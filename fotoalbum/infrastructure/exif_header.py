"""Minimal parser for EXIF dates at the beginning of JPEG and TIFF files."""

from __future__ import annotations

import struct
from datetime import datetime

from fotoalbum.domain.capture_date import EmbeddedDates, parse_date_text

HEADER_READ_BYTES = 65536 + 64
"""Enough for a maximum-size EXIF segment directly after the JPEG start."""

TAG_DATE_TIME = 0x0132
TAG_EXIF_IFD = 0x8769
TAG_DATE_TIME_ORIGINAL = 0x9003
TAG_DATE_TIME_DIGITIZED = 0x9004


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


def _extract_tiff_dates(tiff: bytes) -> EmbeddedDates:
    if len(tiff) < 8:
        return EmbeddedDates()
    endian = {b"II": "<", b"MM": ">"}.get(tiff[:2])
    if endian is None or struct.unpack_from(f"{endian}H", tiff, 2)[0] != 42:
        return EmbeddedDates()

    def read_date(
        entries: dict[int, tuple[int, int, bytes]], tag: int
    ) -> datetime | None:
        entry = entries.get(tag)
        return (
            None if entry is None else parse_date_text(_read_ascii(tiff, entry, endian))
        )

    ifd0_offset = int(struct.unpack_from(f"{endian}I", tiff, 4)[0])
    ifd0 = _read_ifd_entries(tiff, ifd0_offset, endian)
    exif_ifd: dict[int, tuple[int, int, bytes]] = {}
    exif_ptr = ifd0.get(TAG_EXIF_IFD)
    if exif_ptr is not None:
        exif_offset = int(struct.unpack_from(f"{endian}I", exif_ptr[2], 0)[0])
        exif_ifd = _read_ifd_entries(tiff, exif_offset, endian)
    return EmbeddedDates(
        captured=read_date(exif_ifd, TAG_DATE_TIME_ORIGINAL),
        digitized=read_date(exif_ifd, TAG_DATE_TIME_DIGITIZED),
        general=read_date(ifd0, TAG_DATE_TIME),
    )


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


def parse_header_dates(header: bytes) -> EmbeddedDates:
    """Return EXIF dates from the first bytes of a JPEG or TIFF-based file.

    The type is recognized by content, so wrong file extensions do not matter.
    """
    if header[:2] == b"\xff\xd8":
        payload = _find_jpeg_tiff_payload(header)
        return EmbeddedDates() if payload is None else _extract_tiff_dates(payload)
    return _extract_tiff_dates(header)
