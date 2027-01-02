"""Background controller creating and tidying folder albums after a preview."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QProgressBar, QPushButton, QWidget

from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.folder_album_service import FolderAlbumService
from fotoalbum.domain.models import SubfolderAlbumResult

from .album_add_dialog import subfolder_result_status
from .album_export_controller import AlbumExportController
from .album_viewer_tab import AlbumViewerTab
from .controller import LibraryController
from .folder_album_dialog import choose_albums_to_create, choose_albums_to_delete
from .i18n import Translator
from .thumbnail_loader import AsyncThumbnailLoader
from .worker import BackgroundTask, TaskWorker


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
        get_font_size=get_font_size,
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
        get_font_size: Callable[[], int],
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
        self._service = FolderAlbumService(album_service)
        self._get_font_size = get_font_size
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
        self._continue_with: Callable[[Any], None] | None = None
        self._result: Any = None
        self._shutting_down = False

    @property
    def is_busy(self) -> bool:
        """Return ``True`` while subfolder album creation is running."""
        return self._worker is not None and self._worker.isRunning()

    def _backup_busy(self) -> bool:
        backup_ctrl = getattr(self._parent_widget, "backup_controller", None)
        return bool(backup_ctrl is not None and backup_ctrl.is_busy)

    def _can_start(self) -> bool:
        people = getattr(self._parent_widget, "people_controller", None)
        for busy, key in (
            (self.is_busy, "status.albums_from_subfolders_busy"),
            (self._controller.is_busy, "status.busy"),
            (self._is_export_busy(), "status.export_busy"),
            (self._backup_busy(), "status.backup_busy"),
            (people is not None and people.is_busy, "status.faces_busy"),
        ):
            if busy:
                self._on_status(key, {})
                return False
        return True

    def start(self) -> bool:
        """Analyze the folders, then show a preview of possible albums."""
        query = self._controller.service.query_library
        return self._run(
            lambda _status, _progress, _cancel: self._service.suggest(query()),
            self._preview_creation,
            "status.folders_checking",
        )

    def start_clean_up(self) -> bool:
        """Find unneeded folder albums, then show a preview before deleting."""
        query = self._controller.service.query_library
        return self._run(
            lambda _status, _progress, _cancel: self._service.find_cleanup(query()),
            self._preview_clean_up,
            "status.folders_checking",
        )

    def _preview_creation(self, suggestions: Any) -> None:
        if not suggestions:
            self._on_status("status.albums_from_subfolders_unchanged", {})
            return
        chosen = choose_albums_to_create(
            self._parent_widget, self._translator, suggestions, self._get_font_size()
        )
        if not chosen:
            self._on_status("status.albums_from_subfolders_declined", {})
            return
        self._run(
            lambda _status, progress, cancel: self._service.create(
                chosen, progress_callback=progress, cancel_event=cancel
            ),
            self._report_creation,
            "status.albums_from_subfolders_running",
        )

    def _report_creation(self, result: Any) -> None:
        self._on_completed()
        if isinstance(result, SubfolderAlbumResult):
            self._on_status(*subfolder_result_status(result))

    def _preview_clean_up(self, candidates: Any) -> None:
        if not candidates:
            self._on_status("status.albums_cleanup_none", {})
            return
        chosen = choose_albums_to_delete(
            self._parent_widget, self._translator, candidates, self._get_font_size()
        )
        if not chosen:
            self._on_status("status.albums_cleanup_declined", {})
            return
        self._run(
            lambda _status, _progress, _cancel: self._service.clean_up(chosen),
            self._report_clean_up,
            "status.albums_cleanup_running",
            error_key="error.albums_cleanup_failed",
        )

    def _report_clean_up(self, deleted: Any) -> None:
        self._on_completed()
        self._on_status("status.albums_cleanup_done", {"count": deleted})

    def _run(
        self,
        task: BackgroundTask,
        continue_with: Callable[[Any], None],
        status_key: str,
        *,
        error_key: str = "error.unexpected",
    ) -> bool:
        """Run ``task`` in the background and pass its result on afterwards."""
        if self._shutting_down or not self._can_start():
            return False
        worker = TaskWorker(task)
        self._worker, self._continue_with = worker, continue_with
        self._result = None
        worker.progress_changed.connect(self._handle_progress)
        worker.succeeded.connect(self._handle_succeeded)
        worker.failed.connect(lambda _error: self._handle_failed(error_key))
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
        self._on_status(status_key, {})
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
        self._shutting_down = True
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
        self._result = payload

    def _handle_failed(self, error_key: str) -> None:
        self._continue_with = None
        self._on_error(error_key)

    def _handle_finished(self) -> None:
        worker, continue_with = self._worker, self._continue_with
        self._worker = self._continue_with = None
        cancelled = worker is not None and worker.cancel_event.is_set()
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
        if continue_with is None or self._shutting_down:
            return
        if cancelled and not isinstance(self._result, (SubfolderAlbumResult, int)):
            # Cancelled while still checking the folders: nothing was changed.
            self._on_status("status.albums_from_subfolders_declined", {})
            return
        continue_with(self._result)
