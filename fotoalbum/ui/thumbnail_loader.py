"""Multi-core background thumbnail loader built on :class:`QThreadPool`."""

from __future__ import annotations

import os
import threading

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from fotoalbum.domain.models import PictureItem
from fotoalbum.domain.protocols import ThumbnailProvider


class _ThumbnailSignals(QObject):
    ready = Signal(str, str)


class _ThumbnailTask(QRunnable):
    def __init__(
        self,
        provider: ThumbnailProvider,
        picture: PictureItem,
        cache_key: str,
        signals: _ThumbnailSignals,
    ) -> None:
        super().__init__()
        self._provider = provider
        self._picture = picture
        self._cache_key = cache_key
        self._signals = signals

    def run(self) -> None:
        thumb_path = self._provider.get_or_create_thumbnail(self._picture)
        self._signals.ready.emit(
            self._cache_key,
            str(thumb_path) if thumb_path is not None else "",
        )


def make_thumbnail_key(picture: PictureItem) -> str:
    """Return a stable in-memory cache key for one picture revision."""
    return f"{picture.path}|{picture.mtime_ns}|{picture.file_size_bytes}"


class AsyncThumbnailLoader(QObject):
    """Queue on-demand thumbnail sizing across all available CPU cores.

    Attributes:
        thumbnail_ready: Signal emitting ``(cache_key, thumbnail_path_str)``.
            ``thumbnail_path_str`` is empty when decoding failed.
    """

    thumbnail_ready = Signal(str, str)

    def __init__(
        self,
        provider: ThumbnailProvider,
        *,
        max_threads: int | None = None,
        parent: QObject | None = None,
    ) -> None:
        """Create a dedicated thread pool sized to available CPU cores.

        Args:
            provider: Thumbnail storage adapter implementing ``ThumbnailProvider``.
            max_threads: Optional explicit thread limit. When ``None``, all
                logical CPU cores reported by ``os.cpu_count()`` are used.
            parent: Optional Qt parent object.
        """
        super().__init__(parent)
        self._provider = provider
        self._pool = QThreadPool(self)
        workers = max(
            1, max_threads if max_threads is not None else os.cpu_count() or 1
        )
        self._pool.setMaxThreadCount(workers)
        self._signals = _ThumbnailSignals()
        self._signals.ready.connect(self._on_task_ready)
        self._lock = threading.Lock()
        self._in_flight: set[str] = set()
        self._failed_keys: set[str] = set()
        self._shutting_down = False

    @property
    def worker_count(self) -> int:
        """Return the maximum number of concurrent thumbnail worker threads."""
        return self._pool.maxThreadCount()

    def request(self, picture: PictureItem) -> None:
        """Enqueue thumbnail creation for ``picture`` if not already pending."""
        key = make_thumbnail_key(picture)
        with self._lock:
            if (
                self._shutting_down
                or key in self._in_flight
                or key in self._failed_keys
            ):
                return
            self._in_flight.add(key)
        self._pool.start(_ThumbnailTask(self._provider, picture, key, self._signals))

    def _on_task_ready(self, key: str, path_str: str) -> None:
        with self._lock:
            self._in_flight.discard(key)
            if not path_str:
                self._failed_keys.add(key)
        self.thumbnail_ready.emit(key, path_str)

    def wait_for_done(self, timeout_ms: int = 5000) -> bool:
        """Wait for queued thumbnail tasks to finish."""
        return self._pool.waitForDone(timeout_ms)

    def shutdown(self, timeout_ms: int = 5000) -> None:
        """Stop accepting new work and wait for active threads to complete."""
        with self._lock:
            self._shutting_down = True
        self._pool.clear()
        self._pool.waitForDone(timeout_ms)
