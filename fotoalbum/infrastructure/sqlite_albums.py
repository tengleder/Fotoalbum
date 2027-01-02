"""SQLite WAL repository for reference-only picture albums."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from fotoalbum.domain.errors import (
    AlbumNotFoundError,
    DuplicateAlbumNameError,
    InvalidAlbumNameError,
)
from fotoalbum.domain.folder_albums import album_sort_key
from fotoalbum.domain.models import Album, DateSource, PictureItem

from .sqlite_backup import backup_catalog_database
from .sqlite_schema import SCHEMA_SQL


def _normalize_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        raise InvalidAlbumNameError("album name must not be empty")
    return cleaned


class SqliteAlbumRepository:
    """Persist named albums and picture references inside ``catalog.sqlite3``."""

    def __init__(self, db_path: Path) -> None:
        """Open or initialize the SQLite database storing album tables."""
        self._db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as conn:
            conn.executescript(SCHEMA_SQL)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """Open a WAL connection with foreign keys enabled and always close it."""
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

    def list_albums(self) -> tuple[Album, ...]:
        """Return all albums in alphabetical order with current picture counts."""
        sql = """
            SELECT a.id, a.name, a.created_at, COUNT(ap.picture_id)
            FROM albums a
            LEFT JOIN album_pictures ap ON ap.album_id = a.id
            GROUP BY a.id
        """
        with self._connection() as conn:
            rows = conn.execute(sql).fetchall()
        albums = (
            Album(
                album_id=int(row[0]),
                name=str(row[1]),
                created_at=datetime.fromisoformat(str(row[2])),
                picture_count=int(row[3]),
            )
            for row in rows
        )
        return tuple(sorted(albums, key=lambda album: album_sort_key(album.name)))

    def create_album(self, name: str) -> Album:
        """Create and return a new named album."""
        cleaned = _normalize_name(name)
        created_at = datetime.now()
        try:
            with self._connection() as conn:
                cursor = conn.execute(
                    "INSERT INTO albums (name, created_at) VALUES (?, ?)",
                    (cleaned, created_at.isoformat()),
                )
                album_id = int(cursor.lastrowid or 0)
        except sqlite3.IntegrityError as error:
            raise DuplicateAlbumNameError(cleaned) from error
        return Album(
            album_id=album_id,
            name=cleaned,
            created_at=created_at,
            picture_count=0,
        )

    def rename_album(self, album_id: int, new_name: str) -> Album:
        """Rename an existing album and return its updated record."""
        cleaned = _normalize_name(new_name)
        try:
            with self._connection() as conn:
                cursor = conn.execute(
                    "UPDATE albums SET name = ? WHERE id = ?",
                    (cleaned, album_id),
                )
                if cursor.rowcount == 0:
                    raise AlbumNotFoundError(str(album_id))
                row = conn.execute(
                    """
                    SELECT a.id, a.name, a.created_at, COUNT(ap.picture_id)
                    FROM albums a
                    LEFT JOIN album_pictures ap ON ap.album_id = a.id
                    WHERE a.id = ?
                    GROUP BY a.id
                    """,
                    (album_id,),
                ).fetchone()
        except sqlite3.IntegrityError as error:
            raise DuplicateAlbumNameError(cleaned) from error
        if row is None:
            raise AlbumNotFoundError(str(album_id))
        return Album(
            album_id=int(row[0]),
            name=str(row[1]),
            created_at=datetime.fromisoformat(str(row[2])),
            picture_count=int(row[3]),
        )

    def delete_album(self, album_id: int) -> None:
        """Delete an album and its references without touching original files."""
        with self._connection() as conn:
            cursor = conn.execute("DELETE FROM albums WHERE id = ?", (album_id,))
            if cursor.rowcount == 0:
                raise AlbumNotFoundError(str(album_id))

    def delete_albums(self, album_ids: Sequence[int]) -> int:
        """Delete several albums in one transaction and return their number."""
        with self._connection() as conn:
            before = conn.execute("SELECT COUNT(*) FROM albums").fetchone()[0]
            conn.executemany(
                "DELETE FROM albums WHERE id = ?", [(item,) for item in album_ids]
            )
            after = conn.execute("SELECT COUNT(*) FROM albums").fetchone()[0]
        return int(before) - int(after)

    def load_album_members(self) -> dict[int, frozenset[int]]:
        """Return ``{album_id: picture_ids}`` of all albums that have pictures."""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT album_id, picture_id FROM album_pictures"
            ).fetchall()
        members: dict[int, set[int]] = {}
        for album_id, picture_id in rows:
            members.setdefault(int(album_id), set()).add(int(picture_id))
        return {album_id: frozenset(ids) for album_id, ids in members.items()}

    def create_backup(self) -> None:
        """Save a copy next to the automatic startup backups."""
        try:
            saved = backup_catalog_database(self._db_path)
        except sqlite3.Error as error:
            raise OSError(f"database backup failed: {error}") from error
        if saved is None:
            raise OSError("database backup failed: nothing to back up")

    def list_album_pictures(self, album_id: int) -> tuple[PictureItem, ...]:
        """Return all pictures referenced by ``album_id`` sorted newest-first."""
        sql = """
            SELECT p.id, p.path, p.file_name, p.file_size_bytes,
                   p.mtime_ns, p.taken_at, p.date_source
            FROM album_pictures ap
            JOIN pictures p ON p.id = ap.picture_id
            WHERE ap.album_id = ?
            ORDER BY p.taken_at DESC, p.path DESC
        """
        with self._connection() as conn:
            rows = conn.execute(sql, (album_id,)).fetchall()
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

    def list_album_picture_ids(self, album_id: int) -> frozenset[int]:
        """Return all picture IDs currently referenced by ``album_id``."""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT picture_id FROM album_pictures WHERE album_id = ?",
                (album_id,),
            ).fetchall()
        return frozenset(int(row[0]) for row in rows)

    def list_picture_album_names(self, picture_id: int) -> tuple[str, ...]:
        """Return alphabetically sorted names of albums containing a picture."""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT a.name FROM albums a "
                "JOIN album_pictures ap ON ap.album_id = a.id "
                "WHERE ap.picture_id = ? ORDER BY a.name COLLATE NOCASE",
                (picture_id,),
            ).fetchall()
        return tuple(str(row[0]) for row in rows)

    def add_picture_to_album(self, album_id: int, picture_id: int) -> bool:
        """Add a picture reference; return ``True`` if newly inserted."""
        with self._connection() as conn:
            cursor = conn.execute(
                "INSERT OR IGNORE INTO album_pictures "
                "(album_id, picture_id, added_at) VALUES (?, ?, ?)",
                (album_id, picture_id, datetime.now().isoformat()),
            )
        return cursor.rowcount > 0

    def add_pictures_to_album(self, album_id: int, picture_ids: Sequence[int]) -> int:
        """Bulk-link picture references in one transaction; return added count."""
        if not picture_ids:
            return 0
        now = datetime.now().isoformat()
        with self._connection() as conn:
            before = conn.total_changes
            conn.executemany(
                "INSERT OR IGNORE INTO album_pictures "
                "(album_id, picture_id, added_at) VALUES (?, ?, ?)",
                [(album_id, pic_id, now) for pic_id in picture_ids],
            )
            return conn.total_changes - before

    def remove_picture_from_album(self, album_id: int, picture_id: int) -> bool:
        """Remove a picture reference; return ``True`` if a row was deleted."""
        with self._connection() as conn:
            cursor = conn.execute(
                "DELETE FROM album_pictures WHERE album_id = ? AND picture_id = ?",
                (album_id, picture_id),
            )
        return cursor.rowcount > 0

    def remove_pictures_from_album(
        self, album_id: int, picture_ids: Sequence[int]
    ) -> int:
        """Bulk-remove picture references in one transaction; return deleted count."""
        if not picture_ids:
            return 0
        with self._connection() as conn:
            before = conn.total_changes
            conn.executemany(
                "DELETE FROM album_pictures WHERE album_id = ? AND picture_id = ?",
                [(album_id, pic_id) for pic_id in picture_ids],
            )
            return conn.total_changes - before
