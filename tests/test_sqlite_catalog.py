"""Tests for SQLite WAL catalog (latest-first), settings store, and schema."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

from fotoalbum.domain.models import DateRange, DateSource
from fotoalbum.domain.protocols import ScannedFile
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_settings import SqliteSettingsStore


class SqliteCatalogTests(unittest.TestCase):
    def test_persists_folders_settings_and_schema_tables(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "catalog.sqlite3"
            catalog = SqlitePictureCatalog(db_path)
            folders = (Path("C:/PhotosA"), Path("D:/PhotosB"))
            catalog.save_folders(folders, recursive=True)
            self.assertEqual(catalog.load_folders(), folders)

            settings = SqliteSettingsStore(db_path)
            self.assertIsNone(settings.load_font_size())
            self.assertFalse(settings.load_allow_picture_deletion())
            self.assertFalse(settings.load_default_pictures_seeded())
            settings.save_font_size(16)
            settings.save_language("en")
            settings.save_allow_picture_deletion(True)
            settings.save_default_pictures_seeded(True)
            self.assertEqual(settings.load_font_size(), 16)
            self.assertEqual(settings.load_language(), "en")
            self.assertTrue(settings.load_allow_picture_deletion())
            self.assertTrue(settings.load_default_pictures_seeded())

            conn = sqlite3.connect(db_path)
            try:
                tables = {
                    row[0]
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
            finally:
                conn.close()
            self.assertTrue(
                {"pictures", "albums", "album_pictures", "app_settings"} <= tables
            )

    def test_latest_first_order_incremental_sync_and_count(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            catalog = SqlitePictureCatalog(Path(tmp) / "catalog.sqlite3")
            f1 = ScannedFile(Path("a.jpg"), file_size_bytes=10, mtime_ns=100)
            f2 = ScannedFile(Path("b.jpg"), file_size_bytes=20, mtime_ns=200)
            dates = {
                Path("a.jpg"): (datetime(2022, 6, 10, 9, 0), DateSource.EXIF),
                Path("b.jpg"): (datetime(2024, 3, 20, 15, 0), DateSource.EXIF),
            }

            with patch(
                "fotoalbum.infrastructure.exif_reader.resolve_picture_date",
                side_effect=lambda p, _m: dates[p],
            ) as mock_resolve:
                self.assertEqual(catalog.sync_scanned_files((f1, f2)), 2)
                self.assertEqual(mock_resolve.call_count, 2)
                self.assertEqual(catalog.sync_scanned_files((f1, f2)), 0)
                self.assertEqual(mock_resolve.call_count, 2)

            # Latest images must appear FIRST.
            ordered = catalog.query_pictures()
            self.assertEqual([p.file_name for p in ordered], ["b.jpg", "a.jpg"])
            self.assertEqual(catalog.count_pictures(), 2)
            self.assertEqual(
                catalog.get_date_bounds(),
                (date(2022, 6, 10), date(2024, 3, 20)),
            )

            subset = catalog.query_pictures(
                DateRange(start=date(2024, 1, 1), end=date(2024, 12, 31))
            )
            self.assertEqual([p.file_name for p in subset], ["b.jpg"])
            self.assertEqual(catalog.count_pictures(), 2)

            # Deleting a picture cascades cleanly out of album_pictures.
            from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository

            albums = SqliteAlbumRepository(Path(tmp) / "catalog.sqlite3")
            album = albums.create_album("Test")
            assert ordered[0].picture_id is not None
            albums.add_picture_to_album(album.album_id, ordered[0].picture_id)
            self.assertEqual(len(albums.list_album_pictures(album.album_id)), 1)
            self.assertEqual(catalog.delete_pictures([ordered[0].picture_id]), 1)
            self.assertEqual(catalog.count_pictures(), 1)
            self.assertEqual(albums.list_album_pictures(album.album_id), ())


if __name__ == "__main__":
    unittest.main()
