"""Tests for Settings Danger Zone panel, double confirmation, and DB reset."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.models import AppConfig
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_settings import SqliteSettingsStore
from fotoalbum.infrastructure.thumbnail_cache import SqliteThumbnailCache
from fotoalbum.ui.danger_zone_panel import DangerZonePanel, confirm_reset_databases
from fotoalbum.ui.i18n import Translator
from fotoalbum.ui.thumbnail_loader import make_thumbnail_key
from main import create_main_window


def _write_jpeg(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (120, 90), (60, 130, 200)).save(path, "JPEG")
    ts = datetime(2024, 6, 15, 12, 0).timestamp()
    os.utime(path, (ts, ts))


class DangerZonePanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_panel_retranslates_and_respects_busy_state(self) -> None:
        translator = Translator("de")
        panel = DangerZonePanel(translator)
        self.assertEqual(panel.title_label.text(), "Gefahrenbereich")
        self.assertIn("zurücksetzen", panel.reset_button.text())
        self.assertIn("NICHT rückgängig", panel.hint_label.text())
        self.assertTrue(panel.reset_button.isEnabled())

        panel.set_busy(True)
        self.assertFalse(panel.reset_button.isEnabled())
        panel.set_busy(False)
        self.assertTrue(panel.reset_button.isEnabled())

        translator.set_language("en")
        panel.retranslate_ui(translator)
        self.assertEqual(panel.title_label.text(), "Danger Zone")
        self.assertIn("Reset", panel.reset_button.text())
        self.assertIn("CANNOT be undone", panel.hint_label.text())

    def test_confirm_reset_databases_requires_both_confirmations(self) -> None:
        parent = QWidget()
        translator = Translator("de")

        # Decline first confirmation -> second dialog never shown.
        with (
            patch(
                "fotoalbum.ui.danger_zone_panel.QMessageBox.warning",
                return_value=QMessageBox.StandardButton.No,
            ) as warn_mock,
            patch(
                "fotoalbum.ui.danger_zone_panel.QMessageBox.critical",
                return_value=QMessageBox.StandardButton.Yes,
            ) as crit_mock,
        ):
            self.assertFalse(confirm_reset_databases(parent, translator))
            warn_mock.assert_called_once()
            crit_mock.assert_not_called()

        # Accept first, decline second -> False.
        with (
            patch(
                "fotoalbum.ui.danger_zone_panel.QMessageBox.warning",
                return_value=QMessageBox.StandardButton.Yes,
            ),
            patch(
                "fotoalbum.ui.danger_zone_panel.QMessageBox.critical",
                return_value=QMessageBox.StandardButton.No,
            ),
        ):
            self.assertFalse(confirm_reset_databases(parent, translator))

        # Accept both -> True.
        with (
            patch(
                "fotoalbum.ui.danger_zone_panel.QMessageBox.warning",
                return_value=QMessageBox.StandardButton.Yes,
            ),
            patch(
                "fotoalbum.ui.danger_zone_panel.QMessageBox.critical",
                return_value=QMessageBox.StandardButton.Yes,
            ),
        ):
            self.assertTrue(confirm_reset_databases(parent, translator))


class DangerZoneResetIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_main_window_reset_empties_databases_and_caches_safely(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            data_dir = root / "data"
            p1 = photos / "one.jpg"
            _write_jpeg(p1)

            db_path = data_dir / "catalog.sqlite3"
            thumb_path = data_dir / "thumbnails.sqlite3"
            catalog = SqlitePictureCatalog(db_path)
            PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
                AppConfig(source_dirs=(photos,))
            )
            indexed = catalog.query_pictures()
            self.assertEqual(len(indexed), 1)
            pic_id = indexed[0].picture_id
            assert pic_id is not None

            albums = AlbumService(SqliteAlbumRepository(db_path))
            album = albums.create_album("Favoriten")
            albums.set_album_picture_ids(album.album_id, frozenset({pic_id}))

            settings = SqliteSettingsStore(db_path)
            settings.save_language("en")
            settings.save_font_size(14)
            settings.save_allow_picture_deletion(True)

            thumbs = SqliteThumbnailCache(thumb_path)
            thumbs.prewarm_thumbnails(indexed)
            self.assertEqual(thumbs.count_cached(), 1)
            thumbs.close()

            window = create_main_window(
                data_dir=data_dir,
                load_cached=True,
                check_references=False,
            )
            try:
                # Seed in-memory pixmap caches to confirm they are cleared too.
                pm = QPixmap(16, 16)
                pm.fill()
                key = make_thumbnail_key(indexed[0])
                window.preview_panel._model._store_pixmap(key, pm)
                window.album_tab._model._store_pixmap(key, pm)

                # Declining double confirmation leaves all data intact.
                with patch(
                    "fotoalbum.ui.storage_switch.confirm_reset_databases",
                    return_value=False,
                ):
                    window.settings_tab.danger_zone_panel.reset_button.click()
                self.assertEqual(catalog.count_pictures(), 1)
                self.assertEqual(len(albums.list_albums()), 1)
                self.assertTrue(window.settings_tab.allow_deletion_checkbox.isChecked())

                # Confirming both wipes DBs, albums, folder list, and caches.
                with patch(
                    "fotoalbum.ui.storage_switch.confirm_reset_databases",
                    return_value=True,
                ):
                    window.settings_tab.danger_zone_panel.reset_button.click()

                self.assertEqual(window.folder_panel.selected_folders(), ())
                self.assertEqual(window.preview_panel._model.rowCount(), 0)
                self.assertEqual(window.album_tab.album_list.count(), 0)
                self.assertEqual(len(window.preview_panel._model._pixmaps), 0)
                self.assertEqual(len(window.album_tab._model._pixmaps), 0)
                self.assertFalse(
                    window.settings_tab.allow_deletion_checkbox.isChecked()
                )
                self.assertIn("reset to empty", window.status_label.text())

                # On-disk SQLite databases are empty while original photo remains.
                fresh_cat = SqlitePictureCatalog(db_path)
                fresh_albums = SqliteAlbumRepository(db_path)
                fresh_settings = SqliteSettingsStore(db_path)
                fresh_thumbs = SqliteThumbnailCache(thumb_path)
                try:
                    self.assertEqual(fresh_cat.load_folders(), ())
                    self.assertEqual(fresh_cat.count_pictures(), 0)
                    self.assertEqual(fresh_albums.list_albums(), ())
                    self.assertEqual(fresh_thumbs.count_cached(), 0)
                    self.assertEqual(fresh_settings.load_language(), "en")
                    self.assertEqual(fresh_settings.load_font_size(), 14)
                    self.assertFalse(fresh_settings.load_allow_picture_deletion())
                    self.assertTrue(fresh_settings.load_default_pictures_seeded())
                finally:
                    fresh_thumbs.close()
                self.assertTrue(p1.is_file())
            finally:
                window.close()


if __name__ == "__main__":
    unittest.main()
