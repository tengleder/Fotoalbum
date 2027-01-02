"""Tests for folder album suggestions, clean-up, previews, search, and sorting."""

from __future__ import annotations

import os
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QMessageBox,
    QStyleFactory,
    QWidget,
)

from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.folder_album_service import FolderAlbumService
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.folder_albums import (
    CleanupReason,
    FolderKind,
    album_sort_key,
    suggest_folder_albums,
)
from fotoalbum.domain.models import AppConfig, OrganizationSummary, PictureItem
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_backup import list_catalog_backups
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_metadata import SqlitePictureMetadataRepository
from fotoalbum.ui import folder_album_dialog as dialogs
from fotoalbum.ui.folder_album_dialog import FolderAlbumDialog, PreviewRow
from fotoalbum.ui.i18n import Translator
from fotoalbum.ui.main_window import MainWindow
from main import create_main_window

ROOT = Path("C:/Fotos") if os.name == "nt" else Path("/fotos")


def _pictures(*files: str, root: Path = ROOT, start: int = 1) -> list[PictureItem]:
    return [
        PictureItem(
            picture_id=number,
            path=root / name,
            file_name=Path(name).name,
            file_size_bytes=1,
            mtime_ns=1,
            taken_at=datetime(2001, 2, 3),
        )
        for number, name in enumerate(files, start=start)
    ]


class FolderRuleTests(unittest.TestCase):
    def _suggest(self, *files: str) -> dict[str, tuple[FolderKind, int]]:
        result = suggest_folder_albums(_pictures(*files), (ROOT,))
        return {item.name: (item.kind, len(item.picture_ids)) for item in result}

    def test_date_folders_are_combined_per_month(self) -> None:
        self.assertEqual(
            self._suggest(
                "20140514/a.jpg",
                "2014 05 15/a.jpg",
                "2014-05-16/b.jpg",
                "Archiv/2014_05_17/c.jpg",
                "17.05.2014/d.jpg",
                "2014/05/e.jpg",
                "2014/5/f.jpg",
                "2014-05/g.jpg",
                "20140601/h.jpg",
            ),
            {"2014-05": (FolderKind.MONTH, 8), "2014-06": (FolderKind.MONTH, 1)},
        )

    def test_months_are_always_recommended(self) -> None:
        result = suggest_folder_albums(
            _pictures("20140514/a.jpg", "Kapelle/b.jpg", "123/c.jpg"), (ROOT,)
        )
        self.assertEqual(
            {item.name: item.is_recommended() for item in result},
            {"123": False, "2014-05": True, "Kapelle": False},
        )
        self.assertFalse(result[0].is_recommended(1))

    def test_named_folders_keep_their_name(self) -> None:
        self.assertEqual(
            self._suggest(
                "Salzburg 2014/a.jpg",
                "20140302   Terrasse/b.jpg",
                "2014/c.jpg",
                "20141399/d.jpg",
                "root.jpg",
            ),
            {
                "2014": (FolderKind.NAMED, 1),
                "20140302 Terrasse": (FolderKind.NAMED, 1),
                "20141399": (FolderKind.TECHNICAL, 1),
                "Salzburg 2014": (FolderKind.NAMED, 1),
            },
        )

    def test_technical_folders_belong_to_their_parent(self) -> None:
        self.assertEqual(
            self._suggest(
                "Hochzeit/a.jpg",
                "Hochzeit/Serienbilder001/b.jpg",
                "Hochzeit/104_PANA/c.jpg",
                "20140514/Serienbilder001/d.jpg",
                "DCIM/100CANON/e.jpg",
            ),
            {
                "2014-05": (FolderKind.MONTH, 1),
                "100CANON": (FolderKind.TECHNICAL, 1),
                "Hochzeit": (FolderKind.NAMED, 3),
            },
        )

    def test_equal_names_get_their_parent_folder(self) -> None:
        names = self._suggest(
            "Hochzeit/Kapelle/a.jpg", "Taufe/Kapelle/b.jpg", "Garten/c.jpg"
        )
        self.assertEqual(
            set(names), {"Hochzeit – Kapelle", "Taufe – Kapelle", "Garten"}
        )
        other = ROOT.with_name("Andere")
        pictures = _pictures("Garten/a.jpg", "20140501/b.jpg") + _pictures(
            "garten/c.jpg", "20140502/d.jpg", root=other, start=10
        )
        result = {
            item.name: item for item in suggest_folder_albums(pictures, (ROOT, other))
        }
        self.assertEqual(len(result), 3)
        self.assertEqual(result["2014-05"].picture_ids, frozenset({2, 11}))
        self.assertTrue(any(name.endswith("(2)") for name in result))

    def test_nested_source_folder_is_still_an_album_of_the_outer_one(self) -> None:
        pictures = _pictures("Reisen/Rom/a.jpg")
        result = suggest_folder_albums(pictures, (ROOT, ROOT / "Reisen" / "Rom"))
        self.assertEqual([item.name for item in result], ["Rom"])

    def test_alphabetical_order(self) -> None:
        names = ["Zoo", "Ägypten", "album 10", "Album 2", "2014-05", "Über uns", "Uhu"]
        self.assertEqual(
            sorted(names, key=album_sort_key),
            ["2014-05", "Ägypten", "Album 2", "album 10", "Über uns", "Uhu", "Zoo"],
        )


class FolderAlbumLibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.photos = self.root / "photos"
        self.data_dir = self.root / "data"
        self.db_path = self.data_dir / "catalog.sqlite3"
        for folder, count in (
            ("20140514", 3),
            ("20140520", 3),
            ("Salzburg 2014", 6),
            ("Kapelle", 2),
        ):
            for number in range(count):
                path = self.photos / folder / f"{number}.jpg"
                path.parent.mkdir(parents=True, exist_ok=True)
                Image.new("RGB", (16, 12), "teal").save(path)
        self.catalog = SqlitePictureCatalog(self.db_path)
        self.library = PictureLibraryService(FileSystemPictureScanner(), self.catalog)
        self.library.sync_library(AppConfig(source_dirs=(self.photos,)))
        self.albums = AlbumService(SqliteAlbumRepository(self.db_path))
        self.service = FolderAlbumService(self.albums)

    def _query(self) -> OrganizationSummary:
        return self.library.query_library()

    def _ids(self, folder: str) -> list[PictureItem]:
        pictures = self.catalog.query_pictures()
        return [p for p in pictures if p.path.parent.name == folder]

    def _old_albums(self) -> None:
        """Create albums as versions before 2.15.0 did."""
        for folder in ("20140514", "20140520", "Salzburg 2014", "Kapelle"):
            album = self.albums.create_album(folder)
            self.albums.add_pictures(album.album_id, self._ids(folder))

    def _names(self) -> dict[str, int]:
        return {a.name: a.picture_count for a in self.albums.list_albums()}

    def test_create_selected_then_only_missing_pictures(self) -> None:
        found = self.service.suggest(self._query())
        chosen = [s.suggestion for s in found if s.suggestion.is_recommended()]
        progress: list[tuple[int, int]] = []
        result = self.service.create(
            chosen, progress_callback=lambda done, all_: progress.append((done, all_))
        )
        self.assertEqual((result.albums_created, result.pictures_linked), (2, 12))
        self.assertEqual(progress, [(0, 2), (1, 2), (2, 2)])
        self.assertEqual(self._names(), {"2014-05": 6, "Salzburg 2014": 6})

        remaining = self.service.suggest(self._query())
        self.assertEqual([s.suggestion.name for s in remaining], ["Kapelle"])
        month = self.albums.list_albums()[0]
        self.albums.remove_pictures(month.album_id, self._ids("20140514")[:1])
        again = {s.suggestion.name: s for s in self.service.suggest(self._query())}
        self.assertTrue(again["2014-05"].exists)
        self.assertEqual(again["2014-05"].missing_count, 1)

        cancel = threading.Event()
        cancel.set()
        stopped = self.service.create(chosen, cancel_event=cancel)
        self.assertTrue(stopped.cancelled)
        self.assertEqual(stopped.pictures_linked, 0)

    def test_existing_album_with_other_spacing_is_reused(self) -> None:
        self.albums.create_album("salzburg   2014")
        found = {s.suggestion.name: s for s in self.service.suggest(self._query())}
        self.assertTrue(found["Salzburg 2014"].exists)
        self.service.create([found["Salzburg 2014"].suggestion])
        self.assertEqual(self._names(), {"salzburg   2014": 6})

    def test_clean_up_lists_only_unchanged_folder_albums(self) -> None:
        self._old_albums()
        favorite = self._ids("20140514")[0]
        self.albums.toggle_favorite(favorite)
        own = self.albums.create_album("Mein Album")
        self.albums.add_pictures(own.album_id, self._ids("20140514"))

        found = self.service.find_cleanup(self._query())
        self.assertEqual(
            [(c.album.name, c.reason, c.recommended) for c in found],
            [
                ("20140514", CleanupReason.DATE, True),
                ("20140520", CleanupReason.DATE, True),
                ("Kapelle", CleanupReason.SMALL, False),
            ],
        )

        # A changed album is treated as the user's own.
        changed = next(c.album for c in found if c.album.name == "20140520")
        self.albums.add_pictures(changed.album_id, [favorite])
        found_now = self.service.find_cleanup(self._query())
        self.assertNotIn("20140520", [c.album.name for c in found_now])

        # Also if it was changed after the preview.
        self.assertEqual(self.service.clean_up([c for c in found if c.recommended]), 1)
        self.assertEqual(
            set(self._names()),
            {"20140520", "Kapelle", "Mein Album", "Meine Favoriten", "Salzburg 2014"},
        )
        self.assertEqual(self.catalog.count_pictures(), 14)

    def test_clean_up_saves_backup_first_and_stops_without_it(self) -> None:
        self._old_albums()
        found = [c for c in self.service.find_cleanup(self._query()) if c.recommended]
        with (
            patch.object(
                SqliteAlbumRepository, "create_backup", side_effect=OSError("full")
            ),
            self.assertRaises(OSError),
        ):
            self.service.clean_up(found)
        self.assertEqual(len(self._names()), 4)

        self.assertEqual(self.service.clean_up(found), 2)
        backups = list_catalog_backups(self.data_dir / "backups")
        self.assertEqual(len(backups), 1)
        self.assertEqual(len(SqliteAlbumRepository(backups[0]).list_albums()), 4)

    def test_preview_dialog_search_and_selection(self) -> None:
        rows = [
            PreviewRow("2014-05", 6, "", True, True),
            PreviewRow("Kapelle", 2, "", True, False),
            PreviewRow("DCIM", 9, "", False, False),
        ]
        dialog = FolderAlbumDialog(
            rows, Translator("de"), mode="create", font_point_size=11
        )
        self.addCleanup(dialog.close)
        self.assertEqual(dialog.selected_indexes(), (0,))
        self.assertEqual(dialog.summary_label.text(), "1 von 3 ausgewählt")
        dialog.min_spinbox.setValue(2)
        self.assertEqual(dialog.selected_indexes(), (0, 1))
        dialog.search_edit.setText("kap")
        dialog.none_button.click()
        self.assertEqual(dialog.selected_indexes(), (0,))
        dialog.search_edit.clear()
        dialog.none_button.click()
        self.assertFalse(dialog.apply_button.isEnabled())
        dialog.all_button.click()
        self.assertEqual(dialog.selected_indexes(), (0, 1, 2))

    def test_check_marks_are_visible_in_every_display_style(self) -> None:
        previous = self.application.style().name()
        self.addCleanup(QApplication.setStyle, previous)
        rows = [
            PreviewRow("", 1, "", True, True),
            PreviewRow("", 1, "", True, False),
        ]
        styles = QStyleFactory.keys()
        for style in styles:
            with self.subTest(style):
                QApplication.setStyle(style)
                dialog = FolderAlbumDialog(
                    rows, Translator("de"), mode="cleanup", font_point_size=11
                )
                dialog.show()
                for _ in range(5):
                    QApplication.processEvents()
                tree = dialog.tree
                image = tree.viewport().grab().toImage()
                ratio = image.devicePixelRatio()
                dark: list[int] = []
                for row in range(2):
                    rect = tree.visualItemRect(tree.topLevelItem(row))
                    dark.append(
                        sum(
                            QColor(image.pixel(int(x * ratio), int(y * ratio))).value()
                            < 110
                            for x in range(rect.left() + 2, rect.left() + 26)
                            for y in range(rect.top() + 2, rect.bottom() - 2)
                        )
                    )
                dialog.close()
                self.assertGreater(dark[0], dark[1] + 5, "check mark must be visible")

    def test_click_anywhere_in_row_toggles_once(self) -> None:
        rows = [PreviewRow("Kapelle", 2, "Hinweis", True, False)]
        dialog = FolderAlbumDialog(
            rows, Translator("de"), mode="cleanup", font_point_size=11
        )
        self.addCleanup(dialog.close)
        dialog.show()
        QApplication.processEvents()
        tree = dialog.tree
        rect = tree.visualItemRect(tree.topLevelItem(0))
        expected = False
        for x in (rect.left() + 12, rect.left() + 90, rect.right() - 20):
            expected = not expected
            QTest.mouseClick(
                tree.viewport(),
                Qt.MouseButton.LeftButton,
                pos=QPoint(x, rect.center().y()),
            )
            self.assertEqual(bool(dialog.selected_indexes()), expected, x)
            self.assertEqual(dialog.apply_button.isEnabled(), expected)
        tree.setCurrentItem(tree.topLevelItem(0))
        QTest.keyClick(tree, Qt.Key.Key_Space)
        self.assertEqual(dialog.selected_indexes(), ())

    def test_minimum_never_deselects_months_and_clean_up_sorts_selected_first(
        self,
    ) -> None:
        shown: list[FolderAlbumDialog] = []

        def accept(dialog: FolderAlbumDialog) -> QDialog.DialogCode:
            shown.append(dialog)
            if dialog.min_spinbox.isVisibleTo(dialog):
                dialog.min_spinbox.setValue(500)
            return QDialog.DialogCode.Accepted

        parent = QWidget()
        self.addCleanup(parent.close)
        with (
            patch.object(FolderAlbumDialog, "exec", accept),
            patch.object(
                dialogs.QMessageBox,
                "question",
                return_value=QMessageBox.StandardButton.Yes,
            ),
        ):
            created = dialogs.choose_albums_to_create(
                parent, Translator("de"), self.service.suggest(self._query()), 11
            )
            self.assertEqual([item.name for item in created], ["2014-05"])

            self._old_albums()
            for folder in ("Aaa", "Zzz"):
                path = self.photos / folder / "1.jpg"
                path.parent.mkdir()
                Image.new("RGB", (16, 12), "teal").save(path)
            self.library.sync_library(AppConfig(source_dirs=(self.photos,)))
            for folder in ("Aaa", "Zzz"):
                album = self.albums.create_album(folder)
                self.albums.add_pictures(album.album_id, self._ids(folder))
            deleted = dialogs.choose_albums_to_delete(
                parent, Translator("de"), self.service.find_cleanup(self._query()), 11
            )
        tree = shown[-1].tree
        names = [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())]
        self.assertEqual(names, ["20140514", "20140520", "Aaa", "Kapelle", "Zzz"])
        # The choice refers to the displayed order.
        self.assertEqual(
            [item.album.name for item in deleted], ["20140514", "20140520"]
        )

    def _open_window(self) -> MainWindow:
        window = create_main_window(
            language="de",
            data_dir=self.data_dir,
            load_cached=True,
            check_references=False,
        )
        self.addCleanup(window.close)
        window.tabs.setCurrentIndex(1)
        return window

    def _finish(self, window: MainWindow) -> None:
        assert window.album_coordinator is not None
        for _ in range(3):
            window.album_coordinator.wait_for_subfolders_idle(5000)
            QApplication.processEvents()

    def _listed(self, window: MainWindow) -> list[str]:
        items = window.album_tab.album_list
        return [
            items.item(row).toolTip()
            for row in range(items.count())
            if not items.item(row).isHidden()
        ]

    def test_window_clean_up_creation_and_search(self) -> None:
        self._old_albums()
        picture = self._ids("20140514")[0]
        assert picture.picture_id is not None
        notes = SqlitePictureMetadataRepository(self.db_path)
        notes.set_note(picture.picture_id, "wichtig")
        window = self._open_window()
        widgets = window.album_tab._widgets
        accepted = patch.object(
            FolderAlbumDialog, "exec", return_value=QDialog.DialogCode.Accepted
        )
        question = patch.object(dialogs.QMessageBox, "question")

        with accepted, question as ask:
            ask.return_value = QMessageBox.StandardButton.No
            widgets.clean_up_button.click()
            self._finish(window)
            self.assertEqual(len(self._listed(window)), 4)
            self.assertIn("Keine Alben gelöscht", window.status_label.text())

            ask.return_value = QMessageBox.StandardButton.Yes
            widgets.clean_up_button.click()
            self._finish(window)
            self.assertEqual(self._listed(window), ["Kapelle", "Salzburg 2014"])
            self.assertIn("2 Alben gelöscht", window.status_label.text())

            widgets.generate_from_folders_button.click()
            self._finish(window)
        self.assertEqual(self._listed(window), ["2014-05", "Kapelle", "Salzburg 2014"])
        self.assertEqual(notes.get_metadata(picture.picture_id).note, "wichtig")

        widgets.search_edit.setText("SALZ")
        self.assertEqual(self._listed(window), ["Salzburg 2014"])
        assert window.album_coordinator is not None
        window.album_coordinator.refresh()
        self.assertEqual(self._listed(window), ["Salzburg 2014"])
        widgets.search_edit.clear()
        self.assertEqual(len(self._listed(window)), 3)

        with patch.object(
            FolderAlbumDialog, "exec", return_value=QDialog.DialogCode.Rejected
        ):
            widgets.clean_up_button.click()
            self._finish(window)
        self.assertEqual(len(self._listed(window)), 3)


if __name__ == "__main__":
    unittest.main()
