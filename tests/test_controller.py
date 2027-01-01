"""Tests for LibraryController lifecycle, status keys, and date filter queries."""

from __future__ import annotations

import os
import threading
import unittest
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop
from PySide6.QtWidgets import QApplication

from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.errors import SourceFolderNotFoundError
from fotoalbum.domain.models import (
    DEFAULT_IMAGE_EXTENSIONS,
    AppConfig,
    DateRange,
    OrganizationSummary,
    PictureItem,
)
from fotoalbum.domain.protocols import ProgressCallback, ScannedFile
from fotoalbum.ui.controller import LibraryController


class _FakeScanner:
    def __init__(self, *, error: Exception | None = None) -> None:
        self._error = error

    def scan_folders(
        self,
        root_dirs: tuple[Path, ...],
        *,
        recursive: bool = True,
        allowed_extensions: frozenset[str] = DEFAULT_IMAGE_EXTENSIONS,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> tuple[ScannedFile, ...]:
        if self._error is not None:
            raise self._error
        return (ScannedFile(Path("pics/a.jpg"), file_size_bytes=2048, mtime_ns=1),)


class _FakeCatalog:
    def __init__(self) -> None:
        self.items: tuple[PictureItem, ...] = ()

    def load_recursive(self) -> bool:
        return True

    def load_folders(self) -> tuple[Path, ...]:
        return (Path("pics"),)

    def save_folders(
        self, folders: tuple[Path, ...], *, recursive: bool = True
    ) -> None:
        pass

    def sync_scanned_files(
        self,
        scanned: tuple[ScannedFile, ...],
        *,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> int:
        self.items = tuple(
            PictureItem(
                path=f.path,
                file_name=f.path.name,
                file_size_bytes=f.file_size_bytes,
                mtime_ns=f.mtime_ns,
                taken_at=datetime(2024, 6, 1),
            )
            for f in scanned
        )
        return len(self.items)

    def query_pictures(
        self, date_range: DateRange | None = None
    ) -> tuple[PictureItem, ...]:
        if date_range is None:
            return self.items
        return tuple(
            p
            for p in self.items
            if (date_range.start is None or p.taken_at.date() >= date_range.start)
            and (date_range.end is None or p.taken_at.date() <= date_range.end)
        )

    def get_date_bounds(self) -> tuple[date | None, date | None]:
        return (date(2024, 6, 1), date(2024, 6, 1)) if self.items else (None, None)

    def count_pictures(self) -> int:
        return len(self.items)

    def delete_pictures(self, picture_ids: Sequence[int]) -> int:
        return 0


class ControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_empty_folders_emits_prompt_without_starting_worker(self) -> None:
        controller = LibraryController(
            PictureLibraryService(_FakeScanner(), _FakeCatalog())
        )
        statuses: list[tuple[str, object]] = []
        controller.status_changed.connect(lambda k, p: statuses.append((k, p)))
        self.assertFalse(controller.start_sync(AppConfig()))
        self.assertEqual(statuses, [("status.choose_folder", {})])

    def test_sync_and_invalid_date_filter(self) -> None:
        controller = LibraryController(
            PictureLibraryService(_FakeScanner(), _FakeCatalog())
        )
        results: list[object] = []
        errors: list[str] = []
        loop = QEventLoop()

        controller.library_updated.connect(results.append)
        controller.operation_failed.connect(errors.append)
        controller.busy_changed.connect(lambda busy: loop.quit() if not busy else None)

        self.assertTrue(controller.start_sync(AppConfig(source_dirs=(Path("pics"),))))
        loop.exec()
        controller.wait_for_idle()
        self.assertEqual(len(results), 1)
        self.assertIsInstance(results[0], OrganizationSummary)

        self.assertFalse(
            controller.apply_date_filter((date(2025, 1, 1), date(2024, 1, 1)))
        )
        self.assertEqual(errors, ["error.invalid_date_range"])
        self.assertTrue(
            controller.apply_date_filter((date(2024, 1, 1), date(2024, 12, 31)))
        )
        self.assertEqual(len(results), 2)

    def test_sync_maps_missing_folder_error_key(self) -> None:
        controller = LibraryController(
            PictureLibraryService(
                _FakeScanner(error=SourceFolderNotFoundError(Path("missing"))),
                _FakeCatalog(),
            )
        )
        errors: list[str] = []
        loop = QEventLoop()
        controller.operation_failed.connect(errors.append)
        controller.busy_changed.connect(lambda busy: loop.quit() if not busy else None)

        controller.start_sync(AppConfig(source_dirs=(Path("missing"),)))
        loop.exec()
        controller.wait_for_idle()
        self.assertEqual(errors, ["error.folder_not_found"])


if __name__ == "__main__":
    unittest.main()
