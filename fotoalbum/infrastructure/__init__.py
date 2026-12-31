"""Infrastructure layer providing OS, SQLite, EXIF, and thumbnail adapters."""

from __future__ import annotations

from .concurrency import detect_worker_count
from .exif_reader import (
    read_exif_datetime,
    resolve_dates_in_parallel,
    resolve_picture_date,
)
from .filesystem_scanner import FileSystemPictureScanner
from .sqlite_catalog import SqlitePictureCatalog
from .sqlite_settings import SqliteSettingsStore
from .thumbnail_cache import SqliteThumbnailCache

__all__ = [
    "FileSystemPictureScanner",
    "SqlitePictureCatalog",
    "SqliteSettingsStore",
    "SqliteThumbnailCache",
    "detect_worker_count",
    "read_exif_datetime",
    "resolve_dates_in_parallel",
    "resolve_picture_date",
]
