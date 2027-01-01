"""Domain types for image formats that Qt cannot decode itself (HEIC/HEIF)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

HEIF_EXTENSIONS: frozenset[str] = frozenset({".heic", ".heif"})
"""Lowercase extensions of HEIF photos, for example from iPhones."""


@dataclass(frozen=True, slots=True)
class DecodedImage:
    """Upright 8-bit RGB pixels without padding between rows."""

    width: int
    height: int
    rgb: bytes


class ExtraImageDecoder(Protocol):
    """Port decoding image files of formats unknown to Qt."""

    def decode(
        self, path: Path, max_width: int, max_height: int
    ) -> DecodedImage | None:
        """Return the picture fitted into the bounds, or ``None`` if unreadable."""
        ...

    def read_size(self, path: Path) -> tuple[int, int] | None:
        """Return upright ``(width, height)`` without decoding the pixels."""
        ...


def is_heif_file(path: Path) -> bool:
    """Return ``True`` when ``path`` has a HEIC/HEIF file extension."""
    return path.suffix.lower() in HEIF_EXTENSIONS
