"""One-time refresh of HEIC pictures indexed before they could be decoded."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from .heif_support import HEIF_AVAILABLE

_MARKER_KEY = "heif_entries_refreshed"
_OUTDATED_MTIME = -1
_HEIF_FILTER = "(lower(path) LIKE '%.heic' OR lower(path) LIKE '%.heif')"


def refresh_heif_entries_once(db_path: Path) -> int:
    """Mark known HEIC pictures as modified and return how many there are.

    Earlier versions stored the file date instead of the capture date and an empty
    face-scan result. Resetting ``mtime_ns`` makes the regular change detection
    offer an update, which re-reads these files while keeping their IDs and thus
    their albums, notes, and rotations.
    """
    if not HEIF_AVAILABLE:
        return 0
    with closing(sqlite3.connect(db_path, timeout=30.0)) as conn, conn:
        if conn.execute(
            "SELECT 1 FROM app_settings WHERE key = ?", (_MARKER_KEY,)
        ).fetchone():
            return 0
        conn.execute(
            "DELETE FROM picture_face_scans WHERE picture_id IN "
            f"(SELECT id FROM pictures WHERE {_HEIF_FILTER})"
        )
        count = conn.execute(
            f"UPDATE pictures SET mtime_ns = ? WHERE {_HEIF_FILTER}",
            (_OUTDATED_MTIME,),
        ).rowcount
        conn.execute(
            "INSERT INTO app_settings (key, value) VALUES (?, '1')", (_MARKER_KEY,)
        )
    return count
