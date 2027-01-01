"""Frozen-safe resource, data directory, and Windows desktop helpers."""

from __future__ import annotations

import contextlib
import ctypes
import os
import sys
from pathlib import Path

APP_USER_MODEL_ID: str = "tengleder.Fotoalbum"
"""Windows taskbar AppUserModelID grouping Fotoalbum windows and icon."""


def is_frozen() -> bool:
    """Return ``True`` when running inside a frozen executable bundle."""
    return bool(getattr(sys, "frozen", False))


def resource_base_dir() -> Path:
    """Return the root directory containing read-only bundled resources."""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if isinstance(meipass, (str, Path)) and str(meipass):
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def resource_path(*parts: str) -> Path:
    """Resolve a read-only resource path for source and frozen runs."""
    return resource_base_dir().joinpath(*parts)


def default_data_dir() -> Path:
    """Return the writable default directory for SQLite databases and logs."""
    if not is_frozen():
        return Path(__file__).resolve().parents[2] / "data"
    platform: str = sys.platform
    if platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
        if local_app_data:
            return Path(local_app_data) / "Fotoalbum" / "data"
        return Path.home() / "AppData" / "Local" / "Fotoalbum" / "data"
    return Path.home() / ".fotoalbum" / "data"


def default_app_icon_path() -> Path:
    """Return the bundled Windows application icon (``.ico``) path."""
    return resource_path("assets", "fotoalbum.ico")


def default_face_model_path() -> Path:
    """Return the bundled OpenCV YuNet ONNX face-detection model path."""
    return resource_path("assets", "models", "face_detection_yunet_2023mar.onnx")


def set_windows_app_id(app_id: str = APP_USER_MODEL_ID) -> None:
    """Register the Windows AppUserModelID for consistent taskbar grouping."""
    if sys.platform != "win32":
        return
    windll = getattr(ctypes, "windll", None)
    if windll is None:
        return
    with contextlib.suppress(AttributeError, OSError):
        windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
