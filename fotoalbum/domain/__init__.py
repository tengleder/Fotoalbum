"""Core domain models, errors, timeline math, and repository protocols."""

from __future__ import annotations

from .errors import (
    FotoalbumError,
    InvalidDateRangeError,
    MissingSourceFolderError,
    SourceFolderNotFoundError,
    SourcePathNotDirectoryError,
)
from .models import (
    DEFAULT_IMAGE_EXTENSIONS,
    AppConfig,
    DateRange,
    DateSource,
    OrganizationSummary,
    PictureItem,
    ScanPhase,
    ScanStatus,
)
from .protocols import (
    PictureCatalog,
    PictureScanner,
    ProgressCallback,
    ScannedFile,
    SettingsStore,
    StatusCallback,
    ThumbnailProvider,
)
from .timeline import (
    TimelineTick,
    build_timeline_ticks,
    date_at_fraction,
    index_for_fraction,
)

__all__ = [
    "DEFAULT_IMAGE_EXTENSIONS",
    "AppConfig",
    "DateRange",
    "DateSource",
    "FotoalbumError",
    "InvalidDateRangeError",
    "MissingSourceFolderError",
    "OrganizationSummary",
    "PictureCatalog",
    "PictureItem",
    "PictureScanner",
    "ProgressCallback",
    "ScanPhase",
    "ScanStatus",
    "ScannedFile",
    "SettingsStore",
    "SourceFolderNotFoundError",
    "SourcePathNotDirectoryError",
    "StatusCallback",
    "ThumbnailProvider",
    "TimelineTick",
    "build_timeline_ticks",
    "date_at_fraction",
    "index_for_fraction",
]
