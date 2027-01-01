"""Tests that embedded dates always win over file names and file dates."""

from __future__ import annotations

import io
import os
import struct
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication

from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.date_details import (
    read_date_detail,
    set_capture_date_resolver,
)
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.capture_date import (
    DateDetail,
    date_from_file_name,
    parse_date_text,
)
from fotoalbum.domain.models import AppConfig, DateSource
from fotoalbum.infrastructure import exif_reader
from fotoalbum.infrastructure.catalog_upgrades import recheck_file_dates_once
from fotoalbum.infrastructure.exif_reader import resolve_capture_date
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_metadata import SqlitePictureMetadataRepository
from fotoalbum.infrastructure.sqlite_settings import SqliteSettingsStore
from fotoalbum.ui.i18n import Translator
from fotoalbum.ui.picture_details import format_taken_at

WANTED = datetime(2020, 5, 6, 7, 8, 9)
TEXT = "2020:05:06 07:08:09"
OTHER = "2021:01:02 03:04:05"
FILE_DATE = datetime(2024, 3, 4, 5, 6, 7)
FILE_NS = int(FILE_DATE.timestamp()) * 1_000_000_000


def _exif(**dates: str) -> bytes:
    exif = Image.Exif()
    if "general" in dates:
        exif[0x0132] = dates["general"]
    details = exif.get_ifd(0x8769)
    if "captured" in dates:
        details[0x9003] = dates["captured"]
    if "digitized" in dates:
        details[0x9004] = dates["digitized"]
    return exif.tobytes()


def _encode(image_format: str, **options: object) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), "teal").save(buffer, image_format, **options)
    return buffer.getvalue()


def _xmp(body: str) -> bytes:
    return f'<x:xmpmeta xmlns:x="adobe:ns:meta/">{body}</x:xmpmeta>'.encode()


def _jpeg_segment(marker: int, payload: bytes) -> bytes:
    return bytes((0xFF, marker)) + struct.pack(">H", len(payload) + 2) + payload


class CaptureDateRuleTests(unittest.TestCase):
    def test_accepted_and_rejected_notations(self) -> None:
        for text in (
            TEXT,
            "2020-05-06T07:08:09",
            "2020-05-06T07:08:09.123+02:00",
            "2020/05/06 07:08:09",
            b"2020:05:06 07:08:09\x00",
        ):
            with self.subTest(text):
                self.assertEqual(parse_date_text(text), WANTED)
        self.assertEqual(parse_date_text("2020:05:06 07:08"), WANTED.replace(second=0))
        self.assertEqual(parse_date_text("1950:01:02"), datetime(1950, 1, 2))
        future = (datetime.now() + timedelta(days=400)).strftime("%Y:%m:%d %H:%M:%S")
        for bad in (
            "0000:00:00 00:00:00",
            "2020:13:40 00:00:00",
            "0001:01:01 00:00:00",
            "    :  :     :  :  ",
            future,
            "",
            None,
            17,
        ):
            with self.subTest(bad):
                self.assertIsNone(parse_date_text(bad))

    def test_file_name_dates(self) -> None:
        for name, expected in (
            ("IMG-20200506-WA0001", datetime(2020, 5, 6, 12)),
            ("IMG_20200506_070809", WANTED),
            ("PXL_20200506_070809123", WANTED),
            ("20200506070809", WANTED),
            ("WhatsApp Image 2020-05-06 at 07.08.09", WANTED),
            ("Screenshot_2020-05-06-07-08-09", WANTED),
            ("Urlaub 2020_05_06", datetime(2020, 5, 6, 12)),
            ("Foto-20240304", FILE_DATE),
        ):
            with self.subTest(name):
                self.assertEqual(date_from_file_name(name, FILE_DATE), expected)
        for name in (
            "IMG_1234",
            "DSC20201345",
            "120200506",
            "2020-0506",
            "Foto 2020",
            "20250101_neu",
            "20200231",
        ):
            with self.subTest(name):
                self.assertIsNone(date_from_file_name(name, FILE_DATE))


class CaptureDateFileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        set_capture_date_resolver(resolve_capture_date)

    def _resolve(self, name: str, data: bytes) -> tuple[datetime, DateDetail]:
        path = self.root / name
        path.write_bytes(data)
        found = resolve_capture_date(path, FILE_NS)
        return found.taken_at, found.detail

    def test_every_format_uses_embedded_date(self) -> None:
        exif = _exif(captured=TEXT, digitized=OTHER, general=OTHER)
        jpeg, png = _encode("JPEG", exif=exif), _encode("PNG", exif=exif)
        start = jpeg.index(b"\xff\xe1")
        filler = _jpeg_segment(0xE2, b"\0" * 60000) * 2
        for name, data in (
            ("a.jpg", jpeg),
            ("late.jpg", jpeg[:start] + filler + jpeg[start:]),
            ("a.png", png),
            ("a.webp", _encode("WEBP", exif=exif)),
            ("a.tif", _encode("TIFF", exif=exif)),
            ("jpeg-content.png", jpeg),
            ("png-content.jpg", png),
            # The name would suggest another date, but embedded data wins.
            ("IMG-20190101-WA0001.jpg", jpeg),
        ):
            with self.subTest(name):
                self.assertEqual(
                    self._resolve(name, data), (WANTED, DateDetail.CAPTURED)
                )

    def test_tiff_with_directory_at_end_of_file(self) -> None:
        pixels = np.zeros((300, 300, 3), dtype=np.uint8).tobytes()
        date = TEXT.encode() + b"\0"
        date_at = 8 + len(pixels)
        exif_at = date_at + len(date)
        directory_at = exif_at + 2 + 12 + 4
        entries = [
            (256, 3, 1, 300),
            (257, 3, 1, 300),
            (258, 3, 1, 8),
            (259, 3, 1, 1),
            (262, 3, 1, 2),
            (273, 4, 1, 8),
            (277, 3, 1, 3),
            (278, 4, 1, 300),
            (279, 4, 1, len(pixels)),
            (0x8769, 4, 1, exif_at),
        ]
        data = struct.pack("<2sHI", b"II", 42, directory_at) + pixels + date
        data += struct.pack("<HHHIII", 1, 0x9003, 2, len(date), date_at, 0)
        data += struct.pack("<H", len(entries))
        data += b"".join(struct.pack("<HHII", *entry) for entry in entries)
        data += struct.pack("<I", 0)
        self.assertGreater(directory_at, 200_000)
        self.assertEqual(self._resolve("scan.tif", data), (WANTED, DateDetail.CAPTURED))

    def test_order_of_sources(self) -> None:
        xmp = _xmp('<r exif:DateTimeOriginal="2020-05-06T07:08:09"/>')
        element = _xmp(
            "<photoshop:DateCreated>2020-05-06T07:08:09</photoshop:DateCreated>"
        )
        created = _xmp('<r xmp:CreateDate="2020-05-06T07:08:09+01:00"/>')
        for label, options, detail in (
            ("digitized", {"exif": _exif(digitized=TEXT, general=OTHER)}, "digitized"),
            (
                "invalid capture date",
                {"exif": _exif(captured="0000:00:00 00:00:00", digitized=TEXT)},
                "digitized",
            ),
            ("xmp before general", {"exif": _exif(general=OTHER), "xmp": xmp}, "xmp"),
            ("xmp element", {"xmp": element}, "xmp"),
            ("xmp create date", {"xmp": created}, "general"),
            ("general", {"exif": _exif(general=TEXT)}, "general"),
        ):
            with self.subTest(label):
                self.assertEqual(
                    self._resolve("x.jpg", _encode("JPEG", **options)),
                    (WANTED, DateDetail(detail)),
                )

        plain = _encode("JPEG")
        self.assertEqual(
            self._resolve("IMG-20200506-WA0001.jpg", plain),
            (datetime(2020, 5, 6, 12), DateDetail.FILE_NAME),
        )
        self.assertEqual(
            self._resolve("IMG_1234.jpg", plain), (FILE_DATE, DateDetail.FILE_MTIME)
        )
        self.assertEqual(
            self._resolve("broken.jpg", b"\xff\xd8\xff\xe1\x00"),
            (FILE_DATE, DateDetail.FILE_MTIME),
        )
        old = resolve_capture_date(self.root / "IMG_1234.jpg", -(10**18))
        self.assertEqual(old.detail, DateDetail.FILE_MTIME)
        self.assertEqual(DateDetail.FILE_NAME.source, DateSource.FILE_MTIME)
        self.assertEqual(DateDetail.GENERAL.source, DateSource.EXIF)

    def test_camera_photos_need_only_the_quick_search(self) -> None:
        with patch.object(exif_reader.Image, "open") as opened:
            result = self._resolve("a.jpg", _encode("JPEG", exif=_exif(captured=TEXT)))
            self.assertEqual(result[0], WANTED)
            opened.assert_not_called()

        path = self.root / "a.jpg"
        with (
            patch.object(exif_reader, "is_cloud_only_file", return_value=True),
            patch.object(exif_reader.Image, "open") as opened,
            patch.object(Path, "open") as path_opened,
        ):
            found = resolve_capture_date(path, FILE_NS)
            self.assertEqual(found.detail, DateDetail.FILE_MTIME)
            opened.assert_not_called()
            path_opened.assert_not_called()

    def test_known_file_dates_are_rechecked_once(self) -> None:
        photos, db_path = self.root / "photos", self.root / "data" / "catalog.sqlite3"
        photos.mkdir()
        (photos / "a.png").write_bytes(_encode("PNG", exif=_exif(captured=TEXT)))
        (photos / "b.jpg").write_bytes(_encode("JPEG", exif=_exif(captured=OTHER)))
        (photos / "plain.png").write_bytes(_encode("PNG"))
        for path in photos.iterdir():
            os.utime(path, (FILE_DATE.timestamp(),) * 2)
        catalog = SqlitePictureCatalog(db_path)
        service = PictureLibraryService(FileSystemPictureScanner(), catalog)
        config = AppConfig(source_dirs=(photos,))

        def missed(path: Path, _mtime: int) -> tuple[datetime, DateSource]:
            if path.suffix == ".png":
                return FILE_DATE, DateSource.FILE_MTIME
            return parse_date_text(OTHER) or FILE_DATE, DateSource.EXIF

        with patch.object(exif_reader, "resolve_picture_date", missed):
            service.sync_library(config)
        SqliteSettingsStore(db_path)
        target = next(p for p in catalog.query_pictures() if p.file_name == "a.png")
        assert target.picture_id is not None
        albums = AlbumService(SqliteAlbumRepository(db_path))
        albums.add_picture(albums.create_album("Urlaub").album_id, target)
        notes = SqlitePictureMetadataRepository(db_path)
        notes.set_note(target.picture_id, "Strand")
        notes.set_rotation(target.picture_id, 90)

        self.assertEqual(recheck_file_dates_once(db_path), 2)
        waiting = next(p for p in catalog.query_pictures() if p.file_name == "a.png")
        self.assertIsNone(read_date_detail(waiting))
        check = service.check_references()
        self.assertEqual((check.modified_files, check.removed_files), (2, 0))
        service.sync_library(config)

        pictures = {p.file_name: p for p in catalog.query_pictures()}
        self.assertEqual(pictures["a.png"].taken_at, WANTED)
        self.assertEqual(pictures["a.png"].picture_id, target.picture_id)
        self.assertEqual(pictures["plain.png"].taken_at, FILE_DATE)
        self.assertEqual(notes.get_metadata(target.picture_id).note, "Strand")
        self.assertEqual(notes.get_metadata(target.picture_id).rotation_deg, 90)
        self.assertEqual(
            albums.list_picture_album_names(target.picture_id), ("Urlaub",)
        )
        self.assertEqual(recheck_file_dates_once(db_path), 0)
        self.assertFalse(service.check_references().has_changes)

        # The exact origin is shown, but never contradicts the stored date.
        picture, german = pictures["a.png"], Translator("de")
        self.assertEqual(read_date_detail(picture), DateDetail.CAPTURED)
        self.assertEqual(
            format_taken_at(picture, german, read_date_detail(picture)),
            "06.05.2020 07:08 (Aufnahmedatum der Kamera)",
        )
        self.assertIsNone(read_date_detail(target))
        self.assertIn("Datum der Datei", format_taken_at(target, german, None))
        for language in ("de", "en"):
            for detail in DateDetail:
                self.assertIn(
                    "2020", format_taken_at(picture, Translator(language), detail)
                )


if __name__ == "__main__":
    unittest.main()
