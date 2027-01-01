"""Tests for TaskWorker progress throttling, results, and exception signals."""

from __future__ import annotations

import os
import threading
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from fotoalbum.domain.errors import SyncCancelledError
from fotoalbum.domain.protocols import ProgressCallback, StatusCallback
from fotoalbum.ui.worker import TaskWorker


class TaskWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_worker_throttles_progress_for_large_collections(self) -> None:
        worker = TaskWorker(lambda _s, _p, _c: None)
        updates: list[tuple[int, int]] = []
        worker.progress_changed.connect(
            lambda done, total: updates.append((done, total))
        )

        total = 1000
        for completed in range(1, total + 1):
            worker._report_progress(completed, total)

        self.assertEqual(updates[0], (1, total))
        self.assertEqual(updates[-1], (total, total))
        self.assertLessEqual(len(updates), 102)

    def test_worker_emits_succeeded_with_return_value(self) -> None:
        def task(
            _status: StatusCallback,
            _progress: ProgressCallback,
            _cancel: threading.Event,
        ) -> str:
            return "ok"

        worker = TaskWorker(task)
        results: list[object] = []
        worker.succeeded.connect(results.append)
        worker.run()
        self.assertEqual(results, ["ok"])

    def test_worker_emits_cancelled_on_sync_cancelled_error(self) -> None:
        def task(
            _status: StatusCallback,
            _progress: ProgressCallback,
            _cancel: threading.Event,
        ) -> None:
            raise SyncCancelledError("cancelled")

        worker = TaskWorker(task)
        cancelled: list[bool] = []
        errors: list[object] = []
        worker.cancelled.connect(lambda: cancelled.append(True))
        worker.failed.connect(errors.append)
        worker.run()
        self.assertEqual(cancelled, [True])
        self.assertEqual(errors, [])

    def test_worker_emits_failed_with_exception_instance(self) -> None:
        boom = RuntimeError("boom")

        def task(
            _status: StatusCallback,
            _progress: ProgressCallback,
            _cancel: threading.Event,
        ) -> None:
            raise boom

        worker = TaskWorker(task)
        errors: list[object] = []
        worker.failed.connect(errors.append)
        worker.run()
        self.assertEqual(errors, [boom])


if __name__ == "__main__":
    unittest.main()
