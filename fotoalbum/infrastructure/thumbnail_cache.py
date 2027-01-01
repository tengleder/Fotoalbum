"""Packed SQLite WAL BLOB thumbnail cache replacing loose NTFS files."""

from __future__ import annotations

import contextlib
import hashlib
import io
import sqlite3
import threading
import time
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image

from fotoalbum.domain.cloud_files import is_cloud_only_file
from fotoalbum.domain.models import PictureItem
from fotoalbum.domain.protocols import ProgressCallback

from .concurrency import detect_worker_count
from .heif_support import IMAGE_DECODE_ERRORS

_EXIF_ORIENTATION_TAG = 0x0112
_TRANSPOSE_MAP: dict[int, tuple[Image.Transpose, ...]] = {
    2: (Image.Transpose.FLIP_LEFT_RIGHT,),
    3: (Image.Transpose.ROTATE_180,),
    4: (Image.Transpose.FLIP_TOP_BOTTOM,),
    5: (Image.Transpose.FLIP_LEFT_RIGHT, Image.Transpose.ROTATE_90),
    6: (Image.Transpose.ROTATE_270,),
    7: (Image.Transpose.FLIP_LEFT_RIGHT, Image.Transpose.ROTATE_270),
    8: (Image.Transpose.ROTATE_90,),
}
_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS thumbnails (
    cache_key TEXT PRIMARY KEY,
    data BLOB NOT NULL,
    updated_at INTEGER NOT NULL
);
"""


def _apply_orientation(image: Image.Image, orientation: int) -> Image.Image:
    result = image
    for operation in _TRANSPOSE_MAP.get(orientation, ()):
        result = result.transpose(operation)
    return result


class SqliteThumbnailCache:
    """Store 4:3-bounded JPEG preview BLOBs inside one SQLite WAL database."""

    def __init__(
        self,
        db_path: Path,
        *,
        max_width: int = 480,
        max_height: int = 360,
        jpeg_quality: int = 80,
    ) -> None:
        """Open or initialize the packed SQLite thumbnail database."""
        self._db_path = db_path
        self._max_width = max_width
        self._max_height = max_height
        self._jpeg_quality = jpeg_quality
        self._local = threading.local()
        self._conn_lock = threading.Lock()
        self._write_lock = threading.Lock()
        self._connections: set[sqlite3.Connection] = set()
        self._stop_event = threading.Event()
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._write_lock:
            conn = self._get_connection()
            conn.executescript(_SCHEMA_SQL)
            conn.commit()

    def _get_connection(self) -> sqlite3.Connection:
        conn: sqlite3.Connection | None = getattr(self._local, "conn", None)
        if conn is not None:
            return conn
        conn = sqlite3.connect(
            self._db_path,
            timeout=30.0,
            check_same_thread=False,
        )
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA wal_autocheckpoint=200")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA cache_size=-32000")
        conn.execute("PRAGMA temp_store=MEMORY")
        self._local.conn = conn
        with self._conn_lock:
            self._connections.add(conn)
        return conn

    def _cache_key(self, picture: PictureItem) -> str:
        raw = (
            f"{picture.path}|{picture.mtime_ns}|{picture.file_size_bytes}|"
            f"{self._max_width}x{self._max_height}"
        )
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()

    def get_cached_thumbnail_bytes(self, picture: PictureItem) -> bytes | None:
        """Return cached JPEG bytes from SQLite without generating a thumbnail."""
        key = self._cache_key(picture)
        row = (
            self._get_connection()
            .execute("SELECT data FROM thumbnails WHERE cache_key = ?", (key,))
            .fetchone()
        )
        return bytes(row[0]) if row is not None else None

    def _encode_thumbnail(self, picture: PictureItem) -> bytes | None:
        if is_cloud_only_file(picture.path):
            return None
        try:
            with Image.open(picture.path) as image:
                orientation = int(image.getexif().get(_EXIF_ORIENTATION_TAG, 1))
                if hasattr(image, "draft"):
                    image.draft("RGB", (self._max_width, self._max_height))
                # Shrink before rotating to avoid transposing full 12+ MP bitmaps.
                image.thumbnail(
                    (self._max_width, self._max_height),
                    Image.Resampling.BILINEAR,
                )
                small = _apply_orientation(image, orientation)
                if small.mode != "RGB":
                    small = small.convert("RGB")
                buffer = io.BytesIO()
                small.save(
                    buffer,
                    format="JPEG",
                    quality=self._jpeg_quality,
                    optimize=False,
                )
                return buffer.getvalue()
        except IMAGE_DECODE_ERRORS:
            return None

    def request_stop(self) -> None:
        """Signal in-flight workers to abort encoding and DB writes immediately."""
        self._stop_event.set()

    def get_or_create_thumbnail_bytes(self, picture: PictureItem) -> bytes | None:
        """Return cached JPEG bytes, encoding into memory and storing if missing."""
        if self._stop_event.is_set():
            return None
        cached = self.get_cached_thumbnail_bytes(picture)
        if cached is not None:
            return cached
        if self._stop_event.is_set():
            return None
        data = self._encode_thumbnail(picture)
        if data is None or self._stop_event.is_set():
            return None
        key = self._cache_key(picture)
        now = int(time.time())
        with self._write_lock:
            if self._stop_event.is_set():
                return None
            conn = self._get_connection()
            conn.execute(
                "INSERT OR REPLACE INTO thumbnails (cache_key, data, updated_at) "
                "VALUES (?, ?, ?)",
                (key, data, now),
            )
            conn.commit()
        return data

    def prewarm_thumbnails(
        self,
        pictures: tuple[PictureItem, ...],
        *,
        max_workers: int | None = None,
        progress_callback: ProgressCallback | None = None,
    ) -> int:
        """Generate missing thumbnail BLOBs concurrently within the 80% CPU budget."""
        total = len(pictures)
        if total == 0:
            return 0
        workers = min(total, detect_worker_count(max_workers))
        ready_count = 0
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [
                executor.submit(self.get_or_create_thumbnail_bytes, picture)
                for picture in pictures
            ]
            for done, future in enumerate(as_completed(futures), start=1):
                if future.result() is not None:
                    ready_count += 1
                if progress_callback is not None:
                    progress_callback(done, total)
        return ready_count

    def count_cached(self) -> int:
        """Return the total number of thumbnail BLOBs stored in SQLite."""
        row = (
            self._get_connection().execute("SELECT COUNT(*) FROM thumbnails").fetchone()
        )
        return int(row[0]) if row is not None else 0

    def delete_thumbnails(self, pictures: Sequence[PictureItem]) -> int:
        """Delete cached thumbnail BLOB rows for ``pictures``."""
        if not pictures:
            return 0
        keys = [(self._cache_key(picture),) for picture in pictures]
        deleted = 0
        with self._write_lock:
            conn = self._get_connection()
            for (key,) in keys:
                cursor = conn.execute(
                    "DELETE FROM thumbnails WHERE cache_key = ?", (key,)
                )
                deleted += cursor.rowcount
            conn.commit()
        return deleted

    def close(self) -> None:
        """Close every thread-local SQLite connection cleanly."""
        with self._conn_lock:
            connections = list(self._connections)
            self._connections.clear()
        self._local = threading.local()
        for conn in connections:
            with contextlib.suppress(sqlite3.Error):
                conn.close()
