"""Composition root and CLI entry point for the Fotoalbum Qt 6 application."""

from __future__ import annotations

import argparse
import contextlib
import faulthandler
import multiprocessing
import sqlite3
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from fotoalbum import __version__
from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.config import DEFAULT_DATA_DIR, DEFAULT_STORAGE_CONFIG_PATH
from fotoalbum.application.date_details import set_capture_date_resolver
from fotoalbum.application.face_service import FaceLibraryService
from fotoalbum.application.image_decoding import set_extra_image_decoder
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.application.metadata_service import PictureMetadataService
from fotoalbum.application.runtime_paths import (
    default_app_icon_path,
    default_face_model_path,
    set_windows_app_id,
)
from fotoalbum.domain.protocols import StorageBackend
from fotoalbum.infrastructure.catalog_upgrades import (
    recheck_file_dates_once,
    refresh_heif_entries_once,
)
from fotoalbum.infrastructure.database_files import (
    recover_interrupted_replacement,
    replacing_database_files,
)
from fotoalbum.infrastructure.error_logging import install_error_logging
from fotoalbum.infrastructure.exif_reader import resolve_capture_date
from fotoalbum.infrastructure.face_detector import YuNetFaceDetector
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.full_backup import TarBackupService
from fotoalbum.infrastructure.heif_support import HeifImageDecoder
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_backup import backup_catalog_database
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_faces import SqliteFaceRepository
from fotoalbum.infrastructure.sqlite_metadata import SqlitePictureMetadataRepository
from fotoalbum.infrastructure.sqlite_settings import SqliteSettingsStore
from fotoalbum.infrastructure.storage_location import JsonStorageLocationStore
from fotoalbum.infrastructure.thumbnail_cache import SqliteThumbnailCache
from fotoalbum.ui.i18n import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES
from fotoalbum.ui.styles import DEFAULT_FONT_POINT_SIZE

if TYPE_CHECKING:
    from fotoalbum.ui.main_window import MainWindow


def _open_storage_backend(
    target_dir: Path,
    location_store: JsonStorageLocationStore | None,
) -> StorageBackend:
    """Create/open SQLite databases in ``target_dir`` and persist the location."""
    target_dir.mkdir(parents=True, exist_ok=True)
    db_path = target_dir / "catalog.sqlite3"
    settings_store = SqliteSettingsStore(db_path)
    catalog = SqlitePictureCatalog(db_path)
    albums = SqliteAlbumRepository(db_path)
    faces = SqliteFaceRepository(db_path)
    metadata = SqlitePictureMetadataRepository(db_path)
    refresh_heif_entries_once(db_path)
    recheck_file_dates_once(db_path)
    thumbnails = SqliteThumbnailCache(target_dir / "thumbnails.sqlite3")
    if location_store is not None:
        location_store.save_data_dir(target_dir)
    return StorageBackend(
        data_dir=target_dir, catalog=catalog, albums=albums,
        thumbnails=thumbnails, settings_store=settings_store,
        faces=faces, metadata=metadata,
    )  # fmt: skip


def _reset_storage_backend(target_dir: Path) -> StorageBackend:
    """Replace all SQLite databases in ``target_dir`` with empty ones."""
    with replacing_database_files(target_dir):
        return _open_storage_backend(target_dir, location_store=None)


def _install_restored_catalog(target_dir: Path, staged_catalog: Path) -> StorageBackend:
    """Install a restored catalog DB or keep the previous databases on failure."""
    with replacing_database_files(target_dir):
        staged_catalog.replace(target_dir / "catalog.sqlite3")
        return _open_storage_backend(target_dir, location_store=None)


def create_main_window(
    language: str | None = None,
    *,
    data_dir: Path | None = None,
    storage_config_path: Path | None = None,
    load_cached: bool = True,
    check_references: bool = True,
    seed_default_pictures: bool | None = None,
    backup_on_start: bool = True,
) -> MainWindow:
    """Assemble all application layers and return the configured main window."""
    from fotoalbum.ui.controller import LibraryController
    from fotoalbum.ui.i18n import Translator
    from fotoalbum.ui.main_window import MainWindow
    from fotoalbum.ui.thumbnail_loader import AsyncThumbnailLoader

    location_store: JsonStorageLocationStore | None = None
    if data_dir is None:
        config_path = (
            storage_config_path
            if storage_config_path is not None
            else DEFAULT_STORAGE_CONFIG_PATH
        )
        location_store = JsonStorageLocationStore(config_path, DEFAULT_DATA_DIR)
        active_data_dir = location_store.load_data_dir()
    else:
        active_data_dir = data_dir
        if storage_config_path is not None:
            location_store = JsonStorageLocationStore(
                storage_config_path, DEFAULT_DATA_DIR
            )

    set_extra_image_decoder(HeifImageDecoder())
    set_capture_date_resolver(resolve_capture_date)
    recover_interrupted_replacement(active_data_dir)
    if backup_on_start:
        with contextlib.suppress(OSError, sqlite3.Error):
            backup_catalog_database(active_data_dir / "catalog.sqlite3")

    backend = _open_storage_backend(active_data_dir, location_store=None)
    saved_lang = backend.settings_store.load_language()
    active_lang = (
        language
        if language is not None
        else (saved_lang if saved_lang in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE)
    )
    saved_font = backend.settings_store.load_font_size()
    initial_font = saved_font if saved_font is not None else DEFAULT_FONT_POINT_SIZE
    initial_allow_deletion = backend.settings_store.load_allow_picture_deletion()

    scanner = FileSystemPictureScanner()
    service = PictureLibraryService(scanner=scanner, catalog=backend.catalog)
    should_seed = (
        (data_dir is None) if seed_default_pictures is None else seed_default_pictures
    )
    if should_seed:
        service.ensure_default_pictures_folder(backend.settings_store)
    album_service = AlbumService(repository=backend.albums)
    metadata_service = PictureMetadataService(backend.metadata)
    face_service = (
        FaceLibraryService(
            backend.faces,
            YuNetFaceDetector(default_face_model_path()),
            backend.thumbnails,
        )
        if backend.faces is not None
        else None
    )
    controller = LibraryController(service=service)
    loader = AsyncThumbnailLoader(provider=backend.thumbnails)
    translator = Translator(language=active_lang)

    def switch_storage(target_dir: Path) -> StorageBackend:
        return _open_storage_backend(target_dir, location_store=location_store)

    window = MainWindow(
        controller=controller,
        translator=translator,
        loader=loader,
        settings_store=backend.settings_store,
        initial_font_size=initial_font,
        initial_data_dir=active_data_dir,
        default_data_dir=DEFAULT_DATA_DIR,
        initial_allow_deletion=initial_allow_deletion,
        storage_switcher=switch_storage,
        storage_resetter=_reset_storage_backend,
        backup_service=TarBackupService(),
        catalog_installer=_install_restored_catalog,
        album_service=album_service,
        face_service=face_service,
        metadata_service=metadata_service,
    )
    if load_cached:
        summary = controller.load_cached_library()
        if check_references and summary.picture_count > 0:
            window.check_references_async()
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
    multiprocessing.freeze_support()
    set_windows_app_id()
    arguments = build_argument_parser().parse_args(argv)
    crash_handle = install_error_logging(DEFAULT_DATA_DIR)
    try:
        from PySide6.QtGui import QIcon
        from PySide6.QtWidgets import QApplication

        application = QApplication(sys.argv[:1])
        icon_path = default_app_icon_path()
        if icon_path.is_file():
            application.setWindowIcon(QIcon(str(icon_path)))
        window = create_main_window(language=arguments.lang)
        window.show()
        return application.exec()
    finally:
        if crash_handle is not None:
            with contextlib.suppress(Exception):
                faulthandler.disable()
            with contextlib.suppress(OSError):
                crash_handle.close()


if __name__ == "__main__":
    raise SystemExit(main())
