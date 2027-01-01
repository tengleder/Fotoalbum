"""Tests for album export service, folder validation, dialog, and UI flow."""

from __future__ import annotations

import os
import tempfile
import threading
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from fotoalbum.application.album_export import (
    export_album_pictures,
    is_valid_folder_name,
    sanitize_folder_name,
)
from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.errors import AlbumExportTargetError
from fotoalbum.domain.models import AlbumExportResult, AppConfig, PictureItem
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.ui.album_export_dialog import (
    AlbumExportDialog,
    show_export_result_dialog,
)
from fotoalbum.ui.i18n import Translator
from main import create_main_window


def _write_jpeg(path: Path, color: tuple[int, int, int] = (70, 140, 210)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 48), color).save(path, "JPEG")
    ts = datetime(2024, 6, 10, 12, 0).timestamp()
    os.utime(path, (ts, ts))


def _make_item(path: Path, name: str | None = None) -> PictureItem:
    stat = path.stat() if path.exists() else None
    return PictureItem(
        path=path,
        file_name=name or path.name,
        file_size_bytes=stat.st_size if stat else 10,
        mtime_ns=stat.st_mtime_ns if stat else 0,
        taken_at=datetime(2024, 6, 10, 12, 0),
    )


class FolderNameValidationTests(unittest.TestCase):
    def test_sanitize_folder_name_handles_illegal_and_reserved_names(self) -> None:
        self.assertEqual(sanitize_folder_name("Urlaub 2024 ÖÄÜ"), "Urlaub 2024 ÖÄÜ")
        self.assertEqual(sanitize_folder_name('A<b>:c/d\\e|f?*g"'), "A_b__c_d_e_f__g_")
        self.assertEqual(sanitize_folder_name("  Sommer...  "), "Sommer")
        self.assertEqual(sanitize_folder_name("CON"), "CON_")
        self.assertEqual(sanitize_folder_name("nul.txt"), "nul.txt_")
        self.assertEqual(sanitize_folder_name("COM1"), "COM1_")
        self.assertEqual(sanitize_folder_name("   ...  "), "Album")

    def test_is_valid_folder_name(self) -> None:
        self.assertTrue(is_valid_folder_name("Familienhighlights"))
        self.assertTrue(is_valid_folder_name("Urlaub 2024 (Alpen)"))
        self.assertFalse(is_valid_folder_name(""))
        self.assertFalse(is_valid_folder_name("   "))
        self.assertFalse(is_valid_folder_name("."))
        self.assertFalse(is_valid_folder_name(".."))
        self.assertFalse(is_valid_folder_name("a/b"))
        self.assertFalse(is_valid_folder_name("a\\b"))
        self.assertFalse(is_valid_folder_name("bad:name"))
        self.assertFalse(is_valid_folder_name("bad."))
        self.assertFalse(is_valid_folder_name("CON"))
        self.assertFalse(is_valid_folder_name("LPT1"))


class ExportAlbumPicturesTests(unittest.TestCase):
    def test_copies_files_preserves_originals_and_handles_collisions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p1 = root / "SubA" / "photo.jpg"
            p2 = root / "SubB" / "photo.jpg"
            p3 = root / "SubC" / "unique.jpg"
            _write_jpeg(p1, (10, 20, 30))
            _write_jpeg(p2, (200, 100, 50))
            _write_jpeg(p3, (40, 180, 90))

            target = root / "export" / "Urlaub"
            target.mkdir(parents=True)
            preexisting = target / "unique.jpg"
            preexisting.write_bytes(b"existing-content")

            progress: list[tuple[int, int]] = []
            result = export_album_pictures(
                [_make_item(p1), _make_item(p2), _make_item(p3)],
                target,
                progress_callback=lambda done, total: progress.append((done, total)),
            )

            self.assertFalse(result.cancelled)
            self.assertEqual(result.total_count, 3)
            self.assertEqual(result.copied_count, 3)
            self.assertEqual(result.skipped_count, 0)
            self.assertEqual(progress, [(1, 3), (2, 3), (3, 3)])

            self.assertEqual((target / "photo.jpg").read_bytes(), p1.read_bytes())
            self.assertEqual((target / "photo (2).jpg").read_bytes(), p2.read_bytes())
            self.assertEqual(preexisting.read_bytes(), b"existing-content")
            self.assertEqual((target / "unique (2).jpg").read_bytes(), p3.read_bytes())
            self.assertTrue(p1.exists() and p2.exists() and p3.exists())
            self.assertAlmostEqual(
                (target / "photo.jpg").stat().st_mtime, p1.stat().st_mtime, delta=2.0
            )

    def test_skips_missing_and_cloud_only_and_supports_cancel(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            local_pic = root / "local.jpg"
            cloud_pic = root / "cloud.jpg"
            missing_pic = root / "missing.jpg"
            _write_jpeg(local_pic)
            _write_jpeg(cloud_pic)

            target = root / "out"
            with patch(
                "fotoalbum.application.album_export.is_cloud_only_file",
                side_effect=lambda p: p == cloud_pic,
            ):
                result = export_album_pictures(
                    [
                        _make_item(local_pic),
                        _make_item(cloud_pic),
                        _make_item(missing_pic),
                    ],
                    target,
                )

            self.assertEqual(result.copied_count, 1)
            self.assertEqual(result.cloud_skipped_paths, (cloud_pic,))
            self.assertEqual(result.missing_paths, (missing_pic,))
            self.assertEqual(result.skipped_count, 2)
            self.assertTrue((target / "local.jpg").is_file())
            self.assertFalse((target / "cloud.jpg").exists())

            cancel_event = threading.Event()
            cancel_event.set()
            cancelled = export_album_pictures(
                [_make_item(local_pic)], target / "cancel", cancel_event=cancel_event
            )
            self.assertTrue(cancelled.cancelled)
            self.assertEqual(cancelled.copied_count, 0)

    def test_raises_when_target_cannot_be_created(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            blocker = root / "not_a_dir"
            blocker.write_text("file", encoding="utf-8")
            with self.assertRaises(AlbumExportTargetError):
                export_album_pictures([], blocker / "sub")

    def test_path_separators_in_file_name_cannot_escape_target_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "photo.jpg"
            _write_jpeg(src)
            target = root / "export"
            result = export_album_pictures([_make_item(src, "../escape.jpg")], target)
            self.assertEqual(result.copied_count, 1)
            self.assertTrue((target / "escape.jpg").is_file())
            self.assertFalse((root / "escape.jpg").exists())


class AlbumExportDialogAndWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_dialog_defaults_validation_and_target_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            translator = Translator("de")
            dialog = AlbumExportDialog(
                album_name="Sommer: 2024/25",
                picture_count=3,
                translator=translator,
            )
            try:
                self.assertEqual(dialog.folder_name_edit.text(), "Sommer_ 2024_25")
                self.assertFalse(dialog.export_button.isEnabled())
                self.assertTrue(dialog.export_button.isDefault())
                self.assertFalse(dialog.choose_folder_button.autoDefault())
                self.assertFalse(dialog.cancel_button.autoDefault())
                self.assertEqual(
                    dialog.preview_label.text(),
                    translator.t("dialog.export_choose_parent_hint"),
                )

                with patch(
                    "fotoalbum.ui.album_export_dialog.QFileDialog.getExistingDirectory",
                    return_value=str(root),
                ):
                    dialog.choose_folder_button.click()

                self.assertTrue(dialog.export_button.isEnabled())
                self.assertEqual(dialog.selected_target_dir(), root / "Sommer_ 2024_25")

                dialog.folder_name_edit.setText("bad/name")
                self.assertFalse(dialog.export_button.isEnabled())
                self.assertIsNone(dialog.selected_target_dir())

                dialog.folder_name_edit.setText("Urlaub 2024")
                self.assertTrue(dialog.export_button.isEnabled())
                self.assertEqual(dialog.selected_target_dir(), root / "Urlaub 2024")
            finally:
                dialog.close()

    def test_result_dialog_open_folder_and_ok_actions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "Urlaub"
            target.mkdir()
            parent = QWidget()
            translator = Translator("de")
            result = AlbumExportResult(target_dir=target, total_count=2, copied_count=2)

            def _click_open(self_box: QMessageBox) -> int:
                for btn in self_box.buttons():
                    if btn.text() == translator.t("button.open_export_folder"):
                        self_box._clicked = btn  # type: ignore[attr-defined]
                        return 0
                return 0

            with (
                patch.object(QMessageBox, "exec", _click_open),
                patch.object(
                    QMessageBox,
                    "clickedButton",
                    lambda self_box: getattr(self_box, "_clicked", None),
                ),
                patch(
                    "fotoalbum.ui.album_export_dialog.QDesktopServices.openUrl"
                ) as mock_open,
            ):
                show_export_result_dialog(parent, translator, "Urlaub", result)
                mock_open.assert_called_once_with(QUrl.fromLocalFile(str(target)))

            with (
                patch.object(QMessageBox, "exec", return_value=0),
                patch.object(QMessageBox, "clickedButton", return_value=None),
                patch(
                    "fotoalbum.ui.album_export_dialog.QDesktopServices.openUrl"
                ) as mock_open,
            ):
                show_export_result_dialog(parent, translator, "Urlaub", result)
                mock_open.assert_not_called()

    def test_main_window_exports_selected_album_and_retranslates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            data_dir = root / "data"
            export_parent = root / "exports"
            export_parent.mkdir()
            p1 = photos / "one.jpg"
            p2 = photos / "two.jpg"
            _write_jpeg(p1, (10, 80, 160))
            _write_jpeg(p2, (160, 80, 10))

            db_path = data_dir / "catalog.sqlite3"
            catalog = SqlitePictureCatalog(db_path)
            PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
                AppConfig(source_dirs=(photos,))
            )
            albums = AlbumService(SqliteAlbumRepository(db_path))
            empty_album = albums.create_album("Leer")
            full_album = albums.create_album("Urlaub")
            indexed = catalog.query_pictures()
            ids = [p.picture_id for p in indexed if p.picture_id is not None]
            albums.set_album_picture_ids(full_album.album_id, frozenset(ids))

            window = create_main_window(
                language="de",
                data_dir=data_dir,
                load_cached=True,
                check_references=False,
            )
            try:
                assert window.album_coordinator is not None
                window.tabs.setCurrentIndex(1)
                self.assertEqual(
                    window.album_tab.export_button.text(), "Album exportieren..."
                )

                window.album_tab.select_album(empty_album.album_id)
                self.assertFalse(window.album_tab.export_button.isEnabled())

                window.album_tab.select_album(full_album.album_id)
                self.assertTrue(window.album_tab.export_button.isEnabled())

                target_dir = export_parent / "Urlaub"
                with (
                    patch(
                        "fotoalbum.ui.album_export_controller.run_export_album_dialog",
                        return_value=(export_parent, target_dir),
                    ),
                    patch(
                        "fotoalbum.ui.album_export_controller.show_export_result_dialog"
                    ) as mock_done,
                ):
                    window.album_tab.export_button.click()
                    deadline = time.monotonic() + 5.0
                    while (
                        window.album_coordinator.is_export_busy
                        and time.monotonic() < deadline
                    ):
                        self.application.processEvents()
                        time.sleep(0.02)
                    for _ in range(10):
                        self.application.processEvents()
                        time.sleep(0.01)

                mock_done.assert_called_once()
                self.assertTrue((target_dir / "one.jpg").is_file())
                self.assertTrue((target_dir / "two.jpg").is_file())
                self.assertTrue(p1.is_file() and p2.is_file())
                self.assertIn("Urlaub", window.status_label.text())

                window.language_selector.setCurrentIndex(
                    window.language_selector.findData("en")
                )
                self.assertEqual(
                    window.album_tab.export_button.text(), "Export album..."
                )
            finally:
                window.close()


if __name__ == "__main__":
    unittest.main()
