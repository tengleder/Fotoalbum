"""SQLite picture catalog with incremental sync and Step 2 album schema."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

from fotoalbum.domain.errors import SyncCancelledError
from fotoalbum.domain.models import DateRange, DateSource, PictureItem
from fotoalbum.domain.protocols import ProgressCallback, ScannedFile

from .exif_reader import resolve_dates_in_parallel
from .sqlite_schema import SCHEMA_SQL

_DELETE_BLOCK_SIZE = 500
_PictureRow = tuple[int, str, str, int, int, str, str]


def _to_picture(row: _PictureRow) -> PictureItem:
    return PictureItem(
        picture_id=row[0],
        path=Path(row[1]),
        file_name=row[2],
        file_size_bytes=row[3],
        mtime_ns=row[4],
        taken_at=datetime.fromisoformat(row[5]),
        date_source=DateSource(row[6]),
    )


def _delete_paths(
    conn: sqlite3.Connection,
    paths: list[tuple[str]],
    cancel_event: threading.Event | None,
) -> None:
    """Delete pictures in blocks, so that the whole update can be cancelled."""
    for start in range(0, len(paths), _DELETE_BLOCK_SIZE):
        if cancel_event is not None and cancel_event.is_set():
            raise SyncCancelledError("sync cancelled")
        conn.executemany(
            "DELETE FROM pictures WHERE path = ?",
            paths[start : start + _DELETE_BLOCK_SIZE],
        )


class SqlitePictureCatalog:
    """Persist indexed picture metadata and folder selections in SQLite WAL."""

    def __init__(self, db_path: Path, *, max_workers: int | None = None) -> None:
        """Create or open the SQLite catalog database at ``db_path``."""
        self._db_path = db_path
        self._max_workers = max_workers
        self._known_pictures: tuple[list[_PictureRow], tuple[PictureItem, ...]] = (
            [],
            (),
        )
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as conn:
            conn.executescript(SCHEMA_SQL)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """Open a WAL connection, commit on success, and always close it."""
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

    def load_folders(self) -> tuple[Path, ...]:
        """Return persisted source folders in insertion order."""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT path FROM source_folders ORDER BY rowid ASC"
            ).fetchall()
        return tuple(Path(str(row[0])) for row in rows)

    def load_recursive(self) -> bool:
        """Return whether subfolders are scanned (``True`` without folders)."""
        with self._connection() as conn:
            row = conn.execute("SELECT MAX(recursive) FROM source_folders").fetchone()
        return row is None or row[0] is None or bool(row[0])

    def save_folders(
        self,
        folders: tuple[Path, ...],
        *,
        recursive: bool = True,
    ) -> None:
        """Replace stored source folders inside a single transaction."""
        flag = 1 if recursive else 0
        with self._connection() as conn:
            conn.execute("DELETE FROM source_folders")
            conn.executemany(
                "INSERT INTO source_folders (path, recursive) VALUES (?, ?)",
                [(str(folder), flag) for folder in folders],
            )

    def sync_scanned_files(
        self,
        scanned: tuple[ScannedFile, ...],
        *,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> int:
        """Incrementally index new/changed files across CPU cores."""
        with self._connection() as conn:
            existing: dict[str, tuple[int, int]] = {
                str(row[0]): (int(row[1]), int(row[2]))
                for row in conn.execute(
                    "SELECT path, mtime_ns, file_size_bytes FROM pictures"
                ).fetchall()
            }

            scanned_paths = {str(item.path) for item in scanned}
            to_index = tuple(
                item
                for item in scanned
                if existing.get(str(item.path)) != (item.mtime_ns, item.file_size_bytes)
            )
            removed = [(path,) for path in existing if path not in scanned_paths]

            resolved = resolve_dates_in_parallel(
                to_index,
                max_workers=self._max_workers,
                progress_callback=progress_callback,
                cancel_event=cancel_event,
            )
            if cancel_event is not None and cancel_event.is_set():
                raise SyncCancelledError("sync cancelled")
            rows_to_upsert = [
                (
                    str(item.path),
                    item.path.name,
                    item.file_size_bytes,
                    item.mtime_ns,
                    taken_at.isoformat(),
                    source.value,
                )
                for item, taken_at, source in resolved
            ]

            if rows_to_upsert:
                conn.executemany(
                    """
                    INSERT INTO pictures (
                        path, file_name, file_size_bytes, mtime_ns,
                        taken_at, date_source
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(path) DO UPDATE SET
                        file_name = excluded.file_name,
                        file_size_bytes = excluded.file_size_bytes,
                        mtime_ns = excluded.mtime_ns,
                        taken_at = excluded.taken_at,
                        date_source = excluded.date_source
                    """,
                    rows_to_upsert,
                )
            if removed:
                _delete_paths(conn, removed, cancel_event)

            if not to_index and progress_callback is not None:
                progress_callback(len(scanned), len(scanned))

        return len(rows_to_upsert)

    def query_pictures(
        self,
        date_range: DateRange | None = None,
    ) -> tuple[PictureItem, ...]:
        """Return pictures sorted chronologically, optionally date-filtered."""
        clauses: list[str] = []
        params: list[str] = []
        if date_range is not None:
            if date_range.start is not None:
                clauses.append("taken_at >= ?")
                params.append(f"{date_range.start.isoformat()}T00:00:00")
            if date_range.end is not None:
                clauses.append("taken_at <= ?")
                params.append(f"{date_range.end.isoformat()}T23:59:59.999999")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = (
            "SELECT id, path, file_name, file_size_bytes, mtime_ns, "
            f"taken_at, date_source FROM pictures {where_sql} "
            "ORDER BY taken_at DESC, path DESC"
        )
        with self._connection() as conn:
            rows = conn.execute(sql, params).fetchall()

        return self._to_pictures(rows, is_complete=not clauses)

    def _to_pictures(
        self, rows: list[_PictureRow], *, is_complete: bool
    ) -> tuple[PictureItem, ...]:
        """Convert ``rows``, reusing the objects of all unchanged pictures.

        Creating tens of thousands of objects takes much longer than reading the
        rows. An identical result returns the same tuple, so that callers can keep
        what they derived from it.
        """
        known_rows, known = self._known_pictures
        if rows == known_rows:
            return known
        reusable = dict(zip(known_rows, known, strict=True))
        pictures = tuple(reusable.get(row) or _to_picture(row) for row in rows)
        if is_complete:
            self._known_pictures = (rows, pictures)
        return pictures

    def get_date_bounds(self) -> tuple[date | None, date | None]:
        """Return ``(earliest_date, latest_date)`` across all indexed pictures."""
        with self._connection() as conn:
            row = conn.execute(
                "SELECT MIN(taken_at), MAX(taken_at) FROM pictures"
            ).fetchone()
        if row is None or row[0] is None or row[1] is None:
            return (None, None)
        return (
            datetime.fromisoformat(str(row[0])).date(),
            datetime.fromisoformat(str(row[1])).date(),
        )

    def count_pictures(self) -> int:
        """Return total indexed pictures across the whole catalog."""
        with self._connection() as conn:
            row = conn.execute("SELECT COUNT(*) FROM pictures").fetchone()
        return int(row[0]) if row is not None else 0

    def delete_pictures(self, picture_ids: Sequence[int]) -> int:
        """Delete picture rows by ID, cascading to albums, faces, and metadata."""
        unique_ids = tuple(dict.fromkeys(picture_ids))
        if not unique_ids:
            return 0
        deleted = 0
        with self._connection() as conn:
            for picture_id in unique_ids:
                cursor = conn.execute(
                    "DELETE FROM pictures WHERE id = ?", (picture_id,)
                )
                deleted += cursor.rowcount
        return deleted
