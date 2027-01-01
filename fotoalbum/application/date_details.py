"""Access to the exact origin of a picture date for display purposes."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from fotoalbum.domain.capture_date import CaptureDate, DateDetail
from fotoalbum.domain.models import PictureItem

CaptureDateResolver = Callable[[Path, int], CaptureDate]

_resolver: CaptureDateResolver | None = None


def set_capture_date_resolver(resolver: CaptureDateResolver | None) -> None:
    """Register the resolver once at startup (composition root)."""
    global _resolver
    _resolver = resolver


def read_date_detail(picture: PictureItem) -> DateDetail | None:
    """Return the exact date origin, or ``None`` if it cannot be confirmed.

    The catalog stores only whether a date came from the file contents, so that
    older versions can still open it. The origin is therefore determined again
    and used only if it leads to the same date.
    """
    # A negative time marks pictures that are still waiting to be read again.
    if _resolver is None or picture.mtime_ns < 0 or not picture.path.is_file():
        return None
    resolved = _resolver(picture.path, picture.mtime_ns)
    return resolved.detail if resolved.taken_at == picture.taken_at else None
