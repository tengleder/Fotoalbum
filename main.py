"""Composition root and CLI entry point for the Fotoalbum Qt 6 application."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from fotoalbum import __version__
from fotoalbum.application.config import DEFAULT_DATA_DIR
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_settings import SqliteSettingsStore
from fotoalbum.infrastructure.thumbnail_cache import DiskThumbnailCache
from fotoalbum.ui.i18n import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES
from fotoalbum.ui.styles import DEFAULT_FONT_POINT_SIZE

if TYPE_CHECKING:
    from fotoalbum.ui.main_window import MainWindow


def create_main_window(
    language: str | None = None,
    *,
    data_dir: Path = DEFAULT_DATA_DIR,
    load_cached: bool = True,
) -> MainWindow:
    """Assemble all application layers and return the configured main window."""
    from fotoalbum.ui.controller import LibraryController
    from fotoalbum.ui.i18n import Translator
    from fotoalbum.ui.main_window import MainWindow
    from fotoalbum.ui.thumbnail_loader import AsyncThumbnailLoader

    db_path = data_dir / "catalog.sqlite3"
    settings_store = SqliteSettingsStore(db_path)
    saved_lang = settings_store.load_language()
    active_lang = (
        language
        if language is not None
        else (saved_lang if saved_lang in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE)
    )
    saved_font = settings_store.load_font_size()
    initial_font = saved_font if saved_font is not None else DEFAULT_FONT_POINT_SIZE

    catalog = SqlitePictureCatalog(db_path)
    scanner = FileSystemPictureScanner()
    thumbnails = DiskThumbnailCache(data_dir / "thumbnails")
    service = PictureLibraryService(scanner=scanner, catalog=catalog)
    controller = LibraryController(service=service)
    loader = AsyncThumbnailLoader(provider=thumbnails)
    translator = Translator(language=active_lang)

    window = MainWindow(
        controller=controller,
        translator=translator,
        provider=thumbnails,
        loader=loader,
        settings_store=settings_store,
        initial_font_size=initial_font,
    )
    if load_cached:
        controller.load_cached_library()
    return window


def build_argument_parser() -> argparse.ArgumentParser:
    """Create the CLI parser supporting ``--version`` and ``--lang``."""
    parser = argparse.ArgumentParser(
        prog="fotoalbum",
        description="Desktop Qt 6 application for organizing pictures.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"fotoalbum {__version__}",
    )
    parser.add_argument(
        "--lang",
        choices=SUPPORTED_LANGUAGES,
        default=None,
        help="override saved GUI language (de or en)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Parse arguments and launch the Qt desktop application."""
    arguments = build_argument_parser().parse_args(argv)

    from PySide6.QtWidgets import QApplication

    application = QApplication(sys.argv[:1])
    window = create_main_window(language=arguments.lang)
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
