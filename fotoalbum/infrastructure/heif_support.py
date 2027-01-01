"""HEIC/HEIF support based on ``pillow-heif`` (libheif and libde265)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from fotoalbum.domain.cloud_files import is_cloud_only_file
from fotoalbum.domain.image_decoding import DecodedImage

IMAGE_DECODE_ERRORS: tuple[type[Exception], ...] = (
    OSError,
    ValueError,
    RuntimeError,
    EOFError,
    SyntaxError,
)
"""Exceptions raised by Pillow and ``pillow-heif`` for damaged image files."""

_EXIF_IFD = 0x8769
_TAG_DATE_TIME = 0x0132
_TAG_DATE_TIME_ORIGINAL = 0x9003
_TAG_DATE_TIME_DIGITIZED = 0x9004


def _register_heif() -> bool:
    """Let ``PIL.Image.open`` read HEIF files with one decoder thread each."""
    try:
        import pillow_heif
    except ImportError:
        return False
    # The app runs several workers itself and keeps within the 80% CPU budget.
    pillow_heif.options.DECODE_THREADS = 1
    pillow_heif.register_heif_opener()
    return True


HEIF_AVAILABLE: bool = _register_heif()
"""``True`` when the HEIF library could be loaded."""


def read_heif_exif_date(path: Path) -> str | None:
    """Return the raw EXIF capture date without decoding the picture."""
    if not HEIF_AVAILABLE or is_cloud_only_file(path):
        return None
    try:
        with Image.open(path) as image:
            exif = image.getexif()
            details = exif.get_ifd(_EXIF_IFD)
            candidates = (
                details.get(_TAG_DATE_TIME_ORIGINAL),
                details.get(_TAG_DATE_TIME_DIGITIZED),
                exif.get(_TAG_DATE_TIME),
            )
    except IMAGE_DECODE_ERRORS:
        return None
    return next((text for text in candidates if isinstance(text, str) and text), None)


class HeifImageDecoder:
    """Adapter implementing :class:`ExtraImageDecoder` for HEIC/HEIF photos.

    The library already applies the rotation stored in the file.
    """

    def decode(
        self, path: Path, max_width: int, max_height: int
    ) -> DecodedImage | None:
        """Return the picture fitted into the bounds, or ``None`` if unreadable."""
        if not HEIF_AVAILABLE or is_cloud_only_file(path):
            return None
        try:
            with Image.open(path) as image:
                image.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
                rgb = image if image.mode == "RGB" else image.convert("RGB")
                return DecodedImage(rgb.width, rgb.height, rgb.tobytes())
        except IMAGE_DECODE_ERRORS:
            return None

    def read_size(self, path: Path) -> tuple[int, int] | None:
        """Return upright ``(width, height)`` without decoding the pixels."""
        if not HEIF_AVAILABLE or is_cloud_only_file(path):
            return None
        try:
            with Image.open(path) as image:
                return image.size
        except IMAGE_DECODE_ERRORS:
            return None
