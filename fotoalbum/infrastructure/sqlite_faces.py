"""SQLite WAL repository storing face detection counts and box sizes."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from fotoalbum.domain.face_models import DetectedFace, FaceFilterCriteria
from fotoalbum.domain.models import DateSource, PictureItem

from .sqlite_schema import SCHEMA_SQL


class SqliteFaceRepository:
    """Persist per-picture face bounding boxes inside ``catalog.sqlite3``."""

    def __init__(self, db_path: Path) -> None:
        """Open or initialize face-detection tables in ``db_path``."""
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

    def load_scanned_mtimes(self) -> dict[int, int]:
        """Return ``{picture_id: mtime_ns}`` for all previously scanned photos."""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT picture_id, mtime_ns FROM picture_face_scans"
            ).fetchall()
        return {int(row[0]): int(row[1]) for row in rows}

    def save_scan_batch(
        self,
        records: Sequence[tuple[int, int, tuple[DetectedFace, ...]]],
    ) -> None:
        """Upsert scan timestamps and replace face boxes in one transaction."""
        if not records:
            return
        with self._connection() as conn:
            conn.executemany(
                "DELETE FROM picture_faces WHERE picture_id = ?",
                [(pic_id,) for pic_id, _mtime, _faces in records],
            )
            face_rows: list[tuple[int, float, float, float, float]] = []
            scan_rows: list[tuple[int, int]] = []
            for pic_id, mtime_ns, faces in records:
                scan_rows.append((pic_id, mtime_ns))
                for face in faces:
                    face_rows.append(
                        (
                            pic_id,
                            face.confidence,
                            face.rel_width,
                            face.rel_height,
                            face.rel_area,
                        )
                    )
            if face_rows:
                conn.executemany(
                    "INSERT INTO picture_faces "
                    "(picture_id, confidence, rel_width, rel_height, rel_area) "
                    "VALUES (?, ?, ?, ?, ?)",
                    face_rows,
                )
            conn.executemany(
                "INSERT INTO picture_face_scans (picture_id, mtime_ns) "
                "VALUES (?, ?) "
                "ON CONFLICT(picture_id) DO UPDATE SET mtime_ns = excluded.mtime_ns",
                scan_rows,
            )

    def count_scanned_pictures(self) -> int:
        """Return how many pictures currently have saved face-scan metadata."""
        with self._connection() as conn:
            row = conn.execute("SELECT COUNT(*) FROM picture_face_scans").fetchone()
        return int(row[0]) if row is not None else 0

    def query_matching_pictures(
        self,
        criteria: FaceFilterCriteria,
    ) -> tuple[PictureItem, ...]:
        """Return indexed pictures matching ``criteria`` sorted newest-first."""
        params: list[object] = []
        album_join = ""
        if criteria.album_id is not None:
            album_join = (
                "JOIN album_pictures ap ON ap.picture_id = p.id AND ap.album_id = ?"
            )
            params.append(criteria.album_id)
        params.extend([criteria.min_confidence, criteria.min_rel_width])
        having_sql = "HAVING COUNT(f.id) >= 1"
        if criteria.max_faces > 0:
            having_sql += " AND COUNT(f.id) <= ?"
            params.append(criteria.max_faces)

        sql = f"""
            SELECT p.id, p.path, p.file_name, p.file_size_bytes,
                   p.mtime_ns, p.taken_at, p.date_source
            FROM pictures p
            {album_join}
            JOIN picture_faces f ON f.picture_id = p.id
            WHERE f.confidence >= ? AND f.rel_width >= ?
            GROUP BY p.id
            {having_sql}
            ORDER BY p.taken_at DESC, p.path DESC
        """
        with self._connection() as conn:
            rows = conn.execute(sql, params).fetchall()
        return tuple(
            PictureItem(
                picture_id=int(row[0]),
                path=Path(str(row[1])),
                file_name=str(row[2]),
                file_size_bytes=int(row[3]),
                mtime_ns=int(row[4]),
                taken_at=datetime.fromisoformat(str(row[5])),
                date_source=DateSource(str(row[6])),
            )
            for row in rows
        )
