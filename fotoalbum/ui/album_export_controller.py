"""Background controller for exporting album pictures with progress & cancel."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QProgressBar, QPushButton, QWidget

from fotoalbum.application.album_export import export_album_pictures
from fotoalbum.domain.errors import AlbumExportTargetError
from fotoalbum.domain.models import Album, AlbumExportResult, PictureItem
from fotoalbum.domain.protocols import ProgressCallback, StatusCallback

from .album_export_dialog import run_export_album_dialog, show_export_result_dialog
from .album_viewer_tab import AlbumViewerTab
from .i18n import Translator
from .thumbnail_loader import AsyncThumbnailLoader
from .worker import TaskWorker


class AlbumExportController(QObject):
    """Coordinate album export dialog, background copying, and cancellation."""

    def __init__(
        self,
        *,
        parent_widget: QWidget,
        loader: AsyncThumbnailLoader,
        translator: Translator,
        album_tab: AlbumViewerTab,
        get_font_size: Callable[[], int],
        is_sync_busy: Callable[[], bool],
        on_status: Callable[[str, dict[str, object]], None],
        on_error: Callable[[str], None],
        progress_bar: QProgressBar | None = None,
        cancel_button: QPushButton | None = None,
    ) -> None:
        """Initialize the controller with UI hooks and optional progress widgets."""
        super().__init__(parent_widget)
        self._parent_widget = parent_widget
        self._loader = loader
        self._translator = translator
        self._album_tab = album_tab
        self._get_font_size = get_font_size
        self._is_sync_busy = is_sync_busy
        self._on_status = on_status
        self._on_error = on_error
        self._progress_bar = progress_bar
        self._cancel_button = cancel_button
        self._last_parent_dir: Path | None = None
        self._worker: TaskWorker | None = None
        self._active_album_name: str = ""
        self._shutting_down = False

    @property
    def is_busy(self) -> bool:
        """Return ``True`` while a background export worker is running."""
        return self._worker is not None and self._worker.isRunning()

    def start_export(
        self,
        album: Album,
        pictures: tuple[PictureItem, ...],
    ) -> bool:
        """Prompt for a destination folder and copy album files in background."""
        if self.is_busy:
            self._on_status("status.export_busy", {})
            return False
        if self._is_sync_busy():
            self._on_status("status.busy", {})
            return False
        people_ctrl = getattr(self._parent_widget, "people_controller", None)
        if people_ctrl is not None and people_ctrl.is_busy:
            self._on_status("status.faces_busy", {})
            return False
        backup_ctrl = getattr(self._parent_widget, "backup_controller", None)
        if backup_ctrl is not None and backup_ctrl.is_busy:
            self._on_status("status.backup_busy", {})
            return False
        album_coord = getattr(self._parent_widget, "album_coordinator", None)
        if album_coord is not None and album_coord.is_subfolder_busy:
            self._on_status("status.albums_from_subfolders_busy", {})
            return False
        if not pictures:
            self._on_status("status.album_export_empty", {})
            return False

        initial_parent = (
            self._last_parent_dir
            if self._last_parent_dir is not None and self._last_parent_dir.is_dir()
            else None
        )
        chosen = run_export_album_dialog(
            album_name=album.name,
            picture_count=len(pictures),
            translator=self._translator,
            initial_parent_dir=initial_parent,
            font_point_size=self._get_font_size(),
            dialog_pause_callback=self._loader.set_background_paused,
            parent=self._parent_widget,
        )
        if chosen is None:
            return False

        parent_dir, target_dir = chosen
        self._last_parent_dir = parent_dir
        self._active_album_name = album.name

        def run_task(
            _status_callback: StatusCallback,
            progress_callback: ProgressCallback,
            cancel_event: threading.Event,
        ) -> AlbumExportResult:
            return export_album_pictures(
                pictures,
                target_dir,
                progress_callback=progress_callback,
                cancel_event=cancel_event,
            )

        worker = TaskWorker(run_task)
        self._worker = worker
        worker.progress_changed.connect(self._handle_progress)
        worker.succeeded.connect(self._handle_succeeded)
        worker.failed.connect(self._handle_failed)
        worker.finished.connect(self._handle_finished)

        self._loader.set_background_paused(True)
        self._album_tab.set_export_busy(True)
        if self._progress_bar is not None:
            self._progress_bar.setRange(0, len(pictures))
            self._progress_bar.setValue(0)
            self._progress_bar.setFormat(
                self._translator.t(
                    "progress.exporting",
                    completed=0,
                    total=len(pictures),
                    percent=0,
                )
            )
            self._progress_bar.setVisible(True)
        if self._cancel_button is not None:
            self._cancel_button.setVisible(True)
        self._on_status("status.exporting", {"name": album.name})
        worker.start()
        return True

    def cancel_export(self) -> bool:
        """Request cooperative cancellation of an active background export."""
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()
            self._on_status("status.export_cancelling", {})
            return True
        return False

    def wait_for_idle(self, timeout_ms: int = 2000) -> bool:
        """Wait for any active background export thread to finish."""
        return True if self._worker is None else self._worker.wait(timeout_ms)

    def shutdown(self, timeout_ms: int = 2000) -> None:
        """Cancel and wait cooperatively for an active export during exit."""
        self._shutting_down = True
        if self.is_busy:
            self.cancel_export()
            self.wait_for_idle(timeout_ms)

    def _handle_progress(self, completed: int, total: int) -> None:
        if self._progress_bar is None or total <= 0:
            return
        percent = int((completed * 100) / total)
        self._progress_bar.setRange(0, total)
        self._progress_bar.setValue(completed)
        self._progress_bar.setFormat(
            self._translator.t(
                "progress.exporting",
                completed=completed,
                total=total,
                percent=percent,
            )
        )

    def _handle_succeeded(self, payload: object) -> None:
        if not isinstance(payload, AlbumExportResult):
            return
        album_name = self._active_album_name
        if payload.cancelled:
            self._on_status(
                "status.export_cancelled",
                {
                    "name": album_name,
                    "copied": payload.copied_count,
                    "total": payload.total_count,
                },
            )
            return
        if payload.skipped_count > 0:
            self._on_status(
                "status.album_exported_partial",
                {
                    "name": album_name,
                    "copied": payload.copied_count,
                    "skipped": payload.skipped_count,
                    "path": str(payload.target_dir),
                },
            )
        else:
            self._on_status(
                "status.album_exported",
                {
                    "name": album_name,
                    "copied": payload.copied_count,
                    "path": str(payload.target_dir),
                },
            )
        if not self._shutting_down:
            show_export_result_dialog(
                self._parent_widget, self._translator, album_name, payload
            )

    def _handle_failed(self, error: object) -> None:
        if isinstance(error, AlbumExportTargetError):
            self._on_error("error.export_target_unwritable")
            return
        self._on_error("error.unexpected")

    def _handle_finished(self) -> None:
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()
        self._album_tab.set_export_busy(False)
        if not self._is_sync_busy():
            if self._progress_bar is not None:
                self._progress_bar.setVisible(False)
            if self._cancel_button is not None:
                self._cancel_button.setVisible(False)
            self._loader.set_background_paused(False)
