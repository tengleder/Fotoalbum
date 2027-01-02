"""SQLite-backed persistence for lightweight UI preferences."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from fotoalbum.domain.slideshow_models import SlideshowOptions

from .sqlite_schema import SCHEMA_SQL

_KEY_FONT_SIZE = "font_size"
_KEY_LANGUAGE = "language"
_KEY_ACTIVE_ALBUM_ID = "active_album_id"
_KEY_ALLOW_PICTURE_DELETION = "allow_picture_deletion"
_KEY_DEFAULT_PICTURES_SEEDED = "default_pictures_seeded"
_KEY_SLIDESHOW_DYNAMIC = "slideshow_dynamic"
_KEY_SLIDESHOW_SHOW_DATE = "slideshow_show_date"


class SqliteSettingsStore:
    """Persist user-interface preferences in the ``app_settings`` table."""

    def __init__(self, db_path: Path) -> None:
        """Open or initialize the SQLite database storing UI settings."""
        self._db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as conn:
            conn.executescript(SCHEMA_SQL)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._db_path, timeout=30.0)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _get(self, key: str) -> str | None:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT value FROM app_settings WHERE key = ?", (key,)
            ).fetchone()
        return str(row[0]) if row is not None else None

    def _set(self, key: str, value: str) -> None:
        with self._connection() as conn:
            conn.execute(
                "INSERT INTO app_settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )

    def load_font_size(self) -> int | None:
        """Return persisted font size in points, or ``None`` if unset/invalid."""
        raw = self._get(_KEY_FONT_SIZE)
        if raw is None:
            return None
        try:
            return int(raw)
        except ValueError:
            return None

    def save_font_size(self, point_size: int) -> None:
        """Persist the selected UI font size in points."""
        self._set(_KEY_FONT_SIZE, str(point_size))

    def load_language(self) -> str | None:
        """Return persisted language code, or ``None`` if unset."""
        return self._get(_KEY_LANGUAGE)

    def save_language(self, language: str) -> None:
        """Persist the selected language code."""
        self._set(_KEY_LANGUAGE, language)

    def load_active_album_id(self) -> int | None:
        """Return persisted active default album ID, or ``None`` if unset."""
        raw = self._get(_KEY_ACTIVE_ALBUM_ID)
        if raw is None:
            return None
        try:
            return int(raw)
        except ValueError:
            return None

    def save_active_album_id(self, album_id: int | None) -> None:
        """Persist or clear the active default album ID."""
        if album_id is None:
            with self._connection() as conn:
                conn.execute(
                    "DELETE FROM app_settings WHERE key = ?",
                    (_KEY_ACTIVE_ALBUM_ID,),
                )
            return
        self._set(_KEY_ACTIVE_ALBUM_ID, str(album_id))

    def load_allow_picture_deletion(self) -> bool:
        """Return whether permanent picture deletion is enabled in the Viewer."""
        return self._get(_KEY_ALLOW_PICTURE_DELETION) == "1"

    def save_allow_picture_deletion(self, allowed: bool) -> None:
        """Persist whether permanent picture deletion is enabled in the Viewer."""
        self._set(_KEY_ALLOW_PICTURE_DELETION, "1" if allowed else "0")

    def load_default_pictures_seeded(self) -> bool:
        """Return whether the OS default Pictures folder was already seeded."""
        return self._get(_KEY_DEFAULT_PICTURES_SEEDED) == "1"

    def save_default_pictures_seeded(self, seeded: bool) -> None:
        """Record whether the OS default Pictures folder has been seeded."""
        self._set(_KEY_DEFAULT_PICTURES_SEEDED, "1" if seeded else "0")

    def load_slideshow_options(self) -> SlideshowOptions:
        """Return the saved display options of the slideshow."""
        return SlideshowOptions(
            dynamic=self._get(_KEY_SLIDESHOW_DYNAMIC) == "1",
            show_date=self._get(_KEY_SLIDESHOW_SHOW_DATE) == "1",
        )

    def save_slideshow_options(self, options: SlideshowOptions) -> None:
        """Persist the display options of the slideshow."""
        self._set(_KEY_SLIDESHOW_DYNAMIC, "1" if options.dynamic else "0")
        self._set(_KEY_SLIDESHOW_SHOW_DATE, "1" if options.show_date else "0")
