"""Tests for persistent disk thumbnail cache and multi-core pre-warming."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from PIL import Image

from fotoalbum.domain.models import PictureItem
from fotoalbum.infrastructure.concurrency import detect_worker_count
from fotoalbum.infrastructure.thumbnail_cache import DiskThumbnailCache


def _make_picture(path: Path) -> PictureItem:
    stat = path.stat()
    return PictureItem(
        path=path,
        file_name=path.name,
        file_size_bytes=stat.st_size,
        mtime_ns=stat.st_mtime_ns,
        taken_at=datetime(2024, 1, 1),
    )


class ThumbnailCacheTests(unittest.TestCase):
    def test_detect_worker_count_is_positive(self) -> None:
        self.assertGreaterEqual(detect_worker_count(), 1)
        self.assertEqual(detect_worker_count(3), 3)

    def test_fits_landscape_and_portrait_within_4_by_3_and_caches(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            land_path = root / "land.jpg"
            port_path = root / "port.jpg"
            Image.new("RGB", (800, 400), (40, 120, 200)).save(land_path, "JPEG")
            Image.new("RGB", (400, 800), (200, 80, 40)).save(port_path, "JPEG")

            cache = DiskThumbnailCache(root / "cache", max_width=320, max_height=240)
            land = _make_picture(land_path)
            port = _make_picture(port_path)

            self.assertIsNone(cache.get_cached_thumbnail_path(land))
            land_thumb = cache.get_or_create_thumbnail(land)
            port_thumb = cache.get_or_create_thumbnail(port)
            self.assertIsNotNone(land_thumb)
            self.assertIsNotNone(port_thumb)
            assert land_thumb is not None and port_thumb is not None

            self.assertEqual(cache.get_cached_thumbnail_path(land), land_thumb)
            with Image.open(land_thumb) as img:
                self.assertEqual(img.size, (320, 160))
            with Image.open(port_thumb) as img:
                self.assertEqual(img.size, (120, 240))

    def test_prewarm_and_corrupt_image_handling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "good.jpg"
            bad = root / "bad.jpg"
            Image.new("RGB", (640, 480), (10, 180, 90)).save(good, "JPEG")
            bad.write_bytes(b"corrupt")

            cache = DiskThumbnailCache(root / "cache")
            progress: list[tuple[int, int]] = []
            ready = cache.prewarm_thumbnails(
                (_make_picture(good), _make_picture(bad)),
                max_workers=2,
                progress_callback=lambda d, t: progress.append((d, t)),
            )
            self.assertEqual(ready, 1)
            self.assertEqual(progress[-1], (2, 2))


if __name__ == "__main__":
    unittest.main()
