"""Helpers detecting cloud-only placeholder files (e.g. OneDrive On-Demand)."""

from __future__ import annotations

import os
from pathlib import Path

FILE_ATTRIBUTE_OFFLINE: int = 0x00001000
"""Windows attribute marking file data as offline / not immediately available."""

FILE_ATTRIBUTE_RECALL_ON_OPEN: int = 0x00040000
"""Windows attribute marking a placeholder recalled when opened."""

FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS: int = 0x00400000
"""Windows attribute marking a cloud placeholder recalled when reading data."""

CLOUD_ONLY_ATTRIBUTE_MASK: int = (
    FILE_ATTRIBUTE_OFFLINE
    | FILE_ATTRIBUTE_RECALL_ON_OPEN
    | FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
)
"""Bitmask identifying files whose contents are not stored locally on disk."""


def is_cloud_only_attributes(file_attributes: int) -> bool:
    """Return ``True`` when Windows file attributes denote a cloud placeholder."""
    return bool(file_attributes & CLOUD_ONLY_ATTRIBUTE_MASK)


def is_cloud_only_file(path: Path) -> bool:
    """Inspect metadata only (never downloading) to detect cloud placeholders."""
    try:
        stat = os.stat(path)
    except OSError:
        return False
    return is_cloud_only_attributes(int(getattr(stat, "st_file_attributes", 0)))
