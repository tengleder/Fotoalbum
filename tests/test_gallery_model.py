"""Tests for gallery model, full-window delegate, font scaling, and loader."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtCore import QEventLoop, QModelIndex, QSize
from PySide6.QtWidgets import QApplication, QStyleOptionViewItem

from fotoalbum.domain.models import PictureItem
from fotoalbum.ui.full_image_loader import load_fitted_pixmap
from fotoalbum.ui.gallery_delegate import (
    PictureTileDelegate,
    compute_caption_height,
    compute_image_height,
)
from fotoalbum.ui.gallery_model import (
    CAPTION_DATE_ROLE,
    CAPTION_NAME_ROLE,
    PIXMAP_ROLE,
    PictureGalleryModel,
)
from fotoalbum.ui.thumbnail_loader import AsyncThumbnailLoader


class _StubThumbnailProvider:
    def __init__(self, thumb_path: Path) -> None:
        self._thumb_path = thumb_path

    def get_cached_thumbnail_path(self, picture: PictureItem) -> Path | None:
        return None

    def get_or_create_thumbnail(self, picture: PictureItem) -> Path | None:
        return self._thumb_path


class GalleryModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_delegate_4_by_3_full_window_and_font_scaling(self) -> None:
        self.assertEqual(compute_image_height(220), 165)
        self.assertGreater(compute_caption_height(16), compute_caption_height(10))

        delegate = PictureTileDelegate(tile_width=220, font_point_size=16)
        delegate.set_full_viewport_size(QSize(900, 600))
        hint = delegate.sizeHint(QStyleOptionViewItem(), QModelIndex())
        self.assertEqual(hint, QSize(892, 592))
        frame = delegate.image_frame_size()
        self.assertGreater(frame.width(), 800)
        self.assertGreater(frame.height(), 450)

    def test_load_fitted_pixmap_scales_preserving_aspect(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "wide.jpg"
            Image.new("RGB", (1200, 600), (20, 120, 210)).save(path, "JPEG")
            pixmap = load_fitted_pixmap(path, QSize(600, 400))
            self.assertIsNotNone(pixmap)
            assert pixmap is not None
            self.assertEqual((pixmap.width(), pixmap.height()), (600, 300))

    def test_loader_defaults_to_all_available_cpu_cores(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            loader = AsyncThumbnailLoader(_StubThumbnailProvider(Path(tmp) / "t.jpg"))
            self.assertEqual(loader.worker_count, max(1, os.cpu_count() or 1))
            loader.shutdown()

    def test_model_formats_dates_and_loads_thumbnails_async(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            thumb_path = Path(tmp) / "thumb.jpg"
            Image.new("RGB", (320, 240), (30, 140, 220)).save(thumb_path, "JPEG")

            loader = AsyncThumbnailLoader(
                _StubThumbnailProvider(thumb_path), max_threads=1
            )
            model = PictureGalleryModel(
                _StubThumbnailProvider(thumb_path), loader, language="de"
            )
            pic = PictureItem(
                path=Path("pics/urlaub.jpg"),
                file_name="urlaub.jpg",
                file_size_bytes=500,
                mtime_ns=1,
                taken_at=datetime(2024, 7, 19, 10, 0),
            )
            model.set_pictures((pic,))

            idx = model.index(0, 0)
            self.assertEqual(model.data(idx, CAPTION_NAME_ROLE), "urlaub.jpg")
            self.assertEqual(model.data(idx, CAPTION_DATE_ROLE), "19.07.2024")
            model.set_language("en")
            self.assertEqual(model.data(idx, CAPTION_DATE_ROLE), "2024-07-19")

            loop = QEventLoop()
            loader.thumbnail_ready.connect(lambda _k, _p: loop.quit())
            self.assertIsNone(model.data(idx, PIXMAP_ROLE))
            loop.exec()
            self.application.processEvents()
            pixmap = model.data(idx, PIXMAP_ROLE)
            self.assertIsNotNone(pixmap)
            self.assertFalse(pixmap.isNull())
            loader.shutdown()


if __name__ == "__main__":
    unittest.main()
