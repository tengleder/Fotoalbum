"""Qt controller mediating between :class:`MainWindow` and library services."""

from __future__ import annotations

import threading
from datetime import date
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.errors import (
    InvalidDateRangeError,
    MissingSourceFolderError,
    SourceFolderNotFoundError,
    SourcePathNotDirectoryError,
)
from fotoalbum.domain.models import (
    AppConfig,
    DateRange,
    OrganizationSummary,
    ScanPhase,
    ScanStatus,
)
from fotoalbum.domain.protocols import (
    PictureCatalog,
    ProgressCallback,
    StatusCallback,
)

from .worker import TaskWorker


def _map_status_to_key(status: object) -> tuple[str, dict[str, object]]:
    if isinstance(status, ScanStatus):
        if status.phase is ScanPhase.SCANNING:
            return ("status.scanning", {})
        if status.phase is ScanPhase.INDEXING:
            return ("status.indexing", {})
        if status.phase is ScanPhase.COMPLETED:
            return ("status.found", {"count": status.picture_count})
    return ("status.ready", {})


def _map_error_to_key(error: object) -> str:
    if isinstance(error, MissingSourceFolderError):
        return "error.missing_folder"
    if isinstance(error, InvalidDateRangeError):
        return "error.invalid_date_range"
    if isinstance(error, SourceFolderNotFoundError):
        return "error.folder_not_found"
    if isinstance(error, SourcePathNotDirectoryError):
        return "error.not_a_folder"
    return "error.unexpected"


class LibraryController(QObject):
    """Manage background library sync and instant SQLite date-range queries."""

    busy_changed = Signal(bool)
    status_changed = Signal(str, object)
    progress_changed = Signal(int, int)
    library_updated = Signal(object)
    sync_succeeded = Signal()
    sync_cancelled = Signal()
    operation_failed = Signal(str)

    def __init__(
        self,
        service: PictureLibraryService,
        parent: QObject | None = None,
    ) -> None:
        """Initialize the controller with an injected library service."""
        super().__init__(parent)
        self._service = service
        self._worker: TaskWorker | None = None

    @property
    def is_busy(self) -> bool:
        """Return ``True`` while a background sync worker is running."""
        return self._worker is not None and self._worker.isRunning()

    @property
    def service(self) -> PictureLibraryService:
        """Return the underlying :class:`PictureLibraryService`."""
        return self._service

    def saved_folders(self) -> tuple[Path, ...]:
        """Return persisted source folders directly from the catalog."""
        return self._service.load_saved_folders()

    def load_recursive(self) -> bool:
        """Return the persisted "also search subfolders" setting."""
        return self._service.load_recursive()

    def load_initial_folders(self) -> tuple[Path, ...]:
        """Return saved folders or the read-only test dataset path if available."""
        return self._service.load_initial_folders()

    def load_cached_library(self) -> OrganizationSummary:
        """Load previously indexed pictures immediately without scanning disk."""
        summary = self._service.query_library()
        if summary.picture_count > 0:
            self.library_updated.emit(summary)
            self.status_changed.emit("status.found", {"count": summary.picture_count})
        return summary

    def replace_catalog(self, catalog: PictureCatalog) -> OrganizationSummary:
        """Swap the active catalog backend and emit the reloaded summary."""
        self._service.set_catalog(catalog)
        summary = self._service.query_library()
        self.library_updated.emit(summary)
        return summary

    def start_sync(
        self,
        config: AppConfig,
        *,
        date_range: DateRange | None = None,
        allow_empty: bool = False,
    ) -> bool:
        """Scan folders and update the SQLite catalog on a background thread."""
        if self.is_busy:
            self.status_changed.emit("status.busy", {})
            return False
        if not config.source_dirs and not allow_empty:
            self.status_changed.emit("status.choose_folder", {})
            return False

        def run_task(
            status_callback: StatusCallback,
            progress_callback: ProgressCallback,
            cancel_event: threading.Event,
        ) -> OrganizationSummary:
            return self._service.sync_library(
                config,
                date_range=date_range,
                status_callback=status_callback,
                progress_callback=progress_callback,
                cancel_event=cancel_event,
                allow_empty=allow_empty,
            )

        worker = TaskWorker(run_task)
        self._worker = worker
        worker.status_changed.connect(self._handle_status)
        worker.progress_changed.connect(self.progress_changed.emit)
        worker.succeeded.connect(self._handle_succeeded)
        worker.cancelled.connect(self._handle_cancelled)
        worker.failed.connect(self._handle_failed)
        worker.finished.connect(self._handle_finished)

        self.busy_changed.emit(True)
        worker.start()
        return True

    def cancel_sync(self) -> bool:
        """Request cooperative cancellation of an active background sync."""
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()
            self.status_changed.emit("status.cancelling", {})
            return True
        return False

    def apply_date_filter(self, bounds: tuple[date, date] | None) -> bool:
        """Query the SQLite catalog instantly for the selected date range."""
        try:
            date_range = (
                DateRange(start=bounds[0], end=bounds[1])
                if bounds is not None
                else None
            )
        except InvalidDateRangeError as error:
            self.operation_failed.emit(_map_error_to_key(error))
            return False

        summary = self._service.query_library(date_range=date_range)
        self.library_updated.emit(summary)
        key = "status.filtered" if date_range is not None else "status.found"
        self.status_changed.emit(key, {"count": summary.picture_count})
        return True

    def wait_for_idle(self, timeout_ms: int = 5000) -> bool:
        """Wait for any active background worker thread to complete."""
        return True if self._worker is None else self._worker.wait(timeout_ms)

    def _handle_status(self, status: object) -> None:
        key, params = _map_status_to_key(status)
        self.status_changed.emit(key, params)

    def _handle_succeeded(self, result: object) -> None:
        self.library_updated.emit(result)
        self.sync_succeeded.emit()
        if (
            isinstance(result, OrganizationSummary)
            and not result.source_dirs
            and (result.total_catalog_count or 0) == 0
        ):
            self.status_changed.emit("status.catalog_cleared", {})

    def _handle_cancelled(self) -> None:
        self.status_changed.emit("status.sync_cancelled", {})
        self.sync_cancelled.emit()

    def _handle_failed(self, error: object) -> None:
        self.operation_failed.emit(_map_error_to_key(error))

    def _handle_finished(self) -> None:
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()
        self.busy_changed.emit(False)
