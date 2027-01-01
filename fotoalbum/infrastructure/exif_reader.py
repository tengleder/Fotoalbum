"""Capture-date detection with a fast header search and a thorough fallback."""

from __future__ import annotations

import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from PIL import Image

from fotoalbum.domain.capture_date import (
    CaptureDate,
    DateDetail,
    EmbeddedDates,
    date_from_file_name,
    parse_date_text,
)
from fotoalbum.domain.cloud_files import is_cloud_only_file
from fotoalbum.domain.errors import SyncCancelledError
from fotoalbum.domain.models import DateSource
from fotoalbum.domain.protocols import ProgressCallback, ScannedFile

from .concurrency import detect_worker_count
from .exif_header import (
    HEADER_READ_BYTES,
    TAG_DATE_TIME,
    TAG_DATE_TIME_DIGITIZED,
    TAG_DATE_TIME_ORIGINAL,
    TAG_EXIF_IFD,
    parse_header_dates,
)
from .heif_support import IMAGE_DECODE_ERRORS

_TAG_TIFF_XMP = 700
_XMP_CAPTURE_FIELDS = (
    "exif:DateTimeOriginal",
    "photoshop:DateCreated",
    "exif:DateTimeDigitized",
)
_XMP_GENERAL_FIELDS = ("xmp:CreateDate",)


def _read_xmp_date(xmp: str, fields: tuple[str, ...]) -> datetime | None:
    for field in fields:
        # Values are written as attribute or as element content.
        for match in re.finditer(rf"{field}\s*(?:=\s*[\"']|>)\s*([^\"'<]+)", xmp):
            value = parse_date_text(match.group(1))
            if value is not None:
                return value
    return None


def _read_all_dates(path: Path) -> EmbeddedDates:
    """Search the complete metadata of any image format Pillow can open."""
    try:
        with Image.open(path) as image:
            exif = image.getexif()
            details = exif.get_ifd(TAG_EXIF_IFD)
            raw_xmp = image.info.get("xmp") or exif.get(_TAG_TIFF_XMP) or b""
    except IMAGE_DECODE_ERRORS:
        return EmbeddedDates()
    xmp = (
        raw_xmp.decode("utf-8", errors="ignore")
        if isinstance(raw_xmp, bytes)
        else str(raw_xmp)
    )
    return EmbeddedDates(
        captured=parse_date_text(details.get(TAG_DATE_TIME_ORIGINAL)),
        digitized=parse_date_text(details.get(TAG_DATE_TIME_DIGITIZED)),
        xmp=_read_xmp_date(xmp, _XMP_CAPTURE_FIELDS),
        general=_read_xmp_date(xmp, _XMP_GENERAL_FIELDS)
        or parse_date_text(exif.get(TAG_DATE_TIME)),
    )


def read_embedded_date(path: Path) -> CaptureDate | None:
    """Return the best date stored inside a local image file.

    The first 64 KB answer almost every camera photo. Only if they contain no
    capture or digitized date, the complete metadata is searched. Cloud-only
    placeholder files are skipped without triggering a download.
    """
    if is_cloud_only_file(path):
        return None
    try:
        with path.open("rb") as stream:
            quick = parse_header_dates(stream.read(HEADER_READ_BYTES))
    except OSError:
        return None
    if quick.captured is not None or quick.digitized is not None:
        return quick.best()
    return _read_all_dates(path).best() or quick.best()


def read_exif_datetime(path: Path) -> datetime | None:
    """Return the best timestamp stored inside ``path``, or ``None``."""
    found = read_embedded_date(path)
    return None if found is None else found.taken_at


def _file_date(mtime_ns: int) -> datetime:
    try:
        return datetime.fromtimestamp(mtime_ns / 1_000_000_000)
    except (OSError, OverflowError, ValueError):
        # Windows cannot convert times before 1970.
        return datetime(1970, 1, 1)


def resolve_capture_date(path: Path, mtime_ns: int) -> CaptureDate:
    """Return the best date: file contents, then file name, then file date."""
    embedded = read_embedded_date(path)
    if embedded is not None:
        return embedded
    file_date = _file_date(mtime_ns)
    named = date_from_file_name(path.stem, file_date)
    if named is not None:
        return CaptureDate(named, DateDetail.FILE_NAME)
    return CaptureDate(file_date, DateDetail.FILE_MTIME)


def resolve_picture_date(path: Path, mtime_ns: int) -> tuple[datetime, DateSource]:
    """Return the best capture timestamp and its coarse source for the catalog."""
    resolved = resolve_capture_date(path, mtime_ns)
    return resolved.taken_at, resolved.detail.source


def resolve_dates_in_parallel(
    files: tuple[ScannedFile, ...],
    *,
    max_workers: int | None = None,
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> list[tuple[ScannedFile, datetime, DateSource]]:
    """Resolve capture dates concurrently with optional cooperative cancel."""
    total = len(files)
    if total == 0:
        return []
    workers = min(total, detect_worker_count(max_workers))
    results: list[tuple[ScannedFile, datetime, DateSource]] = []

    def _work(item: ScannedFile) -> tuple[ScannedFile, datetime, DateSource] | None:
        if cancel_event is not None and cancel_event.is_set():
            return None
        taken_at, source = resolve_picture_date(item.path, item.mtime_ns)
        return item, taken_at, source

    executor = ThreadPoolExecutor(max_workers=workers)
    cancelled = False
    try:
        futures = [executor.submit(_work, item) for item in files]
        for done, future in enumerate(as_completed(futures), start=1):
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                executor.shutdown(wait=False, cancel_futures=True)
                raise SyncCancelledError("indexing cancelled")
            item_result = future.result()
            if item_result is not None:
                results.append(item_result)
            if progress_callback is not None:
                progress_callback(done, total)
    finally:
        if not cancelled:
            executor.shutdown(wait=True)
    return results
