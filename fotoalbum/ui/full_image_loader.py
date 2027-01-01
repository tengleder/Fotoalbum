"""Asynchronous HiDPI original-image loader for single-picture viewing."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, Signal
from PySide6.QtGui import QImage, QImageReader, QPixmap

from fotoalbum.domain.cloud_files import is_cloud_only_file
from fotoalbum.domain.concurrency import compute_background_worker_count


def load_original_qimage(path: Path, target_size: QSize) -> QImage | None:
    """Decode local ``path`` fitted inside ``target_size`` with EXIF rotation."""
    if target_size.width() <= 0 or target_size.height() <= 0:
        return None
    if is_cloud_only_file(path):
        return None
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    orig_size = reader.size()
    if orig_size.isValid() and not orig_size.isEmpty():
        reader.setScaledSize(
            orig_size.scaled(target_size, Qt.AspectRatioMode.KeepAspectRatio)
        )
    image = reader.read()
    return None if image.isNull() else image


def load_fitted_pixmap(path: Path, target_size: QSize) -> QPixmap | None:
    """Decode ``path`` into a fitted :class:`QPixmap` (convenience wrapper)."""
    image = load_original_qimage(path, target_size)
    return None if image is None else QPixmap.fromImage(image)


def classify_missing_original_error(path: Path) -> str:
    """Return the localization key describing why ``path`` failed to load."""
    if not is_cloud_only_file(path) and not path.is_file():
        return "viewer.original_missing"
    return "viewer.original_unreadable"


class _OriginalSignals(QObject):
    ready = Signal(int, str, object)
    failed = Signal(int, str, str)


class _OriginalTask(QRunnable):
    def __init__(
        self,
        request_id: int,
        path: Path,
        target_size: QSize,
        signals: _OriginalSignals,
    ) -> None:
        super().__init__()
        self._request_id = request_id
        self._path = path
        self._target_size = target_size
        self._signals = signals

    def run(self) -> None:
        image = load_original_qimage(self._path, self._target_size)
        if image is not None:
            self._signals.ready.emit(self._request_id, str(self._path), image)
        else:
            error_key = classify_missing_original_error(self._path)
            self._signals.failed.emit(self._request_id, str(self._path), error_key)


class AsyncOriginalLoader(QObject):
    """Decode selected and adjacent original photos off the Qt UI thread."""

    image_ready = Signal(int, str, object)
    image_failed = Signal(int, str, str)

    def __init__(self, parent: QObject | None = None) -> None:
        """Create a small dedicated thread pool for full-resolution decodes."""
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(min(2, compute_background_worker_count()))
        self._signals = _OriginalSignals()
        self._signals.ready.connect(self.image_ready.emit)
        self._signals.failed.connect(self.image_failed.emit)
        self._next_id = 0

    def request(self, path: Path, target_size: QSize) -> int:
        """Queue decoding ``path`` at ``target_size`` and return its request ID."""
        self._next_id += 1
        req_id = self._next_id
        self._pool.start(_OriginalTask(req_id, path, target_size, self._signals))
        return req_id

    def wait_for_done(self, timeout_ms: int = 5000) -> bool:
        """Wait for queued original-image decodes to finish."""
        return self._pool.waitForDone(timeout_ms)

    def shutdown(self, timeout_ms: int = 5000) -> None:
        """Discard pending tasks and wait for active decodes to exit."""
        self._pool.clear()
        self._pool.waitForDone(timeout_ms)
