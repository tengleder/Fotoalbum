"""Background worker thread keeping the Qt event loop responsive."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QThread, Signal

from fotoalbum.domain.protocols import ProgressCallback, StatusCallback

BackgroundTask = Callable[[StatusCallback, ProgressCallback], Any]
"""Callable executed inside :class:`TaskWorker` with status/progress callbacks."""


class TaskWorker(QThread):
    r"""Execute one callable outside the Qt main thread and emit results.

    Progress emissions are throttled to at most roughly 100 updates per run
    (always including the first and final item) so scanning large archives such
    as ``E:\RENATE_BILDER`` never floods the Qt event loop.

    Attributes:
        status_changed: Signal emitting structured
            :class:`~fotoalbum.domain.models.ScanStatus` updates.
        progress_changed: Signal emitting throttled ``(completed, total)`` counts.
        succeeded: Signal emitting the callable's return value upon completion.
        failed: Signal emitting the raised ``Exception`` instance on failure.
    """

    status_changed = Signal(object)
    progress_changed = Signal(int, int)
    succeeded = Signal(object)
    failed = Signal(object)

    def __init__(self, task: BackgroundTask) -> None:
        """Configure the worker thread with the task to run.

        Args:
            task: Callable accepting ``(status_callback, progress_callback)``.
        """
        super().__init__()
        self._task = task

    def _report_progress(self, completed: int, total: int) -> None:
        """Emit throttled progress updates including the first and final item.

        Args:
            completed: Number of completed items (1-indexed).
            total: Total number of items to process.
        """
        if total <= 0:
            self.progress_changed.emit(completed, total)
            return
        step = max(1, total // 100)
        if completed == 1 or completed == total or completed % step == 0:
            self.progress_changed.emit(completed, total)

    def run(self) -> None:
        """Run the task and forward its outcome via Qt signals."""
        try:
            result = self._task(
                self.status_changed.emit,
                self._report_progress,
            )
        except Exception as error:
            self.failed.emit(error)
            return

        self.succeeded.emit(result)


class SimpleWorker(QThread):
    """Execute a zero-argument callable off the Qt main thread."""

    succeeded = Signal(object)
    failed = Signal(object)

    def __init__(self, task: Callable[[], Any]) -> None:
        """Configure the worker thread with a zero-argument callable."""
        super().__init__()
        self._task = task

    def run(self) -> None:
        """Execute ``task`` and emit either ``succeeded`` or ``failed``."""
        try:
            result = self._task()
        except Exception as error:
            self.failed.emit(error)
            return
        self.succeeded.emit(result)
