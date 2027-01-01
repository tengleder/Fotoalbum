"""Fast multi-folder filesystem scanner skipping cloud-only placeholders."""

from __future__ import annotations

import os
import threading
from pathlib import Path

from fotoalbum.domain.cloud_files import is_cloud_only_attributes
from fotoalbum.domain.errors import (
    SourceFolderNotFoundError,
    SourcePathNotDirectoryError,
    SyncCancelledError,
)
from fotoalbum.domain.models import DEFAULT_IMAGE_EXTENSIONS
from fotoalbum.domain.protocols import ProgressCallback, ScannedFile


class FileSystemPictureScanner:
    """Discover and deduplicate local picture files across one or more folders."""

    def scan_folders(
        self,
        root_dirs: tuple[Path, ...],
        *,
        recursive: bool = True,
        allowed_extensions: frozenset[str] = DEFAULT_IMAGE_EXTENSIONS,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> tuple[ScannedFile, ...]:
        """Scan ``root_dirs``, skipping cloud-only placeholders (e.g. OneDrive).

        Args:
            root_dirs: Folders to inspect.
            recursive: When ``True``, descend into subdirectories.
            allowed_extensions: Lowercase extensions (with leading dot).
            progress_callback: Optional callback receiving ``(completed, total)``.
            cancel_event: Optional cooperative cancellation flag.

        Returns:
            Deduplicated, deterministically sorted tuple of local scanned files.

        Raises:
            SourceFolderNotFoundError: If any folder does not exist.
            SourcePathNotDirectoryError: If any path is not a directory.
            SyncCancelledError: If ``cancel_event`` is set during scanning.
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
            if cancel_event is not None and cancel_event.is_set():
                raise SyncCancelledError("scan cancelled")
            current = stack.pop()
            try:
                with os.scandir(current) as entries:
                    for entry in entries:
                        if cancel_event is not None and cancel_event.is_set():
                            raise SyncCancelledError("scan cancelled")
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                if recursive:
                                    dir_stat = entry.stat(follow_symlinks=False)
                                    dir_attrs = int(
                                        getattr(dir_stat, "st_file_attributes", 0)
                                    )
                                    if not is_cloud_only_attributes(dir_attrs):
                                        stack.append(Path(entry.path))
                                continue
                            if not entry.is_file(follow_symlinks=False):
                                continue
                            suffix = os.path.splitext(entry.name)[1].lower()
                            if suffix not in allowed_extensions:
                                continue
                            stat = entry.stat(follow_symlinks=False)
                            attrs = int(getattr(stat, "st_file_attributes", 0))
                            if is_cloud_only_attributes(attrs):
                                continue
                            norm_key = os.path.normcase(os.path.abspath(entry.path))
                            if norm_key in seen_paths:
                                continue
                            seen_paths.add(norm_key)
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
