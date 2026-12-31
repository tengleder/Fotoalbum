"""Domain model and pure diff helper for detecting changed image references."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .models import PictureItem
from .protocols import ScannedFile


def normalize_path_key(path: Path) -> str:
    """Return a normalized OS-aware string key for comparing filesystem paths."""
    return os.path.normcase(os.path.abspath(str(path)))


@dataclass(frozen=True, slots=True)
class ReferenceCheckResult:
    """Summary of differences between the existing catalog and disk references."""

    missing_folders: tuple[Path, ...] = ()
    folders_changed: bool = False
    added_files: int = 0
    removed_files: int = 0
    modified_files: int = 0

    @property
    def has_changes(self) -> bool:
        """Return ``True`` when folders or image files differ from the catalog."""
        return bool(
            self.missing_folders
            or self.folders_changed
            or self.added_files
            or self.removed_files
            or self.modified_files
        )

    @property
    def signature(self) -> tuple[object, ...]:
        """Return a hashable key identifying this exact mismatch snapshot."""
        missing_keys = tuple(
            sorted(normalize_path_key(path) for path in self.missing_folders)
        )
        return (
            missing_keys,
            self.folders_changed,
            self.added_files,
            self.removed_files,
            self.modified_files,
        )


def compare_catalog_references(
    *,
    saved_folders: tuple[Path, ...],
    target_folders: tuple[Path, ...],
    missing_folders: tuple[Path, ...],
    indexed_pictures: tuple[PictureItem, ...],
    scanned_files: tuple[ScannedFile, ...],
) -> ReferenceCheckResult:
    """Compare persisted catalog references against currently scanned files."""
    saved_keys = {normalize_path_key(path) for path in saved_folders}
    target_keys = {normalize_path_key(path) for path in target_folders}
    folders_changed = saved_keys != target_keys

    indexed_map: dict[str, tuple[int, int]] = {
        normalize_path_key(item.path): (item.mtime_ns, item.file_size_bytes)
        for item in indexed_pictures
    }
    scanned_map: dict[str, tuple[int, int]] = {
        normalize_path_key(item.path): (item.mtime_ns, item.file_size_bytes)
        for item in scanned_files
    }

    added_files = sum(1 for key in scanned_map if key not in indexed_map)
    removed_files = sum(1 for key in indexed_map if key not in scanned_map)
    modified_files = sum(
        1
        for key, signature in scanned_map.items()
        if key in indexed_map and indexed_map[key] != signature
    )

    return ReferenceCheckResult(
        missing_folders=missing_folders,
        folders_changed=folders_changed,
        added_files=added_files,
        removed_files=removed_files,
        modified_files=modified_files,
    )
