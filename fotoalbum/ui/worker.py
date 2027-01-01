"""Background worker threads with cooperative cancellation and throttling."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QThread, Signal

from fotoalbum.domain.errors import SyncCancelledError
from fotoalbum.domain.protocols import ProgressCallback, StatusCallback

BackgroundTask = Callable[
    [StatusCallback, ProgressCallback, threading.Event],
    Any,
]
"""Callable executed inside :class:`TaskWorker` with status/progress/cancel."""


class TaskWorker(QThread):
    """Execute one cancellable callable outside the Qt main thread."""

    status_changed = Signal(object)
    progress_changed = Signal(int, int)
    succeeded = Signal(object)
    cancelled = Signal()
    failed = Signal(object)

    def __init__(self, task: BackgroundTask) -> None:
        """Configure the worker thread with the task to run."""
        super().__init__()
        self._task = task
        self._cancel_event = threading.Event()

    @property
    def cancel_event(self) -> threading.Event:
        """Return the cooperative cancellation flag for this worker."""
        return self._cancel_event

    def request_cancel(self) -> None:
        """Signal the running task to stop at its next safe checkpoint."""
        self._cancel_event.set()

    def _report_progress(self, completed: int, total: int) -> None:
        """Emit throttled progress updates including the first and final item."""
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
                self._cancel_event,
            )
        except SyncCancelledError:
            self.cancelled.emit()
            return
        except Exception as error:
            self.failed.emit(error)
            return

        self.succeeded.emit(result)


class SimpleWorker(QThread):
    """Execute a zero-argument cancellable callable off the Qt main thread."""

    succeeded = Signal(object)
    failed = Signal(object)

    def __init__(self, task: Callable[[], Any]) -> None:
        """Configure the worker thread with a zero-argument callable."""
        super().__init__()
        self._task = task
        self._cancel_event = threading.Event()

    @property
    def cancel_event(self) -> threading.Event:
        """Return the cooperative cancellation flag for this worker."""
        return self._cancel_event

    def request_cancel(self) -> None:
        """Signal the running task to stop cooperatively."""
        self._cancel_event.set()

    def run(self) -> None:
        """Execute ``task`` and emit either ``succeeded`` or ``failed``."""
        try:
            result = self._task()
        except Exception as error:
            self.failed.emit(error)
            return
        self.succeeded.emit(result)
