"""LIFO multi-core thumbnail loader decoding QImage off the UI thread."""

from __future__ import annotations

import threading
from collections import deque
from collections.abc import Sequence

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
from PySide6.QtGui import QImage

from fotoalbum.domain.concurrency import compute_background_worker_count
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
        """Create a dedicated multi-core thread pool within the 80% CPU budget."""
        super().__init__(parent)
        self._provider = provider
        self._pool = QThreadPool(self)
        workers = (
            max(1, max_threads)
            if max_threads is not None
            else compute_background_worker_count()
        )
        self._pool.setMaxThreadCount(workers)
        self._signals = _LoaderSignals()
        self._signals.ready.connect(self._on_ready)
        self._lock = threading.Lock()
        self._high_queue: deque[tuple[str, PictureItem]] = deque()
        self._bg_queue: deque[PictureItem] = deque()
        self._bg_source: Sequence[PictureItem] = ()
        self._bg_suspended: tuple[Sequence[PictureItem], deque[PictureItem]] = (
            (),
            deque(),
        )
        self._queued_keys: set[str] = set()
        self._in_flight: set[str] = set()
        self._failed_keys: set[str] = set()
        self._active_workers = 0
        self._max_bg_workers = max(1, min(4, workers // 4))
        self._active_bg_workers = 0
        self._bg_paused = False
        self._shutting_down = False
        self._provider_closed = False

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
        """Queue all pictures for low-priority idle thumbnail generation.

        Returning from an album to the same ``pictures`` continues the earlier work
        instead of checking the whole library again.
        """
        with self._lock:
            if self._shutting_down:
                return
            if pictures is not self._bg_source:
                suspended_source, suspended_queue = self._bg_suspended
                if len(self._bg_source) >= len(suspended_source):
                    self._bg_suspended = (self._bg_source, self._bg_queue)
                # Keys are created by the workers, so that the GUI is not blocked.
                self._bg_queue = (
                    suspended_queue if pictures is suspended_source else deque(pictures)
                )
                self._bg_source = pictures
            self._schedule_locked()

    def set_background_paused(self, paused: bool) -> None:
        """Pause or resume background thumbnail pre-warming."""
        with self._lock:
            self._bg_paused = paused
            if not paused and self._bg_queue:
                self._schedule_locked()

    def clear_pending(self) -> None:
        """Drop stale queued high-priority items after a large timeline jump."""
        with self._lock:
            for key, _ in self._high_queue:
                self._queued_keys.discard(key)
            self._high_queue.clear()

    def _schedule_locked(self) -> None:
        if self._shutting_down:
            return
        available = self._pool.maxThreadCount() - self._active_workers
        high_needed = min(available, len(self._high_queue))
        bg_slots = (
            0
            if self._bg_paused
            else max(0, self._max_bg_workers - self._active_bg_workers)
        )
        bg_needed = min(available - high_needed, bg_slots, len(self._bg_queue))
        for _ in range(max(0, high_needed + bg_needed)):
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
            if not self._bg_paused and self._active_bg_workers < self._max_bg_workers:
                while self._bg_queue:
                    picture = self._bg_queue.popleft()
                    key = make_thumbnail_key(picture)
                    if key in self._in_flight or key in self._failed_keys:
                        continue
                    self._in_flight.add(key)
                    self._active_bg_workers += 1
                    return key, picture, False
            self._active_workers -= 1
            return None

    def _run_worker_loop(self) -> None:
        while True:
            item = self._pop_next()
            if item is None:
                return
            key, picture, is_high = item
            thumb_bytes: bytes | None = None
            image: QImage | None = None
            try:
                thumb_bytes = self._provider.get_or_create_thumbnail_bytes(picture)
                if is_high and thumb_bytes is not None:
                    loaded = QImage.fromData(thumb_bytes)
                    if not loaded.isNull():
                        image = loaded
            finally:
                with self._lock:
                    self._in_flight.discard(key)
                    if not is_high:
                        self._active_bg_workers -= 1
                    if thumb_bytes is None or (is_high and image is None):
                        self._failed_keys.add(key)
            if is_high:
                self._signals.ready.emit(key, image)

    def _on_ready(self, key: str, image: object) -> None:
        if isinstance(image, QImage) and not image.isNull():
            self.thumbnail_ready.emit(key, image)
        else:
            self.thumbnail_ready.emit(key, None)

    def wait_for_done(self, timeout_ms: int = 5000) -> bool:
        """Wait for active thumbnail worker loops to exit."""
        return self._pool.waitForDone(timeout_ms)

    def evict_pictures(self, pictures: Sequence[PictureItem]) -> None:
        """Remove cached thumbnail BLOBs for permanently deleted pictures."""
        if pictures:
            self._provider.delete_thumbnails(pictures)

    def release_provider(self, timeout_ms: int = 5000) -> None:
        """Drain workers and close the active provider to release file locks."""
        with self._lock:
            self._shutting_down = True
            self._high_queue.clear()
            self._bg_queue, self._bg_source = deque(), ()
            self._bg_suspended = ((), deque())
            self._queued_keys.clear()
        self._pool.clear()
        request_stop = getattr(self._provider, "request_stop", None)
        if callable(request_stop):
            request_stop()
        self._pool.waitForDone(timeout_ms)
        if not self._provider_closed:
            self._provider.close()
            self._provider_closed = True

    def replace_provider(
        self, provider: ThumbnailProvider, timeout_ms: int = 5000
    ) -> None:
        """Swap the thumbnail backend after draining active worker threads."""
        self.release_provider(timeout_ms)
        with self._lock:
            self._provider = provider
            self._failed_keys.clear()
            self._provider_closed = False
            self._shutting_down = False

    def shutdown(self, timeout_ms: int = 2000) -> None:
        """Stop accepting work, abort in-flight encodes, and close provider."""
        self.release_provider(timeout_ms)
