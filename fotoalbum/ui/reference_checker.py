"""Background coordinator checking whether disk references match the catalog."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QWidget

from fotoalbum.application.config import build_config
from fotoalbum.domain.errors import SyncCancelledError
from fotoalbum.domain.reference_check import ReferenceCheckResult, normalize_path_key

from .controller import LibraryController
from .i18n import Translator
from .reference_check_dialog import (
    ReferenceWarningBanner,
    prompt_reference_update,
    show_originals_unavailable_warning,
)
from .worker import SimpleWorker


def folders_differ_from_saved(
    selected_folders: tuple[str, ...],
    saved_folders: tuple[Path, ...],
) -> bool:
    """Return ``True`` when normalized UI folders differ from persisted folders."""
    ui_dirs = build_config(selected_folders).source_dirs
    ui_keys = {normalize_path_key(path) for path in ui_dirs}
    saved_keys = {normalize_path_key(path) for path in saved_folders}
    return ui_keys != saved_keys


class ReferenceCheckCoordinator(QObject):
    """Run non-blocking reference checks and manage prompt/warning deduplication."""

    changes_detected = Signal(object)

    def __init__(
        self,
        controller: LibraryController,
        parent: QObject | None = None,
    ) -> None:
        """Initialize the coordinator bound to ``controller``."""
        super().__init__(parent)
        self._controller = controller
        self._worker: SimpleWorker | None = None
        self._generation = 0
        self._dismissed_signature: tuple[object, ...] | None = None

    def reset_dismissed(self) -> None:
        """Clear any previously rejected mismatch snapshot."""
        self._dismissed_signature = None

    def start_check(
        self,
        *,
        expected_folders: tuple[Path, ...] | None = None,
        recursive: bool = True,
    ) -> bool:
        """Start a background reference comparison if idle.

        Returns:
            ``True`` when a new check worker was started, ``False`` if skipped.
        """
        if self._controller.is_busy:
            return False
        if self._worker is not None and self._worker.isRunning():
            return False

        self._generation += 1
        generation = self._generation
        service = self._controller.service

        def run_check() -> ReferenceCheckResult:
            try:
                return service.check_references(
                    expected_folders=expected_folders,
                    recursive=recursive,
                    cancel_event=worker.cancel_event,
                )
            except SyncCancelledError:
                return ReferenceCheckResult()

        worker = SimpleWorker(run_check)
        self._worker = worker
        worker.succeeded.connect(
            lambda result, gen=generation: self._handle_result(gen, result)
        )
        worker.finished.connect(self._handle_finished)
        worker.start()
        return True

    def present_changes(
        self,
        parent: QWidget,
        result: object,
        translator: Translator,
        warning_banner: ReferenceWarningBanner,
        *,
        on_accept: Callable[[], None],
        on_warning_status: Callable[[], None],
    ) -> None:
        """Prompt the user on new mismatches, or warn clearly if rejected."""
        if not isinstance(result, ReferenceCheckResult) or not result.has_changes:
            return
        if self._controller.is_busy or result.signature == self._dismissed_signature:
            return
        if prompt_reference_update(parent, result, translator):
            self._dismissed_signature = None
            on_accept()
            return
        self._dismissed_signature = result.signature
        warning_banner.setVisible(True)
        on_warning_status()
        show_originals_unavailable_warning(parent, translator)

    def cancel_pending(self) -> None:
        """Invalidate and cooperatively cancel any in-flight check."""
        self._generation += 1
        if self._worker is not None and self._worker.isRunning():
            self._worker.request_cancel()

    def wait_for_idle(self, timeout_ms: int = 5000) -> bool:
        """Wait for any running reference check thread to finish."""
        return True if self._worker is None else self._worker.wait(timeout_ms)

    def _handle_result(self, generation: int, result: object) -> None:
        if generation != self._generation:
            return
        if isinstance(result, ReferenceCheckResult) and result.has_changes:
            self.changes_detected.emit(result)

    def _handle_finished(self) -> None:
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()
