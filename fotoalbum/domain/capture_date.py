"""Pure rules for finding the capture date of a picture."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from .models import DateSource

_EARLIEST_YEAR = 1826  # The oldest surviving photograph.
_DATE_TEXT = re.compile(
    r"^\s*(\d{4})[:\-/.](\d{1,2})[:\-/.](\d{1,2})"
    r"(?:[T\s]+(\d{1,2})[:.](\d{2})(?:[:.](\d{2}))?)?"
)
_FILE_NAME_DATE = re.compile(
    r"(?<!\d)((?:19|20)\d{2})([-_.]?)(0[1-9]|1[0-2])\2(0[1-9]|[12]\d|3[01])"
    r"(?:(?:[-_ T.]|\sat\s|\sum\s)?([01]\d|2[0-3])([-_.]?)([0-5]\d)\6([0-5]\d)"
    r"(?:\d{3})?(?!\d)|(?!\d))"
)


class DateDetail(StrEnum):
    """Exact origin of a picture date, from most to least reliable."""

    CAPTURED = "captured"
    DIGITIZED = "digitized"
    XMP = "xmp"
    GENERAL = "general"
    FILE_NAME = "file_name"
    FILE_MTIME = "file_mtime"

    @property
    def source(self) -> DateSource:
        """Return the coarse origin stored in the catalog."""
        outside = (DateDetail.FILE_NAME, DateDetail.FILE_MTIME)
        return DateSource.FILE_MTIME if self in outside else DateSource.EXIF


@dataclass(frozen=True, slots=True)
class CaptureDate:
    """Best known date of a picture together with its exact origin."""

    taken_at: datetime
    detail: DateDetail


@dataclass(frozen=True, slots=True)
class EmbeddedDates:
    """Valid dates found inside an image file."""

    captured: datetime | None = None
    digitized: datetime | None = None
    xmp: datetime | None = None
    general: datetime | None = None

    def best(self) -> CaptureDate | None:
        """Return the most reliable date, or ``None`` if there is none."""
        for value, detail in (
            (self.captured, DateDetail.CAPTURED),
            (self.digitized, DateDetail.DIGITIZED),
            (self.xmp, DateDetail.XMP),
            (self.general, DateDetail.GENERAL),
        ):
            if value is not None:
                return CaptureDate(value, detail)
        return None


def _is_plausible(value: datetime) -> bool:
    return value.year >= _EARLIEST_YEAR and value <= datetime.now() + timedelta(days=1)


def parse_date_text(raw: object) -> datetime | None:
    """Parse EXIF, XMP, and similar notations into a naive local timestamp.

    Time zone suffixes are ignored because the camera's local time is displayed.
    Impossible dates, year 0000, and dates in the future return ``None``.
    """
    if isinstance(raw, bytes):
        raw = raw.decode("ascii", errors="ignore")
    if not isinstance(raw, str):
        return None
    match = _DATE_TEXT.match(raw.strip("\x00 "))
    if match is None:
        return None
    try:
        year, month, day, hour, minute, second = (int(p or 0) for p in match.groups())
        value = datetime(year, month, day, hour, minute, second)
    except ValueError:
        return None
    return value if _is_plausible(value) else None


def date_from_file_name(name: str, file_date: datetime) -> datetime | None:
    """Return the date contained in names such as ``IMG-20200506-WA0001.jpg``.

    A name without a time uses the time of ``file_date`` if it is the same day, and
    noon otherwise. Dates later than the file itself are ignored, because such
    digits cannot be the capture date.
    """
    match = _FILE_NAME_DATE.search(name)
    if match is None:
        return None
    year, _, month, day, hour, _, minute, second = match.groups()
    try:
        value = datetime(int(year), int(month), int(day), 12)
        if hour is not None:
            value = value.replace(
                hour=int(hour), minute=int(minute), second=int(second)
            )
        elif value.date() == file_date.date():
            value = file_date
    except ValueError:
        return None
    if value > file_date + timedelta(days=1) or not _is_plausible(value):
        return None
    return value
