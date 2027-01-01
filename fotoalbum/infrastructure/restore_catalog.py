"""Helpers rewriting a restored catalog copy before it becomes the live database."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Collection
from pathlib import Path

from fotoalbum.domain.errors import SyncCancelledError
from fotoalbum.domain.reference_check import normalize_path_key


def raise_if_cancelled(cancel_event: threading.Event | None) -> None:
    """Raise :class:`SyncCancelledError` once cancellation was requested."""
    if cancel_event is not None and cancel_event.is_set():
        raise SyncCancelledError("restore cancelled")


def resolve_restored_roots(
    staged_db: Path,
    raw_roots: object,
    pictures_dir: Path,
    restored_files: Collection[Path],
) -> list[tuple[Path, int]]:
    """Return restored source folders with their original subfolder setting.

    The setting is read from the catalog copy inside the archive, so backups
    created by earlier versions are supported as well. A folder whose restored
    pictures are located in subfolders always stays recursive; otherwise the next
    library update would drop those pictures from the catalog.
    """
    conn = sqlite3.connect(staged_db, timeout=30.0)
    try:
        rows = conn.execute("SELECT path, recursive FROM source_folders").fetchall()
    finally:
        conn.close()
    flags = {normalize_path_key(Path(str(path))): int(rec) for path, rec in rows}

    parents = {path.parent for path in restored_files}
    roots: list[tuple[Path, int]] = []
    for entry in raw_roots if isinstance(raw_roots, list) else []:
        if not isinstance(entry, dict) or not isinstance(entry.get("slug"), str):
            continue
        root = pictures_dir / entry["slug"]
        if not root.is_dir():
            continue
        original = entry.get("original_path")
        flag = (
            flags.get(normalize_path_key(Path(original)), 1)
            if isinstance(original, str)
            else 1
        )
        has_nested = any(p != root and p.is_relative_to(root) for p in parents)
        roots.append((root, 1 if flag or has_nested else 0))
    if not roots and pictures_dir.is_dir():
        roots.append((pictures_dir, 1))
    return roots


def remap_restored_catalog(
    staged_db: Path,
    restored_roots: list[tuple[Path, int]],
    path_map: dict[str, Path],
    cancel_event: threading.Event | None = None,
) -> tuple[int, int]:
    """Update picture paths in ``staged_db`` while preserving IDs and albums."""
    conn = sqlite3.connect(staged_db, timeout=30.0)
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("DELETE FROM source_folders")
        if restored_roots:
            conn.executemany(
                "INSERT INTO source_folders (path, recursive) VALUES (?, ?)",
                [(str(root), rec) for root, rec in restored_roots],
            )
        rows = conn.execute("SELECT id, path FROM pictures").fetchall()
        updates: list[tuple[str, int, int, int]] = []
        deletes: list[tuple[int,]] = []
        for row_id, raw_path in rows:
            raise_if_cancelled(cancel_event)
            new_path = path_map.get(normalize_path_key(Path(str(raw_path))))
            if new_path is not None and new_path.is_file():
                stat = new_path.stat()
                updates.append(
                    (str(new_path), stat.st_size, stat.st_mtime_ns, int(row_id))
                )
            else:
                deletes.append((int(row_id),))
        if updates:
            conn.executemany(
                "UPDATE pictures SET path = ?, file_size_bytes = ?, mtime_ns = ? "
                "WHERE id = ?",
                updates,
            )
        if deletes:
            conn.executemany("DELETE FROM pictures WHERE id = ?", deletes)
        conn.execute(
            "INSERT INTO app_settings (key, value) "
            "VALUES ('default_pictures_seeded', '1') "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value"
        )
        album_row = conn.execute("SELECT COUNT(*) FROM albums").fetchone()
        conn.commit()
        return (len(updates), int(album_row[0]) if album_row is not None else 0)
    finally:
        conn.close()
