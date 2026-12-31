"""Tests for catalog reference change detection, prompt, and warning banner."""

from __future__ import annotations

import os
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtWidgets import QApplication

from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.models import AppConfig
from fotoalbum.domain.reference_check import ReferenceCheckResult
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.ui.controller import LibraryController
from fotoalbum.ui.i18n import Translator
from fotoalbum.ui.main_window import MainWindow
from fotoalbum.ui.thumbnail_loader import AsyncThumbnailLoader
from main import create_main_window
from tests.test_main_window import _NullThumbnails


def _write_jpeg(path: Path, size: tuple[int, int] = (320, 240)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, (80, 140, 200)).save(path, "JPEG")
    ts = datetime(2024, 5, 10, 12, 0).timestamp()
    os.utime(path, (ts, ts))


class ReferenceCheckServiceTests(unittest.TestCase):
    def test_empty_catalog_and_unchanged_disk_have_no_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = SqlitePictureCatalog(root / "db" / "catalog.sqlite3")
            service = PictureLibraryService(FileSystemPictureScanner(), catalog)

            self.assertFalse(service.check_references().has_changes)

            photos = root / "photos"
            _write_jpeg(photos / "one.jpg")
            service.sync_library(AppConfig(source_dirs=(photos,)))

            self.assertFalse(service.check_references().has_changes)

    def test_detects_added_removed_modified_changed_and_missing_folders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            other = root / "other"
            _write_jpeg(photos / "keep.jpg")
            _write_jpeg(photos / "remove.jpg")
            _write_jpeg(photos / "modify.jpg", size=(320, 240))
            _write_jpeg(other / "extra.jpg")

            catalog = SqlitePictureCatalog(root / "db" / "catalog.sqlite3")
            service = PictureLibraryService(FileSystemPictureScanner(), catalog)
            service.sync_library(AppConfig(source_dirs=(photos,)))

            # Modify, remove, and add files in the indexed folder.
            (photos / "remove.jpg").unlink()
            _write_jpeg(photos / "added.jpg")
            _write_jpeg(photos / "modify.jpg", size=(480, 360))
            now = time.time() + 5
            os.utime(photos / "modify.jpg", (now, now))

            file_diff = service.check_references()
            self.assertTrue(file_diff.has_changes)
            self.assertFalse(file_diff.folders_changed)
            self.assertEqual(file_diff.missing_folders, ())
            self.assertEqual(file_diff.added_files, 1)
            self.assertEqual(file_diff.removed_files, 1)
            self.assertEqual(file_diff.modified_files, 1)

            # Changed folder selection vs database.
            folder_diff = service.check_references(expected_folders=(other,))
            self.assertTrue(folder_diff.has_changes)
            self.assertTrue(folder_diff.folders_changed)

            # Missing folder on disk.
            missing = root / "gone"
            missing_diff = service.check_references(expected_folders=(missing,))
            self.assertTrue(missing_diff.has_changes)
            self.assertEqual(missing_diff.missing_folders, (missing,))


class ReferenceCheckWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_reject_shows_warning_and_banner_and_deduplicates_prompt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            data_dir = root / "data"
            _write_jpeg(photos / "a.jpg")

            catalog = SqlitePictureCatalog(data_dir / "catalog.sqlite3")
            service = PictureLibraryService(FileSystemPictureScanner(), catalog)
            service.sync_library(AppConfig(source_dirs=(photos,)))
            controller = LibraryController(service)
            loader = AsyncThumbnailLoader(_NullThumbnails(), max_threads=1)
            window = MainWindow(
                controller,
                Translator("de"),
                loader,
                initial_data_dir=data_dir,
                default_data_dir=data_dir,
            )
            try:
                mismatch = ReferenceCheckResult(removed_files=1)
                with (
                    patch(
                        "fotoalbum.ui.reference_checker.prompt_reference_update",
                        return_value=False,
                    ) as prompt_mock,
                    patch(
                        "fotoalbum.ui.reference_checker.show_originals_unavailable_warning"
                    ) as warn_mock,
                ):
                    window._on_references_changed(mismatch)
                    window._on_references_changed(mismatch)

                self.assertEqual(prompt_mock.call_count, 1)
                self.assertEqual(warn_mock.call_count, 1)
                self.assertFalse(window.warning_banner.isHidden())
                self.assertIn("Originalbilder", window.status_label.text())
            finally:
                window.close()

    def test_accept_syncs_and_hides_warning_banner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            data_dir = root / "data"
            _write_jpeg(photos / "a.jpg")

            catalog = SqlitePictureCatalog(data_dir / "catalog.sqlite3")
            service = PictureLibraryService(FileSystemPictureScanner(), catalog)
            service.sync_library(AppConfig(source_dirs=(photos,)))
            window = create_main_window(
                language="de",
                data_dir=data_dir,
                load_cached=True,
                check_references=False,
            )
            try:
                window.warning_banner.setVisible(True)
                mismatch = ReferenceCheckResult(added_files=1)
                with patch(
                    "fotoalbum.ui.reference_checker.prompt_reference_update",
                    return_value=True,
                ) as prompt_mock:
                    window._on_references_changed(mismatch)
                    window._controller.wait_for_idle(5000)
                    self.application.processEvents()

                self.assertEqual(prompt_mock.call_count, 1)
                self.assertTrue(window.warning_banner.isHidden())
            finally:
                window.close()

    def test_switching_to_pictures_tab_checks_modified_folders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            data_dir = root / "data"
            _write_jpeg(photos / "a.jpg")

            catalog = SqlitePictureCatalog(data_dir / "catalog.sqlite3")
            service = PictureLibraryService(FileSystemPictureScanner(), catalog)
            service.sync_library(AppConfig(source_dirs=(photos,)))
            window = create_main_window(
                language="de",
                data_dir=data_dir,
                load_cached=True,
                check_references=False,
            )
            try:
                window.tabs.setCurrentIndex(2)
                window.folder_panel.folder_list.addItem(str(root / "extra"))
                with patch.object(
                    window, "check_references_async", return_value=True
                ) as check_mock:
                    window.tabs.setCurrentIndex(0)
                check_mock.assert_called_once_with(use_ui_folders=True)
            finally:
                window.close()


if __name__ == "__main__":
    unittest.main()
