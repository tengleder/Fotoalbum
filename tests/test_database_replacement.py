"""Tests that a failed reset or restore keeps databases and thumbnails usable."""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtWidgets import QApplication

import main as app_main
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.models import AppConfig, RestoreBackupResult
from fotoalbum.infrastructure.database_files import (
    DATABASE_FILE_NAMES,
    SET_ASIDE_SUFFIX,
    recover_interrupted_replacement,
    replacing_database_files,
)
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_metadata import SqlitePictureMetadataRepository
from fotoalbum.infrastructure.thumbnail_cache import SqliteThumbnailCache
from fotoalbum.ui.backup_install import handle_restore_succeeded
from fotoalbum.ui.main_window import MainWindow


def _snapshot(data_dir: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in data_dir.iterdir() if p.is_file()}


class ReplacingDatabaseFilesTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for name in DATABASE_FILE_NAMES:
            (self.dir / name).write_bytes(f"old {name}".encode())
        self.before = _snapshot(self.dir)

    def test_success_removes_previous_files(self) -> None:
        with replacing_database_files(self.dir):
            self.assertFalse((self.dir / "catalog.sqlite3").exists())
            (self.dir / "catalog.sqlite3").write_bytes(b"new")
        self.assertEqual(_snapshot(self.dir), {"catalog.sqlite3": b"new"})

    def test_failure_in_body_restores_every_file(self) -> None:
        with self.assertRaises(OSError), replacing_database_files(self.dir):
            (self.dir / "catalog.sqlite3").write_bytes(b"half written")
            raise sqlite3.DatabaseError("broken")
        self.assertEqual(_snapshot(self.dir), self.before)

    def test_failure_while_moving_restores_every_file(self) -> None:
        original = Path.replace

        def replace(path: Path, target: Path) -> Path:
            if path.name == "thumbnails.sqlite3":
                raise PermissionError(13, "in use")
            return original(path, target)

        with (
            patch.object(Path, "replace", replace),
            self.assertRaises(PermissionError),
            replacing_database_files(self.dir),
        ):
            self.fail("body must not run")
        self.assertEqual(_snapshot(self.dir), self.before)

    def test_interrupted_replacement_is_recovered(self) -> None:
        for name in DATABASE_FILE_NAMES:
            (self.dir / name).replace(self.dir / f"{name}{SET_ASIDE_SUFFIX}")
        recover_interrupted_replacement(self.dir)
        self.assertEqual(_snapshot(self.dir), self.before)

        # A finished replacement only leaves obsolete copies behind.
        (self.dir / f"catalog.sqlite3{SET_ASIDE_SUFFIX}").write_bytes(b"obsolete")
        recover_interrupted_replacement(self.dir)
        self.assertEqual(_snapshot(self.dir), self.before)


class FailedReplacementWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data_dir = self.root / "data"
        photo = self.root / "photos" / "a.jpg"
        photo.parent.mkdir()
        Image.new("RGB", (64, 48), (40, 130, 210)).save(photo, "JPEG")
        self.catalog = SqlitePictureCatalog(self.data_dir / "catalog.sqlite3")
        PictureLibraryService(FileSystemPictureScanner(), self.catalog).sync_library(
            AppConfig(source_dirs=(photo.parent,))
        )
        self.picture = self.catalog.query_pictures()[0]
        assert self.picture.picture_id is not None
        self.picture_id = self.picture.picture_id
        self.notes = SqlitePictureMetadataRepository(self.data_dir / "catalog.sqlite3")
        self.notes.set_note(self.picture_id, "wichtig")

    def _open_window(self) -> MainWindow:
        window = app_main.create_main_window(
            language="de",
            data_dir=self.data_dir,
            load_cached=True,
            check_references=False,
        )
        self.addCleanup(window.close)
        return window

    def _assert_still_usable(self, window: MainWindow) -> None:
        self.assertEqual(self.catalog.count_pictures(), 1)
        self.assertEqual(self.notes.get_metadata(self.picture_id).note, "wichtig")
        self.assertEqual(list(self.data_dir.glob(f"*{SET_ASIDE_SUFFIX}")), [])
        self.assertEqual(window.preview_panel._model.rowCount(), 1)

        window.preview_panel.clear_image_cache()
        ready: list[object] = []
        window._loader.thumbnail_ready.connect(lambda *_args: ready.append(1))
        window._loader.request(self.picture)
        deadline = time.monotonic() + 5.0
        while not ready and time.monotonic() < deadline:
            self.application.processEvents()
            time.sleep(0.01)
        self.assertTrue(ready, "thumbnails must load again")

    def _click_reset(self, window: MainWindow) -> None:
        with patch(
            "fotoalbum.ui.storage_switch.confirm_reset_databases", return_value=True
        ):
            window.settings_tab.danger_zone_panel.reset_button.click()

    @unittest.skipUnless(sys.platform == "win32", "needs Windows file locks")
    def test_reset_with_file_used_by_other_program_changes_nothing(self) -> None:
        SqliteThumbnailCache(self.data_dir / "thumbnails.sqlite3").close()
        for name in ("thumbnails.sqlite3", "catalog.sqlite3"):
            with self.subTest(name):
                window = self._open_window()
                other = sqlite3.connect(self.data_dir / name)
                try:
                    other.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()
                    self._click_reset(window)
                    self.assertIn("nicht zurückgesetzt", window.status_label.text())
                    self._assert_still_usable(window)
                finally:
                    other.close()

                # Once the other program is closed, the reset works.
                if name == "catalog.sqlite3":
                    self._click_reset(window)
                    self.assertEqual(self.catalog.count_pictures(), 0)
                window.close()

    def test_failed_restore_install_keeps_database_and_removes_copies(self) -> None:
        window = self._open_window()
        restore_dir = self.root / "restored" / "B"
        restore_dir.mkdir(parents=True)
        (restore_dir / "copy.jpg").write_bytes(b"copy")
        staged = self.data_dir / "catalog.sqlite3.restore.tmp"
        staged.write_bytes(b"this is not a database")

        handle_restore_succeeded(
            window,
            RestoreBackupResult(restore_dir=restore_dir, staged_catalog_path=staged),
            app_main._install_restored_catalog,
            cancel_requested=False,
        )

        self.assertIn(
            "bisherige Datenbank bleibt unverändert", window.status_label.text()
        )
        self.assertFalse(restore_dir.exists())
        self.assertFalse(staged.exists())
        self._assert_still_usable(window)


if __name__ == "__main__":
    unittest.main()
