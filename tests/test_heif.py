"""Tests for displaying, dating, and upgrading HEIC (iPhone) pictures."""

from __future__ import annotations

import io
import os
import sqlite3
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image, ImageDraw
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.image_decoding import set_extra_image_decoder
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.models import AppConfig, DateSource
from fotoalbum.infrastructure import heif_support
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.heif_support import HEIF_AVAILABLE, HeifImageDecoder
from fotoalbum.infrastructure.heif_upgrade import refresh_heif_entries_once
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_faces import SqliteFaceRepository
from fotoalbum.infrastructure.sqlite_metadata import SqlitePictureMetadataRepository
from fotoalbum.infrastructure.sqlite_settings import SqliteSettingsStore
from fotoalbum.infrastructure.thumbnail_cache import SqliteThumbnailCache
from fotoalbum.ui.full_image_loader import load_original_qimage
from fotoalbum.ui.picture_info_panel import read_pixel_size
from main import create_main_window

CAPTURED = datetime(2023, 7, 8, 9, 10, 11)


def _write_heic(
    path: Path, size: tuple[int, int] = (400, 200), *, orientation: int = 1
) -> None:
    """Write a blue HEIC picture with a red square in its stored top left."""
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", size, "blue")
    ImageDraw.Draw(image).rectangle((0, 0, size[1] // 2, size[1] // 2), fill="red")
    exif = Image.Exif()
    exif[0x0112] = orientation
    exif.get_ifd(0x8769)[0x9003] = CAPTURED.strftime("%Y:%m:%d %H:%M:%S")
    image.save(path, "HEIF", quality=90, exif=exif.tobytes())
    ts = datetime(2026, 1, 2, 12, 0).timestamp()
    os.utime(path, (ts, ts))


def _is_red(image: QImage, x: int, y: int) -> bool:
    color = QColor(image.pixel(x, y))
    return color.red() > 180 and color.blue() < 90


class HeifTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.assertTrue(HEIF_AVAILABLE, "pillow-heif must be installed")
        set_extra_image_decoder(HeifImageDecoder())
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.photos = self.root / "photos"
        self.data_dir = self.root / "data"
        self.db_path = self.data_dir / "catalog.sqlite3"

    def _sync(self) -> SqlitePictureCatalog:
        catalog = SqlitePictureCatalog(self.db_path)
        PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
            AppConfig(source_dirs=(self.photos,))
        )
        return catalog

    def test_full_view_is_upright_fitted_and_rotatable(self) -> None:
        plain, rotated = self.photos / "plain.heic", self.photos / "rot.HEIC"
        _write_heic(plain)
        _write_heic(rotated, orientation=6)
        before = plain.read_bytes()

        image = load_original_qimage(plain, QSize(800, 600))
        assert image is not None
        self.assertEqual((image.width(), image.height()), (800, 400))
        self.assertTrue(_is_red(image, 20, 20))

        # Orientation 6 is shown turned by 90 degrees, and only once.
        image = load_original_qimage(rotated, QSize(300, 600))
        assert image is not None
        self.assertEqual((image.width(), image.height()), (300, 600))
        self.assertTrue(_is_red(image, 280, 20))
        self.assertFalse(_is_red(image, 20, 20))

        image = load_original_qimage(plain, QSize(300, 600), extra_rotation_deg=90)
        assert image is not None
        self.assertEqual((image.width(), image.height()), (300, 600))
        self.assertTrue(_is_red(image, 280, 20))
        self.assertEqual(plain.read_bytes(), before)

    def test_sync_reads_capture_date_size_and_thumbnail(self) -> None:
        _write_heic(self.photos / "a.heic", orientation=6)
        picture = self._sync().query_pictures()[0]
        self.assertEqual(picture.taken_at, CAPTURED)
        self.assertEqual(picture.date_source, DateSource.EXIF)
        self.assertEqual(read_pixel_size(picture), (200, 400))

        cache = SqliteThumbnailCache(self.data_dir / "thumbnails.sqlite3")
        self.addCleanup(cache.close)
        data = cache.get_or_create_thumbnail_bytes(picture)
        assert data is not None
        with Image.open(io.BytesIO(data)) as thumbnail:
            self.assertEqual(thumbnail.format, "JPEG")
            self.assertEqual(thumbnail.size, (180, 360))

    def test_damaged_and_cloud_only_files_are_skipped(self) -> None:
        good, cut = self.photos / "good.heic", self.photos / "cut.heic"
        _write_heic(good)
        cut.write_bytes(good.read_bytes()[:900])
        (self.photos / "text.heic").write_bytes(b"not an image" * 20)
        pictures = {p.file_name: p for p in self._sync().query_pictures()}
        cache = SqliteThumbnailCache(self.data_dir / "thumbnails.sqlite3")
        self.addCleanup(cache.close)
        for name in ("cut.heic", "text.heic"):
            with self.subTest(name):
                picture = pictures[name]
                self.assertEqual(picture.date_source, DateSource.FILE_MTIME)
                self.assertIsNone(load_original_qimage(picture.path, QSize(400, 300)))
                self.assertIsNone(cache.get_or_create_thumbnail_bytes(picture))

        self.assertIsNone(read_pixel_size(pictures["text.heic"]))

        with (
            patch.object(heif_support, "is_cloud_only_file", return_value=True),
            patch.object(heif_support.Image, "open") as opened,
        ):
            decoder = HeifImageDecoder()
            self.assertIsNone(decoder.decode(good, 100, 100))
            self.assertIsNone(decoder.read_size(good))
            self.assertIsNone(heif_support.read_heif_exif_date(good))
            opened.assert_not_called()

    def test_known_pictures_are_refreshed_once_and_keep_user_data(self) -> None:
        heic, jpeg = self.photos / "a.heic", self.photos / "b.jpg"
        _write_heic(heic)
        Image.new("RGB", (40, 30)).save(jpeg)
        catalog = self._sync()
        ids = {p.file_name: p.picture_id for p in catalog.query_pictures()}
        pic_id, jpeg_id = ids["a.heic"], ids["b.jpg"]
        assert pic_id is not None and jpeg_id is not None

        # Recreate what earlier versions stored for an undecodable picture.
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            "UPDATE pictures SET taken_at = '2026-01-02T12:00:00', "
            "date_source = 'file_mtime' WHERE id = ?",
            (pic_id,),
        )
        conn.commit()
        conn.close()
        SqliteSettingsStore(self.db_path)
        faces = SqliteFaceRepository(self.db_path)
        stamps = {p.picture_id: p.mtime_ns for p in catalog.query_pictures()}
        faces.save_scan_batch(
            [(pic_id, stamps[pic_id], ()), (jpeg_id, stamps[jpeg_id], ())]
        )
        albums = AlbumService(SqliteAlbumRepository(self.db_path))
        album = albums.create_album("Urlaub")
        albums.add_pictures(album.album_id, catalog.query_pictures())
        notes = SqlitePictureMetadataRepository(self.db_path)
        notes.set_note(pic_id, "Strand")
        notes.set_rotation(pic_id, 90)

        self.assertEqual(refresh_heif_entries_once(self.db_path), 1)
        self.assertEqual(set(faces.load_scanned_mtimes()), {jpeg_id})
        service = PictureLibraryService(FileSystemPictureScanner(), catalog)
        check = service.check_references()
        self.assertEqual((check.modified_files, check.removed_files), (1, 0))

        self._sync()
        picture = next(p for p in catalog.query_pictures() if p.picture_id == pic_id)
        self.assertEqual(picture.taken_at, CAPTURED)
        self.assertEqual(notes.get_metadata(pic_id).note, "Strand")
        self.assertEqual(notes.get_metadata(pic_id).rotation_deg, 90)
        self.assertEqual(albums.list_picture_album_names(pic_id), ("Urlaub",))
        self.assertFalse(service.check_references().has_changes)
        self.assertEqual(refresh_heif_entries_once(self.db_path), 0)
        self.assertFalse(service.check_references().has_changes)

    def test_new_library_needs_no_refresh(self) -> None:
        window = create_main_window(
            language="de", data_dir=self.data_dir, check_references=False
        )
        window.close()
        _write_heic(self.photos / "a.heic")
        catalog = self._sync()
        self.assertEqual(refresh_heif_entries_once(self.db_path), 0)
        service = PictureLibraryService(FileSystemPictureScanner(), catalog)
        self.assertFalse(service.check_references().has_changes)

    def test_window_shows_heic_in_grid_and_full_view(self) -> None:
        _write_heic(self.photos / "a.heic")
        self._sync()
        window = create_main_window(
            language="de",
            data_dir=self.data_dir,
            load_cached=True,
            check_references=False,
        )
        self.addCleanup(window.close)
        window.show()
        panel = window.preview_panel
        picture = panel._pictures[0]
        deadline = time.monotonic() + 8.0
        while (
            panel._model.cached_pixmap_for(picture) is None
            and time.monotonic() < deadline
        ):
            self.application.processEvents()
            time.sleep(0.01)
        self.assertIsNotNone(panel._model.cached_pixmap_for(picture))

        panel.open_single_view(0)
        panel.single_view._loader.wait_for_done(5000)
        QApplication.processEvents()
        self.assertFalse(panel.single_view.image_label.pixmap().isNull())
        self.assertIsNone(panel.single_view._missing_error_key)


if __name__ == "__main__":
    unittest.main()
