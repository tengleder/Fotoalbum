"""Offscreen Qt tests for tabs, 16 pt font, original viewer, and back button."""

from __future__ import annotations

import os
import tempfile
import threading
import unittest
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtWidgets import QApplication, QFileDialog, QSizePolicy

from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.models import (
    DEFAULT_IMAGE_EXTENSIONS,
    DateRange,
    OrganizationSummary,
    PictureItem,
)
from fotoalbum.domain.protocols import ProgressCallback, ScannedFile
from fotoalbum.ui.controller import LibraryController
from fotoalbum.ui.i18n import Translator
from fotoalbum.ui.main_window import MainWindow
from fotoalbum.ui.thumbnail_loader import AsyncThumbnailLoader


class _BlockingScanner:
    def __init__(self, gate: threading.Event | None = None) -> None:
        self._gate = gate

    def scan_folders(
        self,
        root_dirs: tuple[Path, ...],
        *,
        recursive: bool = True,
        allowed_extensions: frozenset[str] = DEFAULT_IMAGE_EXTENSIONS,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> tuple[ScannedFile, ...]:
        if self._gate is not None:
            while not self._gate.is_set():
                if cancel_event is not None and cancel_event.is_set():
                    from fotoalbum.domain.errors import SyncCancelledError

                    raise SyncCancelledError("cancelled")
                self._gate.wait(timeout=0.05)
        return ()


class _StubCatalog:
    def load_recursive(self) -> bool:
        return True

    def load_folders(self) -> tuple[Path, ...]:
        return (Path("C:/Pictures"),)

    def save_folders(
        self, folders: tuple[Path, ...], *, recursive: bool = True
    ) -> None:
        pass

    def sync_scanned_files(
        self,
        scanned: tuple[ScannedFile, ...],
        *,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> int:
        return 0

    def query_pictures(
        self, date_range: DateRange | None = None
    ) -> tuple[PictureItem, ...]:
        return ()

    def get_date_bounds(self) -> tuple[date | None, date | None]:
        return (None, None)

    def count_pictures(self) -> int:
        return 0

    def delete_pictures(self, picture_ids: Sequence[int]) -> int:
        return 0


class _NullThumbnails:
    def get_cached_thumbnail_bytes(self, picture: PictureItem) -> bytes | None:
        return None

    def get_or_create_thumbnail_bytes(self, picture: PictureItem) -> bytes | None:
        return None

    def delete_thumbnails(self, pictures: Sequence[PictureItem]) -> int:
        return 0

    def close(self) -> None:
        pass


def _make_window(
    *,
    gate: threading.Event | None = None,
    language: str = "de",
) -> tuple[MainWindow, LibraryController]:
    service = PictureLibraryService(_BlockingScanner(gate=gate), _StubCatalog())
    controller = LibraryController(service=service)
    loader = AsyncThumbnailLoader(provider=_NullThumbnails(), max_threads=1)
    window = MainWindow(controller, Translator(language), loader)
    return window, controller


class MainWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_tabs_font_size_16pt_and_live_language_switch(self) -> None:
        from fotoalbum import __version__

        window, _ = _make_window()
        self.assertEqual(window.windowTitle(), f"Fotoalbum {__version__}")
        self.assertEqual(window.about_button.text(), "Über")
        self.assertEqual(window.tabs.tabText(0), "Bildbetrachter")
        self.assertEqual(window.tabs.tabText(1), "Alben")
        self.assertEqual(window.tabs.tabText(2), "Personen")
        self.assertEqual(window.tabs.tabText(3), "Diashow")
        self.assertEqual(window.tabs.tabText(4), "Einstellungen")
        self.assertFalse(window.settings_tab.allow_deletion_checkbox.isChecked())
        self.assertTrue(window.viewer_bar.delete_row_widget.isHidden())
        self.assertEqual(window.preview_panel.full_window_button.text(), "Vollbild")
        self.assertEqual(
            window.preview_panel.single_view.back_button.text(),
            "← Zurück zur Übersicht",
        )
        self.assertEqual(window.font_size_spinbox.maximum(), 16)
        self.assertGreaterEqual(window.progress_bar.minimumWidth(), 380)
        self.assertEqual(
            window.progress_bar.sizePolicy().horizontalPolicy(),
            QSizePolicy.Policy.Expanding,
        )

        window.font_size_spinbox.setValue(16)
        self.assertEqual(window.tabs.font().pointSize(), 16)
        self.assertGreaterEqual(window.progress_bar.minimumWidth(), 540)

        window.language_selector.setCurrentIndex(
            window.language_selector.findData("en")
        )
        self.assertEqual(window.about_button.text(), "About")
        self.assertEqual(window.tabs.tabText(0), "Viewer")
        self.assertEqual(window.tabs.tabText(1), "Albums")
        self.assertEqual(window.tabs.tabText(2), "People")
        self.assertEqual(window.tabs.tabText(3), "Slideshow")
        self.assertEqual(window.tabs.tabText(4), "Settings")
        self.assertEqual(window.preview_panel.full_window_button.text(), "Full window")
        self.assertEqual(
            window.preview_panel.single_view.back_button.text(),
            "← Back to overview",
        )
        window.close()

    def test_original_viewer_navigation_back_button_and_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "new.jpg"
            p2 = Path(tmp) / "old.jpg"
            Image.new("RGB", (800, 600), (40, 120, 200)).save(p1, "JPEG")
            Image.new("RGB", (600, 800), (200, 90, 40)).save(p2, "JPEG")
            newest = PictureItem(
                p1, "new.jpg", p1.stat().st_size, 0, datetime(2025, 6, 3)
            )
            older = PictureItem(
                p2, "old.jpg", p2.stat().st_size, 0, datetime(2022, 1, 10)
            )
            summary = OrganizationSummary(
                source_dirs=(Path(tmp),),
                pictures=(newest, older),
                total_bytes=newest.file_size_bytes + older.file_size_bytes,
                earliest_date=date(2022, 1, 10),
                latest_date=date(2025, 6, 3),
                total_catalog_count=8,
            )

            window, _ = _make_window()
            window.date_filter_bar.enable_checkbox.setChecked(True)
            window._on_library_updated(summary)
            self.assertEqual(
                window.date_filter_bar.selection_count_label.text(),
                "Ausgewählt: 2 von 8 Bildern",
            )
            self.assertEqual(
                window.preview_panel.timeline_rail.current_date, date(2025, 6, 3)
            )

            clicked: list[object] = []
            window.preview_panel.picture_clicked.connect(clicked.append)
            window.preview_panel._on_item_clicked(
                window.preview_panel._model.index(0, 0)
            )
            self.assertEqual(clicked, [newest])
            self.assertTrue(window.preview_panel.is_single_view)
            self.assertEqual(window.preview_panel.single_view.current_index, 0)

            window.preview_panel.single_view.next_button.click()
            self.assertEqual(window.preview_panel.single_view.current_index, 1)

            window.preview_panel.single_view.back_button.click()
            self.assertFalse(window.preview_panel.is_single_view)
            window.close()

    def test_settings_cards_do_not_stretch_vertically_and_remove_tracks_selection(
        self,
    ) -> None:
        window, _ = _make_window()
        try:
            for card in (
                window.folder_panel,
                window.database_panel,
                window.settings_tab.display_frame,
            ):
                self.assertEqual(
                    card.sizePolicy().verticalPolicy(),
                    QSizePolicy.Policy.Maximum,
                )

            # No item selected -> Remove disabled.
            self.assertFalse(window.folder_panel.remove_button.isEnabled())
            window.folder_panel.folder_list.setCurrentRow(0)
            self.assertTrue(window.folder_panel.remove_button.isEnabled())

            # Language switch updates database folder card too.
            window.language_selector.setCurrentIndex(
                window.language_selector.findData("en")
            )
            self.assertEqual(
                window.database_panel.title_label.text(), "Database folder"
            )
            self.assertEqual(
                window.database_panel.choose_button.text(), "Choose folder..."
            )
            self.assertEqual(window.database_panel.reset_button.text(), "Default")
        finally:
            window.close()

    def test_load_button_shows_inline_and_top_progress_bars(self) -> None:
        gate = threading.Event()
        window, controller = _make_window(gate=gate)
        try:
            self.assertTrue(window.progress_bar.isHidden())
            self.assertTrue(window.folder_panel.progress_container.isHidden())

            window.folder_panel.load_button.click()
            self.assertTrue(controller.is_busy)
            self.assertFalse(window.progress_bar.isHidden())
            self.assertFalse(window.folder_panel.progress_container.isHidden())
            self.assertFalse(window.folder_panel.progress_bar.isHidden())

            window._update_progress(400, 0)
            self.assertEqual(window.progress_bar.maximum(), 0)
            self.assertIn("400", window.folder_panel.progress_bar.format())

            window._update_progress(50, 100)
            self.assertEqual(window.progress_bar.maximum(), 100)
            self.assertEqual(window.progress_bar.value(), 50)
            self.assertEqual(window.folder_panel.progress_bar.value(), 50)
            self.assertIn("50 %", window.folder_panel.progress_bar.format())
        finally:
            gate.set()
            controller.wait_for_idle()
            self.application.processEvents()
        self.assertTrue(window.progress_bar.isHidden())
        self.assertTrue(window.folder_panel.progress_container.isHidden())
        window.close()

    def test_choose_folder_uses_parent_dir_safe_options_and_pauses_bg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "archive"
            archive.mkdir()
            pause_events: list[bool] = []
            from fotoalbum.ui.folder_bar import FolderSelectionPanel

            panel = FolderSelectionPanel(
                Translator("de"),
                initial_folders=(archive,),
                dialog_pause_callback=pause_events.append,
            )
            with patch(
                "fotoalbum.ui.folder_bar.QFileDialog.getExistingDirectory",
                return_value=str(root / "extra"),
            ) as dlg_mock:
                panel._choose_folder()

            self.assertEqual(pause_events, [True, False])
            args, _kwargs = dlg_mock.call_args
            self.assertEqual(args[2], str(root))
            expected_opts = (
                QFileDialog.Option.ShowDirsOnly | QFileDialog.Option.DontResolveSymlinks
            )
            self.assertEqual(args[3], expected_opts)

    def test_help_and_close_guard(self) -> None:
        gate = threading.Event()
        window, controller = _make_window(gate=gate)
        with patch("fotoalbum.ui.help_dialog.HtmlHelpDialog.exec") as exec_mock:
            window.help_button.click()
        self.assertEqual(exec_mock.call_count, 1)

        with patch("fotoalbum.ui.help_dialog.AboutDialog.exec") as about_exec:
            window.about_button.click()
        self.assertEqual(about_exec.call_count, 1)

        from fotoalbum.ui.gallery_delegate import MAX_TILE_WIDTH
        from fotoalbum.ui.help_dialog import AboutDialog

        self.assertGreaterEqual(MAX_TILE_WIDTH, 640)
        about_dlg = AboutDialog(Translator("de"), parent=window)
        self.assertGreaterEqual(about_dlg.width(), 680)
        self.assertGreaterEqual(about_dlg.height(), 320)
        about_text = about_dlg.body_label.text()
        self.assertIn("Thomas Engleder", about_text)
        self.assertIn("GNU General Public License v3.0", about_text)
        self.assertIn("https://github.com/tengleder/Fotoalbum", about_text)
        about_dlg.close()

        from fotoalbum.ui.help_dialog import HtmlHelpDialog, show_help_dialog

        with tempfile.TemporaryDirectory() as tmp:
            fake_html = Path(tmp) / "help.html"
            fake_html.write_text("<html><body><h1>Hilfe</h1></body></html>", "utf-8")
            dlg = HtmlHelpDialog(fake_html, Translator("de"), parent=window)
            self.assertEqual(dlg.windowTitle(), "Hilfe zu Fotoalbum")
            dlg.close()

            missing = Path(tmp) / "missing.html"
            with patch("fotoalbum.ui.help_dialog.QMessageBox.information") as info_mock:
                show_help_dialog(window, Translator("de"), help_html_path=missing)
            self.assertEqual(info_mock.call_args.args[1], "Hilfe zu Fotoalbum")

        window.show()
        window.folder_panel.load_button.click()
        self.assertTrue(controller.is_busy)
        self.assertFalse(window.cancel_sync_button.isHidden())
        self.assertFalse(window.folder_panel.cancel_button.isHidden())
        # Closing while busy cancels cooperatively and NEVER traps the user.
        window.close()
        self.assertFalse(window.isVisible())
        self.assertFalse(controller.is_busy)
        self.application.processEvents()


if __name__ == "__main__":
    unittest.main()
