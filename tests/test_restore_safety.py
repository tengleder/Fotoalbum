"""Tests for cancelled/failed restores and the persisted subfolder setting."""

from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
import threading
import time
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtWidgets import QApplication

from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.errors import BackupTargetError
from fotoalbum.domain.models import AppConfig, RestoreBackupResult
from fotoalbum.infrastructure import full_restore
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.full_backup import create_tar_backup
from fotoalbum.infrastructure.full_restore import restore_tar_backup
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.ui.main_window import MainWindow
from main import create_main_window


def _jpeg(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 48), (40, 130, 210)).save(path, "JPEG")


def _sync(
    data_dir: Path, *folders: Path, recursive: bool = True
) -> SqlitePictureCatalog:
    catalog = SqlitePictureCatalog(data_dir / "catalog.sqlite3")
    PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
        AppConfig(source_dirs=folders, recursive=recursive)
    )
    return catalog


def _backup(data_dir: Path, archive: Path, *folders: Path) -> Path:
    pictures = SqlitePictureCatalog(data_dir / "catalog.sqlite3").query_pictures()
    result = create_tar_backup(
        archive, data_dir, folders, pictures, 0, app_version="2.11.0"
    )
    return result.archive_path


def _recursive_flags(catalog_path: Path) -> list[int]:
    conn = sqlite3.connect(catalog_path)
    try:
        rows = conn.execute("SELECT recursive FROM source_folders ORDER BY rowid")
        return [int(row[0]) for row in rows]
    finally:
        conn.close()


class RestoreSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.photos = self.root / "photos"
        for name in ("a.jpg", "b.jpg", "sub/c.jpg", "sub/d.jpg"):
            _jpeg(self.photos / name)
        self.source_data = self.root / "source_data"
        _sync(self.source_data, self.photos)
        self.archive = _backup(self.source_data, self.root / "B.tar", self.photos)
        self.parent = self.root / "restored"
        self.data_dir = self.root / "data"
        # A folder with the backup's name that belongs to the user.
        self.own_file = self.parent / "B" / "own.txt"
        self.own_file.parent.mkdir(parents=True)
        self.own_file.write_text("keep", encoding="utf-8")

    def _assert_nothing_left(self) -> None:
        self.assertEqual([p.name for p in self.parent.iterdir()], ["B"])
        self.assertEqual(self.own_file.read_text(encoding="utf-8"), "keep")
        self.assertEqual(list(self.data_dir.glob("*.restore.tmp")), [])

    def test_cancel_at_any_picture_removes_only_own_files(self) -> None:
        for stop_after in (0, 2, 4):
            with self.subTest(stop_after=stop_after):
                cancel = threading.Event()
                if stop_after == 0:
                    cancel.set()

                def progress(
                    done: int,
                    _total: int,
                    limit: int = stop_after,
                    event: threading.Event = cancel,
                ) -> None:
                    if done >= limit:
                        event.set()

                result = restore_tar_backup(
                    self.archive,
                    self.parent,
                    self.data_dir,
                    progress_callback=progress,
                    cancel_event=cancel,
                )
                self.assertTrue(result.cancelled)
                self.assertIsNone(result.staged_catalog_path)
                self._assert_nothing_left()

    def test_cancel_while_catalog_is_remapped(self) -> None:
        cancel = threading.Event()
        original = full_restore.remap_restored_catalog

        def remap(*args: Any) -> tuple[int, int]:
            counts = original(*args)
            cancel.set()
            return counts

        with patch.object(full_restore, "remap_restored_catalog", remap):
            result = restore_tar_backup(
                self.archive, self.parent, self.data_dir, cancel_event=cancel
            )
        self.assertTrue(result.cancelled)
        self._assert_nothing_left()

    def test_full_disk_removes_partial_files(self) -> None:
        original = shutil.copyfileobj
        calls: list[int] = []

        def copy(src: Any, dst: Any, length: int = 0) -> None:
            calls.append(1)
            if len(calls) == 3:
                dst.write(b"partial")
                raise OSError(28, "No space left on device")
            original(src, dst, length)

        with (
            patch.object(full_restore.shutil, "copyfileobj", copy),
            self.assertRaises(BackupTargetError),
        ):
            restore_tar_backup(self.archive, self.parent, self.data_dir)
        self._assert_nothing_left()

    def test_restored_subfolder_setting_follows_backup(self) -> None:
        nested = self.photos / "sub"
        cases: tuple[tuple[str, tuple[Path, ...], bool, list[int]], ...] = (
            ("flat", (self.photos,), False, [0]),
            ("deep", (self.photos,), True, [1]),
            # Nested folders are merged into one, which then needs subfolders.
            ("nested", (self.photos, nested), False, [1]),
        )
        for name, folders, recursive, expected in cases:
            with self.subTest(name):
                source = self.root / f"src_{name}"
                count = _sync(source, *folders, recursive=recursive).count_pictures()
                archive = _backup(source, self.root / f"{name}.tar", *folders)
                result = restore_tar_backup(
                    archive, self.parent, self.root / f"dst_{name}"
                )
                self.assertEqual(result.restored_pictures, count)
                assert result.staged_catalog_path is not None
                staged = result.staged_catalog_path
                self.assertEqual(_recursive_flags(staged), expected)

                catalog = SqlitePictureCatalog(staged)
                check = PictureLibraryService(
                    FileSystemPictureScanner(), catalog
                ).check_references(recursive=catalog.load_recursive())
                self.assertFalse(check.has_changes)

    def _window(self, data_dir: Path) -> MainWindow:
        window = create_main_window(
            language="de",
            data_dir=data_dir,
            load_cached=True,
            check_references=False,
        )
        self.addCleanup(window.close)
        return window

    def _restore_in_window(self, window: MainWindow) -> bool:
        """Run a restore through the UI; return whether success was reported."""
        ctl = "fotoalbum.ui.backup_controller."
        with (
            patch(ctl + "QFileDialog.getOpenFileName", return_value=(self.archive, "")),
            patch(
                ctl + "QFileDialog.getExistingDirectory", return_value=str(self.parent)
            ),
            patch(ctl + "confirm_restore_backup", return_value=True),
            patch("fotoalbum.ui.backup_install.show_restore_result_dialog") as done,
            patch.object(window, "check_references_async"),
        ):
            self.assertTrue(window.backup_controller.start_restore())
            deadline = time.monotonic() + 10.0
            while (
                window.backup_controller._worker is not None
                and time.monotonic() < deadline
            ):
                self.application.processEvents()
                time.sleep(0.01)
            self.assertIsNone(window.backup_controller._worker)
            return done.called

    def _live_library(self) -> None:
        _jpeg(self.root / "live" / "x.jpg")
        _sync(self.data_dir, self.root / "live")

    def _live_names(self) -> list[str]:
        catalog = SqlitePictureCatalog(self.data_dir / "catalog.sqlite3")
        return sorted(p.file_name for p in catalog.query_pictures())

    def test_late_cancel_in_window_keeps_live_database(self) -> None:
        self._live_library()
        window = self._window(self.data_dir)
        service = window.backup_controller._service
        assert service is not None
        original: Callable[..., RestoreBackupResult] = service.restore_backup

        def restore(*args: Any, **kwargs: Any) -> RestoreBackupResult:
            result = original(*args, **kwargs)
            self.assertFalse(result.cancelled)
            kwargs["cancel_event"].set()
            return result

        with patch.object(service, "restore_backup", restore):
            self.assertFalse(self._restore_in_window(window))
        self.assertIn("abgebrochen", window.status_label.text())
        self.assertEqual(self._live_names(), ["x.jpg"])
        self._assert_nothing_left()

        # Without a cancel request the same restore replaces the library.
        self.assertTrue(self._restore_in_window(window))
        self.assertEqual(self._live_names(), ["a.jpg", "b.jpg", "c.jpg", "d.jpg"])

    def test_checkbox_follows_database_at_start_switch_and_restore(self) -> None:
        flat_dir = self.root / "flat_data"
        _sync(flat_dir, self.photos, recursive=False)
        window = self._window(flat_dir)
        checkbox = window.folder_panel.recursive_checkbox
        self.assertFalse(checkbox.isChecked())

        with patch.object(window, "check_references_async"):
            window._on_data_dir_changed(self.source_data)
            self.assertTrue(checkbox.isChecked())
            window._on_data_dir_changed(flat_dir)
            self.assertFalse(checkbox.isChecked())

        self.assertTrue(self._restore_in_window(window))
        self.assertTrue(checkbox.isChecked())


if __name__ == "__main__":
    unittest.main()
