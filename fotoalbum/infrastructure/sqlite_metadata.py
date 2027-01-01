"""SQLite WAL repository storing non-destructive picture rotation and notes."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from fotoalbum.domain.metadata_models import PictureMetadata, normalize_rotation_deg

from .sqlite_schema import SCHEMA_SQL


class SqlitePictureMetadataRepository:
    """Persist display rotation angles and notes inside ``catalog.sqlite3``."""

    def __init__(self, db_path: Path) -> None:
        """Open or initialize the ``picture_metadata`` table in ``db_path``."""
        self._db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as conn:
            conn.executescript(SCHEMA_SQL)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """Open a WAL connection with foreign keys enabled and close it cleanly."""
        conn = sqlite3.connect(self._db_path, timeout=30.0)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def load_all_rotations(self) -> dict[int, int]:
        """Return ``{picture_id: rotation_deg}`` for all non-zero rotations."""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT picture_id, rotation_deg FROM picture_metadata "
                "WHERE rotation_deg != 0"
            ).fetchall()
        result: dict[int, int] = {}
        for pic_id, raw_deg in rows:
            deg = normalize_rotation_deg(int(raw_deg))
            if deg != 0:
                result[int(pic_id)] = deg
        return result

    def get_metadata(self, picture_id: int) -> PictureMetadata:
        """Return stored rotation and note for ``picture_id`` (defaults if unset)."""
        with self._connection() as conn:
            row = conn.execute(
                "SELECT rotation_deg, note FROM picture_metadata WHERE picture_id = ?",
                (picture_id,),
            ).fetchone()
        if row is None:
            return PictureMetadata(picture_id=picture_id)
        return PictureMetadata(
            picture_id=picture_id,
            rotation_deg=normalize_rotation_deg(int(row[0])),
            note=str(row[1]),
        )

    def set_rotation(self, picture_id: int, rotation_deg: int) -> int:
        """Persist normalized clockwise rotation while preserving any note."""
        normalized = normalize_rotation_deg(rotation_deg)
        with self._connection() as conn:
            row = conn.execute(
                "SELECT note FROM picture_metadata WHERE picture_id = ?",
                (picture_id,),
            ).fetchone()
            existing_note = str(row[0]) if row is not None else ""
            if normalized == 0 and existing_note == "":
                conn.execute(
                    "DELETE FROM picture_metadata WHERE picture_id = ?",
                    (picture_id,),
                )
            else:
                conn.execute(
                    "INSERT INTO picture_metadata (picture_id, rotation_deg, note) "
                    "VALUES (?, ?, ?) "
                    "ON CONFLICT(picture_id) DO UPDATE SET "
                    "rotation_deg = excluded.rotation_deg",
                    (picture_id, normalized, existing_note),
                )
        return normalized

    def set_note(self, picture_id: int, note: str) -> str:
        """Persist a free-text note while preserving any rotation."""
        cleaned = note.replace("\r\n", "\n")
        with self._connection() as conn:
            row = conn.execute(
                "SELECT rotation_deg FROM picture_metadata WHERE picture_id = ?",
                (picture_id,),
            ).fetchone()
            existing_rot = normalize_rotation_deg(int(row[0])) if row is not None else 0
            if existing_rot == 0 and cleaned == "":
                conn.execute(
                    "DELETE FROM picture_metadata WHERE picture_id = ?",
                    (picture_id,),
                )
            else:
                conn.execute(
                    "INSERT INTO picture_metadata (picture_id, rotation_deg, note) "
                    "VALUES (?, ?, ?) "
                    "ON CONFLICT(picture_id) DO UPDATE SET note = excluded.note",
                    (picture_id, existing_rot, cleaned),
                )
        return cleaned
