"""One-time refreshes of pictures indexed by earlier, less capable versions."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from .heif_support import HEIF_AVAILABLE

_OUTDATED_MTIME = -1
_HEIF_MARKER = "heif_entries_refreshed"
_HEIF_FILTER = "(lower(path) LIKE '%.heic' OR lower(path) LIKE '%.heif')"
_DATES_MARKER = "file_dates_rechecked"
_DATES_FILTER = "date_source = 'file_mtime'"


def _mark_outdated_once(
    db_path: Path, marker: str, row_filter: str, *, rescan_faces: bool
) -> int:
    """Let change detection offer re-reading the matching pictures once.

    Resetting ``mtime_ns`` makes them count as modified. The update keeps their
    IDs and thus their albums, notes, and rotations.
    """
    with closing(sqlite3.connect(db_path, timeout=30.0)) as conn, conn:
        if conn.execute(
            "SELECT 1 FROM app_settings WHERE key = ?", (marker,)
        ).fetchone():
            return 0
        if rescan_faces:
            conn.execute(
                "DELETE FROM picture_face_scans WHERE picture_id IN "
                f"(SELECT id FROM pictures WHERE {row_filter})"
            )
        count = conn.execute(
            f"UPDATE pictures SET mtime_ns = ? WHERE {row_filter}", (_OUTDATED_MTIME,)
        ).rowcount
        conn.execute("INSERT INTO app_settings (key, value) VALUES (?, '1')", (marker,))
    return count


def refresh_heif_entries_once(db_path: Path) -> int:
    """Re-read HEIC pictures that versions before 2.14.0 could not decode."""
    if not HEIF_AVAILABLE:
        return 0
    return _mark_outdated_once(db_path, _HEIF_MARKER, _HEIF_FILTER, rescan_faces=True)


def recheck_file_dates_once(db_path: Path) -> int:
    """Re-read pictures dated by file, as versions before 2.14.1 missed some dates."""
    return _mark_outdated_once(
        db_path, _DATES_MARKER, _DATES_FILTER, rescan_faces=False
    )
