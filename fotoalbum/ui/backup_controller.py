"""Background controller orchestrating full ``.tar`` backup and restore."""

from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QFileDialog

from fotoalbum import __version__
from fotoalbum.domain.errors import (
    BackupTargetError,
    InvalidBackupArchiveError,
    MissingBackupPartsError,
)
from fotoalbum.domain.models import FullBackupResult, RestoreBackupResult
from fotoalbum.domain.protocols import (
    BackupService,
    CatalogInstaller,
    ProgressCallback,
    StatusCallback,
)

from .backup_install import (
    check_free_space,
    handle_backup_succeeded,
    handle_restore_succeeded,
)
from .backup_panel import confirm_restore_backup
from .worker import TaskWorker


class BackupRestoreController(QObject):
    """Run uncompressed 3.5 GB multi-part ``.tar`` backup & restore off UI thread."""

    def __init__(
        self,
        window: Any,
        backup_service: BackupService | None,
        catalog_installer: CatalogInstaller | None,
    ) -> None:
        """Bind backup/restore ports to ``MainWindow`` widgets and state."""
        super().__init__(window)
        self._win = window
        self._service = backup_service
        self._installer = catalog_installer
        self._worker: TaskWorker | None = None
        self._mode: str = ""
        self._shutting_down = False

    @property
    def is_busy(self) -> bool:
        """Return ``True`` while a backup or restore worker is active."""
        return self._worker is not None and self._worker.isRunning()

    def _can_start(self) -> bool:
        w = self._win
        if self._service is None:
            return False
        if self.is_busy:
            w._set_status("status.backup_busy", {})
            return False
        if w._controller.is_busy:
            w._set_status("status.busy", {})
            return False
        if w.people_controller.is_busy:
            w._set_status("status.faces_busy", {})
            return False
        if w.album_coordinator is not None and w.album_coordinator.is_busy:
            key = (
                "status.albums_from_subfolders_busy"
                if w.album_coordinator.is_subfolder_busy
                else "status.export_busy"
            )
            w._set_status(key, {})
            return False
        return True

    def start_backup(self) -> bool:
        """Prompt for a ``.tar`` path and back up all pictures + catalog DB."""
        if not self._can_start() or self._service is None:
            return False
        w = self._win
        summary = w._controller.service.query_library()
        if not summary.pictures:
            w._set_status("status.backup_empty", {})
            return False
        default_name = f"Fotoalbum-Backup-{datetime.now().strftime('%Y%m%d')}.tar"
        w._loader.set_background_paused(True)
        try:
            chosen, _ = QFileDialog.getSaveFileName(
                w,
                w._translator.t("dialog.backup_save_title"),
                default_name,
                "TAR Archive (*.tar)",
            )
        finally:
            w._loader.set_background_paused(False)
        if not chosen:
            return False
        archive_path = Path(chosen)
        if archive_path.suffix.lower() != ".tar":
            archive_path = archive_path.with_suffix(".tar")
        needed = self._service.estimate_backup_bytes(w._data_dir, summary.pictures)
        if not check_free_space(w, archive_path.parent, needed):
            return False

        album_count = (
            len(w.album_coordinator._service.list_albums())
            if w.album_coordinator is not None
            else 0
        )
        service, data_dir = self._service, w._data_dir

        def run_task(
            _status: StatusCallback,
            progress: ProgressCallback,
            cancel: threading.Event,
        ) -> FullBackupResult:
            return service.create_backup(
                archive_path,
                data_dir,
                summary.source_dirs,
                summary.pictures,
                album_count,
                app_version=__version__,
                progress_callback=progress,
                cancel_event=cancel,
            )

        self._launch("backup", len(summary.pictures), run_task)
        return True

    def start_restore(self) -> bool:
        """Pick a backup ``.tar``, verify all parts, extract, and swap catalog."""
        if not self._can_start() or self._service is None or self._installer is None:
            return False
        w = self._win
        w._loader.set_background_paused(True)
        try:
            chosen, _ = QFileDialog.getOpenFileName(
                w,
                w._translator.t("dialog.restore_open_title"),
                "",
                "TAR Archive (*.tar)",
            )
            if not chosen:
                return False
            try:
                info = self._service.inspect_backup(Path(chosen))
            except MissingBackupPartsError:
                w._show_error("error.backup_missing_parts")
                return False
            except InvalidBackupArchiveError:
                w._show_error("error.backup_invalid_archive")
                return False
            dest_parent = QFileDialog.getExistingDirectory(
                w,
                w._translator.t("dialog.restore_choose_folder_title"),
                "",
                QFileDialog.Option.ShowDirsOnly
                | QFileDialog.Option.DontResolveSymlinks,
            )
        finally:
            w._loader.set_background_paused(False)
        if not dest_parent:
            return False
        target_parent = Path(dest_parent)
        if not check_free_space(w, target_parent, info.estimated_bytes):
            return False
        if not confirm_restore_backup(w, w._translator, info, target_parent):
            return False

        service, data_dir = self._service, w._data_dir

        def run_task(
            _status: StatusCallback,
            progress: ProgressCallback,
            cancel: threading.Event,
        ) -> RestoreBackupResult:
            return service.restore_backup(
                info.archive_path,
                target_parent,
                data_dir,
                progress_callback=progress,
                cancel_event=cancel,
            )

        self._launch("restore", max(1, info.picture_count), run_task)
        return True

    def _launch(self, mode: str, total: int, task: Any) -> None:
        w = self._win
        self._mode = mode
        worker = TaskWorker(task)
        self._worker = worker
        worker.progress_changed.connect(self._on_progress)
        worker.succeeded.connect(self._on_succeeded)
        worker.failed.connect(self._on_failed)
        worker.finished.connect(self._on_finished)

        w._loader.set_background_paused(True)
        w.settings_tab.set_busy(True)
        w.progress_bar.setRange(0, max(1, total))
        w.progress_bar.setValue(0)
        key = "progress.backing_up" if mode == "backup" else "progress.restoring"
        w.progress_bar.setFormat(
            w._translator.t(key, completed=0, total=total, percent=0)
        )
        w.progress_bar.setVisible(True)
        w.cancel_sync_button.setVisible(True)
        w._set_status(
            "status.backing_up" if mode == "backup" else "status.restoring", {}
        )
        worker.start()

    def cancel(self) -> bool:
        """Request cooperative cancellation of active backup or restore."""
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()
            self._win._set_status("status.backup_cancelling", {})
            return True
        return False

    def wait_for_idle(self, timeout_ms: int = 2000) -> bool:
        """Wait for active backup/restore worker thread to finish."""
        return True if self._worker is None else self._worker.wait(timeout_ms)

    def shutdown(self, timeout_ms: int = 2000) -> None:
        """Cancel and wait cooperatively when closing the application."""
        self._shutting_down = True
        if self.is_busy:
            self.cancel()
            # Let a cancelled restore remove its extracted photos before exiting.
            restoring = self._mode == "restore"
            self.wait_for_idle(max(timeout_ms, 30_000) if restoring else timeout_ms)

    def _on_progress(self, completed: int, total: int) -> None:
        w = self._win
        if total <= 0:
            return
        pct = int((completed * 100) / total)
        key = "progress.backing_up" if self._mode == "backup" else "progress.restoring"
        w.progress_bar.setRange(0, total)
        w.progress_bar.setValue(completed)
        w.progress_bar.setFormat(
            w._translator.t(key, completed=completed, total=total, percent=pct)
        )

    def _on_succeeded(self, payload: object) -> None:
        if isinstance(payload, FullBackupResult):
            handle_backup_succeeded(
                self._win, payload, shutting_down=self._shutting_down
            )
        elif isinstance(payload, RestoreBackupResult) and self._installer is not None:
            worker = self._worker
            cancelled = worker is not None and worker.cancel_event.is_set()
            handle_restore_succeeded(
                self._win,
                payload,
                self._installer,
                cancel_requested=cancelled or self._shutting_down,
            )

    def _on_failed(self, error: object) -> None:
        w = self._win
        if isinstance(error, MissingBackupPartsError):
            w._show_error("error.backup_missing_parts")
        elif isinstance(error, InvalidBackupArchiveError):
            w._show_error("error.backup_invalid_archive")
        elif isinstance(error, BackupTargetError):
            w._show_error("error.backup_target_unwritable")
        else:
            w._show_error("error.unexpected")

    def _on_finished(self) -> None:
        w = self._win
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()
        if not w._controller.is_busy:
            w.settings_tab.set_busy(False)
            w.progress_bar.setVisible(False)
            w.cancel_sync_button.setVisible(False)
            w._loader.set_background_paused(False)


def create_backup_controller(
    window: Any,
    backup_service: BackupService | None,
    catalog_installer: CatalogInstaller | None,
) -> BackupRestoreController:
    """Construct a :class:`BackupRestoreController` bound to ``window``."""
    return BackupRestoreController(window, backup_service, catalog_installer)
