"""Offscreen Qt tests for tabs, 16 pt font, full-window, counts, and marker."""

from __future__ import annotations

import os
import threading
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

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
    ) -> tuple[ScannedFile, ...]:
        if self._gate is not None:
            self._gate.wait(timeout=5.0)
        return ()


class _StubCatalog:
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


class _NullThumbnails:
    def get_cached_thumbnail_path(self, picture: PictureItem) -> Path | None:
        return None

    def get_or_create_thumbnail(self, picture: PictureItem) -> Path | None:
        return None


def _make_window(
    *,
    gate: threading.Event | None = None,
    language: str = "de",
) -> tuple[MainWindow, LibraryController]:
    service = PictureLibraryService(_BlockingScanner(gate=gate), _StubCatalog())
    controller = LibraryController(service=service)
    provider = _NullThumbnails()
    loader = AsyncThumbnailLoader(provider=provider, max_threads=1)
    window = MainWindow(controller, Translator(language), provider, loader)
    return window, controller


class MainWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_tabs_font_size_16pt_and_live_language_switch(self) -> None:
        window, _ = _make_window()
        self.assertEqual(window.tabs.tabText(0), "Bilder")
        self.assertEqual(window.tabs.tabText(1), "Einstellungen")
        self.assertEqual(window.preview_panel.full_window_button.text(), "Vollbild")
        self.assertEqual(window.font_size_spinbox.maximum(), 16)

        window.font_size_spinbox.setValue(16)
        self.assertEqual(window.tabs.font().pointSize(), 16)

        window.language_selector.setCurrentIndex(
            window.language_selector.findData("en")
        )
        self.assertEqual(window.tabs.tabText(0), "Pictures")
        self.assertEqual(window.tabs.tabText(1), "Settings")
        self.assertEqual(window.preview_panel.full_window_button.text(), "Full window")
        window.close()

    def test_full_window_toggle_date_count_and_red_marker_date(self) -> None:
        window, _ = _make_window()
        newest = PictureItem(
            path=Path("p/new.jpg"),
            file_name="new.jpg",
            file_size_bytes=10,
            mtime_ns=0,
            taken_at=datetime(2025, 6, 3),
        )
        older = PictureItem(
            path=Path("p/old.jpg"),
            file_name="old.jpg",
            file_size_bytes=10,
            mtime_ns=0,
            taken_at=datetime(2022, 1, 10),
        )
        summary = OrganizationSummary(
            source_dirs=(Path("p"),),
            pictures=(newest, older),
            total_bytes=20,
            earliest_date=date(2022, 1, 10),
            latest_date=date(2025, 6, 3),
            total_catalog_count=8,
        )
        window.date_filter_bar.enable_checkbox.setChecked(True)
        window._on_library_updated(summary)
        self.assertEqual(
            window.date_filter_bar.selection_count_label.text(),
            "Ausgewählt: 2 von 8 Bildern",
        )
        self.assertEqual(
            window.preview_panel.timeline_rail.current_date,
            date(2025, 6, 3),
        )

        window.preview_panel.full_window_button.setChecked(True)
        self.assertTrue(window.preview_panel.is_full_window)
        window.preview_panel.smaller_button.click()
        self.assertFalse(window.preview_panel.is_full_window)
        window.close()

    def test_help_and_close_guard(self) -> None:
        gate = threading.Event()
        window, controller = _make_window(gate=gate)
        with patch("fotoalbum.ui.help_dialog.QMessageBox.information") as info_mock:
            window.help_button.click()
        self.assertEqual(info_mock.call_args.args[1], "Hilfe zu Fotoalbum")

        window.show()
        try:
            window.folder_panel.load_button.click()
            self.assertTrue(controller.is_busy)
            window.close()
            self.assertTrue(window.isVisible())
        finally:
            gate.set()
            controller.wait_for_idle()
            self.application.processEvents()
        window.quit_button.click()
        self.assertFalse(window.isVisible())


if __name__ == "__main__":
    unittest.main()
