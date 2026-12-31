"""Fast multi-folder filesystem scanner using :func:`os.scandir`."""

from __future__ import annotations

import os
from pathlib import Path

from fotoalbum.domain.errors import (
    SourceFolderNotFoundError,
    SourcePathNotDirectoryError,
)
from fotoalbum.domain.models import DEFAULT_IMAGE_EXTENSIONS
from fotoalbum.domain.protocols import ProgressCallback, ScannedFile


class FileSystemPictureScanner:
    """Discover and deduplicate picture files across one or more folders."""

    def scan_folders(
        self,
        root_dirs: tuple[Path, ...],
        *,
        recursive: bool = True,
        allowed_extensions: frozenset[str] = DEFAULT_IMAGE_EXTENSIONS,
        progress_callback: ProgressCallback | None = None,
    ) -> tuple[ScannedFile, ...]:
        """Scan ``root_dirs`` and return sorted :class:`ScannedFile` records.

        Args:
            root_dirs: Folders to inspect.
            recursive: When ``True``, descend into subdirectories.
            allowed_extensions: Lowercase extensions (with leading dot).
            progress_callback: Optional callback receiving ``(completed, total)``.

        Returns:
            Deduplicated, deterministically sorted tuple of scanned files.

        Raises:
            SourceFolderNotFoundError: If any folder does not exist.
            SourcePathNotDirectoryError: If any path is not a directory.
        """
        for root_dir in root_dirs:
            if not root_dir.exists():
                raise SourceFolderNotFoundError(root_dir)
            if not root_dir.is_dir():
                raise SourcePathNotDirectoryError(root_dir)

        seen_paths: set[str] = set()
        found: list[ScannedFile] = []
        stack: list[Path] = list(root_dirs)

        while stack:
            current = stack.pop()
            try:
                with os.scandir(current) as entries:
                    for entry in entries:
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                if recursive:
                                    stack.append(Path(entry.path))
                                continue
                            if not entry.is_file(follow_symlinks=False):
                                continue
                            suffix = os.path.splitext(entry.name)[1].lower()
                            if suffix not in allowed_extensions:
                                continue
                            norm_key = os.path.normcase(os.path.abspath(entry.path))
                            if norm_key in seen_paths:
                                continue
                            seen_paths.add(norm_key)
                            stat = entry.stat(follow_symlinks=False)
                            found.append(
                                ScannedFile(
                                    path=Path(entry.path),
                                    file_size_bytes=stat.st_size,
                                    mtime_ns=stat.st_mtime_ns,
                                )
                            )
                            if progress_callback is not None and (
                                len(found) == 1 or len(found) % 200 == 0
                            ):
                                progress_callback(len(found), 0)
                        except OSError:
                            continue
            except OSError:
                continue

        found.sort(key=lambda item: str(item.path).casefold())
        if (
            progress_callback is not None
            and found
            and len(found) != 1
            and len(found) % 200 != 0
        ):
            progress_callback(len(found), 0)
        return tuple(found)
