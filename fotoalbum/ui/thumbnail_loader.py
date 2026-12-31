"""LIFO multi-core thumbnail loader decoding QImage off the UI thread."""

from __future__ import annotations

import os
import threading
from collections import deque
from collections.abc import Sequence

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
from PySide6.QtGui import QImage

from fotoalbum.domain.models import PictureItem
from fotoalbum.domain.protocols import ThumbnailProvider

_MAX_HIGH_PENDING = 96


def make_thumbnail_key(picture: PictureItem) -> str:
    """Return a stable in-memory cache key for one picture revision."""
    return f"{picture.path}|{picture.mtime_ns}|{picture.file_size_bytes}"


class _LoaderSignals(QObject):
    ready = Signal(str, object)


class _WorkerRunnable(QRunnable):
    def __init__(self, loader: AsyncThumbnailLoader) -> None:
        super().__init__()
        self._loader = loader

    def run(self) -> None:
        self._loader._run_worker_loop()


class AsyncThumbnailLoader(QObject):
    """Prioritize visible thumbnails (LIFO) and decode JPEGs on worker threads."""

    thumbnail_ready = Signal(str, object)

    def __init__(
        self,
        provider: ThumbnailProvider,
        *,
        max_threads: int | None = None,
        parent: QObject | None = None,
    ) -> None:
        """Create a dedicated multi-core thread pool sized to logical CPU cores."""
        super().__init__(parent)
        self._provider = provider
        self._pool = QThreadPool(self)
        workers = max(
            1, max_threads if max_threads is not None else os.cpu_count() or 1
        )
        self._pool.setMaxThreadCount(workers)
        self._signals = _LoaderSignals()
        self._signals.ready.connect(self._on_ready)
        self._lock = threading.Lock()
        self._high_queue: deque[tuple[str, PictureItem]] = deque()
        self._bg_queue: deque[tuple[str, PictureItem]] = deque()
        self._queued_keys: set[str] = set()
        self._in_flight: set[str] = set()
        self._failed_keys: set[str] = set()
        self._active_workers = 0
        self._shutting_down = False

    @property
    def worker_count(self) -> int:
        """Return the maximum number of concurrent thumbnail worker threads."""
        return self._pool.maxThreadCount()

    def request(self, picture: PictureItem) -> None:
        """Push ``picture`` onto the LIFO high-priority visible queue."""
        key = make_thumbnail_key(picture)
        with self._lock:
            if (
                self._shutting_down
                or key in self._in_flight
                or key in self._failed_keys
            ):
                return
            if key not in self._queued_keys:
                if len(self._high_queue) >= _MAX_HIGH_PENDING:
                    stale_key, _ = self._high_queue.popleft()
                    self._queued_keys.discard(stale_key)
                self._high_queue.append((key, picture))
                self._queued_keys.add(key)
            self._schedule_locked()

    def prefetch(self, pictures: Sequence[PictureItem]) -> None:
        """Queue surrounding viewport pictures at high priority."""
        for picture in reversed(pictures):
            self.request(picture)

    def start_background_prewarm(self, pictures: Sequence[PictureItem]) -> None:
        """Queue all pictures for low-priority idle thumbnail generation."""
        with self._lock:
            if self._shutting_down:
                return
            self._bg_queue.clear()
            for picture in pictures:
                key = make_thumbnail_key(picture)
                if key not in self._in_flight and key not in self._failed_keys:
                    self._bg_queue.append((key, picture))
            self._schedule_locked()

    def clear_pending(self) -> None:
        """Drop stale queued high-priority items after a large timeline jump."""
        with self._lock:
            for key, _ in self._high_queue:
                self._queued_keys.discard(key)
            self._high_queue.clear()

    def _schedule_locked(self) -> None:
        needed = self._pool.maxThreadCount() - self._active_workers
        pending = len(self._high_queue) + len(self._bg_queue)
        to_start = min(needed, pending)
        for _ in range(to_start):
            self._active_workers += 1
            self._pool.start(_WorkerRunnable(self))

    def _pop_next(self) -> tuple[str, PictureItem, bool] | None:
        with self._lock:
            if self._shutting_down:
                self._active_workers -= 1
                return None
            if self._high_queue:
                key, picture = self._high_queue.pop()
                self._queued_keys.discard(key)
                self._in_flight.add(key)
                return key, picture, True
            while self._bg_queue:
                key, picture = self._bg_queue.popleft()
                if key in self._in_flight or key in self._failed_keys:
                    continue
                self._in_flight.add(key)
                return key, picture, False
            self._active_workers -= 1
            return None

    def _run_worker_loop(self) -> None:
        while True:
            item = self._pop_next()
            if item is None:
                return
            key, picture, is_high = item
            thumb_bytes = self._provider.get_or_create_thumbnail_bytes(picture)
            image: QImage | None = None
            if thumb_bytes is not None:
                loaded = QImage.fromData(thumb_bytes)
                if not loaded.isNull():
                    image = loaded
            with self._lock:
                self._in_flight.discard(key)
                if image is None:
                    self._failed_keys.add(key)
            if is_high or image is not None:
                self._signals.ready.emit(key, image)

    def _on_ready(self, key: str, image: object) -> None:
        if isinstance(image, QImage) and not image.isNull():
            self.thumbnail_ready.emit(key, image)
        else:
            self.thumbnail_ready.emit(key, None)

    def wait_for_done(self, timeout_ms: int = 5000) -> bool:
        """Wait for active thumbnail worker loops to exit."""
        return self._pool.waitForDone(timeout_ms)

    def shutdown(self, timeout_ms: int = 5000) -> None:
        """Stop accepting work, clear queues, and wait for workers to finish."""
        with self._lock:
            self._shutting_down = True
            self._high_queue.clear()
            self._bg_queue.clear()
            self._queued_keys.clear()
        self._pool.waitForDone(timeout_ms)
        self._provider.close()
