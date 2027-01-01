"""Tests for fast JPEG APP1 EXIF reading and parallel capture-date resolution."""

from __future__ import annotations

import struct
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from fotoalbum.domain.models import DateSource
from fotoalbum.domain.protocols import ScannedFile
from fotoalbum.infrastructure.exif_reader import (
    read_exif_datetime,
    resolve_dates_in_parallel,
    resolve_picture_date,
)


def _build_jpeg_with_exif(date_str: str) -> bytes:
    date_bytes = date_str.encode("ascii") + b"\x00"
    tiff_header = b"II" + struct.pack("<HI", 42, 8)
    # IFD0 with 1 entry: ExifIFD pointer (0x8769) -> offset 26
    ifd0 = struct.pack("<H", 1) + struct.pack("<HHII", 0x8769, 4, 1, 26)
    ifd0 += struct.pack("<I", 0)
    # ExifIFD at offset 26 with 1 entry: DateTimeOriginal (0x9003) -> offset 44
    exif_ifd = struct.pack("<H", 1) + struct.pack(
        "<HHII", 0x9003, 2, len(date_bytes), 44
    )
    exif_ifd += struct.pack("<I", 0)
    tiff = tiff_header + ifd0 + exif_ifd + date_bytes
    app1_payload = b"Exif\x00\x00" + tiff
    app1 = b"\xff\xe1" + struct.pack(">H", len(app1_payload) + 2) + app1_payload
    return b"\xff\xd8" + app1 + b"\xff\xd9"


class ExifReaderTests(unittest.TestCase):
    def test_reads_datetime_original_from_jpeg_app1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "photo.jpg"
            path.write_bytes(_build_jpeg_with_exif("2023:08:15 14:32:10"))
            dt = read_exif_datetime(path)
            self.assertEqual(dt, datetime(2023, 8, 15, 14, 32, 10))
            resolved, source = resolve_picture_date(path, 0)
            self.assertEqual(resolved, datetime(2023, 8, 15, 14, 32, 10))
            self.assertEqual(source, DateSource.EXIF)

    def test_falls_back_to_mtime_when_exif_missing_or_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            no_exif = Path(tmp) / "plain.png"
            no_exif.write_bytes(b"not-a-jpeg")
            bad_date = Path(tmp) / "zero.jpg"
            bad_date.write_bytes(_build_jpeg_with_exif("0000:00:00 00:00:00"))
            fallback_ns = int(datetime(2021, 5, 1, 10, 0).timestamp() * 1_000_000_000)

            for path in (no_exif, bad_date):
                dt, source = resolve_picture_date(path, fallback_ns)
                self.assertEqual(source, DateSource.FILE_MTIME)
                self.assertEqual(dt.year, 2021)

    def test_resolve_dates_in_parallel_emits_progress(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            files: list[ScannedFile] = []
            for idx in range(4):
                p = Path(tmp) / f"img_{idx}.jpg"
                p.write_bytes(_build_jpeg_with_exif(f"2024:01:0{idx + 1} 12:00:00"))
                files.append(
                    ScannedFile(path=p, file_size_bytes=p.stat().st_size, mtime_ns=0)
                )
            progress: list[tuple[int, int]] = []
            resolved = resolve_dates_in_parallel(
                tuple(files),
                max_workers=2,
                progress_callback=lambda d, t: progress.append((d, t)),
            )
            self.assertEqual(len(resolved), 4)
            self.assertEqual(progress[-1], (4, 4))
            self.assertTrue(all(src is DateSource.EXIF for _, _, src in resolved))

    def test_read_exif_skips_cloud_only_file_without_opening(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cloud.jpg"
            path.write_bytes(_build_jpeg_with_exif("2024:05:01 10:00:00"))
            with (
                patch(
                    "fotoalbum.infrastructure.exif_reader.is_cloud_only_file",
                    return_value=True,
                ),
                patch.object(Path, "open") as mock_open,
            ):
                self.assertIsNone(read_exif_datetime(path))
                mock_open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
