"""Tests for Albums editor, staged Cancel/Apply picker, and Viewer deletion."""

from __future__ import annotations

import os
import tempfile
import unittest
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtWidgets import QApplication

from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.folder_album_service import SuggestedAlbum
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.errors import (
    AlbumNotFoundError,
    DuplicateAlbumNameError,
    InvalidAlbumNameError,
)
from fotoalbum.domain.folder_albums import AlbumSuggestion
from fotoalbum.domain.models import AppConfig
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_settings import SqliteSettingsStore
from fotoalbum.infrastructure.thumbnail_cache import SqliteThumbnailCache
from fotoalbum.ui.album_add_dialog import AlbumAddPicturesDialog
from fotoalbum.ui.gallery_model import IN_ALBUM_ROLE
from fotoalbum.ui.main_window import MainWindow
from main import create_main_window


def _write_jpeg(path: Path, day: int = 10) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (320, 240), (70, 140, 210)).save(path, "JPEG")
    ts = datetime(2024, 6, day, 12, 0).timestamp()
    os.utime(path, (ts, ts))


_CREATE_DIALOG = "fotoalbum.ui.subfolder_album_controller.choose_albums_to_create"


def _accept_all(
    _parent: object,
    _translator: object,
    suggestions: Sequence[SuggestedAlbum],
    _pt: int,
) -> tuple[AlbumSuggestion, ...]:
    return tuple(item.suggestion for item in suggestions)


def _finish_folder_albums(window: MainWindow) -> None:
    """Wait for the analysis and the creation that follows the preview."""
    assert window.album_coordinator is not None
    for _ in range(3):
        window.album_coordinator.wait_for_subfolders_idle(5000)
        QApplication.processEvents()


class AlbumRepositoryAndServiceTests(unittest.TestCase):
    def test_crud_validation_cascade_and_staged_set_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            _write_jpeg(photos / "one.jpg", day=1)
            _write_jpeg(photos / "two.jpg", day=2)

            db_path = root / "data" / "catalog.sqlite3"
            catalog = SqlitePictureCatalog(db_path)
            PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
                AppConfig(source_dirs=(photos,))
            )
            repo = SqliteAlbumRepository(db_path)
            settings = SqliteSettingsStore(db_path)
            service = AlbumService(repo)
            pics = catalog.query_pictures()
            self.assertEqual(len(pics), 2)
            assert pics[0].picture_id is not None and pics[1].picture_id is not None

            with self.assertRaises(InvalidAlbumNameError):
                service.create_album("   ")

            first = service.create_album("Urlaub")
            with self.assertRaises(DuplicateAlbumNameError):
                service.create_album("Urlaub")
            second = service.create_album("Garten")

            listed = service.list_albums()
            self.assertEqual([a.name for a in listed], ["Garten", "Urlaub"])

            # Staged diff applies additions and removals atomically.
            added, removed = service.set_album_picture_ids(
                first.album_id, frozenset({pics[0].picture_id})
            )
            self.assertEqual((added, removed), (1, 0))
            added, removed = service.set_album_picture_ids(
                first.album_id, frozenset({pics[1].picture_id})
            )
            self.assertEqual((added, removed), (1, 1))
            self.assertEqual(
                service.get_album_picture_ids(first.album_id),
                frozenset({pics[1].picture_id}),
            )

            renamed = service.rename_album(first.album_id, "Sommerurlaub")
            self.assertEqual(renamed.name, "Sommerurlaub")
            self.assertEqual(renamed.picture_count, 1)

            self.assertFalse(settings.load_allow_picture_deletion())
            settings.save_allow_picture_deletion(True)
            self.assertTrue(settings.load_allow_picture_deletion())

            # Deleting an album never touches the pictures catalog or disk files.
            service.delete_album(first.album_id)
            with self.assertRaises(AlbumNotFoundError):
                service.delete_album(first.album_id)
            self.assertEqual(catalog.count_pictures(), 2)
            self.assertTrue((photos / "one.jpg").is_file())
            self.assertEqual(
                [a.album_id for a in service.list_albums()], [second.album_id]
            )


class AlbumWindowFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_viewer_album_browsing_staged_picker_and_optional_deletion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            data_dir = root / "data_a"
            data_b = root / "data_b"
            p_top = photos / "top.jpg"
            p_alpen = photos / "Reise" / "alpen.jpg"
            _write_jpeg(p_top, day=1)
            _write_jpeg(p_alpen, day=2)

            catalog_a = SqlitePictureCatalog(data_dir / "catalog.sqlite3")
            PictureLibraryService(FileSystemPictureScanner(), catalog_a).sync_library(
                AppConfig(source_dirs=(photos,))
            )
            thumbs_a = SqliteThumbnailCache(data_dir / "thumbnails.sqlite3")
            thumbs_a.prewarm_thumbnails(catalog_a.query_pictures())
            thumbs_a.close()

            window = create_main_window(
                language="de",
                data_dir=data_dir,
                load_cached=True,
                check_references=False,
            )
            try:
                assert window.album_coordinator is not None
                self.assertEqual(window.tabs.tabText(0), "Bildbetrachter")
                self.assertEqual(window.tabs.tabText(1), "Alben")
                self.assertEqual(window.album_tab._delegate._mark_mode, "remove")

                # Album creation happens exclusively in the Alben tab.
                window.tabs.setCurrentIndex(1)
                with patch(
                    "fotoalbum.ui.album_add_dialog.QInputDialog.getText",
                    return_value=("Favoriten", True),
                ):
                    window.album_tab.new_album_button.click()

                albums = window.album_coordinator._service.list_albums()
                fav_id = albums[0].album_id

                # Picker dialog has Abbrechen (left) and Übernehmen (right), staging
                # changes strictly in memory until Apply is clicked.
                dialog = AlbumAddPicturesDialog(
                    album_name="Favoriten",
                    query_pictures=window._controller.service.query_library,
                    member_ids=frozenset(),
                    loader=window._loader,
                    translator=window._translator,
                    parent=window,
                )
                try:
                    self.assertEqual(dialog.cancel_button.text(), "Abbrechen")
                    self.assertEqual(dialog.apply_button.text(), "Übernehmen")
                    self.assertEqual(
                        dialog.width(), max(860, round(window.width() * 0.80))
                    )
                    idx0 = dialog.preview_panel._model.index(0, 0)
                    dialog.preview_panel._on_item_clicked(idx0)
                    self.assertTrue(
                        bool(dialog.preview_panel._model.data(idx0, IN_ALBUM_ROLE))
                    )
                    self.assertEqual(len(dialog.selected_member_ids()), 1)
                    # Rejecting leaves DB unchanged.
                    dialog.reject()
                finally:
                    dialog.close()
                self.assertEqual(
                    window.album_coordinator._service.get_album_picture_ids(fav_id),
                    frozenset(),
                )

                # Apply commits the staged picture ID.
                all_pics = window._controller.service.query_library().pictures
                assert all_pics[0].picture_id is not None
                window.album_coordinator._service.set_album_picture_ids(
                    fav_id, frozenset({all_pics[0].picture_id})
                )
                window.album_coordinator.refresh()

                # Viewer source combo switches between All pictures and Favoriten.
                window.tabs.setCurrentIndex(0)
                self.assertFalse(window.viewer_bar.show_all_button.isEnabled())
                idx_fav = window.viewer_bar.source_combo.findData(fav_id)
                window.viewer_bar.source_combo.setCurrentIndex(idx_fav)
                self.assertEqual(window.preview_panel._model.rowCount(), 1)
                self.assertTrue(window.viewer_bar.show_all_button.isEnabled())

                # Clicking a picture in Viewer ALWAYS opens the sharp original view.
                window.preview_panel._on_item_clicked(
                    window.preview_panel._model.index(0, 0)
                )
                self.assertTrue(window.preview_panel.is_single_view)
                window.preview_panel.show_overview()

                # "Alle Bilder anzeigen" button returns straight to All pictures.
                window.viewer_bar.show_all_button.click()
                self.assertEqual(window.preview_panel._model.rowCount(), 2)
                self.assertFalse(window.viewer_bar.show_all_button.isEnabled())

                # Deletion controls stay hidden until enabled in Settings.
                self.assertTrue(window.viewer_bar.delete_row_widget.isHidden())
                window.settings_tab.allow_deletion_checkbox.setChecked(True)
                self.assertFalse(window.viewer_bar.delete_row_widget.isHidden())

                # Mark one picture, then click "Abbrechen" -> clears marks & exits.
                window.viewer_bar.select_delete_button.setChecked(True)
                self.assertFalse(window.viewer_bar.cancel_delete_button.isHidden())
                window.preview_panel._on_item_clicked(
                    window.preview_panel._model.index(0, 0)
                )
                self.assertIn("(1)", window.viewer_bar.delete_selected_button.text())
                window.viewer_bar.cancel_delete_button.click()
                self.assertFalse(window.viewer_bar.select_delete_button.isChecked())
                self.assertTrue(window.viewer_bar.cancel_delete_button.isHidden())
                self.assertEqual(window.preview_panel._marked_ids, frozenset())

                # Mark again and cancel confirmation -> kept!
                window.viewer_bar.select_delete_button.setChecked(True)
                window.preview_panel._on_item_clicked(
                    window.preview_panel._model.index(0, 0)
                )
                self.assertIn("(1)", window.viewer_bar.delete_selected_button.text())
                with patch(
                    "fotoalbum.ui.viewer_deletion.confirm_delete_pictures",
                    return_value=False,
                ):
                    window.viewer_bar.delete_selected_button.click()
                self.assertTrue(p_alpen.exists())
                self.assertEqual(window.preview_panel._model.rowCount(), 2)

                # Confirm deletion -> file removed, catalog & album updated!
                with patch(
                    "fotoalbum.ui.viewer_deletion.confirm_delete_pictures",
                    return_value=True,
                ):
                    window.viewer_bar.delete_selected_button.click()
                self.assertFalse(p_alpen.exists())
                self.assertTrue(p_top.exists())
                self.assertEqual(window.preview_panel._model.rowCount(), 1)
                self.assertEqual(
                    window.album_coordinator._service.get_album_pictures(fav_id), ()
                )

                # Generate albums from subfolders & switch DB resets deletion flag.
                window.tabs.setCurrentIndex(1)
                with patch(_CREATE_DIALOG, side_effect=_accept_all) as preview:
                    window.album_tab.generate_from_folders_button.click()
                    _finish_folder_albums(window)
                    preview.assert_not_called()  # Only a root picture is left.
                window.database_panel.data_dir_changed.emit(data_b)
                self.assertFalse(
                    window.settings_tab.allow_deletion_checkbox.isChecked()
                )
                self.assertEqual(window.album_tab.album_list.count(), 0)

                # Live language switch updates Viewer & Albums labels.
                window.language_selector.setCurrentIndex(
                    window.language_selector.findData("en")
                )
                self.assertEqual(window.tabs.tabText(0), "Viewer")
                self.assertEqual(window.tabs.tabText(1), "Albums")
            finally:
                window.close()

    def test_subfolder_album_generation_shows_progress_and_completes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            data_dir = root / "data"
            for idx in range(4):
                _write_jpeg(photos / f"Reise_{idx:02d}" / f"pic_{idx}.jpg", day=idx + 1)

            catalog = SqlitePictureCatalog(data_dir / "catalog.sqlite3")
            PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
                AppConfig(source_dirs=(photos,))
            )
            window = create_main_window(
                language="de",
                data_dir=data_dir,
                load_cached=True,
                check_references=False,
            )
            try:
                assert window.album_coordinator is not None
                window.tabs.setCurrentIndex(1)
                self.assertFalse(window.progress_bar.isVisible())
                self.assertFalse(window.cancel_sync_button.isVisible())

                with patch(_CREATE_DIALOG, side_effect=_accept_all):
                    window.album_tab.generate_from_folders_button.click()
                    # Immediately visible and guarded while the background runs.
                    self.assertFalse(window.progress_bar.isHidden())
                    self.assertFalse(window.cancel_sync_button.isHidden())
                    self.assertFalse(
                        window.album_tab.generate_from_folders_button.isEnabled()
                    )
                    _finish_folder_albums(window)

                self.assertFalse(window.album_coordinator.is_subfolder_busy)
                self.assertFalse(window.progress_bar.isVisible())
                self.assertFalse(window.cancel_sync_button.isVisible())
                self.assertTrue(
                    window.album_tab.generate_from_folders_button.isEnabled()
                )
                self.assertEqual(window.album_tab.album_list.count(), 4)
                self.assertIn("4 neue Alben", window.status_label.text())
            finally:
                window.close()


if __name__ == "__main__":
    unittest.main()
