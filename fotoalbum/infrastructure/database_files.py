"""All-or-nothing replacement of the SQLite files in one database folder."""

from __future__ import annotations

import contextlib
import sqlite3
from collections.abc import Iterator
from pathlib import Path

CATALOG_FILE_NAMES: tuple[str, ...] = (
    "catalog.sqlite3",
    "catalog.sqlite3-wal",
    "catalog.sqlite3-shm",
)
THUMBNAIL_FILE_NAMES: tuple[str, ...] = (
    "thumbnails.sqlite3",
    "thumbnails.sqlite3-wal",
    "thumbnails.sqlite3-shm",
)
DATABASE_FILE_NAMES: tuple[str, ...] = CATALOG_FILE_NAMES + THUMBNAIL_FILE_NAMES
SET_ASIDE_SUFFIX: str = ".replaced"


def _set_aside_path(data_dir: Path, name: str) -> Path:
    return data_dir / f"{name}{SET_ASIDE_SUFFIX}"


def _move_back(data_dir: Path) -> None:
    """Return set-aside files, the main catalog last to mark completion."""
    for name in reversed(DATABASE_FILE_NAMES):
        source = _set_aside_path(data_dir, name)
        if source.exists():
            with contextlib.suppress(OSError):
                source.replace(data_dir / name)


def _delete_set_aside(data_dir: Path) -> None:
    for name in DATABASE_FILE_NAMES:
        with contextlib.suppress(OSError):
            _set_aside_path(data_dir, name).unlink(missing_ok=True)


def recover_interrupted_replacement(data_dir: Path) -> None:
    """Finish a replacement that was interrupted, for example by a power cut."""
    if (data_dir / CATALOG_FILE_NAMES[0]).exists():
        _delete_set_aside(data_dir)
    else:
        _move_back(data_dir)


@contextlib.contextmanager
def replacing_database_files(data_dir: Path) -> Iterator[None]:
    """Move all database files aside while the caller creates their successors.

    On Windows a file opened by another program cannot be renamed. Such a lock is
    therefore detected before anything is lost. If moving or the caller's code
    fails, the previous files are put back; otherwise they are deleted.

    Args:
        data_dir: Folder containing the catalog and thumbnail databases.

    Raises:
        OSError: If the files could not be replaced; the old ones remain active.
    """
    recover_interrupted_replacement(data_dir)
    moved_all = False
    try:
        for name in DATABASE_FILE_NAMES:
            source = data_dir / name
            if source.exists():
                source.replace(_set_aside_path(data_dir, name))
        moved_all = True
        yield
    except BaseException as error:
        if moved_all:
            for name in DATABASE_FILE_NAMES:
                with contextlib.suppress(OSError):
                    (data_dir / name).unlink(missing_ok=True)
        _move_back(data_dir)
        if isinstance(error, sqlite3.Error):
            raise OSError(f"database replacement failed: {error}") from error
        raise
    _delete_set_aside(data_dir)
