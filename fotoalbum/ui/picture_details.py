"""Helpers formatting the picture details shown in the Info & Note panel."""

from __future__ import annotations

from PySide6.QtGui import QImageIOHandler, QImageReader

from fotoalbum.application.image_decoding import (
    needs_extra_decoder,
    read_extra_image_size,
)
from fotoalbum.domain.capture_date import DateDetail
from fotoalbum.domain.cloud_files import is_cloud_only_file
from fotoalbum.domain.models import DateSource, PictureItem

from .i18n import Translator


def format_taken_at(
    picture: PictureItem, translator: Translator, detail: DateDetail | None = None
) -> str:
    """Return localized capture date/time including its source.

    Without a confirmed ``detail`` the source stored in the catalog is named.
    """
    fmt = "%d.%m.%Y %H:%M" if translator.language == "de" else "%Y-%m-%d %H:%M"
    if detail is None:
        is_exif = picture.date_source == DateSource.EXIF
        key = "info.date_embedded" if is_exif else "info.date_file_mtime"
    else:
        key = f"info.date_{detail.value}"
    return translator.t(key, date=picture.taken_at.strftime(fmt))


def read_pixel_size(picture: PictureItem) -> tuple[int, int] | None:
    """Read upright (EXIF-aware) dimensions from the header of local files."""
    path = picture.path
    if is_cloud_only_file(path) or not path.is_file():
        return None
    if needs_extra_decoder(path):
        return read_extra_image_size(path)
    reader = QImageReader(str(path))
    size = reader.size()
    if not size.isValid() or size.isEmpty():
        return None
    if reader.transformation() & QImageIOHandler.Transformation.TransformationRotate90:
        size.transpose()
    return (size.width(), size.height())
