"""Tests for Step 2 albums, SQLite repo, subfolder generation, and UI flow."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtWidgets import QApplication

from fotoalbum.application.album_service import (
    AlbumService,
    extract_subfolder_album_name,
)
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.errors import (
    AlbumNotFoundError,
    DuplicateAlbumNameError,
    InvalidAlbumNameError,
)
from fotoalbum.domain.models import AppConfig
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_settings import SqliteSettingsStore
from fotoalbum.ui.gallery_model import IN_ALBUM_ROLE
from main import create_main_window


def _write_jpeg(path: Path, day: int = 10) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (320, 240), (70, 140, 210)).save(path, "JPEG")
    ts = datetime(2024, 6, day, 12, 0).timestamp()
    os.utime(path, (ts, ts))


class AlbumRepositoryAndServiceTests(unittest.TestCase):
    def test_crud_validation_cascade_and_active_album_setting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            _write_jpeg(photos / "one.jpg", day=1)
            _write_jpeg(photos / "two.jpg", day=2)

            db_path = root / "data" / "catalog.sqlite3"
            catalog = SqlitePictureCatalog(db_path)
            PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
                AppConfig(source_dirs=(photos,))
            )
            repo = SqliteAlbumRepository(db_path)
            settings = SqliteSettingsStore(db_path)
            service = AlbumService(repo)
            pics = catalog.query_pictures()
            self.assertEqual(len(pics), 2)

            with self.assertRaises(InvalidAlbumNameError):
                service.create_album("   ")

            first = service.create_album("Urlaub")
            with self.assertRaises(DuplicateAlbumNameError):
                service.create_album("Urlaub")
            second = service.create_album("Garten")

            listed = service.list_albums()
            self.assertEqual([a.name for a in listed], ["Garten", "Urlaub"])

            # Add, toggle, and bulk add references.
            self.assertTrue(service.add_picture(first.album_id, pics[0]))
            self.assertFalse(service.add_picture(first.album_id, pics[0]))
            assert pics[1].picture_id is not None
            self.assertEqual(
                repo.add_pictures_to_album(first.album_id, [pics[1].picture_id]), 1
            )
            self.assertEqual(len(service.get_album_pictures(first.album_id)), 2)

            # Toggle removes then re-adds.
            self.assertFalse(service.toggle_picture(first.album_id, pics[0]))
            self.assertTrue(service.toggle_picture(first.album_id, pics[0]))

            renamed = service.rename_album(first.album_id, "Sommerurlaub")
            self.assertEqual(renamed.name, "Sommerurlaub")
            self.assertEqual(renamed.picture_count, 2)

            # Active default album persistence.
            self.assertIsNone(settings.load_active_album_id())
            settings.save_active_album_id(first.album_id)
            self.assertEqual(settings.load_active_album_id(), first.album_id)
            settings.save_active_album_id(None)
            self.assertIsNone(settings.load_active_album_id())

            # Deleting an album never touches the pictures catalog or disk files.
            service.delete_album(first.album_id)
            with self.assertRaises(AlbumNotFoundError):
                service.delete_album(first.album_id)
            self.assertEqual(catalog.count_pictures(), 2)
            self.assertTrue((photos / "one.jpg").is_file())
            self.assertEqual(
                [a.album_id for a in service.list_albums()], [second.album_id]
            )

    def test_generate_albums_from_subfolders_skips_root_and_is_idempotent(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            _write_jpeg(photos / "root_photo.jpg", day=1)
            _write_jpeg(photos / "Urlaub 2024" / "beach.jpg", day=2)
            _write_jpeg(photos / "Urlaub 2024" / "sunset.jpg", day=3)
            _write_jpeg(photos / "Familie" / "Oma" / "party.jpg", day=4)

            self.assertIsNone(
                extract_subfolder_album_name(photos / "root_photo.jpg", (photos,))
            )
            self.assertEqual(
                extract_subfolder_album_name(
                    photos / "Urlaub 2024" / "beach.jpg", (photos,)
                ),
                "Urlaub 2024",
            )
            self.assertEqual(
                extract_subfolder_album_name(
                    photos / "Familie" / "Oma" / "party.jpg", (photos,)
                ),
                "Oma",
            )

            db_path = root / "data" / "catalog.sqlite3"
            catalog = SqlitePictureCatalog(db_path)
            PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
                AppConfig(source_dirs=(photos,))
            )
            service = AlbumService(SqliteAlbumRepository(db_path))

            first_run = service.generate_albums_from_subfolders(
                catalog.query_pictures(), (photos,)
            )
            self.assertEqual(first_run.albums_created, 2)
            self.assertEqual(first_run.pictures_linked, 3)
            self.assertEqual(first_run.subfolder_count, 2)

            by_name = {a.name: a.picture_count for a in service.list_albums()}
            self.assertEqual(by_name, {"Oma": 1, "Urlaub 2024": 2})

            # Running again reuses existing albums and inserts zero duplicates.
            second_run = service.generate_albums_from_subfolders(
                catalog.query_pictures(), (photos,)
            )
            self.assertEqual(second_run.albums_created, 0)
            self.assertEqual(second_run.pictures_linked, 0)


class AlbumWindowFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_create_click_to_add_subfolder_button_and_db_switch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            data_dir = root / "data_a"
            data_b = root / "data_b"
            _write_jpeg(photos / "top.jpg", day=1)
            _write_jpeg(photos / "Reise" / "alpen.jpg", day=2)

            catalog_a = SqlitePictureCatalog(data_dir / "catalog.sqlite3")
            PictureLibraryService(FileSystemPictureScanner(), catalog_a).sync_library(
                AppConfig(source_dirs=(photos,))
            )
            window = create_main_window(
                language="de",
                data_dir=data_dir,
                load_cached=True,
                check_references=False,
            )
            try:
                assert window.album_coordinator is not None
                self.assertEqual(window.tabs.tabText(1), "Alben")

                # Create album -> immediately set as active default album.
                with patch(
                    "fotoalbum.ui.album_add_dialog.QInputDialog.getText",
                    return_value=("Favoriten", True),
                ):
                    window.album_bar.new_album_button.click()

                fav_id = window.album_coordinator.active_album_id
                self.assertIsNotNone(fav_id)
                self.assertEqual(window.album_bar.selected_album_id(), fav_id)

                # Clicking a picture in preview toggles it with green check badge
                # and stays in overview mode (does not jump to single viewer).
                idx0 = window.preview_panel._model.index(0, 0)
                window.preview_panel._on_item_clicked(idx0)
                self.assertFalse(window.preview_panel.is_single_view)
                self.assertTrue(
                    bool(window.preview_panel._model.data(idx0, IN_ALBUM_ROLE))
                )

                window.preview_panel._on_item_clicked(idx0)
                self.assertFalse(
                    bool(window.preview_panel._model.data(idx0, IN_ALBUM_ROLE))
                )

                # Add via album tab dialog callback and remove via button.
                window.preview_panel._on_item_clicked(idx0)
                window.tabs.setCurrentIndex(1)
                self.assertEqual(window.album_tab._model.rowCount(), 1)
                window.album_tab.list_view.setCurrentIndex(
                    window.album_tab._model.index(0, 0)
                )
                window.album_tab.remove_picture_button.click()
                self.assertEqual(window.album_tab._model.rowCount(), 0)

                # Generate albums from subfolders button.
                window.album_tab.generate_from_folders_button.click()
                names = {
                    a.name for a in window.album_coordinator._service.list_albums()
                }
                self.assertIn("Reise", names)

                # Switch DB folder -> album state resets to fresh empty DB B.
                window.database_panel.data_dir_changed.emit(data_b)
                self.assertIsNone(window.album_coordinator.active_album_id)
                self.assertEqual(window.album_tab.album_list.count(), 0)

                # Live language switch updates album labels.
                window.language_selector.setCurrentIndex(
                    window.language_selector.findData("en")
                )
                self.assertEqual(window.tabs.tabText(1), "Albums")
                self.assertEqual(
                    window.album_tab.generate_from_folders_button.text(),
                    "Albums from subfolders",
                )
            finally:
                window.close()


if __name__ == "__main__":
    unittest.main()
