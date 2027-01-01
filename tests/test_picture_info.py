"""Tests for the Info & Note panel in the full-size picture views."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.models import AppConfig, DateSource, PictureItem
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_metadata import SqlitePictureMetadataRepository
from fotoalbum.ui.main_window import MainWindow
from fotoalbum.ui.picture_info_panel import read_pixel_size
from main import create_main_window


def _write_jpeg(path: Path, day: int, *, orientation: int = 1) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (240, 120), (40, 130, 210))
    exif = image.getexif()
    exif[0x0112] = orientation
    image.save(path, "JPEG", exif=exif)
    ts = datetime(2025, 6, day, 12, 0).timestamp()
    os.utime(path, (ts, ts))


def _sync(photos: Path, db_path: Path) -> tuple[PictureItem, ...]:
    catalog = SqlitePictureCatalog(db_path)
    PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
        AppConfig(source_dirs=(photos,))
    )
    return catalog.query_pictures()


class PictureInfoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data_dir = self.root / "data"
        self.db_path = self.data_dir / "catalog.sqlite3"
        # Newest first: new.jpg is row 0 and old.jpg is row 1.
        _write_jpeg(self.root / "photos" / "new.jpg", 20)
        _write_jpeg(self.root / "photos" / "old.jpg", 10)
        self.pictures = _sync(self.root / "photos", self.db_path)
        self.assertEqual([p.file_name for p in self.pictures], ["new.jpg", "old.jpg"])

    def _open_window(self) -> MainWindow:
        window = create_main_window(
            language="de",
            data_dir=self.data_dir,
            load_cached=True,
            check_references=False,
        )
        self.addCleanup(window.close)
        window.show()
        window.preview_panel.open_single_view(0)
        QApplication.processEvents()
        return window

    def _stored_note(self, index: int) -> str:
        pic_id = self.pictures[index].picture_id
        assert pic_id is not None
        return SqlitePictureMetadataRepository(self.db_path).get_metadata(pic_id).note

    def test_album_names_are_sorted_and_scoped_to_picture(self) -> None:
        service = AlbumService(SqliteAlbumRepository(self.db_path))
        for name in ("urlaub", "Familie", "Leer"):
            album = service.create_album(name)
            if name != "Leer":
                service.add_picture(album.album_id, self.pictures[0])
        first, second = (p.picture_id for p in self.pictures)
        assert first is not None and second is not None
        self.assertEqual(service.list_picture_album_names(first), ("Familie", "urlaub"))
        self.assertEqual(service.list_picture_album_names(second), ())

    def test_pixel_size_respects_exif_orientation_and_missing_files(self) -> None:
        portrait = self.root / "portrait.jpg"
        _write_jpeg(portrait, 1, orientation=6)

        def item(path: Path) -> PictureItem:
            return PictureItem(
                picture_id=None,
                path=path,
                file_name=path.name,
                file_size_bytes=1,
                mtime_ns=1,
                taken_at=datetime(2025, 6, 1),
                date_source=DateSource.EXIF,
            )

        self.assertEqual(read_pixel_size(self.pictures[0]), (240, 120))
        self.assertEqual(read_pixel_size(item(portrait)), (120, 240))
        self.assertIsNone(read_pixel_size(item(self.root / "missing.jpg")))

    def test_panel_shows_live_details_and_retranslates(self) -> None:
        window = self._open_window()
        view = window.preview_panel.single_view
        panel = view.info_panel
        self.assertFalse(panel.isVisible())

        QTest.keyClick(view, Qt.Key.Key_I)
        self.assertTrue(panel.isVisible())
        self.assertEqual(panel.values["file_name"].toolTip(), "new.jpg")
        self.assertEqual(
            panel.values["folder"].toolTip(), str(self.pictures[0].path.parent)
        )
        self.assertEqual(panel.values["resolution"].text(), "240 × 120 Pixel")
        self.assertIn("20.06.2025 12:00", panel.values["date"].text())
        self.assertEqual(panel.values["albums"].text(), "In keinem Album")

        view.rotate_button.click()
        self.assertEqual(panel.values["rotation"].text(), "90°")
        view.favorite_button.click()
        self.assertEqual(panel.values["albums"].text(), "Meine Favoriten")

        selector = window.language_selector
        selector.setCurrentIndex(selector.findData("en"))
        self.assertEqual(panel.save_button.text(), "Save note")
        self.assertEqual(panel.values["resolution"].text(), "240 × 120 pixels")

        view.info_button.click()
        self.assertFalse(panel.isVisible())

    def test_typing_in_note_never_triggers_viewer_shortcuts(self) -> None:
        window = self._open_window()
        window.preview_panel.set_single_delete_enabled(True)
        deleted: list[object] = []
        view = window.preview_panel.single_view
        view.delete_requested.connect(deleted.append)
        view.info_button.click()
        edit = view.info_panel.note_edit
        edit.setFocus()

        QTest.keyClicks(edit, "if r")
        for key in (Qt.Key.Key_Left, Qt.Key.Key_Delete, Qt.Key.Key_Delete):
            QTest.keyClick(edit, key)
        for _ in range(6):
            QTest.keyClick(edit, Qt.Key.Key_Right)
            QTest.keyClick(edit, Qt.Key.Key_Left)

        self.assertEqual(edit.toPlainText(), "if ")
        self.assertEqual(view.current_index, 0)
        self.assertEqual(deleted, [])
        self.assertTrue(view.info_panel.isVisible())
        self.assertFalse(view.favorite_button.isChecked())

    def test_note_is_saved_on_button_navigation_escape_tab_and_close(self) -> None:
        window = self._open_window()
        view = window.preview_panel.single_view
        panel = view.info_panel
        view.info_button.click()

        panel.note_edit.setPlainText("Omas Geburtstag\nin Ulm")
        panel.save_button.click()
        self.assertEqual(self._stored_note(0), "Omas Geburtstag\nin Ulm")
        self.assertIn("new.jpg", window.status_label.text())
        self.assertFalse(panel.is_dirty())

        panel.note_edit.setPlainText("geblättert")
        view.step(1)
        self.assertEqual(self._stored_note(0), "geblättert")
        self.assertEqual(panel.note_edit.toPlainText(), "")
        self.assertEqual(self._stored_note(1), "")

        panel.note_edit.setPlainText("Escape")
        QTest.keyClick(panel.note_edit, Qt.Key.Key_Escape)
        self.assertFalse(window.preview_panel.is_single_view)
        self.assertEqual(self._stored_note(1), "Escape")

        window.preview_panel.open_single_view(1)
        self.assertEqual(panel.note_edit.toPlainText(), "Escape")
        panel.note_edit.setPlainText("Reiter")
        window.tabs.setCurrentIndex(4)
        self.assertEqual(self._stored_note(1), "Reiter")

        window.tabs.setCurrentIndex(0)
        panel.note_edit.setPlainText("Fenster zu")
        window.close()
        self.assertEqual(self._stored_note(1), "Fenster zu")
        self.assertEqual(self._stored_note(0), "geblättert")

    def test_note_edited_in_albums_tab_appears_in_viewer(self) -> None:
        service = AlbumService(SqliteAlbumRepository(self.db_path))
        album = service.create_album("Familie")
        service.add_picture(album.album_id, self.pictures[0])
        window = self._open_window()
        viewer = window.preview_panel.single_view
        viewer.info_button.click()
        self.assertEqual(viewer.info_panel.values["albums"].text(), "Familie")

        window.tabs.setCurrentIndex(1)
        window.album_tab.select_album(album.album_id)
        window.album_tab._open_single(0)
        album_view = window.album_tab.single_view
        album_view.info_button.click()
        album_view.info_panel.note_edit.setPlainText("aus dem Album")

        window.tabs.setCurrentIndex(0)
        self.assertEqual(viewer.info_panel.note_edit.toPlainText(), "aus dem Album")

    def test_failed_save_reports_error_and_keeps_text(self) -> None:
        window = self._open_window()
        view = window.preview_panel.single_view
        view.info_button.click()
        view.info_panel.note_edit.setPlainText("wichtig")
        with patch.object(
            SqlitePictureMetadataRepository, "set_note", side_effect=OSError("locked")
        ):
            view.info_panel.save_button.click()
            self.assertIn("nicht gespeichert", window.status_label.text())
            view.info_button.click()
        view.info_button.click()
        self.assertEqual(view.info_panel.note_edit.toPlainText(), "wichtig")
        self.assertTrue(view.info_panel.is_dirty())
        view.info_panel.save_button.click()
        self.assertEqual(self._stored_note(0), "wichtig")

    def test_note_is_saved_before_delete_request_is_handled(self) -> None:
        window = self._open_window()
        window.preview_panel.set_single_delete_enabled(True)
        view = window.preview_panel.single_view
        view.info_button.click()
        view.info_panel.note_edit.setPlainText("vor dem Löschen")
        seen: list[str] = []
        view.delete_requested.disconnect(
            window.preview_panel._on_single_delete_requested
        )
        view.delete_requested.connect(lambda _p: seen.append(self._stored_note(0)))
        view.delete_button.click()
        self.assertEqual(seen, ["vor dem Löschen"])

    def test_unsaved_note_never_reaches_another_database(self) -> None:
        other_dir = self.root / "other"
        _write_jpeg(self.root / "others" / "x.jpg", 5)
        _write_jpeg(self.root / "others" / "y.jpg", 6)
        others = _sync(self.root / "others", other_dir / "catalog.sqlite3")
        self.assertEqual(
            {p.picture_id for p in others}, {p.picture_id for p in self.pictures}
        )
        window = self._open_window()
        view = window.preview_panel.single_view
        view.info_button.click()
        view.info_panel.note_edit.setPlainText("gehört zu new.jpg")
        window.tabs.setCurrentIndex(4)
        window._on_data_dir_changed(other_dir)
        window.tabs.setCurrentIndex(0)
        window.close()

        self.assertEqual(self._stored_note(0), "gehört zu new.jpg")
        repo = SqlitePictureMetadataRepository(other_dir / "catalog.sqlite3")
        for pic in others:
            assert pic.picture_id is not None
            self.assertEqual(repo.get_metadata(pic.picture_id).note, "")


if __name__ == "__main__":
    unittest.main()
