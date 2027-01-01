"""Unit tests for missing and unreadable original-image notices in SinglePictureView."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtCore import QSize
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QSizePolicy

from fotoalbum.domain.models import DateSource, PictureItem
from fotoalbum.ui.full_image_loader import AsyncOriginalLoader, load_original_qimage
from fotoalbum.ui.i18n import Translator
from fotoalbum.ui.single_picture_view import SinglePictureView


def _make_item(path: Path, picture_id: int) -> PictureItem:
    size = path.stat().st_size if path.is_file() else 1234
    mtime_ns = path.stat().st_mtime_ns if path.is_file() else 1_700_000_000_000_000_000
    return PictureItem(
        picture_id=picture_id,
        path=path,
        file_name=path.name,
        file_size_bytes=size,
        mtime_ns=mtime_ns,
        taken_at=datetime(2026, 5, 10, 14, 30, 0),
        date_source=DateSource.EXIF,
    )


def _wait_for_loader(view: SinglePictureView) -> None:
    view._loader.wait_for_done(5000)
    QApplication.processEvents()


class SinglePictureViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_missing_original_replaces_placeholder_with_localized_notice(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing_path = Path(tmp) / "deleted.jpg"
            pic = _make_item(missing_path, 1)
            translator = Translator(language="de")
            view = SinglePictureView(translator)
            try:
                placeholder = QPixmap(64, 48)
                placeholder.fill()
                view.show_picture((pic,), 0, placeholder=placeholder)
                _wait_for_loader(view)

                self.assertTrue(view.image_label.pixmap().isNull())
                self.assertIn(
                    "Originaldatei wurde nicht gefunden",
                    view.image_label.text(),
                )
                self.assertIn(str(missing_path), view.image_label.text())

                translator.set_language("en")
                view.retranslate_ui(translator)
                self.assertIn("Original file not found", view.image_label.text())
                self.assertIn(str(missing_path), view.image_label.text())
            finally:
                view.shutdown()

    def test_corrupt_existing_file_shows_unreadable_notice(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            corrupt_path = Path(tmp) / "broken.jpg"
            corrupt_path.write_bytes(b"not-a-valid-image")
            pic = _make_item(corrupt_path, 2)
            translator = Translator(language="de")
            view = SinglePictureView(translator)
            try:
                view.show_picture((pic,), 0)
                _wait_for_loader(view)

                self.assertTrue(view.image_label.pixmap().isNull())
                self.assertIn(
                    "konnte leider nicht geöffnet werden",
                    view.image_label.text(),
                )
                self.assertIn(str(corrupt_path), view.image_label.text())
            finally:
                view.shutdown()

    def test_stepping_from_missing_to_valid_restores_image(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing_path = Path(tmp) / "gone.jpg"
            valid_path = Path(tmp) / "present.jpg"
            Image.new("RGB", (120, 90), color=(30, 120, 200)).save(
                valid_path, format="JPEG"
            )
            missing_pic = _make_item(missing_path, 1)
            valid_pic = _make_item(valid_path, 2)
            translator = Translator(language="de")
            view = SinglePictureView(translator)
            try:
                view.show_picture((missing_pic, valid_pic), 0)
                _wait_for_loader(view)
                self.assertIn(
                    "Originaldatei wurde nicht gefunden",
                    view.image_label.text(),
                )

                view.step(1)
                _wait_for_loader(view)
                self.assertFalse(view.image_label.pixmap().isNull())
                self.assertEqual(view.image_label.text(), "")
            finally:
                view.shutdown()

    def test_exif_rotated_portrait_fits_target_and_label_ignores_size_hint(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rotated_path = Path(tmp) / "portrait_rot6.jpg"
            img = Image.new("RGB", (1200, 900), color=(40, 140, 210))
            exif = img.getexif()
            exif[0x0112] = 6  # Rotate 90 CW -> displayed portrait 900x1200
            img.save(rotated_path, format="JPEG", exif=exif)

            loaded = load_original_qimage(rotated_path, QSize(800, 400))
            assert loaded is not None
            self.assertLessEqual(loaded.width(), 800)
            self.assertLessEqual(loaded.height(), 400)
            self.assertLess(loaded.width(), loaded.height())

            view = SinglePictureView(Translator("de"))
            try:
                policy = view.image_label.sizePolicy()
                self.assertEqual(policy.horizontalPolicy(), QSizePolicy.Policy.Ignored)
                self.assertEqual(policy.verticalPolicy(), QSizePolicy.Policy.Ignored)
            finally:
                view.shutdown()

    def test_async_original_loader_catches_unexpected_exceptions(self) -> None:
        loader = AsyncOriginalLoader()
        errors: list[tuple[int, str, str]] = []
        loader.image_failed.connect(lambda r, p, k: errors.append((r, p, k)))
        try:
            with patch(
                "fotoalbum.ui.full_image_loader.load_original_qimage",
                side_effect=RuntimeError("boom"),
            ):
                loader.request(Path("dummy.jpg"), QSize(400, 300))
                loader.wait_for_done(5000)
                QApplication.processEvents()
            self.assertEqual(len(errors), 1)
            self.assertEqual(errors[0][2], "viewer.original_unreadable")
        finally:
            loader.shutdown()


if __name__ == "__main__":
    unittest.main()
