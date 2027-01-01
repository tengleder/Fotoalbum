"""Unit and integration tests for automatic SQLite catalog startup backups."""

from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from fotoalbum.domain.protocols import ScannedFile
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_backup import (
    backup_catalog_database,
    list_catalog_backups,
)
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_settings import SqliteSettingsStore


def _make_scanned_file(
    folder: Path, name: str, payload: bytes = b"fake-jpeg"
) -> ScannedFile:
    file_path = folder / name
    file_path.write_bytes(payload)
    stat = file_path.stat()
    return ScannedFile(
        path=file_path,
        file_size_bytes=stat.st_size,
        mtime_ns=stat.st_mtime_ns,
    )


class SqliteBackupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_skips_missing_or_empty_database(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = root / "catalog.sqlite3"
            self.assertIsNone(backup_catalog_database(missing))
            self.assertFalse((root / "backups").exists())

            empty = root / "catalog.sqlite3"
            empty.write_bytes(b"")
            self.assertIsNone(backup_catalog_database(empty))
            self.assertFalse((root / "backups").exists())

    def test_backs_up_wal_catalog_and_albums_intact(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            photos.mkdir()
            db_path = root / "catalog.sqlite3"

            catalog = SqlitePictureCatalog(db_path)
            albums = SqliteAlbumRepository(db_path)
            settings = SqliteSettingsStore(db_path)

            catalog.save_folders((photos,))
            pic_a = _make_scanned_file(photos, "a.jpg", b"aaa")
            pic_b = _make_scanned_file(photos, "b.jpg", b"bbb")
            catalog.sync_scanned_files((pic_a, pic_b))
            indexed = catalog.query_pictures()
            self.assertEqual(len(indexed), 2)

            album = albums.create_album("Sommerurlaub")
            albums.add_pictures_to_album(
                album.album_id, [item.picture_id for item in indexed]
            )
            settings.save_font_size(14)
            settings.save_language("en")

            # Keep a WAL read transaction open so a newly committed row stays in -wal.
            reader = sqlite3.connect(db_path, timeout=30.0)
            writer = sqlite3.connect(db_path, timeout=30.0)
            try:
                reader.execute("PRAGMA journal_mode=WAL")
                reader.execute("BEGIN")
                reader.execute("SELECT COUNT(*) FROM albums").fetchone()

                writer.execute("PRAGMA journal_mode=WAL")
                writer.execute(
                    "INSERT INTO albums (name, created_at) VALUES (?, ?)",
                    ("Uncheckpointed", datetime(2026, 7, 1, 9, 30, 0).isoformat()),
                )
                writer.commit()

                backup_path = backup_catalog_database(db_path)
            finally:
                writer.close()
                reader.close()

            self.assertIsNotNone(backup_path)
            assert backup_path is not None
            self.assertTrue(backup_path.is_file())
            self.assertEqual(list(backup_path.parent.glob("*.tmp")), [])

            # Copy only the backup file alone (no -wal/-shm) to verify self-containment.
            restored_dir = root / "restored"
            restored_dir.mkdir()
            restored_db = restored_dir / "catalog.sqlite3"
            shutil.copy2(backup_path, restored_db)

            check_conn = sqlite3.connect(restored_db)
            try:
                result = check_conn.execute("PRAGMA quick_check").fetchone()
                self.assertEqual(result, ("ok",))
            finally:
                check_conn.close()

            restored_catalog = SqlitePictureCatalog(restored_db)
            restored_albums = SqliteAlbumRepository(restored_db)
            restored_settings = SqliteSettingsStore(restored_db)

            self.assertEqual(restored_catalog.load_folders(), (photos,))
            self.assertEqual(restored_catalog.count_pictures(), 2)
            album_names = {a.name for a in restored_albums.list_albums()}
            self.assertEqual(album_names, {"Sommerurlaub", "Uncheckpointed"})
            sommer = next(
                a for a in restored_albums.list_albums() if a.name == "Sommerurlaub"
            )
            self.assertEqual(
                len(restored_albums.list_album_pictures(sommer.album_id)), 2
            )
            self.assertEqual(restored_settings.load_font_size(), 14)
            self.assertEqual(restored_settings.load_language(), "en")

    def test_same_second_collisions_get_unique_filenames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / "catalog.sqlite3"
            SqlitePictureCatalog(db_path)

            fixed = datetime(2026, 6, 1, 12, 0, 0)
            first = backup_catalog_database(db_path, now=fixed)
            second = backup_catalog_database(db_path, now=fixed)
            third = backup_catalog_database(db_path, now=fixed)

            assert first is not None and second is not None and third is not None
            self.assertEqual(first.name, "catalog-backup-20260601-120000.sqlite3")
            self.assertEqual(second.name, "catalog-backup-20260601-120000-1.sqlite3")
            self.assertEqual(third.name, "catalog-backup-20260601-120000-2.sqlite3")

            listed = list_catalog_backups(root / "backups")
            self.assertEqual(listed, (third, second, first))

    def test_rotation_retains_latest_max_backups(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / "catalog.sqlite3"
            SqlitePictureCatalog(db_path)

            base = datetime(2026, 6, 1, 10, 0, 0)
            created: list[Path] = []
            for idx in range(5):
                path = backup_catalog_database(
                    db_path,
                    max_backups=3,
                    now=base + timedelta(minutes=idx),
                )
                assert path is not None
                created.append(path)

            retained = list_catalog_backups(root / "backups")
            self.assertEqual(retained, (created[4], created[3], created[2]))
            self.assertFalse(created[0].exists())
            self.assertFalse(created[1].exists())

    def test_create_main_window_creates_startup_backup_and_tolerates_unwritable_dir(
        self,
    ) -> None:
        import main

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            data_dir.mkdir()
            photos = Path(tmp) / "photos"
            photos.mkdir()
            db_path = data_dir / "catalog.sqlite3"

            catalog = SqlitePictureCatalog(db_path)
            albums = SqliteAlbumRepository(db_path)
            pic = _make_scanned_file(photos, "startup.jpg")
            catalog.sync_scanned_files((pic,))
            albums.create_album("StartAlbum")

            window = main.create_main_window(
                data_dir=data_dir,
                load_cached=False,
                check_references=False,
            )
            window.close()

            backups = list_catalog_backups(data_dir / "backups")
            self.assertEqual(len(backups), 1)

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            data_dir.mkdir()
            SqlitePictureCatalog(data_dir / "catalog.sqlite3")
            # Block creation of the backups directory with a regular file.
            (data_dir / "backups").write_text("not a directory", encoding="utf-8")

            window = main.create_main_window(
                data_dir=data_dir,
                load_cached=False,
                check_references=False,
            )
            window.close()


if __name__ == "__main__":
    unittest.main()
