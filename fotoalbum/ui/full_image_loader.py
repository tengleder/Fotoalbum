"""Asynchronous HiDPI original-image loader for single-picture viewing."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, Signal
from PySide6.QtGui import QImage, QImageIOHandler, QImageReader, QPixmap, QTransform

from fotoalbum.application.image_decoding import (
    decode_extra_image,
    needs_extra_decoder,
)
from fotoalbum.domain.cloud_files import is_cloud_only_file
from fotoalbum.domain.concurrency import compute_background_worker_count
from fotoalbum.domain.metadata_models import normalize_rotation_deg


def _load_extra_qimage(path: Path, target_size: QSize, rot: int) -> QImage | None:
    """Decode formats unknown to Qt (HEIC) fitted for a later rotation by ``rot``."""
    fit = target_size.transposed() if rot in (90, 270) else target_size
    decoded = decode_extra_image(path, fit.width(), fit.height())
    if decoded is None:
        return None
    # ``copy`` detaches the image from the temporary Python buffer.
    image = QImage(
        decoded.rgb,
        decoded.width,
        decoded.height,
        decoded.width * 3,
        QImage.Format.Format_RGB888,
    ).copy()
    return image.scaled(
        fit,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


def _rotated(image: QImage, rot: int) -> QImage:
    if rot == 0:
        return image
    return image.transformed(
        QTransform().rotate(rot), Qt.TransformationMode.SmoothTransformation
    )


def load_original_qimage(
    path: Path,
    target_size: QSize,
    *,
    extra_rotation_deg: int = 0,
) -> QImage | None:
    """Decode local ``path`` fitted inside ``target_size`` with EXIF/user rotation."""
    if target_size.width() <= 0 or target_size.height() <= 0:
        return None
    if is_cloud_only_file(path):
        return None
    rot = normalize_rotation_deg(extra_rotation_deg)
    if needs_extra_decoder(path):
        extra = _load_extra_qimage(path, target_size, rot)
        return None if extra is None else _rotated(extra, rot)
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    orig_size = reader.size()
    if orig_size.isValid() and not orig_size.isEmpty():
        exif_swaps = bool(
            reader.transformation()
            & QImageIOHandler.Transformation.TransformationRotate90
        )
        swaps_axes = exif_swaps ^ (rot in (90, 270))
        fit_target = (
            QSize(target_size.height(), target_size.width())
            if swaps_axes
            else target_size
        )
        reader.setScaledSize(
            orig_size.scaled(fit_target, Qt.AspectRatioMode.KeepAspectRatio)
        )
    image = reader.read()
    if image.isNull():
        return None
    image = _rotated(image, rot)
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
        extra_rotation_deg: int = 0,
    ) -> None:
        super().__init__()
        self._request_id = request_id
        self._path = path
        self._target_size = target_size
        self._signals = signals
        self._extra_rotation_deg = extra_rotation_deg

    def run(self) -> None:
        try:
            image = load_original_qimage(
                self._path,
                self._target_size,
                extra_rotation_deg=self._extra_rotation_deg,
            )
            if image is not None:
                self._signals.ready.emit(self._request_id, str(self._path), image)
                return
            error_key = classify_missing_original_error(self._path)
            self._signals.failed.emit(self._request_id, str(self._path), error_key)
        except Exception:
            self._signals.failed.emit(
                self._request_id, str(self._path), "viewer.original_unreadable"
            )


class AsyncOriginalLoader(QObject):
    """Decode selected and adjacent original photos off the Qt UI thread."""

    image_ready = Signal(int, str, object)
    image_failed = Signal(int, str, str)

    def __init__(self, parent: QObject | None = None) -> None:
        """Create a small dedicated thread pool for full-resolution decodes."""
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(min(2, compute_background_worker_count()))
        self._shutting_down = False
        self._signals = _OriginalSignals(self)
        self._signals.ready.connect(self._on_ready)
        self._signals.failed.connect(self._on_failed)
        self._next_id = 0

    def _on_ready(self, req_id: int, path_str: str, image: object) -> None:
        if not self._shutting_down:
            self.image_ready.emit(req_id, path_str, image)

    def _on_failed(self, req_id: int, path_str: str, error_key: str) -> None:
        if not self._shutting_down:
            self.image_failed.emit(req_id, path_str, error_key)

    def request(
        self,
        path: Path,
        target_size: QSize,
        *,
        extra_rotation_deg: int = 0,
    ) -> int:
        """Queue decoding ``path`` at ``target_size`` and return its request ID."""
        if self._shutting_down:
            return 0
        self._next_id += 1
        req_id = self._next_id
        self._pool.start(
            _OriginalTask(
                req_id,
                path,
                target_size,
                self._signals,
                extra_rotation_deg=extra_rotation_deg,
            )
        )
        return req_id

    def wait_for_done(self, timeout_ms: int = 5000) -> bool:
        """Wait for queued original-image decodes to finish."""
        return self._pool.waitForDone(timeout_ms)

    def shutdown(self, timeout_ms: int = 5000) -> None:
        """Discard pending tasks and wait for active decodes to exit."""
        self._shutting_down = True
        self._pool.clear()
        self._pool.waitForDone(timeout_ms)
