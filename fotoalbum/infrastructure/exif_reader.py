"""Fast EXIF capture-date reader (JPEG, TIFF, HEIC) with multi-core batch helper."""

from __future__ import annotations

import struct
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from fotoalbum.domain.cloud_files import is_cloud_only_file
from fotoalbum.domain.errors import SyncCancelledError
from fotoalbum.domain.image_decoding import HEIF_EXTENSIONS, is_heif_file
from fotoalbum.domain.models import DateSource
from fotoalbum.domain.protocols import ProgressCallback, ScannedFile

from .concurrency import detect_worker_count
from .heif_support import read_heif_exif_date

_HEADER_READ_BYTES = 65536
_EXIF_EXTENSIONS = frozenset({".jpg", ".jpeg", ".tif", ".tiff"}) | HEIF_EXTENSIONS
_TAG_DATE_TIME = 0x0132
_TAG_EXIF_IFD = 0x8769
_TAG_DATE_TIME_ORIGINAL = 0x9003
_TAG_DATE_TIME_DIGITIZED = 0x9004


def _parse_exif_datetime(raw: str) -> datetime | None:
    cleaned = raw.strip("\x00 ").strip()
    if len(cleaned) < 19 or cleaned.startswith("0000:00:00"):
        return None
    try:
        return datetime.strptime(cleaned[:19], "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None


def _read_ifd_entries(
    tiff: bytes,
    offset: int,
    endian: str,
) -> dict[int, tuple[int, int, bytes]]:
    if offset < 0 or offset + 2 > len(tiff):
        return {}
    count = int(struct.unpack_from(f"{endian}H", tiff, offset)[0])
    entries: dict[int, tuple[int, int, bytes]] = {}
    cursor = offset + 2
    for _ in range(count):
        if cursor + 12 > len(tiff):
            break
        tag, field_type, value_count = struct.unpack_from(f"{endian}HHI", tiff, cursor)
        raw_value = tiff[cursor + 8 : cursor + 12]
        entries[tag] = (field_type, value_count, raw_value)
        cursor += 12
    return entries


def _read_ascii(
    tiff: bytes,
    entry: tuple[int, int, bytes],
    endian: str,
) -> str | None:
    field_type, value_count, raw_value = entry
    if field_type != 2 or value_count <= 0:
        return None
    if value_count <= 4:
        data = raw_value[:value_count]
    else:
        offset = int(struct.unpack_from(f"{endian}I", raw_value, 0)[0])
        if offset + value_count > len(tiff):
            return None
        data = tiff[offset : offset + value_count]
    return data.decode("ascii", errors="ignore")


def _extract_tiff_datetime(tiff: bytes) -> datetime | None:
    if len(tiff) < 8:
        return None
    byte_order = tiff[:2]
    if byte_order == b"II":
        endian = "<"
    elif byte_order == b"MM":
        endian = ">"
    else:
        return None
    if struct.unpack_from(f"{endian}H", tiff, 2)[0] != 42:
        return None
    ifd0_offset = int(struct.unpack_from(f"{endian}I", tiff, 4)[0])
    ifd0 = _read_ifd_entries(tiff, ifd0_offset, endian)
    exif_ptr = ifd0.get(_TAG_EXIF_IFD)
    if exif_ptr is not None:
        exif_offset = int(struct.unpack_from(f"{endian}I", exif_ptr[2], 0)[0])
        exif_ifd = _read_ifd_entries(tiff, exif_offset, endian)
        for tag in (_TAG_DATE_TIME_ORIGINAL, _TAG_DATE_TIME_DIGITIZED):
            entry = exif_ifd.get(tag)
            if entry is not None:
                text = _read_ascii(tiff, entry, endian)
                parsed = _parse_exif_datetime(text) if text else None
                if parsed is not None:
                    return parsed
    dt_entry = ifd0.get(_TAG_DATE_TIME)
    if dt_entry is not None:
        text = _read_ascii(tiff, dt_entry, endian)
        return _parse_exif_datetime(text) if text else None
    return None


def _find_jpeg_tiff_payload(header: bytes) -> bytes | None:
    if len(header) < 4 or header[:2] != b"\xff\xd8":
        return None
    pos = 2
    while pos + 4 <= len(header):
        if header[pos] != 0xFF:
            break
        marker = header[pos + 1]
        if marker in (0xD9, 0xDA):
            break
        if marker == 0xFF:
            pos += 1
            continue
        seg_len = int(struct.unpack_from(">H", header, pos + 2)[0])
        if seg_len < 2 or pos + 2 + seg_len > len(header):
            break
        payload = header[pos + 4 : pos + 2 + seg_len]
        if marker == 0xE1 and payload.startswith(b"Exif\x00\x00"):
            return payload[6:]
        pos += 2 + seg_len
    return None


def read_exif_datetime(path: Path) -> datetime | None:
    """Extract the capture timestamp of a local JPEG, TIFF, or HEIC file.

    JPEG and TIFF files are read up to 64 KB; HEIC metadata needs the HEIF library.

    Skips cloud-only placeholder files without triggering a download. Returns
    ``None`` on missing EXIF headers, unreadable files, or bad dates.
    """
    if is_cloud_only_file(path):
        return None
    if is_heif_file(path):
        text = read_heif_exif_date(path)
        return _parse_exif_datetime(text) if text else None
    try:
        with path.open("rb") as stream:
            header = stream.read(_HEADER_READ_BYTES)
    except OSError:
        return None
    suffix = path.suffix.lower()
    if suffix in (".jpg", ".jpeg"):
        tiff = _find_jpeg_tiff_payload(header)
        return _extract_tiff_datetime(tiff) if tiff is not None else None
    if suffix in (".tif", ".tiff"):
        return _extract_tiff_datetime(header)
    return None


def resolve_picture_date(path: Path, mtime_ns: int) -> tuple[datetime, DateSource]:
    """Return the best capture timestamp and source for ``path``."""
    if path.suffix.lower() in _EXIF_EXTENSIONS:
        exif_dt = read_exif_datetime(path)
        if exif_dt is not None:
            return exif_dt, DateSource.EXIF
    return datetime.fromtimestamp(mtime_ns / 1_000_000_000), DateSource.FILE_MTIME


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
