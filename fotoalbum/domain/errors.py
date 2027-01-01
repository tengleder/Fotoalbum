"""Domain-specific exception hierarchy independent of UI language."""

from __future__ import annotations

from pathlib import Path


class FotoalbumError(Exception):
    """Base exception for expected domain and storage errors."""


class MissingSourceFolderError(FotoalbumError):
    """Raised when an inspection is requested without any selected folder."""


class InvalidDateRangeError(FotoalbumError):
    """Raised when a date-range filter has a start date later than its end date."""


class SourceFolderNotFoundError(FotoalbumError):
    """Raised when a configured source folder does not exist."""

    def __init__(self, path: Path) -> None:
        """Store the missing folder path.

        Args:
            path: Folder path that could not be located.
        """
        super().__init__(str(path))
        self.path = path


class SourcePathNotDirectoryError(FotoalbumError):
    """Raised when a configured source path exists but is not a directory."""

    def __init__(self, path: Path) -> None:
        """Store the non-directory path.

        Args:
            path: Path that is not a directory.
        """
        super().__init__(str(path))
        self.path = path


class InvalidAlbumNameError(FotoalbumError):
    """Raised when an album name is blank or invalid."""


class DuplicateAlbumNameError(FotoalbumError):
    """Raised when trying to create or rename an album to an existing name."""


class AlbumNotFoundError(FotoalbumError):
    """Raised when an album ID does not exist in the database."""


class SyncCancelledError(FotoalbumError):
    """Raised when a running scan, indexing sync, or restore is cancelled."""


class AlbumExportTargetError(FotoalbumError):
    """Raised when the chosen album export folder cannot be created or written."""

    def __init__(self, path: Path) -> None:
        """Store the unwritable target folder path.

        Args:
            path: Destination folder path that could not be created or written.
        """
        super().__init__(str(path))
        self.path = path


class BackupTargetError(FotoalbumError):
    """Raised when a backup or restore destination cannot be created or written."""

    def __init__(self, path: Path) -> None:
        """Store the failing destination path."""
        super().__init__(str(path))
        self.path = path


class InvalidBackupArchiveError(FotoalbumError):
    """Raised when a backup ``.tar`` archive is corrupt, unsafe, or unrecognized."""


class MissingBackupPartsError(InvalidBackupArchiveError):
    """Raised when one or more parts of a multi-part backup are missing."""

    def __init__(self, missing_names: tuple[str, ...]) -> None:
        """Store the missing part filenames."""
        super().__init__(", ".join(missing_names))
        self.missing_names = missing_names
