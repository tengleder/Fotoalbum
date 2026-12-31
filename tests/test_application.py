"""Unit tests for application config normalization and PictureLibraryService."""

from __future__ import annotations

import unittest
from datetime import date, datetime
from pathlib import Path

from fotoalbum.application.config import (
    DEFAULT_CONFIG,
    DEFAULT_TEST_DATA_DIR,
    build_config,
)
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.errors import MissingSourceFolderError
from fotoalbum.domain.models import (
    DEFAULT_IMAGE_EXTENSIONS,
    AppConfig,
    DateRange,
    PictureItem,
    ScanPhase,
    ScanStatus,
)
from fotoalbum.domain.protocols import ProgressCallback, ScannedFile


class _FakeScanner:
    def __init__(self, files: tuple[ScannedFile, ...]) -> None:
        self._files = files

    def scan_folders(
        self,
        root_dirs: tuple[Path, ...],
        *,
        recursive: bool = True,
        allowed_extensions: frozenset[str] = DEFAULT_IMAGE_EXTENSIONS,
        progress_callback: ProgressCallback | None = None,
    ) -> tuple[ScannedFile, ...]:
        return self._files


class _FakeCatalog:
    def __init__(self) -> None:
        self.folders: tuple[Path, ...] = ()
        self.items: tuple[PictureItem, ...] = ()

    def load_folders(self) -> tuple[Path, ...]:
        return self.folders

    def save_folders(
        self, folders: tuple[Path, ...], *, recursive: bool = True
    ) -> None:
        self.folders = folders

    def sync_scanned_files(
        self,
        scanned: tuple[ScannedFile, ...],
        *,
        progress_callback: ProgressCallback | None = None,
    ) -> int:
        self.items = tuple(
            PictureItem(
                path=f.path,
                file_name=f.path.name,
                file_size_bytes=f.file_size_bytes,
                mtime_ns=f.mtime_ns,
                taken_at=datetime(2024, 5, 1),
            )
            for f in scanned
        )
        return len(self.items)

    def query_pictures(
        self, date_range: DateRange | None = None
    ) -> tuple[PictureItem, ...]:
        return self.items

    def get_date_bounds(self) -> tuple[date | None, date | None]:
        return (date(2024, 5, 1), date(2024, 5, 1)) if self.items else (None, None)

    def count_pictures(self) -> int:
        return len(self.items)


class ApplicationTests(unittest.TestCase):
    def test_default_config_and_build_config_deduplication(self) -> None:
        self.assertEqual(DEFAULT_CONFIG.source_dirs, (DEFAULT_TEST_DATA_DIR,))
        cfg = build_config(["  C:/Pics ", "", "c:/pics", "D:/More"])
        self.assertEqual(cfg.source_dirs, (Path("C:/Pics"), Path("D:/More")))

    def test_sync_library_requires_folders_and_emits_phases(self) -> None:
        service = PictureLibraryService(_FakeScanner(()), _FakeCatalog())
        with self.assertRaises(MissingSourceFolderError):
            service.sync_library(AppConfig())

        scanned = (ScannedFile(Path("p/a.jpg"), file_size_bytes=120, mtime_ns=1),)
        service = PictureLibraryService(_FakeScanner(scanned), _FakeCatalog())
        statuses: list[ScanStatus] = []
        summary = service.sync_library(
            AppConfig(source_dirs=(Path("p"),)),
            status_callback=statuses.append,
        )
        self.assertEqual(summary.picture_count, 1)
        self.assertEqual(summary.total_catalog_count, 1)
        self.assertEqual(summary.total_bytes, 120)
        self.assertEqual(
            [s.phase for s in statuses],
            [ScanPhase.SCANNING, ScanPhase.INDEXING, ScanPhase.COMPLETED],
        )


if __name__ == "__main__":
    unittest.main()
