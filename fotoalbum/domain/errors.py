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
