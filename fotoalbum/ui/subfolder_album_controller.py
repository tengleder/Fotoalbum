"""Background controller creating albums from subfolders with progress & cancel."""

from __future__ import annotations

import threading
from collections.abc import Callable

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QProgressBar, QPushButton, QWidget

from fotoalbum.application.album_service import AlbumService
from fotoalbum.domain.models import SubfolderAlbumResult
from fotoalbum.domain.protocols import ProgressCallback, StatusCallback

from .album_add_dialog import subfolder_result_status
from .album_export_controller import AlbumExportController
from .album_viewer_tab import AlbumViewerTab
from .controller import LibraryController
from .i18n import Translator
from .thumbnail_loader import AsyncThumbnailLoader
from .worker import TaskWorker


def create_album_workers(
    *,
    parent_widget: QWidget,
    album_service: AlbumService,
    controller: LibraryController,
    loader: AsyncThumbnailLoader,
    translator: Translator,
    album_tab: AlbumViewerTab,
    get_font_size: Callable[[], int],
    on_status: Callable[[str, dict[str, object]], None],
    on_error: Callable[[str], None],
    on_subfolders_completed: Callable[[], None],
    progress_bar: QProgressBar | None,
    cancel_button: QPushButton | None,
) -> tuple[AlbumExportController, SubfolderAlbumController]:
    """Create linked export and subfolder-generation background controllers."""
    exporter = AlbumExportController(
        parent_widget=parent_widget,
        loader=loader,
        translator=translator,
        album_tab=album_tab,
        get_font_size=get_font_size,
        is_sync_busy=lambda: controller.is_busy,
        on_status=on_status,
        on_error=on_error,
        progress_bar=progress_bar,
        cancel_button=cancel_button,
    )
    subfolder_gen = SubfolderAlbumController(
        parent_widget=parent_widget,
        album_service=album_service,
        controller=controller,
        loader=loader,
        translator=translator,
        album_tab=album_tab,
        is_export_busy=lambda: exporter.is_busy,
        on_status=on_status,
        on_error=on_error,
        on_completed=on_subfolders_completed,
        progress_bar=progress_bar,
        cancel_button=cancel_button,
    )
    return exporter, subfolder_gen


class SubfolderAlbumController(QObject):
    """Run subfolder-to-album generation off the UI thread with live progress."""

    def __init__(
        self,
        *,
        parent_widget: QWidget,
        album_service: AlbumService,
        controller: LibraryController,
        loader: AsyncThumbnailLoader,
        translator: Translator,
        album_tab: AlbumViewerTab,
        is_export_busy: Callable[[], bool],
        on_status: Callable[[str, dict[str, object]], None],
        on_error: Callable[[str], None],
        on_completed: Callable[[], None],
        progress_bar: QProgressBar | None = None,
        cancel_button: QPushButton | None = None,
    ) -> None:
        """Initialize the controller with album/library services and UI hooks."""
        super().__init__(parent_widget)
        self._parent_widget = parent_widget
        self._service = album_service
        self._controller = controller
        self._loader = loader
        self._translator = translator
        self._album_tab = album_tab
        self._is_export_busy = is_export_busy
        self._on_status = on_status
        self._on_error = on_error
        self._on_completed = on_completed
        self._progress_bar = progress_bar
        self._cancel_button = cancel_button
        self._worker: TaskWorker | None = None

    @property
    def is_busy(self) -> bool:
        """Return ``True`` while subfolder album creation is running."""
        return self._worker is not None and self._worker.isRunning()

    def _backup_busy(self) -> bool:
        backup_ctrl = getattr(self._parent_widget, "backup_controller", None)
        return bool(backup_ctrl is not None and backup_ctrl.is_busy)

    def start(self) -> bool:
        """Launch background album generation from indexed picture subfolders."""
        if self.is_busy:
            self._on_status("status.albums_from_subfolders_busy", {})
            return False
        if self._controller.is_busy:
            self._on_status("status.busy", {})
            return False
        if self._is_export_busy():
            self._on_status("status.export_busy", {})
            return False
        if self._backup_busy():
            self._on_status("status.backup_busy", {})
            return False
        people_ctrl = getattr(self._parent_widget, "people_controller", None)
        if people_ctrl is not None and people_ctrl.is_busy:
            self._on_status("status.faces_busy", {})
            return False

        def run_task(
            _status_callback: StatusCallback,
            progress_callback: ProgressCallback,
            cancel_event: threading.Event,
        ) -> SubfolderAlbumResult:
            summary = self._controller.service.query_library()
            return self._service.generate_albums_from_subfolders(
                summary.pictures,
                summary.source_dirs,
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
        self._album_tab.set_subfolder_busy(True)
        if self._progress_bar is not None:
            self._progress_bar.setRange(0, 0)
            self._progress_bar.setFormat(
                self._translator.t("progress.albums_from_subfolders_preparing")
            )
            self._progress_bar.setVisible(True)
        if self._cancel_button is not None:
            self._cancel_button.setVisible(True)
        self._on_status("status.albums_from_subfolders_running", {})
        worker.start()
        return True

    def cancel(self) -> bool:
        """Request cooperative cancellation of active subfolder album creation."""
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()
            self._on_status("status.albums_from_subfolders_cancelling", {})
            return True
        return False

    def wait_for_idle(self, timeout_ms: int = 2000) -> bool:
        """Wait for the active background worker to finish."""
        return True if self._worker is None else self._worker.wait(timeout_ms)

    def shutdown(self, timeout_ms: int = 2000) -> None:
        """Cancel and wait cooperatively during window close."""
        if self.is_busy:
            self.cancel()
            self.wait_for_idle(timeout_ms)

    def _handle_progress(self, completed: int, total: int) -> None:
        if self._progress_bar is None or total <= 0:
            return
        percent = int((completed * 100) / total)
        self._progress_bar.setRange(0, total)
        self._progress_bar.setValue(completed)
        self._progress_bar.setFormat(
            self._translator.t(
                "progress.albums_from_subfolders",
                completed=completed,
                total=total,
                percent=percent,
            )
        )

    def _handle_succeeded(self, payload: object) -> None:
        if not isinstance(payload, SubfolderAlbumResult):
            return
        self._on_completed()
        key, params = subfolder_result_status(payload)
        self._on_status(key, params)

    def _handle_failed(self, _error: object) -> None:
        self._on_error("error.unexpected")

    def _handle_finished(self) -> None:
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()
        self._album_tab.set_subfolder_busy(False)
        if (
            not self._controller.is_busy
            and not self._is_export_busy()
            and not self._backup_busy()
        ):
            if self._progress_bar is not None:
                self._progress_bar.setVisible(False)
            if self._cancel_button is not None:
                self._cancel_button.setVisible(False)
            self._loader.set_background_paused(False)
