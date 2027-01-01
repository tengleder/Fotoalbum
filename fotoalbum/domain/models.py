"""Immutable domain models for picture library indexing and previewing."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from pathlib import Path

from .errors import InvalidDateRangeError

DEFAULT_IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".jpg",
        ".jpeg",
        ".png",
        ".tif",
        ".tiff",
        ".heic",
        ".heif",
        ".webp",
        ".raw",
        ".cr2",
        ".nef",
        ".arw",
        ".dng",
    }
)
"""Lowercase file extensions recognized as pictures by default."""

FAVORITES_ALBUM_NAME: str = "Meine Favoriten"
"""Canonical name of the automatic Favorites bookmark album."""


class ScanPhase(StrEnum):
    """Language-agnostic lifecycle phases emitted during library sync."""

    SCANNING = "scanning"
    INDEXING = "indexing"
    COMPLETED = "completed"


class DateSource(StrEnum):
    """Origin of a picture's recorded capture timestamp."""

    EXIF = "exif"
    FILE_MTIME = "file_mtime"


@dataclass(frozen=True, slots=True)
class ScanStatus:
    """Structured progress status reported independently of UI language.

    Attributes:
        phase: Current sync lifecycle phase.
        picture_count: Total pictures available when ``phase`` is ``COMPLETED``.
    """

    phase: ScanPhase
    picture_count: int = 0


@dataclass(frozen=True, slots=True)
class DateRange:
    """Inclusive optional calendar date bounds for filtering pictures.

    Attributes:
        start: Optional earliest capture date (inclusive).
        end: Optional latest capture date (inclusive).
    """

    start: date | None = None
    end: date | None = None

    def __post_init__(self) -> None:
        """Validate that ``start`` is not later than ``end``."""
        if self.start is not None and self.end is not None and self.start > self.end:
            raise InvalidDateRangeError(
                f"Start date {self.start.isoformat()} is after "
                f"end date {self.end.isoformat()}."
            )

    @property
    def is_active(self) -> bool:
        """Return ``True`` when at least one date bound is configured."""
        return self.start is not None or self.end is not None


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Validated configuration for scanning one or more source folders.

    Attributes:
        source_dirs: Root folders to scan for picture files.
        recursive: When ``True``, descend into subdirectories.
        allowed_extensions: Lowercase file extensions (with leading dot).
    """

    source_dirs: tuple[Path, ...] = ()
    recursive: bool = True
    allowed_extensions: frozenset[str] = DEFAULT_IMAGE_EXTENSIONS

    def __post_init__(self) -> None:
        """Validate that all configured extensions are normalized."""
        for ext in self.allowed_extensions:
            if not ext or not ext.startswith(".") or ext != ext.lower():
                raise ValueError(
                    f"Invalid file extension {ext!r}: must be non-empty, "
                    "lowercase, and start with '.'."
                )


@dataclass(frozen=True, slots=True)
class PictureItem:
    """Indexed metadata for a single picture file.

    Attributes:
        path: Full path to the picture file.
        file_name: Basename shown in preview captions.
        file_size_bytes: File size in bytes (non-negative).
        mtime_ns: Filesystem modification timestamp in nanoseconds.
        taken_at: Naive local capture timestamp used for chronological sorting.
        date_source: Whether ``taken_at`` came from EXIF or filesystem mtime.
        picture_id: Optional persistent database row ID (used by Step 2 albums).
    """

    path: Path
    file_name: str
    file_size_bytes: int
    mtime_ns: int
    taken_at: datetime
    date_source: DateSource = DateSource.FILE_MTIME
    picture_id: int | None = None

    def __post_init__(self) -> None:
        """Validate that ``file_size_bytes`` is non-negative."""
        if self.file_size_bytes < 0:
            raise ValueError(
                f"file_size_bytes must be non-negative, got {self.file_size_bytes}."
            )


@dataclass(frozen=True, slots=True)
class OrganizationSummary:
    """Result returned by syncing or querying the picture catalog."""

    source_dirs: tuple[Path, ...]
    pictures: tuple[PictureItem, ...]
    total_bytes: int
    earliest_date: date | None = None
    latest_date: date | None = None
    total_catalog_count: int | None = None
    warnings: tuple[str, ...] = ()

    @property
    def picture_count(self) -> int:
        """Return the number of pictures in this summary."""
        return len(self.pictures)


@dataclass(frozen=True, slots=True)
class Album:
    """Named album referencing indexed pictures without copying image files.

    Attributes:
        album_id: Persistent SQLite primary key of the album.
        name: User-chosen unique display name of the album.
        created_at: Timestamp when the album was created.
        picture_count: Number of picture references currently in the album.
    """

    album_id: int
    name: str
    created_at: datetime
    picture_count: int = 0


@dataclass(frozen=True, slots=True)
class SubfolderAlbumResult:
    """Summary returned after generating albums from picture subfolders."""

    albums_created: int = 0
    albums_updated: int = 0
    pictures_linked: int = 0
    subfolder_count: int = 0
    cancelled: bool = False


@dataclass(frozen=True, slots=True)
class DeletePicturesResult:
    """Outcome returned after permanently deleting picture files and DB rows."""

    deleted_count: int = 0
    failed_paths: tuple[Path, ...] = ()


@dataclass(frozen=True, slots=True)
class AlbumExportResult:
    """Outcome returned after copying an album's pictures into an export folder."""

    target_dir: Path
    total_count: int = 0
    copied_count: int = 0
    missing_paths: tuple[Path, ...] = ()
    cloud_skipped_paths: tuple[Path, ...] = ()
    failed_paths: tuple[Path, ...] = ()
    cancelled: bool = False

    @property
    def skipped_count(self) -> int:
        """Return total number of pictures that were not copied."""
        return (
            len(self.missing_paths)
            + len(self.cloud_skipped_paths)
            + len(self.failed_paths)
        )


@dataclass(frozen=True, slots=True)
class BackupArchiveInfo:
    """Metadata read from a validated Fotoalbum ``.tar`` backup archive."""

    archive_path: Path
    part_paths: tuple[Path, ...]
    created_at: str
    app_version: str
    picture_count: int
    album_count: int
    estimated_bytes: int

    @property
    def part_count(self) -> int:
        """Return number of ``.tar`` archive parts belonging to this backup."""
        return len(self.part_paths)


@dataclass(frozen=True, slots=True)
class FullBackupResult:
    """Outcome returned after creating a single- or multi-part ``.tar`` backup."""

    archive_path: Path
    part_paths: tuple[Path, ...] = ()
    total_pictures: int = 0
    backed_up_pictures: int = 0
    missing_paths: tuple[Path, ...] = ()
    cloud_skipped_paths: tuple[Path, ...] = ()
    failed_paths: tuple[Path, ...] = ()
    archive_size_bytes: int = 0
    cancelled: bool = False

    @property
    def part_count(self) -> int:
        """Return the number of created ``.tar`` parts."""
        return len(self.part_paths)

    @property
    def skipped_count(self) -> int:
        """Return total number of pictures skipped or failing during backup."""
        return (
            len(self.missing_paths)
            + len(self.cloud_skipped_paths)
            + len(self.failed_paths)
        )


@dataclass(frozen=True, slots=True)
class RestoreBackupResult:
    """Outcome returned after extracting a backup and staging its catalog."""

    restore_dir: Path
    staged_catalog_path: Path | None = None
    restored_pictures: int = 0
    restored_albums: int = 0
    skipped_entries: int = 0
    cancelled: bool = False
