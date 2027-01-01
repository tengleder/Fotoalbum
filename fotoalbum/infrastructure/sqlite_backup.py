"""Automatic online backup helper for the SQLite catalog and album database."""

from __future__ import annotations

import contextlib
import sqlite3
from datetime import datetime
from pathlib import Path

DEFAULT_BACKUP_DIR_NAME: str = "backups"
DEFAULT_MAX_BACKUPS: int = 10
BACKUP_FILE_PREFIX: str = "catalog-backup-"
BACKUP_FILE_SUFFIX: str = ".sqlite3"
_TIMESTAMP_FORMAT: str = "%Y%m%d-%H%M%S"
_STAMP_LENGTH: int = 15


def _backup_sort_key(path: Path) -> tuple[str, int, str]:
    """Build a deterministic sort key ordering backups newest-first."""
    stem = path.name
    if stem.startswith(BACKUP_FILE_PREFIX):
        stem = stem[len(BACKUP_FILE_PREFIX) :]
    if stem.endswith(BACKUP_FILE_SUFFIX):
        stem = stem[: -len(BACKUP_FILE_SUFFIX)]

    base_timestamp = stem[:_STAMP_LENGTH]
    suffix = stem[_STAMP_LENGTH:]
    collision_index = 0
    if suffix.startswith("-"):
        with contextlib.suppress(ValueError):
            collision_index = int(suffix[1:])
    return (base_timestamp, collision_index, path.name)


def _unique_backup_path(target_dir: Path, timestamp: datetime) -> Path:
    """Return a non-existing backup file path for ``timestamp``."""
    stamp = timestamp.strftime(_TIMESTAMP_FORMAT)
    candidate = target_dir / f"{BACKUP_FILE_PREFIX}{stamp}{BACKUP_FILE_SUFFIX}"
    if not candidate.exists():
        return candidate

    counter = 1
    while True:
        candidate = (
            target_dir / f"{BACKUP_FILE_PREFIX}{stamp}-{counter}{BACKUP_FILE_SUFFIX}"
        )
        if not candidate.exists():
            return candidate
        counter += 1


def list_catalog_backups(backup_dir: Path) -> tuple[Path, ...]:
    """Return existing catalog backup files sorted newest-first."""
    if not backup_dir.is_dir():
        return ()
    pattern = f"{BACKUP_FILE_PREFIX}*{BACKUP_FILE_SUFFIX}"
    files = [entry for entry in backup_dir.glob(pattern) if entry.is_file()]
    files.sort(key=_backup_sort_key, reverse=True)
    return tuple(files)


def backup_catalog_database(
    db_path: Path,
    *,
    backup_dir: Path | None = None,
    max_backups: int = DEFAULT_MAX_BACKUPS,
    now: datetime | None = None,
) -> Path | None:
    """Create an atomic, WAL-safe snapshot of ``db_path`` and prune old copies.

    Uses SQLite's online backup API (``Connection.backup()``) so uncheckpointed
    WAL transactions are included in a self-contained single-file copy. Writes
    to a sibling ``.tmp`` file first and replaces the target only after both
    connections are closed (required on Windows to avoid file locks).

    Args:
        db_path: Path to ``catalog.sqlite3``.
        backup_dir: Destination directory. Defaults to ``db_path.parent / "backups"``.
        max_backups: Maximum number of newest backup files to retain (at least 1).
        now: Optional timestamp override for deterministic filenames in tests.

    Returns:
        Path to the newly created backup file, or ``None`` if ``db_path`` does
        not exist yet or is empty.
    """
    if not db_path.is_file() or db_path.stat().st_size == 0:
        return None

    target_dir = (
        backup_dir
        if backup_dir is not None
        else db_path.parent / DEFAULT_BACKUP_DIR_NAME
    )
    target_dir.mkdir(parents=True, exist_ok=True)

    target_path = _unique_backup_path(
        target_dir, now if now is not None else datetime.now()
    )
    temp_path = target_path.with_suffix(".sqlite3.tmp")

    src: sqlite3.Connection | None = None
    dst: sqlite3.Connection | None = None
    succeeded = False
    try:
        src = sqlite3.connect(db_path, timeout=30.0)
        dst = sqlite3.connect(temp_path, timeout=30.0)
        src.backup(dst)
        succeeded = True
    finally:
        if dst is not None:
            dst.close()
        if src is not None:
            src.close()
        if not succeeded:
            with contextlib.suppress(OSError):
                temp_path.unlink()

    temp_path.replace(target_path)

    keep = max(1, max_backups)
    for stale in list_catalog_backups(target_dir)[keep:]:
        with contextlib.suppress(OSError):
            stale.unlink()

    return target_path
