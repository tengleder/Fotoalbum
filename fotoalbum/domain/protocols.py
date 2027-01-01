"""Abstract protocols and callback aliases shared across layers."""

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Protocol

from .face_models import FaceRepository
from .metadata_models import PictureMetadataRepository
from .models import (
    DEFAULT_IMAGE_EXTENSIONS,
    Album,
    BackupArchiveInfo,
    DateRange,
    FullBackupResult,
    PictureItem,
    RestoreBackupResult,
    ScanStatus,
)

ProgressCallback = Callable[[int, int], None]
"""Callback receiving ``(completed, total)`` item counts during long operations."""

StatusCallback = Callable[[ScanStatus], None]
"""Callback receiving structured, language-agnostic :class:`ScanStatus` updates."""


@dataclass(frozen=True, slots=True)
class ScannedFile:
    """Lightweight filesystem record collected before EXIF indexing."""

    path: Path
    file_size_bytes: int
    mtime_ns: int


class PictureScanner(Protocol):
    """Port for discovering picture files from one or more storage folders."""

    def scan_folders(
        self,
        root_dirs: tuple[Path, ...],
        *,
        recursive: bool = True,
        allowed_extensions: frozenset[str] = DEFAULT_IMAGE_EXTENSIONS,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> tuple[ScannedFile, ...]:
        """Return deduplicated picture files across ``root_dirs``."""
        ...


class PictureCatalog(Protocol):
    """Port for persistent indexing, querying, and Step 2 album references."""

    def load_folders(self) -> tuple[Path, ...]:
        """Return persisted source folders in display order."""
        ...

    def load_recursive(self) -> bool:
        """Return whether subfolders of the source folders are scanned."""
        ...

    def save_folders(
        self,
        folders: tuple[Path, ...],
        *,
        recursive: bool = True,
    ) -> None:
        """Persist the active source folder configuration."""
        ...

    def sync_scanned_files(
        self,
        scanned: tuple[ScannedFile, ...],
        *,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> int:
        """Incrementally index new/changed files and prune removed paths."""
        ...

    def query_pictures(
        self,
        date_range: DateRange | None = None,
    ) -> tuple[PictureItem, ...]:
        """Return indexed pictures sorted chronologically, optionally filtered."""
        ...

    def get_date_bounds(self) -> tuple[date | None, date | None]:
        """Return ``(earliest_date, latest_date)`` across the entire catalog."""
        ...

    def count_pictures(self) -> int:
        """Return the total number of indexed pictures ignoring filters."""
        ...

    def delete_pictures(self, picture_ids: Sequence[int]) -> int:
        """Delete indexed picture rows by ID (cascading album references)."""
        ...


class SettingsStore(Protocol):
    """Port for persisting lightweight user-interface preferences."""

    def load_font_size(self) -> int | None:
        """Return saved UI font point size, or ``None`` if unset."""
        ...

    def save_font_size(self, point_size: int) -> None:
        """Persist the selected UI font point size."""
        ...

    def load_language(self) -> str | None:
        """Return saved language code, or ``None`` if unset."""
        ...

    def save_language(self, language: str) -> None:
        """Persist the selected language code."""
        ...

    def load_active_album_id(self) -> int | None:
        """Return the persisted active default album ID, or ``None`` if unset."""
        ...

    def save_active_album_id(self, album_id: int | None) -> None:
        """Persist or clear the active default album ID."""
        ...

    def load_allow_picture_deletion(self) -> bool:
        """Return whether permanent picture deletion is enabled in the Viewer."""
        ...

    def save_allow_picture_deletion(self, allowed: bool) -> None:
        """Persist whether permanent picture deletion is enabled in the Viewer."""
        ...

    def load_default_pictures_seeded(self) -> bool:
        """Return whether the OS default Pictures folder was already seeded."""
        ...

    def save_default_pictures_seeded(self, seeded: bool) -> None:
        """Record whether the OS default Pictures folder has been seeded."""
        ...


class AlbumRepository(Protocol):
    """Port for creating, managing, and populating reference-only albums."""

    def list_albums(self) -> tuple[Album, ...]:
        """Return all albums ordered newest-first with picture counts."""
        ...

    def create_album(self, name: str) -> Album:
        """Create and return a new named album."""
        ...

    def rename_album(self, album_id: int, new_name: str) -> Album:
        """Rename an existing album and return its updated record."""
        ...

    def delete_album(self, album_id: int) -> None:
        """Delete an album and its references without touching original files."""
        ...

    def list_album_pictures(self, album_id: int) -> tuple[PictureItem, ...]:
        """Return pictures referenced by ``album_id`` sorted newest-first."""
        ...

    def list_album_picture_ids(self, album_id: int) -> frozenset[int]:
        """Return all indexed picture IDs currently referenced by ``album_id``."""
        ...

    def list_picture_album_names(self, picture_id: int) -> tuple[str, ...]:
        """Return alphabetically sorted names of albums containing a picture."""
        ...

    def add_picture_to_album(self, album_id: int, picture_id: int) -> bool:
        """Add a picture reference; return ``True`` if newly inserted."""
        ...

    def add_pictures_to_album(self, album_id: int, picture_ids: Sequence[int]) -> int:
        """Bulk-link picture references; return the count of newly inserted rows."""
        ...

    def remove_picture_from_album(self, album_id: int, picture_id: int) -> bool:
        """Remove a picture reference; return ``True`` if a row was deleted."""
        ...

    def remove_pictures_from_album(
        self, album_id: int, picture_ids: Sequence[int]
    ) -> int:
        """Bulk-remove picture references; return the count of deleted rows."""
        ...


class ThumbnailProvider(Protocol):
    """Port for reading and lazily generating cached preview images."""

    def get_cached_thumbnail_bytes(self, picture: PictureItem) -> bytes | None:
        """Return cached JPEG thumbnail bytes without generating a new one."""
        ...

    def get_or_create_thumbnail_bytes(self, picture: PictureItem) -> bytes | None:
        """Return cached JPEG thumbnail bytes, creating and storing if missing."""
        ...

    def delete_thumbnails(self, pictures: Sequence[PictureItem]) -> int:
        """Delete cached thumbnail BLOBs for ``pictures`` and return count."""
        ...

    def close(self) -> None:
        """Release any open storage connections or handles."""
        ...


@dataclass(frozen=True, slots=True)
class StorageBackend:
    """Swappable set of persistent catalog, album, thumbnail, and settings adapters."""

    data_dir: Path
    catalog: PictureCatalog
    albums: AlbumRepository
    thumbnails: ThumbnailProvider
    settings_store: SettingsStore
    faces: FaceRepository | None = None
    metadata: PictureMetadataRepository | None = None


StorageBackendFactory = Callable[[Path], StorageBackend]
"""Factory opening a :class:`StorageBackend` for a chosen database directory."""


class StorageLocationStore(Protocol):
    """Port for persisting which folder holds the SQLite database files."""

    def default_data_dir(self) -> Path:
        """Return the built-in default database folder."""
        ...

    def load_data_dir(self) -> Path:
        """Return the persisted database folder, or the default if unset."""
        ...

    def save_data_dir(self, data_dir: Path) -> None:
        """Persist ``data_dir`` as the active database folder."""
        ...


CatalogInstaller = Callable[[Path, Path], StorageBackend]
"""Callable installing a staged restored catalog DB and returning its backend."""


class BackupService(Protocol):
    """Port for creating, inspecting, and restoring full ``.tar`` backups."""

    def estimate_backup_bytes(
        self,
        data_dir: Path,
        pictures: Sequence[PictureItem],
    ) -> int:
        """Estimate uncompressed backup archive size in bytes."""
        ...

    def create_backup(
        self,
        archive_path: Path,
        data_dir: Path,
        source_folders: tuple[Path, ...],
        pictures: tuple[PictureItem, ...],
        album_count: int,
        *,
        app_version: str,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> FullBackupResult:
        """Write a single- or multi-part uncompressed ``.tar`` backup archive."""
        ...

    def inspect_backup(self, archive_path: Path) -> BackupArchiveInfo:
        """Validate a backup archive and verify all referenced parts exist."""
        ...

    def restore_backup(
        self,
        archive_path: Path,
        restore_parent_dir: Path,
        data_dir: Path,
        *,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> RestoreBackupResult:
        """Extract pictures into a new subfolder and stage a remapped catalog."""
        ...
