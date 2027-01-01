"""Safe-to-import default configuration and input normalization helpers."""

from __future__ import annotations

import ctypes
import sys
from collections.abc import Sequence
from pathlib import Path
from uuid import UUID

from fotoalbum.application.runtime_paths import default_data_dir
from fotoalbum.domain.models import DEFAULT_IMAGE_EXTENSIONS, AppConfig

_WINDOWS_FOLDERID_PICTURES = "{33E28130-4E1E-4676-835A-98395C3BC3BB}"


class _Guid(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def from_uuid(cls, value: UUID) -> _Guid:
        return cls.from_buffer_copy(value.bytes_le)


def default_pictures_dir() -> Path:
    """Return the OS default Pictures folder (Windows ``FOLDERID_Pictures``)."""
    if sys.platform == "win32":
        windll = getattr(ctypes, "windll", None)
        if windll is not None:
            path_ptr = ctypes.c_wchar_p()
            guid = _Guid.from_uuid(UUID(_WINDOWS_FOLDERID_PICTURES))
            try:
                hr = windll.shell32.SHGetKnownFolderPath(
                    ctypes.byref(guid),
                    0,
                    None,
                    ctypes.byref(path_ptr),
                )
                if hr == 0 and path_ptr.value:
                    return Path(path_ptr.value)
            except (AttributeError, OSError):
                pass
            finally:
                if path_ptr:
                    windll.ole32.CoTaskMemFree(path_ptr)
    return Path.home() / "Pictures"


DEFAULT_TEST_DATA_DIR: Path = Path(r"E:\RENATE_BILDER")
"""Default read-only development test picture dataset path."""

DEFAULT_PICTURES_DIR: Path = default_pictures_dir()
"""Operating system default Pictures folder used for new empty catalogs."""

DEFAULT_DATA_DIR: Path = default_data_dir()
"""Local directory storing the SQLite catalog and cached thumbnails."""

DEFAULT_STORAGE_CONFIG_PATH: Path = DEFAULT_DATA_DIR / "database_location.json"
"""Bootstrap JSON file recording the user's chosen database directory."""

DEFAULT_CONFIG: AppConfig = AppConfig(source_dirs=(DEFAULT_PICTURES_DIR,))
"""Safe default configuration pointing to the OS Pictures folder."""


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
