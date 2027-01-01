"""Shared constants and path helpers for multi-part ``.tar`` backups."""

from __future__ import annotations

import contextlib
import os
import sqlite3
from collections.abc import Sequence
from pathlib import Path

from fotoalbum.domain.models import PictureItem
from fotoalbum.domain.reference_check import normalize_path_key

DEFAULT_MAX_PART_BYTES: int = int(3.5 * 1024**3)
BACKUP_FORMAT_VERSION: int = 1
MANIFEST_MEMBER: str = "manifest.json"
CATALOG_MEMBER: str = "database/catalog.sqlite3"
PICTURES_PREFIX: str = "pictures/"
TAR_HEADER_ALLOWANCE: int = 1024
_ILLEGAL_SLUG_CHARS = frozenset('<>:"/\\|?*')


def sanitize_slug(raw: str, fallback: str) -> str:
    """Convert a folder name into a safe cross-platform archive slug."""
    cleaned = "".join(
        "_" if (ch in _ILLEGAL_SLUG_CHARS or ord(ch) < 0x20) else ch
        for ch in raw.strip()
    ).rstrip(". ")
    return cleaned or fallback


def build_root_slugs(source_folders: tuple[Path, ...]) -> list[tuple[str, Path]]:
    """Assign deterministic numbered slugs to configured source folders."""
    roots: list[tuple[str, Path]] = []
    for idx, folder in enumerate(source_folders, start=1):
        name = sanitize_slug(folder.name or folder.anchor, f"folder{idx}")
        roots.append((f"{idx:02d}_{name}", folder))
    return roots


def _make_unique_arcname(arcname: str, used_keys: set[str]) -> str:
    candidate = arcname
    key = candidate.casefold()
    if key not in used_keys:
        used_keys.add(key)
        return candidate
    parent, name = arcname.rsplit("/", 1) if "/" in arcname else ("", arcname)
    p = Path(name)
    counter = 2
    while True:
        alt = f"{p.stem} ({counter}){p.suffix}"
        candidate = f"{parent}/{alt}" if parent else alt
        if candidate.casefold() not in used_keys:
            used_keys.add(candidate.casefold())
            return candidate
        counter += 1


def archive_path_for_picture(
    picture: PictureItem,
    roots: list[tuple[str, Path]],
    used_keys: set[str],
) -> str:
    """Map ``picture.path`` to a unique POSIX path inside ``pictures/``."""
    pic_key = normalize_path_key(picture.path)
    for slug, root in roots:
        root_key = normalize_path_key(root)
        try:
            common = os.path.commonpath([root_key, pic_key])
        except ValueError:
            continue
        if common == root_key:
            rel = os.path.relpath(pic_key, root_key)
            depth = len(Path(rel).parts)
            rel_posix = "/".join(picture.path.parts[-depth:])
            return _make_unique_arcname(
                f"{PICTURES_PREFIX}{slug}/{rel_posix}", used_keys
            )
    safe_name = Path(picture.file_name).name or "image"
    return _make_unique_arcname(f"{PICTURES_PREFIX}00_other/{safe_name}", used_keys)


def snapshot_catalog(data_dir: Path, snapshot_path: Path) -> bool:
    """Create a WAL-safe online snapshot of ``catalog.sqlite3`` if present."""
    source_db = data_dir / "catalog.sqlite3"
    if not source_db.is_file() or source_db.stat().st_size == 0:
        return False
    src: sqlite3.Connection | None = None
    dst: sqlite3.Connection | None = None
    try:
        src = sqlite3.connect(source_db, timeout=30.0)
        dst = sqlite3.connect(snapshot_path, timeout=30.0)
        src.backup(dst)
        return True
    finally:
        if dst is not None:
            dst.close()
        if src is not None:
            src.close()


def cleanup_files(paths: Sequence[Path]) -> None:
    """Best-effort delete temporary files ignoring OS errors."""
    for path in paths:
        with contextlib.suppress(OSError):
            path.unlink(missing_ok=True)


def part_tmp_path(archive_path: Path, part_num: int) -> Path:
    """Return temp path for backup part ``part_num`` (1-indexed)."""
    stem = (
        archive_path.stem
        if archive_path.suffix.lower() == ".tar"
        else archive_path.name
    )
    if part_num == 1:
        return archive_path.parent / f"{stem}.tar.tmp"
    return archive_path.parent / f"{stem}-part{part_num:03d}.tar.tmp"


def final_part_paths(archive_path: Path, part_count: int) -> list[Path]:
    """Return final ``.tar`` paths for a single- or multi-part backup."""
    stem = (
        archive_path.stem
        if archive_path.suffix.lower() == ".tar"
        else archive_path.name
    )
    if part_count == 1:
        return [archive_path.parent / f"{stem}.tar"]
    return [
        archive_path.parent / f"{stem}-part{i:03d}.tar"
        for i in range(1, part_count + 1)
    ]
