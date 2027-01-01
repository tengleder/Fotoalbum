"""Tests for 3.5 GB multi-part uncompressed .tar backup, restore, and UI flow."""

from __future__ import annotations

import os
import tarfile
import tempfile
import threading
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtWidgets import QApplication

from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.errors import (
    InvalidBackupArchiveError,
    MissingBackupPartsError,
)
from fotoalbum.domain.models import AppConfig
from fotoalbum.infrastructure.catalog_upgrades import (
    recheck_file_dates_once,
    refresh_heif_entries_once,
)
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.full_backup import (
    CATALOG_MEMBER,
    DEFAULT_MAX_PART_BYTES,
    MANIFEST_MEMBER,
    create_tar_backup,
)
from fotoalbum.infrastructure.full_restore import (
    inspect_tar_backup,
    restore_tar_backup,
)
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_settings import SqliteSettingsStore
from fotoalbum.infrastructure.thumbnail_cache import SqliteThumbnailCache
from fotoalbum.ui.backup_panel import BackupRestorePanel, format_byte_size
from fotoalbum.ui.i18n import Translator
from main import _install_restored_catalog, create_main_window


def _write_jpeg(path: Path, color: tuple[int, int, int], size: tuple[int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, "JPEG", quality=92)
    ts = datetime(2024, 8, 12, 14, 30).timestamp()
    os.utime(path, (ts, ts))


def _seed_library(
    root: Path,
    *,
    current: bool = True,
) -> tuple[Path, Path, Path, Path, list[Path]]:
    data_dir = root / "data"
    root_a = root / "Urlaub_Österreich"
    root_b = root / "Familie"
    p1 = root_a / "Berg" / "foto.jpg"
    p2 = root_b / "foto.jpg"
    p3 = root_a / "Hütte_Ü.jpg"
    p4 = root_b / "Garten" / "sommer.jpg"
    _write_jpeg(p1, (30, 100, 200), (600, 450))
    _write_jpeg(p2, (200, 100, 30), (600, 450))
    _write_jpeg(p3, (40, 180, 90), (600, 450))
    _write_jpeg(p4, (160, 80, 200), (600, 450))

    db_path = data_dir / "catalog.sqlite3"
    catalog = SqlitePictureCatalog(db_path)
    if current:
        # The app does this for every database it opens.
        SqliteSettingsStore(db_path)
        refresh_heif_entries_once(db_path)
        recheck_file_dates_once(db_path)
    PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
        AppConfig(source_dirs=(root_a, root_b))
    )
    indexed = catalog.query_pictures()
    thumbs = SqliteThumbnailCache(data_dir / "thumbnails.sqlite3")
    thumbs.prewarm_thumbnails(indexed)
    thumbs.close()

    albums = AlbumService(SqliteAlbumRepository(db_path))
    fav = albums.create_album("Favoriten")
    ids = frozenset(p.picture_id for p in indexed[:2] if p.picture_id is not None)
    albums.set_album_picture_ids(fav.album_id, ids)
    return data_dir, root_a, root_b, db_path, [p1, p2, p3, p4]


class FullBackupAndRestoreTests(unittest.TestCase):
    def test_default_part_limit_is_3_5_gib(self) -> None:
        self.assertEqual(DEFAULT_MAX_PART_BYTES, int(3.5 * 1024**3))

    def test_multipart_backup_excludes_cache_and_restores_all_albums(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_dir, root_a, root_b, db_path, _photos = _seed_library(root)
            catalog = SqlitePictureCatalog(db_path)
            indexed = catalog.query_pictures()
            backup_path = root / "backups" / "MyBackup.tar"

            # Force splitting into multiple standalone parts using small limit.
            result = create_tar_backup(
                backup_path,
                data_dir,
                (root_a, root_b),
                indexed,
                album_count=1,
                app_version="2.5.2",
                max_part_bytes=max(p.file_size_bytes for p in indexed)
                + catalog._db_path.stat().st_size
                + 2048,
            )
            self.assertFalse(result.cancelled)
            self.assertEqual(result.backed_up_pictures, 4)
            self.assertGreaterEqual(result.part_count, 2)
            self.assertTrue(result.archive_path.name.endswith("-part001.tar"))

            # Verify every part is a valid tar and thumbnails.sqlite3 is excluded.
            all_names: list[str] = []
            for part in result.part_paths:
                with tarfile.open(part, mode="r:") as tar:
                    names = tar.getnames()
                    all_names.extend(names)
                    self.assertFalse(any("thumbnails.sqlite3" in n for n in names))
            self.assertIn(MANIFEST_MEMBER, all_names)
            self.assertIn(CATALOG_MEMBER, all_names)

            # Selecting part002 auto-resolves part001.
            info = inspect_tar_backup(result.part_paths[1])
            self.assertEqual(info.archive_path, result.part_paths[0])
            self.assertEqual(info.picture_count, 4)
            self.assertEqual(info.album_count, 1)
            self.assertEqual(info.part_count, result.part_count)

            # Missing sibling part raises MissingBackupPartsError.
            part2 = result.part_paths[1]
            part2_hidden = part2.with_suffix(".hidden")
            part2.rename(part2_hidden)
            with self.assertRaises(MissingBackupPartsError):
                inspect_tar_backup(result.part_paths[0])
            part2_hidden.rename(part2)

            # Restore into a fresh data dir and verify reference check is clean.
            restore_data = root / "restored_data"
            restore_parent = root / "restored_photos"
            restored = restore_tar_backup(
                info.archive_path, restore_parent, restore_data
            )
            self.assertFalse(restored.cancelled)
            self.assertEqual(restored.restored_pictures, 4)
            self.assertEqual(restored.restored_albums, 1)
            assert restored.staged_catalog_path is not None
            backend = _install_restored_catalog(
                restore_data, restored.staged_catalog_path
            )
            try:
                svc = PictureLibraryService(FileSystemPictureScanner(), backend.catalog)
                self.assertFalse(svc.check_references().has_changes)
                restored_albums = backend.albums.list_albums()
                self.assertEqual(len(restored_albums), 1)
                self.assertEqual(restored_albums[0].name, "Favoriten")
                self.assertEqual(restored_albums[0].picture_count, 2)
                self.assertTrue(
                    any(
                        "Hütte_Ü.jpg" in str(p.path)
                        for p in backend.catalog.query_pictures()
                    )
                )
            finally:
                backend.thumbnails.close()

    def test_backup_of_earlier_version_asks_once_for_date_recheck(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_dir, root_a, root_b, db_path, _photos = _seed_library(
                root, current=False
            )
            indexed = SqlitePictureCatalog(db_path).query_pictures()
            result = create_tar_backup(
                root / "Old.tar",
                data_dir,
                (root_a, root_b),
                indexed,
                1,
                app_version="2",
            )
            target = root / "restored_data"
            restored = restore_tar_backup(
                result.archive_path, root / "restored_photos", target
            )
            assert restored.staged_catalog_path is not None
            backend = _install_restored_catalog(target, restored.staged_catalog_path)
            self.addCleanup(backend.thumbnails.close)
            service = PictureLibraryService(FileSystemPictureScanner(), backend.catalog)
            check = service.check_references()
            self.assertEqual((check.modified_files, check.removed_files), (4, 0))

            service.sync_library(AppConfig(source_dirs=backend.catalog.load_folders()))
            self.assertFalse(service.check_references().has_changes)
            self.assertEqual(backend.albums.list_albums()[0].picture_count, 2)
            backend.thumbnails.close()

    def test_cloud_skip_missing_cancel_and_security_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_dir, root_a, root_b, db_path, photos = _seed_library(root)
            catalog = SqlitePictureCatalog(db_path)
            indexed = catalog.query_pictures()
            cloud_pic, missing_pic = photos[0], photos[1]
            missing_pic.unlink()

            target = root / "partial.tar"
            with patch(
                "fotoalbum.infrastructure.full_backup.is_cloud_only_file",
                side_effect=lambda p: p == cloud_pic,
            ):
                res = create_tar_backup(
                    target, data_dir, (root_a, root_b), indexed, 1, app_version="2.5.2"
                )
            self.assertEqual(res.backed_up_pictures, 2)
            self.assertEqual(res.cloud_skipped_paths, (cloud_pic,))
            self.assertEqual(res.missing_paths, (missing_pic,))

            # Cancel cleans up temp files.
            cancel = threading.Event()
            cancel.set()
            cancelled = create_tar_backup(
                root / "cancelled.tar",
                data_dir,
                (root_a, root_b),
                indexed,
                1,
                app_version="2.5.2",
                cancel_event=cancel,
            )
            self.assertTrue(cancelled.cancelled)
            self.assertFalse((root / "cancelled.tar").exists())
            self.assertFalse((root / "cancelled.tar.tmp").exists())

            # Invalid archive / path traversal / symlink rejected.
            bad_tar = root / "bad.tar"
            with tarfile.open(bad_tar, "w") as tar:
                info = tarfile.TarInfo(name="pictures/../escape.jpg")
                info.size = 4
                import io

                tar.addfile(info, io.BytesIO(b"evil"))
            with self.assertRaises(InvalidBackupArchiveError):
                inspect_tar_backup(bad_tar)

            sym_tar = root / "sym.tar"
            with tarfile.open(sym_tar, "w") as tar:
                import io
                import json

                manifest = json.dumps(
                    {
                        "format_version": 1,
                        "parts": ["sym.tar"],
                        "picture_count": 1,
                        "album_count": 0,
                        "roots": [],
                        "picture_entries": {},
                    }
                ).encode()
                mi = tarfile.TarInfo(name=MANIFEST_MEMBER)
                mi.size = len(manifest)
                tar.addfile(mi, io.BytesIO(manifest))
                ci = tarfile.TarInfo(name=CATALOG_MEMBER)
                ci.size = 1
                tar.addfile(ci, io.BytesIO(b"x"))
                si = tarfile.TarInfo(name="pictures/link.jpg")
                si.type = tarfile.SYMTYPE
                si.linkname = "/etc/passwd"
                tar.addfile(si)
            with self.assertRaises(InvalidBackupArchiveError):
                inspect_tar_backup(sym_tar)


class BackupRestoreWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_panel_retranslation_and_full_backup_reset_restore_round_trip(self) -> None:
        self.assertEqual(format_byte_size(512), "512 B")
        self.assertEqual(format_byte_size(2048), "2.0 KB")
        translator = Translator("de")
        panel = BackupRestorePanel(translator)
        self.assertEqual(panel.backup_button.text(), "Sicherung erstellen...")
        self.assertEqual(panel.restore_button.text(), "Sicherung wiederherstellen...")
        panel.set_busy(True)
        self.assertFalse(panel.backup_button.isEnabled())
        self.assertFalse(panel.restore_button.isEnabled())
        translator.set_language("en")
        panel.retranslate_ui(translator)
        self.assertEqual(panel.backup_button.text(), "Create backup...")
        self.assertEqual(panel.restore_button.text(), "Restore backup...")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_dir, _ra, _rb, _db, _photos = _seed_library(root)
            archive_path = root / "out" / "Full.tar"
            restore_parent = root / "restored"
            window = create_main_window(
                language="de",
                data_dir=data_dir,
                load_cached=True,
                check_references=False,
            )
            try:
                assert window.album_coordinator is not None
                # 1. Create backup via UI controller.
                with (
                    patch(
                        "fotoalbum.ui.backup_controller.QFileDialog.getSaveFileName",
                        return_value=(str(archive_path), "TAR Archive (*.tar)"),
                    ),
                    patch(
                        "fotoalbum.ui.backup_install.show_backup_result_dialog"
                    ) as mock_bk_done,
                ):
                    self.assertTrue(window.backup_controller.start_backup())
                    deadline = time.monotonic() + 5.0
                    while (
                        window.backup_controller.is_busy and time.monotonic() < deadline
                    ):
                        self.application.processEvents()
                        time.sleep(0.02)
                    for _ in range(10):
                        self.application.processEvents()
                        time.sleep(0.01)
                mock_bk_done.assert_called_once()
                self.assertTrue(archive_path.is_file())

                # 2. Wipe everything with Danger Zone Reset.
                with patch(
                    "fotoalbum.ui.storage_switch.confirm_reset_databases",
                    return_value=True,
                ):
                    window.settings_tab.danger_zone_panel.reset_button.click()
                self.assertEqual(window.preview_panel._model.rowCount(), 0)
                self.assertEqual(window.album_tab.album_list.count(), 0)

                # 3. Restore backup via UI controller.
                with (
                    patch(
                        "fotoalbum.ui.backup_controller.QFileDialog.getOpenFileName",
                        return_value=(str(archive_path), "TAR Archive (*.tar)"),
                    ),
                    patch(
                        "fotoalbum.ui.backup_controller.QFileDialog.getExistingDirectory",
                        return_value=str(restore_parent),
                    ),
                    patch(
                        "fotoalbum.ui.backup_controller.confirm_restore_backup",
                        return_value=True,
                    ),
                    patch(
                        "fotoalbum.ui.backup_install.show_restore_result_dialog"
                    ) as mock_rs_done,
                ):
                    self.assertTrue(window.backup_controller.start_restore())
                    deadline = time.monotonic() + 5.0
                    while (
                        window.backup_controller.is_busy and time.monotonic() < deadline
                    ):
                        self.application.processEvents()
                        time.sleep(0.02)
                    for _ in range(10):
                        self.application.processEvents()
                        time.sleep(0.01)
                mock_rs_done.assert_called_once()
                self.assertEqual(window.preview_panel._model.rowCount(), 4)
                self.assertEqual(window.album_tab.album_list.count(), 1)
                self.assertIn("Favoriten", window.album_tab.album_list.item(0).text())
            finally:
                window.close()


if __name__ == "__main__":
    unittest.main()
