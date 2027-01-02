"""Tests for gallery model, fit_rect, LIFO QImage loader, and original loader."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtCore import QEventLoop, QRect, QSize
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from fotoalbum.domain.concurrency import compute_background_worker_count
from fotoalbum.domain.models import PictureItem
from fotoalbum.ui.full_image_loader import load_fitted_pixmap
from fotoalbum.ui.gallery_delegate import (
    compute_caption_height,
    compute_image_height,
    fit_rect,
)
from fotoalbum.ui.gallery_model import (
    CAPTION_DATE_ROLE,
    CAPTION_NAME_ROLE,
    PIXMAP_ROLE,
    PictureGalleryModel,
)
from fotoalbum.ui.thumbnail_loader import AsyncThumbnailLoader


class _StubThumbnailProvider:
    def __init__(self, jpeg_bytes: bytes = b"") -> None:
        self._jpeg_bytes = jpeg_bytes

    def get_cached_thumbnail_bytes(self, picture: PictureItem) -> bytes | None:
        return None

    def get_or_create_thumbnail_bytes(self, picture: PictureItem) -> bytes | None:
        return self._jpeg_bytes or None

    def close(self) -> None:
        pass


class GalleryModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_delegate_4_by_3_fit_rect_and_font_scaling(self) -> None:
        self.assertEqual(compute_image_height(220), 165)
        self.assertGreater(compute_caption_height(16), compute_caption_height(10))
        rect = fit_rect(QSize(100, 200), QRect(10, 10, 320, 240))
        self.assertEqual((rect.width(), rect.height()), (120, 240))
        self.assertEqual(rect.left(), 110)

    def test_load_fitted_pixmap_scales_preserving_aspect(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "wide.jpg"
            Image.new("RGB", (1200, 600), (20, 120, 210)).save(path, "JPEG")
            pixmap = load_fitted_pixmap(path, QSize(600, 400))
            self.assertIsNotNone(pixmap)
            assert pixmap is not None
            self.assertEqual((pixmap.width(), pixmap.height()), (600, 300))

    def test_loader_defaults_to_80_percent_cpu_budget(self) -> None:
        loader = AsyncThumbnailLoader(_StubThumbnailProvider())
        self.assertEqual(loader.worker_count, compute_background_worker_count())
        loader.shutdown()

    def test_model_formats_dates_and_decodes_in_memory_qimage(self) -> None:
        buf = io.BytesIO()
        Image.new("RGB", (320, 240), (30, 140, 220)).save(buf, "JPEG")
        loader = AsyncThumbnailLoader(
            _StubThumbnailProvider(buf.getvalue()), max_threads=1
        )
        model = PictureGalleryModel(loader, language="de")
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

        received: list[object] = []
        loop = QEventLoop()
        loader.thumbnail_ready.connect(
            lambda _k, img: (received.append(img), loop.quit())
        )
        self.assertIsNone(model.data(idx, PIXMAP_ROLE))
        loop.exec()
        self.application.processEvents()
        self.assertIsInstance(received[0], QImage)
        pixmap = model.data(idx, PIXMAP_ROLE)
        self.assertIsNotNone(pixmap)
        self.assertFalse(pixmap.isNull())
        loader.shutdown()

    def test_background_prewarm_does_not_emit_ui_signals_and_respects_pause(
        self,
    ) -> None:
        buf = io.BytesIO()
        Image.new("RGB", (160, 120), (40, 120, 200)).save(buf, "JPEG")
        calls: list[str] = []

        class _CountingProvider:
            def get_cached_thumbnail_bytes(self, picture: PictureItem) -> bytes | None:
                return None

            def get_or_create_thumbnail_bytes(
                self, picture: PictureItem
            ) -> bytes | None:
                calls.append(picture.file_name)
                return buf.getvalue()

            def close(self) -> None:
                pass

        loader = AsyncThumbnailLoader(_CountingProvider(), max_threads=2)
        emitted: list[str] = []
        loader.thumbnail_ready.connect(lambda key, _img: emitted.append(key))
        pic = PictureItem(
            path=Path("pics/bg.jpg"),
            file_name="bg.jpg",
            file_size_bytes=200,
            mtime_ns=2,
            taken_at=datetime(2024, 3, 1, 9, 0),
        )
        loader.set_background_paused(True)
        loader.start_background_prewarm((pic,))
        loader.wait_for_done(500)
        self.assertEqual(calls, [])

        loader.set_background_paused(False)
        loader.wait_for_done(2000)
        self.application.processEvents()
        self.assertEqual(calls, ["bg.jpg"])
        self.assertEqual(emitted, [])
        loader.shutdown()


class BackgroundPrewarmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_returning_to_the_library_continues_the_background_work(self) -> None:
        checked: list[str] = []

        class _Provider:
            def get_or_create_thumbnail_bytes(self, picture: PictureItem) -> bytes:
                checked.append(picture.file_name)
                return b"data"

            def close(self) -> None:
                pass

        def pictures(prefix: str, count: int) -> tuple[PictureItem, ...]:
            return tuple(
                PictureItem(
                    picture_id=index,
                    path=Path(f"{prefix}{index}.jpg"),
                    file_name=f"{prefix}{index}.jpg",
                    file_size_bytes=1,
                    mtime_ns=1,
                    taken_at=datetime(2025, 6, 1),
                )
                for index in range(count)
            )

        loader = AsyncThumbnailLoader(_Provider(), max_threads=2)
        self.addCleanup(loader.shutdown)
        library, album = pictures("library", 50), pictures("album", 5)
        for shown in (library, album, library, album, library):
            loader.start_background_prewarm(shown)
            self.assertTrue(loader.wait_for_done(5000))
        names = [name for name in checked if name.startswith("library")]
        self.assertEqual(sorted(names), sorted(p.file_name for p in library))

        # Interrupted work is completed later.
        checked.clear()
        other = pictures("other", 50)
        loader.set_background_paused(True)
        loader.start_background_prewarm(other)
        loader.start_background_prewarm(album)
        loader.start_background_prewarm(other)
        loader.set_background_paused(False)
        self.assertTrue(loader.wait_for_done(5000))
        self.assertEqual(sorted(checked), sorted(p.file_name for p in other))

        # Another database must be checked completely.
        checked.clear()
        loader.replace_provider(_Provider())
        loader.start_background_prewarm(other)
        self.assertTrue(loader.wait_for_done(5000))
        self.assertEqual(len(checked), len(other))


if __name__ == "__main__":
    unittest.main()
