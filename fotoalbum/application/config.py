"""Safe-to-import default configuration and input normalization helpers."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from fotoalbum.domain.models import DEFAULT_IMAGE_EXTENSIONS, AppConfig

DEFAULT_TEST_DATA_DIR: Path = Path(r"E:\RENATE_BILDER")
"""Default read-only development test picture dataset path."""

DEFAULT_DATA_DIR: Path = Path(__file__).resolve().parents[2] / "data"
"""Local directory storing the SQLite catalog and cached thumbnails."""

DEFAULT_STORAGE_CONFIG_PATH: Path = DEFAULT_DATA_DIR / "database_location.json"
"""Bootstrap JSON file recording the user's chosen database directory."""

DEFAULT_CONFIG: AppConfig = AppConfig(source_dirs=(DEFAULT_TEST_DATA_DIR,))
"""Safe read-only default configuration pointing to the test dataset."""


def build_config(
    source_dirs: Sequence[str | Path],
    *,
    recursive: bool = True,
    allowed_extensions: frozenset[str] = DEFAULT_IMAGE_EXTENSIONS,
) -> AppConfig:
    """Normalize raw folder entries into a validated :class:`AppConfig`.

    Blank string paths are skipped and duplicate entries are removed while
    preserving order.

    Args:
        source_dirs: Sequence of raw folder path strings or ``Path`` objects.
        recursive: Whether to scan subdirectories beneath each folder.
        allowed_extensions: Lowercase extensions (with leading dot) to include.

    Returns:
        Validated immutable :class:`AppConfig` instance.
    """
    normalized: list[Path] = []
    seen: set[str] = set()
    for raw in source_dirs:
        if isinstance(raw, str):
            stripped = raw.strip()
            if not stripped:
                continue
            path = Path(stripped)
        else:
            path = raw
        key = str(path).casefold()
        if key not in seen:
            seen.add(key)
            normalized.append(path)

    return AppConfig(
        source_dirs=tuple(normalized),
        recursive=recursive,
        allowed_extensions=allowed_extensions,
    )
