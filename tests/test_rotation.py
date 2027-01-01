"""Tests for non-destructive picture rotation across domain, SQLite, loader, and UI."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.application.metadata_service import PictureMetadataService
from fotoalbum.domain.metadata_models import normalize_rotation_deg
from fotoalbum.domain.models import AppConfig
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_metadata import SqlitePictureMetadataRepository
from fotoalbum.ui.full_image_loader import load_original_qimage
from fotoalbum.ui.gallery_model import ROTATION_ROLE
from main import create_main_window


def _write_landscape_jpeg(path: Path, size: tuple[int, int] = (240, 120)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, (40, 130, 210)).save(path, "JPEG")
    ts = datetime(2025, 6, 15, 12, 0).timestamp()
    os.utime(path, (ts, ts))


class RotationDomainAndRepositoryTests(unittest.TestCase):
    def test_normalize_rotation_deg(self) -> None:
        self.assertEqual(normalize_rotation_deg(0), 0)
        self.assertEqual(normalize_rotation_deg(90), 90)
        self.assertEqual(normalize_rotation_deg(180), 180)
        self.assertEqual(normalize_rotation_deg(270), 270)
        self.assertEqual(normalize_rotation_deg(360), 0)
        self.assertEqual(normalize_rotation_deg(-90), 270)
        self.assertEqual(normalize_rotation_deg(450), 90)

    def test_sqlite_metadata_persistence_note_preservation_and_cascade(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            _write_landscape_jpeg(photos / "a.jpg")
            _write_landscape_jpeg(photos / "b.jpg")
            db_path = root / "data" / "catalog.sqlite3"
            catalog = SqlitePictureCatalog(db_path)
            PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
                AppConfig(source_dirs=(photos,))
            )
            pics = catalog.query_pictures()
            assert pics[0].picture_id is not None and pics[1].picture_id is not None
            pic_a, pic_b = pics[0].picture_id, pics[1].picture_id

            repo = SqlitePictureMetadataRepository(db_path)
            service = PictureMetadataService(repo)
            self.assertEqual(service.load_all_rotations(), {})

            # Cycle 0 -> 90 -> 180 -> 270 -> 0 and reverse via -90.
            self.assertEqual(service.rotate_picture(pic_a, 90), 90)
            self.assertEqual(service.load_all_rotations(), {pic_a: 90})
            self.assertEqual(service.rotate_picture(pic_a, 90), 180)
            self.assertEqual(service.rotate_picture(pic_a, 90), 270)
            self.assertEqual(service.rotate_picture(pic_a, 90), 0)
            self.assertEqual(service.load_all_rotations(), {})
            self.assertEqual(service.rotate_picture(pic_a, -90), 270)

            # Preserving notes when rotating back to 0°.
            service.save_note(pic_b, "Summer trip")
            self.assertEqual(service.rotate_picture(pic_b, 90), 90)
            self.assertEqual(service.get_metadata(pic_b).note, "Summer trip")
            self.assertEqual(service.rotate_picture(pic_b, -90), 0)
            self.assertEqual(service.get_metadata(pic_b).note, "Summer trip")
            self.assertEqual(service.get_metadata(pic_b).rotation_deg, 0)

            # Cascade delete cleans up picture_metadata rows.
            catalog.delete_pictures([pic_a])
            self.assertEqual(service.load_all_rotations(), {})

    def test_load_original_qimage_rotates_without_modifying_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            photo = Path(tmp) / "wide.jpg"
            _write_landscape_jpeg(photo, size=(240, 120))
            before_bytes = photo.read_bytes()
            before_mtime = photo.stat().st_mtime_ns

            img_0 = load_original_qimage(photo, QSize(300, 300), extra_rotation_deg=0)
            img_90 = load_original_qimage(photo, QSize(300, 300), extra_rotation_deg=90)
            assert img_0 is not None and img_90 is not None
            self.assertGreater(img_0.width(), img_0.height())
            self.assertGreater(img_90.height(), img_90.width())

            self.assertEqual(photo.read_bytes(), before_bytes)
            self.assertEqual(photo.stat().st_mtime_ns, before_mtime)


class RotationWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_rotate_button_shortcuts_retranslation_and_restart_persistence(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            data_dir = root / "data"
            _write_landscape_jpeg(photos / "photo.jpg")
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
                window.preview_panel.open_single_view(0)
                sv = window.preview_panel.single_view
                model = window.preview_panel._model
                self.assertEqual(sv.rotate_button.text(), "90° drehen")
                self.assertEqual(model.index(0, 0).data(ROTATION_ROLE), 0)

                # Click Rotate button -> 90°.
                sv.rotate_button.click()
                self.assertEqual(model.index(0, 0).data(ROTATION_ROLE), 90)
                self.assertIn("90°", window.status_label.text())

                # Press R -> 180°.
                sv.keyPressEvent(
                    QKeyEvent(
                        QKeyEvent.Type.KeyPress,
                        Qt.Key.Key_R,
                        Qt.KeyboardModifier.NoModifier,
                    )
                )
                self.assertEqual(model.index(0, 0).data(ROTATION_ROLE), 180)

                # Press Shift+R -> 90°.
                sv.keyPressEvent(
                    QKeyEvent(
                        QKeyEvent.Type.KeyPress,
                        Qt.Key.Key_R,
                        Qt.KeyboardModifier.ShiftModifier,
                    )
                )
                self.assertEqual(model.index(0, 0).data(ROTATION_ROLE), 90)

                # Live language switch updates button text.
                window.language_selector.setCurrentIndex(
                    window.language_selector.findData("en")
                )
                self.assertEqual(sv.rotate_button.text(), "Rotate 90°")
            finally:
                window.close()

            # Reopen fresh window -> rotation persists from catalog.sqlite3.
            window2 = create_main_window(
                language="de",
                data_dir=data_dir,
                load_cached=True,
                check_references=False,
            )
            try:
                self.assertEqual(
                    window2.preview_panel._model.index(0, 0).data(ROTATION_ROLE), 90
                )
            finally:
                window2.close()


if __name__ == "__main__":
    unittest.main()
