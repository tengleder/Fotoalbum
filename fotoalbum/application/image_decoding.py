"""Access to the optional decoder for image formats that Qt cannot read."""

from __future__ import annotations

from pathlib import Path

from fotoalbum.domain.image_decoding import (
    DecodedImage,
    ExtraImageDecoder,
    is_heif_file,
)

_decoder: ExtraImageDecoder | None = None


def set_extra_image_decoder(decoder: ExtraImageDecoder | None) -> None:
    """Register the decoder once at startup (composition root)."""
    global _decoder
    _decoder = decoder


def needs_extra_decoder(path: Path) -> bool:
    """Return ``True`` when ``path`` must be read with the extra decoder."""
    return is_heif_file(path)


def decode_extra_image(
    path: Path, max_width: int, max_height: int
) -> DecodedImage | None:
    """Decode ``path`` fitted into the bounds, or return ``None``."""
    return None if _decoder is None else _decoder.decode(path, max_width, max_height)


def read_extra_image_size(path: Path) -> tuple[int, int] | None:
    """Return the upright pixel size of ``path``, or ``None``."""
    return None if _decoder is None else _decoder.read_size(path)
