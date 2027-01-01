"""Tests for database folder persistence and live storage switching."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtWidgets import QApplication

from fotoalbum.domain.protocols import ScannedFile
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.storage_location import JsonStorageLocationStore
from fotoalbum.ui.controller import LibraryController
from fotoalbum.ui.i18n import Translator
from fotoalbum.ui.main_window import MainWindow
from fotoalbum.ui.thumbnail_loader import AsyncThumbnailLoader
from main import create_main_window
from tests.test_main_window import _BlockingScanner, _NullThumbnails, _StubCatalog


def _seed_catalog(data_dir: Path, image_dir: Path, name: str) -> None:
    image_dir.mkdir(parents=True, exist_ok=True)
    img_path = image_dir / name
    Image.new("RGB", (640, 480), (60, 140, 210)).save(img_path, "JPEG")
    ts = datetime(2024, 6, 15, 12, 0).timestamp()
    os.utime(img_path, (ts, ts))
    stat = img_path.stat()

    catalog = SqlitePictureCatalog(data_dir / "catalog.sqlite3")
    catalog.save_folders((image_dir,), recursive=True)
    catalog.sync_scanned_files((ScannedFile(img_path, stat.st_size, stat.st_mtime_ns),))


class StorageLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_json_store_defaults_on_missing_or_corrupt_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            default_dir = root / "default_db"
            config_path = root / "database_location.json"
            store = JsonStorageLocationStore(config_path, default_dir)

            self.assertEqual(store.default_data_dir(), default_dir)
            self.assertEqual(store.load_data_dir(), default_dir)

            config_path.write_text("{not valid json", encoding="utf-8")
            self.assertEqual(store.load_data_dir(), default_dir)

            config_path.write_text('{"data_dir": "   "}', encoding="utf-8")
            self.assertEqual(store.load_data_dir(), default_dir)

    def test_json_store_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            default_dir = root / "default_db"
            custom_dir = root / "custom_db"
            config_path = root / "nested" / "database_location.json"
            store = JsonStorageLocationStore(config_path, default_dir)

            store.save_data_dir(custom_dir)
            self.assertEqual(store.load_data_dir(), custom_dir)

    def test_live_switch_persists_and_reloads_across_restart(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config_path = root / "database_location.json"
            dir_a = root / "db_a"
            dir_b = root / "db_b"
            _seed_catalog(dir_a, root / "photos_a", "a.jpg")
            _seed_catalog(dir_b, root / "photos_b", "b.jpg")
            JsonStorageLocationStore(config_path, dir_a).save_data_dir(dir_a)

            window = create_main_window(
                storage_config_path=config_path,
                load_cached=True,
            )
            try:
                self.assertEqual(window.database_panel.current_data_dir(), dir_a)
                self.assertEqual(window.preview_panel._model.rowCount(), 1)
                window.font_size_spinbox.setValue(15)
                window.language_selector.setCurrentIndex(
                    window.language_selector.findData("en")
                )
                window.date_filter_bar.enable_checkbox.setChecked(True)

                # Switch to DB B with pre-existing picture.
                window.database_panel.data_dir_changed.emit(dir_b)
                self.assertEqual(window.database_panel.current_data_dir(), dir_b)
                self.assertEqual(window.preview_panel._model.rowCount(), 1)
                self.assertFalse(window.date_filter_bar.enable_checkbox.isChecked())
                self.assertEqual(
                    window.folder_panel.selected_folders(),
                    (str(root / "photos_b"),),
                )
                self.assertIn("1 pictures loaded", window.status_label.text())
                self.assertEqual(
                    JsonStorageLocationStore(config_path, dir_a).load_data_dir(),
                    dir_b,
                )

                # Switch to fresh empty DB C.
                dir_c = root / "db_c"
                window.database_panel.data_dir_changed.emit(dir_c)
                self.assertEqual(window.database_panel.current_data_dir(), dir_c)
                self.assertEqual(window.preview_panel._model.rowCount(), 0)
                self.assertIn(str(dir_c), window.status_label.text())
            finally:
                window.close()

            # Restart reads saved folder and preserved font/language.
            restarted = create_main_window(
                storage_config_path=config_path,
                load_cached=True,
            )
            try:
                self.assertEqual(restarted.database_panel.current_data_dir(), dir_c)
                self.assertEqual(restarted.font_size_spinbox.value(), 15)
                self.assertEqual(restarted.tabs.tabText(4), "Settings")
                self.assertEqual(
                    restarted.date_filter_bar.from_edit.date().toPython(),
                    date(2000, 1, 1),
                )
            finally:
                restarted.close()

    def test_unwritable_switch_restores_previous_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            current_dir = root / "db_current"
            bad_dir = root / "db_bad"

            def failing_switcher(_target: Path) -> None:
                raise OSError("permission denied")

            from fotoalbum.application.library_service import PictureLibraryService

            service = PictureLibraryService(_BlockingScanner(), _StubCatalog())
            controller = LibraryController(service=service)
            loader = AsyncThumbnailLoader(provider=_NullThumbnails(), max_threads=1)
            window = MainWindow(
                controller,
                Translator("de"),
                loader,
                initial_data_dir=current_dir,
                default_data_dir=current_dir,
                storage_switcher=failing_switcher,  # type: ignore[arg-type]
            )
            try:
                window.database_panel.data_dir_changed.emit(bad_dir)
                self.assertEqual(window.database_panel.current_data_dir(), current_dir)
                self.assertEqual(
                    window.database_panel.path_edit.text(), str(current_dir)
                )
                self.assertIn("Datenbank-Ordner", window.status_label.text())
            finally:
                window.close()


if __name__ == "__main__":
    unittest.main()
