"""Composition root and CLI entry point for the Fotoalbum Qt 6 application."""

from __future__ import annotations

import argparse
import contextlib
import faulthandler
import multiprocessing
import sqlite3
import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import IO, TYPE_CHECKING

from fotoalbum import __version__
from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.config import DEFAULT_DATA_DIR, DEFAULT_STORAGE_CONFIG_PATH
from fotoalbum.application.face_service import FaceLibraryService
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.application.runtime_paths import (
    default_app_icon_path,
    default_face_model_path,
    set_windows_app_id,
)
from fotoalbum.domain.protocols import StorageBackend
from fotoalbum.infrastructure.face_detector import YuNetFaceDetector
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.full_backup import TarBackupService
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_backup import backup_catalog_database
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_faces import SqliteFaceRepository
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
    thumbnails = SqliteThumbnailCache(target_dir / "thumbnails.sqlite3")
    if location_store is not None:
        location_store.save_data_dir(target_dir)
    return StorageBackend(
        data_dir=target_dir, catalog=catalog, albums=albums,
        thumbnails=thumbnails, settings_store=settings_store, faces=faces,
    )  # fmt: skip


_RESET_DB_FILES: tuple[str, ...] = (
    "catalog.sqlite3",
    "catalog.sqlite3-wal",
    "catalog.sqlite3-shm",
    "thumbnails.sqlite3",
    "thumbnails.sqlite3-wal",
    "thumbnails.sqlite3-shm",
)


def _reset_storage_backend(target_dir: Path) -> StorageBackend:
    """Remove all SQLite database files in ``target_dir`` and recreate empty DBs."""
    for name in _RESET_DB_FILES:
        (target_dir / name).unlink(missing_ok=True)
    return _open_storage_backend(target_dir, location_store=None)


def _install_restored_catalog(target_dir: Path, staged_catalog: Path) -> StorageBackend:
    """Atomically install a restored catalog DB and clear old thumbnail cache."""
    for name in (
        "catalog.sqlite3-wal",
        "catalog.sqlite3-shm",
        "thumbnails.sqlite3",
        "thumbnails.sqlite3-wal",
        "thumbnails.sqlite3-shm",
    ):
        (target_dir / name).unlink(missing_ok=True)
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


def install_error_logging(log_dir: Path) -> IO[str] | None:
    """Install lazy exception hooks and ``faulthandler`` for ``pythonw.exe``."""
    error_log = log_dir / "fotoalbum-error.log"

    def _write_exception(
        prefix: str,
        exc_type: type[BaseException],
        exc_value: BaseException,
        exc_tb: TracebackType | None,
    ) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            return
        with contextlib.suppress(OSError):
            log_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().isoformat(timespec="seconds")
            with error_log.open("a", encoding="utf-8") as handle:
                handle.write(f"\n[{timestamp}] {prefix}\n")
                traceback.print_exception(exc_type, exc_value, exc_tb, file=handle)

    prev_excepthook = sys.excepthook

    def _handle_excepthook(
        exc_type: type[BaseException],
        exc_value: BaseException,
        exc_tb: TracebackType | None,
    ) -> None:
        _write_exception("Unhandled exception", exc_type, exc_value, exc_tb)
        if sys.stderr is not None:
            prev_excepthook(exc_type, exc_value, exc_tb)

    sys.excepthook = _handle_excepthook
    prev_thread_hook = threading.excepthook

    def _handle_thread_hook(args: threading.ExceptHookArgs) -> None:
        if args.exc_value is not None:
            name = args.thread.name if args.thread is not None else "unknown"
            _write_exception(
                f"Unhandled thread exception ({name})",
                args.exc_type,
                args.exc_value,
                args.exc_traceback,
            )
        if sys.stderr is not None:
            prev_thread_hook(args)

    threading.excepthook = _handle_thread_hook
    if sys.stderr is not None:
        return None
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        crash_handle = (log_dir / "fotoalbum-crash.log").open("a", encoding="utf-8")
        faulthandler.enable(file=crash_handle)
        return crash_handle
    except OSError:
        return None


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
