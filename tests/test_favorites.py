"""Tests for one-click Favorites and the automatic 'Meine Favoriten' album."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.models import FAVORITES_ALBUM_NAME, AppConfig
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.ui.gallery_model import FAVORITE_ROLE
from main import create_main_window


def _write_jpeg(path: Path, day: int = 10) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (320, 240), (180, 90, 120)).save(path, "JPEG")
    ts = datetime(2025, 5, day, 12, 0).timestamp()
    os.utime(path, (ts, ts))


class FavoritesServiceTests(unittest.TestCase):
    def test_toggle_favorite_auto_creates_album_and_cascades_delete(self) -> None:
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
            pics = catalog.query_pictures()
            service = AlbumService(SqliteAlbumRepository(db_path))

            self.assertIsNone(service.find_favorites_album())
            self.assertEqual(service.list_favorite_picture_ids(), frozenset())

            self.assertTrue(service.toggle_favorite(pics[0]))
            fav = service.find_favorites_album()
            assert fav is not None
            self.assertEqual(fav.name, FAVORITES_ALBUM_NAME)
            assert pics[0].picture_id is not None
            self.assertEqual(
                service.list_favorite_picture_ids(), frozenset({pics[0].picture_id})
            )

            # Toggling again removes the picture from Favorites.
            self.assertFalse(service.toggle_favorite(pics[0]))
            self.assertEqual(service.list_favorite_picture_ids(), frozenset())

            # Deleting a favorited picture cascades cleanly.
            self.assertTrue(service.toggle_favorite(pics[1]))
            assert pics[1].picture_id is not None
            catalog.delete_pictures([pics[1].picture_id])
            self.assertEqual(service.list_favorite_picture_ids(), frozenset())


class FavoritesWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_viewer_favorite_button_shortcut_badges_and_language_switch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            data_dir = root / "data"
            _write_jpeg(photos / "a.jpg", day=1)
            _write_jpeg(photos / "b.jpg", day=2)
            catalog = SqlitePictureCatalog(data_dir / "catalog.sqlite3")
            PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
                AppConfig(source_dirs=(photos,))
            )

            window = create_main_window(
                language="de",
                data_dir=data_dir,
                load_cached=True,
                check_references=False,
            )
            try:
                self.assertFalse(window.viewer_bar.favorites_button.isEnabled())
                self.assertEqual(
                    window.viewer_bar.favorites_button.text(), "♥ Favoriten"
                )

                # Open single view and click favorite button on first picture.
                window.preview_panel.open_single_view(0)
                sv = window.preview_panel.single_view
                self.assertEqual(sv.favorite_button.text(), "♡ Favorit")
                sv.favorite_button.click()
                self.assertTrue(sv.favorite_button.isChecked())
                self.assertEqual(sv.favorite_button.text(), "♥ Favorit")
                self.assertTrue(window.viewer_bar.favorites_button.isEnabled())

                # Grid badge role is True for row 0, False for row 1.
                model = window.preview_panel._model
                self.assertTrue(model.index(0, 0).data(FAVORITE_ROLE))
                self.assertFalse(model.index(1, 0).data(FAVORITE_ROLE))

                # Step to picture 2 and toggle favorite with 'F' key.
                sv.step(1)
                event = QKeyEvent(
                    QKeyEvent.Type.KeyPress,
                    Qt.Key.Key_F,
                    Qt.KeyboardModifier.NoModifier,
                )
                sv.keyPressEvent(event)
                self.assertTrue(sv.favorite_button.isChecked())
                self.assertTrue(model.index(1, 0).data(FAVORITE_ROLE))

                # Automatic album appears in Viewer, Albums, and People filter.
                assert window.album_coordinator is not None
                albums = window.album_coordinator._service.list_albums()
                self.assertEqual([a.name for a in albums], [FAVORITES_ALBUM_NAME])
                self.assertEqual(albums[0].picture_count, 2)
                self.assertGreaterEqual(
                    window.people_tab.album_filter_combo.findData(albums[0].album_id), 1
                )

                # Back to overview and jump to Favorites via Viewer button.
                sv.back_button.click()
                window.viewer_bar.favorites_button.click()
                self.assertEqual(
                    window.album_coordinator.viewer_album_id, albums[0].album_id
                )
                self.assertEqual(model.rowCount(), 2)

                # Live switch to English retranslates Favorites controls cleanly.
                window.language_selector.setCurrentIndex(
                    window.language_selector.findData("en")
                )
                self.assertEqual(
                    window.viewer_bar.favorites_button.text(), "♥ Favorites"
                )
                window.preview_panel.open_single_view(0)
                self.assertEqual(sv.favorite_button.text(), "♥ Favorite")

                # Un-favorite inside Favorites view reloads after returning to overview.
                sv.favorite_button.click()
                self.assertEqual(sv.favorite_button.text(), "♡ Favorite")
                sv.back_button.click()
                self.assertEqual(model.rowCount(), 1)
            finally:
                window.close()


if __name__ == "__main__":
    unittest.main()
