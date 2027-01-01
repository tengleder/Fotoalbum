# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build specification for Fotoalbum (onedir and onefile)."""

from __future__ import annotations

import os
from pathlib import Path

from PyInstaller.building.api import COLLECT, EXE, PYZ
from PyInstaller.building.build_main import Analysis
from PyInstaller.utils.hooks import copy_metadata

PROJECT_ROOT = Path(SPECPATH).resolve().parent
BUILD_MODE = os.environ.get("FOTOALBUM_BUILD_MODE", "onedir").strip().lower()
if BUILD_MODE not in {"onedir", "onefile"}:
    raise ValueError(
        f"Unsupported FOTOALBUM_BUILD_MODE={BUILD_MODE!r}; expected 'onedir' or 'onefile'."
    )

VERSION_FILE = os.environ.get("FOTOALBUM_VERSION_FILE", "").strip() or None
ICON_PATH = PROJECT_ROOT / "assets" / "fotoalbum.ico"

datas = [
    (
        str(PROJECT_ROOT / "fotoalbum" / "ui" / "locales" / "*.json"),
        "fotoalbum/ui/locales",
    ),
    (str(PROJECT_ROOT / "Fotoalbum-Hilfe.html"), "."),
    (str(PROJECT_ROOT / "Fotoalbum-Help.html"), "."),
    (str(PROJECT_ROOT / "assets" / "fotoalbum.ico"), "assets"),
    (str(PROJECT_ROOT / "assets" / "fotoalbum.png"), "assets"),
    (
        str(PROJECT_ROOT / "assets" / "models" / "face_detection_yunet_2023mar.onnx"),
        "assets/models",
    ),
    (str(PROJECT_ROOT / "LICENSE"), "."),
    (str(PROJECT_ROOT / "THIRD_PARTY_NOTICES.md"), "."),
    *copy_metadata("pillow-heif"),
]

excludes = [
    # Heavy unused Qt modules (HtmlHelpDialog falls back to QTextBrowser cleanly).
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DExtras",
    "PySide6.Qt3DAnimation",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.QtQuick3D",
    "PySide6.QtQml",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtCharts",
    "PySide6.QtGraphs",
    "PySide6.QtGraphsWidgets",
    "PySide6.QtDesigner",
    "PySide6.QtTest",
    "PySide6.QtSql",
    "PySide6.QtNetwork",
    "PySide6.QtBluetooth",
    "PySide6.QtPositioning",
    "PySide6.QtLocation",
    "PySide6.QtSensors",
    "PySide6.QtSerialPort",
    "PySide6.QtNfc",
    "PySide6.QtWebSockets",
    "PySide6.QtWebChannel",
    "PySide6.QtRemoteObjects",
    "PySide6.QtHttpServer",
    "PySide6.QtSpatialAudio",
    "PySide6.QtDataVisualization",
    # Unused stdlib/development tooling.
    "tkinter",
    "pytest",
    "mypy",
    "ruff",
    "mkdocs",
]

a = Analysis(
    [str(PROJECT_ROOT / "main.py")],
    pathex=[str(PROJECT_ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=["pillow_heif", "_pillow_heif"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

if BUILD_MODE == "onedir":
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="Fotoalbum",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        icon=str(ICON_PATH) if ICON_PATH.is_file() else None,
        version=VERSION_FILE,
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        upx_exclude=[],
        name="Fotoalbum",
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name="Fotoalbum",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        icon=str(ICON_PATH) if ICON_PATH.is_file() else None,
        version=VERSION_FILE,
    )
