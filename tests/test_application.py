"""Unit tests for application config normalization and PictureLibraryService."""

from __future__ import annotations

import tempfile
import threading
import unittest
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from fotoalbum.application.config import (
    DEFAULT_CONFIG,
    DEFAULT_PICTURES_DIR,
    build_config,
    default_pictures_dir,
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
        cancel_event: threading.Event | None = None,
    ) -> tuple[ScannedFile, ...]:
        return self._files


class _FakeCatalog:
    def __init__(self) -> None:
        self.folders: tuple[Path, ...] = ()
        self.items: tuple[PictureItem, ...] = ()

    def load_recursive(self) -> bool:
        return True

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
        cancel_event: threading.Event | None = None,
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

    def delete_pictures(self, picture_ids: Sequence[int]) -> int:
        id_set = set(picture_ids)
        before = len(self.items)
        self.items = tuple(p for p in self.items if p.picture_id not in id_set)
        return before - len(self.items)


class ApplicationTests(unittest.TestCase):
    def test_default_config_and_build_config_deduplication(self) -> None:
        self.assertEqual(DEFAULT_CONFIG.source_dirs, (DEFAULT_PICTURES_DIR,))
        self.assertIsInstance(default_pictures_dir(), Path)
        cfg = build_config(["  C:/Pics ", "", "c:/pics", "D:/More"])
        self.assertEqual(cfg.source_dirs, (Path("C:/Pics"), Path("D:/More")))

    def test_load_initial_folders_uses_os_pictures_dir_when_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            os_pics = Path(tmp) / "Bilder"
            os_pics.mkdir()
            service = PictureLibraryService(_FakeScanner(()), _FakeCatalog())
            with patch(
                "fotoalbum.application.library_service.default_pictures_dir",
                return_value=os_pics,
            ):
                self.assertEqual(service.load_initial_folders(), (os_pics,))

    def test_ensure_default_pictures_folder_seeds_once_without_dupes(self) -> None:
        class _Settings:
            def __init__(self) -> None:
                self.seeded = False

            def load_font_size(self) -> int | None:
                return None

            def save_font_size(self, point_size: int) -> None:
                pass

            def load_language(self) -> str | None:
                return None

            def save_language(self, language: str) -> None:
                pass

            def load_active_album_id(self) -> int | None:
                return None

            def save_active_album_id(self, album_id: int | None) -> None:
                pass

            def load_allow_picture_deletion(self) -> bool:
                return False

            def save_allow_picture_deletion(self, allowed: bool) -> None:
                pass

            def load_default_pictures_seeded(self) -> bool:
                return self.seeded

            def save_default_pictures_seeded(self, seeded: bool) -> None:
                self.seeded = seeded

        with tempfile.TemporaryDirectory() as tmp:
            os_pics = Path(tmp) / "Bilder"
            os_pics.mkdir()
            existing = Path(tmp) / "Archive"
            catalog = _FakeCatalog()
            catalog.folders = (existing,)
            settings = _Settings()
            service = PictureLibraryService(_FakeScanner(()), catalog)
            with patch(
                "fotoalbum.application.library_service.default_pictures_dir",
                return_value=os_pics,
            ):
                self.assertTrue(service.ensure_default_pictures_folder(settings))
                self.assertEqual(catalog.folders, (existing, os_pics))
                # Removing it later must NOT re-seed it again.
                catalog.folders = (existing,)
                self.assertFalse(service.ensure_default_pictures_folder(settings))
                self.assertEqual(catalog.folders, (existing,))

    def test_delete_pictures_removes_files_and_skips_os_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "del.jpg"
            p2 = Path(tmp) / "locked.jpg"
            Image.new("RGB", (64, 64), (10, 20, 30)).save(p1, "JPEG")
            Image.new("RGB", (64, 64), (40, 50, 60)).save(p2, "JPEG")
            catalog = _FakeCatalog()
            pic1 = PictureItem(p1, "del.jpg", 10, 1, datetime(2024, 1, 1), picture_id=1)
            pic2 = PictureItem(
                p2, "locked.jpg", 10, 1, datetime(2024, 1, 2), picture_id=2
            )
            catalog.items = (pic1, pic2)
            service = PictureLibraryService(_FakeScanner(()), catalog)

            real_unlink = Path.unlink

            def fake_unlink(self: Path, missing_ok: bool = False) -> None:
                if self == p2:
                    raise PermissionError("locked")
                real_unlink(self, missing_ok=missing_ok)

            with patch.object(Path, "unlink", fake_unlink):
                result = service.delete_pictures((pic1, pic2))

            self.assertEqual(result.deleted_count, 1)
            self.assertEqual(result.failed_paths, (p2,))
            self.assertFalse(p1.exists())
            self.assertTrue(p2.exists())
            self.assertEqual([p.picture_id for p in catalog.items], [2])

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
