"""Tests for packed SQLite WAL BLOB thumbnail cache and multi-core pre-warming."""

from __future__ import annotations

import io
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from fotoalbum.domain.concurrency import compute_background_worker_count
from fotoalbum.domain.models import PictureItem
from fotoalbum.infrastructure.concurrency import detect_worker_count
from fotoalbum.infrastructure.thumbnail_cache import SqliteThumbnailCache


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
    def test_detect_worker_count_caps_at_80_percent_and_reserves_20_percent(
        self,
    ) -> None:
        self.assertGreaterEqual(detect_worker_count(), 1)
        self.assertEqual(detect_worker_count(), compute_background_worker_count())
        self.assertEqual(detect_worker_count(3), 3)

        expected = {1: 1, 2: 1, 4: 3, 5: 4, 8: 6, 10: 8, 16: 12, 32: 25}
        for total_cpus, exp_workers in expected.items():
            workers = compute_background_worker_count(total_cpus)
            self.assertEqual(workers, exp_workers, f"cpu_count={total_cpus}")
            if total_cpus >= 2:
                self.assertLessEqual(workers / total_cpus, 0.80)
                self.assertGreaterEqual((total_cpus - workers) / total_cpus, 0.20)

    def test_stores_blobs_in_single_sqlite_file_without_loose_jpegs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache_dir = root / "cache"
            cache_dir.mkdir()
            land_path = root / "land.jpg"
            port_path = root / "port.jpg"
            rot_path = root / "rotated.jpg"
            Image.new("RGB", (800, 400), (40, 120, 200)).save(land_path, "JPEG")
            Image.new("RGB", (400, 800), (200, 80, 40)).save(port_path, "JPEG")

            rotated = Image.new("RGB", (800, 400), (10, 160, 80))
            exif = rotated.getexif()
            exif[0x0112] = 6
            rotated.save(rot_path, "JPEG", exif=exif.tobytes())

            db_path = cache_dir / "thumbnails.sqlite3"
            cache = SqliteThumbnailCache(db_path, max_width=320, max_height=240)
            try:
                land = _make_picture(land_path)
                port = _make_picture(port_path)
                rot = _make_picture(rot_path)

                self.assertIsNone(cache.get_cached_thumbnail_bytes(land))
                land_bytes = cache.get_or_create_thumbnail_bytes(land)
                port_bytes = cache.get_or_create_thumbnail_bytes(port)
                rot_bytes = cache.get_or_create_thumbnail_bytes(rot)
                assert land_bytes and port_bytes and rot_bytes

                self.assertEqual(cache.get_cached_thumbnail_bytes(land), land_bytes)
                self.assertEqual(cache.count_cached(), 3)
                self.assertEqual(list(cache_dir.rglob("*.jpg")), [])

                with Image.open(io.BytesIO(land_bytes)) as img:
                    self.assertEqual(img.size, (320, 160))
                with Image.open(io.BytesIO(port_bytes)) as img:
                    self.assertEqual(img.size, (120, 240))
                with Image.open(io.BytesIO(rot_bytes)) as img:
                    self.assertLess(img.width, img.height)

                self.assertEqual(cache.delete_thumbnails([land]), 1)
                self.assertIsNone(cache.get_cached_thumbnail_bytes(land))
                self.assertEqual(cache.count_cached(), 2)
            finally:
                cache.close()

    def test_prewarm_and_corrupt_image_handling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "good.jpg"
            bad = root / "bad.jpg"
            Image.new("RGB", (640, 480), (10, 180, 90)).save(good, "JPEG")
            bad.write_bytes(b"corrupt")

            cache = SqliteThumbnailCache(root / "thumbnails.sqlite3")
            try:
                progress: list[tuple[int, int]] = []
                ready = cache.prewarm_thumbnails(
                    (_make_picture(good), _make_picture(bad)),
                    max_workers=2,
                    progress_callback=lambda d, t: progress.append((d, t)),
                )
                self.assertEqual(ready, 1)
                self.assertEqual(cache.count_cached(), 1)
                self.assertEqual(progress[-1], (2, 2))
            finally:
                cache.close()

    def test_request_stop_aborts_thumbnail_generation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            img = root / "sample.jpg"
            Image.new("RGB", (320, 240), (10, 80, 160)).save(img, "JPEG")
            cache = SqliteThumbnailCache(root / "thumbs.sqlite3")
            try:
                pic = _make_picture(img)
                cache.request_stop()
                self.assertIsNone(cache.get_or_create_thumbnail_bytes(pic))
                self.assertEqual(cache.count_cached(), 0)
            finally:
                cache.close()

    def test_skips_cloud_only_file_without_opening_image(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            img = root / "cloud.jpg"
            Image.new("RGB", (320, 240), (10, 80, 160)).save(img, "JPEG")
            cache = SqliteThumbnailCache(root / "thumbs.sqlite3")
            try:
                pic = _make_picture(img)
                with (
                    patch(
                        "fotoalbum.infrastructure.thumbnail_cache.is_cloud_only_file",
                        return_value=True,
                    ),
                    patch("fotoalbum.infrastructure.thumbnail_cache.Image.open") as m,
                ):
                    self.assertIsNone(cache.get_or_create_thumbnail_bytes(pic))
                    m.assert_not_called()
            finally:
                cache.close()


if __name__ == "__main__":
    unittest.main()
