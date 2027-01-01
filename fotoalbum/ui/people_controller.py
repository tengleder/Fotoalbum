"""Background controller for the People (Personen) local face-detection tab."""

from __future__ import annotations

import threading
from typing import Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QInputDialog, QMessageBox

from fotoalbum.application.face_service import FaceLibraryService
from fotoalbum.domain.face_models import FaceRepository, FaceScanSummary
from fotoalbum.domain.protocols import (
    ProgressCallback,
    StatusCallback,
    ThumbnailProvider,
)

from .worker import TaskWorker


class PeopleController(QObject):
    """Coordinate incremental face scanning, live filtering, and album saving."""

    def __init__(
        self,
        window: Any,
        face_service: FaceLibraryService | None,
    ) -> None:
        """Bind ``face_service`` to ``MainWindow`` widgets and progress bar."""
        super().__init__(window)
        self._win = window
        self._service = face_service
        self._worker: TaskWorker | None = None
        self._last_matched_ids: frozenset[int] = frozenset()

        w = window
        w.people_tab.scan_requested.connect(self.start_scan)
        w.people_tab.filters_changed.connect(self.apply_filters)
        w.people_tab.save_album_requested.connect(self.save_to_album)
        self.apply_filters()

    @property
    def is_busy(self) -> bool:
        """Return ``True`` while a background face scan is active."""
        return self._worker is not None and self._worker.isRunning()

    def replace_backend(
        self,
        repository: FaceRepository | None,
        thumbnails: ThumbnailProvider | None = None,
    ) -> None:
        """Swap face storage after a database switch, reset, or restore."""
        if self._service is not None and repository is not None:
            self._service.set_backend(repository, thumbnails)
        self._win.people_tab.clear_image_cache()
        self.apply_filters()

    def apply_filters(self) -> None:
        """Run an instant SQL filter query and refresh the People preview grid."""
        w = self._win
        if self._service is None:
            w.people_tab.set_results((), scanned_count=0, total_count=0)
            self._last_matched_ids = frozenset()
            return
        total = w._controller.service.count_pictures()
        scanned = self._service.count_scanned_pictures()
        criteria = w.people_tab.current_criteria()
        summary = self._service.query_people_summary(criteria, total)
        self._last_matched_ids = frozenset(
            pic.picture_id for pic in summary.pictures if pic.picture_id is not None
        )
        w.people_tab.set_results(
            summary.pictures,
            scanned_count=scanned,
            total_count=total,
        )

    def _can_start_scan(self) -> bool:
        w = self._win
        if self._service is None:
            return False
        if self.is_busy:
            w._set_status("status.faces_busy", {})
            return False
        if w._controller.is_busy:
            w._set_status("status.busy", {})
            return False
        if w.backup_controller.is_busy:
            w._set_status("status.backup_busy", {})
            return False
        ac = w.album_coordinator
        if ac is not None and ac.is_busy:
            key = (
                "status.albums_from_subfolders_busy"
                if ac.is_subfolder_busy
                else "status.export_busy"
            )
            w._set_status(key, {})
            return False
        return True

    def start_scan(self) -> bool:
        """Launch incremental background face detection with progress & Cancel."""
        if not self._can_start_scan() or self._service is None:
            return False
        w = self._win
        pictures = w._controller.service.query_library().pictures
        if not pictures:
            w._set_status("status.faces_empty", {})
            return False

        service = self._service

        def run_task(
            _status: StatusCallback,
            progress: ProgressCallback,
            cancel_event: threading.Event,
        ) -> FaceScanSummary:
            return service.scan_pictures(
                pictures,
                progress_callback=progress,
                cancel_event=cancel_event,
            )

        worker = TaskWorker(run_task)
        self._worker = worker
        worker.progress_changed.connect(self._handle_progress)
        worker.succeeded.connect(self._handle_succeeded)
        worker.failed.connect(self._handle_failed)
        worker.finished.connect(self._handle_finished)

        w._loader.set_background_paused(True)
        w.people_tab.set_busy(True)
        w.progress_bar.setRange(0, len(pictures))
        w.progress_bar.setValue(0)
        w.progress_bar.setFormat(
            w._translator.t(
                "progress.scanning_faces",
                completed=0,
                total=len(pictures),
                percent=0,
            )
        )
        w.progress_bar.setVisible(True)
        w.cancel_sync_button.setVisible(True)
        w._set_status("status.scanning_faces", {})
        worker.start()
        return True

    def cancel(self) -> bool:
        """Request cooperative cancellation of the active face scan."""
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()
            self._win._set_status("status.faces_cancelling", {})
            return True
        return False

    def wait_for_idle(self, timeout_ms: int = 2000) -> bool:
        """Wait for the active background face scan thread to exit."""
        return True if self._worker is None else self._worker.wait(timeout_ms)

    def shutdown(self, timeout_ms: int = 2000) -> None:
        """Cancel and wait cooperatively during window close."""
        if self.is_busy:
            self.cancel()
            self.wait_for_idle(timeout_ms)

    def save_to_album(self) -> bool:
        """Prompt for an album name and save the currently filtered faces to it."""
        w = self._win
        ac = w.album_coordinator
        if ac is None or not self._last_matched_ids:
            return False
        t = w._translator.t
        default_name = t("people.default_album_name")
        raw_name, ok = QInputDialog.getText(
            w,
            t("dialog.save_people_album_title"),
            t("dialog.save_people_album_prompt"),
            text=default_name,
        )
        if not ok:
            return False
        name = raw_name.strip()
        if not name:
            w._show_error("error.album_empty_name")
            return False

        existing = next(
            (
                a
                for a in ac._service.list_albums()
                if a.name.casefold() == name.casefold()
            ),
            None,
        )
        if existing is None:
            album = ac._service.create_album(name)
            ac._service.set_album_picture_ids(album.album_id, self._last_matched_ids)
        else:
            box = QMessageBox(w)
            box.setIcon(QMessageBox.Icon.Question)
            box.setWindowTitle(t("dialog.save_people_album_exists_title"))
            box.setText(t("dialog.save_people_album_exists_body", name=existing.name))
            replace_btn = box.addButton(
                t("button.replace_album"), QMessageBox.ButtonRole.AcceptRole
            )
            add_btn = box.addButton(
                t("button.add_to_existing_album"), QMessageBox.ButtonRole.ActionRole
            )
            cancel_btn = box.addButton(
                t("button.cancel"), QMessageBox.ButtonRole.RejectRole
            )
            box.setDefaultButton(replace_btn)
            box.exec()
            clicked = box.clickedButton()
            if clicked == cancel_btn:
                return False
            if clicked == replace_btn:
                ac._service.set_album_picture_ids(
                    existing.album_id, self._last_matched_ids
                )
            elif clicked == add_btn:
                current_ids = ac._service.get_album_picture_ids(existing.album_id)
                ac._service.set_album_picture_ids(
                    existing.album_id, current_ids | self._last_matched_ids
                )
            album = existing

        ac.refresh()
        w._set_status(
            "status.people_saved_album",
            {"name": album.name, "count": len(self._last_matched_ids)},
        )
        return True

    def _handle_progress(self, completed: int, total: int) -> None:
        if total <= 0:
            return
        percent = int((completed * 100) / total)
        self._win.progress_bar.setRange(0, total)
        self._win.progress_bar.setValue(completed)
        self._win.progress_bar.setFormat(
            self._win._translator.t(
                "progress.scanning_faces",
                completed=completed,
                total=total,
                percent=percent,
            )
        )

    def _handle_succeeded(self, payload: object) -> None:
        if not isinstance(payload, FaceScanSummary):
            return
        self.apply_filters()
        if payload.cancelled:
            self._win._set_status(
                "status.faces_cancelled", {"scanned": payload.scanned_count}
            )
        elif payload.scanned_count == 0 and payload.skipped_unavailable == 0:
            self._win._set_status("status.faces_up_to_date", {})
        else:
            self._win._set_status(
                "status.faces_done",
                {
                    "found": payload.faces_found_pictures,
                    "scanned": payload.scanned_count,
                },
            )

    def _handle_failed(self, _error: object) -> None:
        self._win._show_error("error.unexpected")

    def _handle_finished(self) -> None:
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()
        w = self._win
        w.people_tab.set_busy(False)
        ac = w.album_coordinator
        other_busy = (
            w._controller.is_busy
            or w.backup_controller.is_busy
            or (ac is not None and ac.is_busy)
        )
        if not other_busy:
            w.progress_bar.setVisible(False)
            w.cancel_sync_button.setVisible(False)
            w._loader.set_background_paused(False)


def create_people_controller(
    window: Any,
    face_service: FaceLibraryService | None,
) -> PeopleController:
    """Create and attach a :class:`PeopleController` to ``window``."""
    return PeopleController(window, face_service)
