"""On-demand high-resolution image loader for full-window preview mode."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImageReader, QPixmap


def load_fitted_pixmap(path: Path, target_size: QSize) -> QPixmap | None:
    """Decode ``path`` scaled to fit inside ``target_size`` with EXIF rotation.

    Returns ``None`` if the image file cannot be read or decoded.
    """
    if target_size.width() <= 0 or target_size.height() <= 0:
        return None
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    orig_size = reader.size()
    if orig_size.isValid() and not orig_size.isEmpty():
        reader.setScaledSize(
            orig_size.scaled(target_size, Qt.AspectRatioMode.KeepAspectRatio)
        )
    image = reader.read()
    if image.isNull():
        return None
    return QPixmap.fromImage(image)
