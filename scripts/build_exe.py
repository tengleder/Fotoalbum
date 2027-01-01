"""Build standalone Windows executables for Fotoalbum via PyInstaller."""

from __future__ import annotations

import argparse
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SPEC_PATH = PROJECT_ROOT / "packaging" / "fotoalbum.spec"
ICON_PATH = PROJECT_ROOT / "assets" / "fotoalbum.ico"
FACE_MODEL_PATH = (
    PROJECT_ROOT / "assets" / "models" / "face_detection_yunet_2023mar.onnx"
)
HELP_HTML_PATH = PROJECT_ROOT / "Fotoalbum-Hilfe.html"
HELP_EN_HTML_PATH = PROJECT_ROOT / "Fotoalbum-Help.html"
VERSION_INFO_PATH = PROJECT_ROOT / "build" / "version_info.txt"


def _load_app_version() -> str:
    """Read ``__version__`` directly from ``fotoalbum/__init__.py``."""
    init_text = (PROJECT_ROOT / "fotoalbum" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(
        r'^__version__(?:\s*:\s*str)?\s*=\s*"([^"]+)"',
        init_text,
        flags=re.MULTILINE,
    )
    if match is None:
        raise ValueError("Could not locate __version__ in fotoalbum/__init__.py.")
    return match.group(1)


def parse_version_tuple(version: str) -> tuple[int, int, int, int]:
    """Convert a version string like ``'2.5.2'`` into a 4-integer Windows tuple.

    Pre-release/build suffixes (for example ``'2.6.0-rc1'``) are ignored for
    the numeric ``VSVersionInfo`` tuple.

    Args:
        version: Semantic version string.

    Returns:
        Four-element integer tuple ``(major, minor, patch, build)``.

    Raises:
        ValueError: If fewer than one numeric component is present.
    """
    core = version.strip().split("-", maxsplit=1)[0].split("+", maxsplit=1)[0]
    parts = [part for part in core.split(".") if part]
    if not parts or not all(part.isdigit() for part in parts):
        raise ValueError(f"Invalid version string for Windows metadata: {version!r}")
    numbers = [int(part) for part in parts[:4]]
    while len(numbers) < 4:
        numbers.append(0)
    return (numbers[0], numbers[1], numbers[2], numbers[3])


def render_version_info(version: str) -> str:
    """Render PyInstaller ``VSVersionInfo`` metadata text for ``Fotoalbum.exe``.

    Args:
        version: Semantic version string shown in Windows File Properties.

    Returns:
        Python expression string accepted by PyInstaller's ``version=`` option.
    """
    ver_tuple = parse_version_tuple(version)
    return f"""# UTF-8
# Generated automatically by scripts/build_exe.py
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={ver_tuple},
    prodvers={ver_tuple},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0),
  ),
  kids=[
    StringFileInfo(
      [
        StringTable(
          "040904B0",
          [
            StringStruct("CompanyName", "Thomas Engleder"),
            StringStruct("FileDescription", "Fotoalbum - Desktop Picture Organizer"),
            StringStruct("FileVersion", "{version}"),
            StringStruct("InternalName", "Fotoalbum"),
            StringStruct("LegalCopyright", "GNU GPL v3.0 - Thomas Engleder"),
            StringStruct("OriginalFilename", "Fotoalbum.exe"),
            StringStruct("ProductName", "Fotoalbum"),
            StringStruct("ProductVersion", "{version}"),
          ],
        )
      ]
    ),
    VarFileInfo([VarStruct("Translation", [1033, 1200])]),
  ],
)
"""


def _ensure_prerequisites(*, skip_help: bool, check_only: bool) -> bool:
    """Ensure spec, icon, license, locales, and offline help assets exist."""
    required = [
        SPEC_PATH,
        FACE_MODEL_PATH,
        PROJECT_ROOT / "LICENSE",
        PROJECT_ROOT / "fotoalbum" / "ui" / "locales" / "de.json",
        PROJECT_ROOT / "fotoalbum" / "ui" / "locales" / "en.json",
    ]
    missing = [path for path in required if not path.is_file()]
    if missing:
        for path in missing:
            print(f"Missing required build input: {path}", file=sys.stderr)
        return False

    if not ICON_PATH.is_file():
        if check_only:
            print(f"Missing icon file: {ICON_PATH}", file=sys.stderr)
            return False
        subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "scripts" / "generate_app_icon.py")],
            check=True,
        )

    if not skip_help and (
        not HELP_HTML_PATH.is_file() or not HELP_EN_HTML_PATH.is_file()
    ):
        if check_only:
            for path in (HELP_HTML_PATH, HELP_EN_HTML_PATH):
                if not path.is_file():
                    print(f"Missing offline help HTML: {path}", file=sys.stderr)
            return False
        subprocess.run(
            [
                sys.executable,
                str(PROJECT_ROOT / "scripts" / "build_standalone_help.py"),
            ],
            check=True,
        )
    return True


def _format_size(num_bytes: int) -> str:
    """Format a byte count using MiB for readable build summaries."""
    return f"{num_bytes / (1024 * 1024):.1f} MiB"


def _run_pyinstaller(mode: str, *, clean: bool) -> None:
    """Invoke PyInstaller for a single build mode (``onedir`` or ``onefile``)."""
    env = os.environ.copy()
    env["FOTOALBUM_BUILD_MODE"] = mode
    env["FOTOALBUM_VERSION_FILE"] = str(VERSION_INFO_PATH)
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm"]
    if clean:
        cmd.append("--clean")
    if mode == "onefile":
        cmd.extend(["--distpath", str(PROJECT_ROOT / "dist" / "onefile")])
        cmd.extend(["--workpath", str(PROJECT_ROOT / "build" / "onefile")])
    else:
        cmd.extend(["--distpath", str(PROJECT_ROOT / "dist")])
        cmd.extend(["--workpath", str(PROJECT_ROOT / "build" / "onedir")])
    cmd.append(str(SPEC_PATH))

    print(f"Building Fotoalbum ({mode})...")
    subprocess.run(cmd, env=env, cwd=PROJECT_ROOT, check=True)

    if mode == "onefile":
        exe_path = PROJECT_ROOT / "dist" / "onefile" / "Fotoalbum.exe"
        if exe_path.is_file():
            print(f"Built {exe_path} ({_format_size(exe_path.stat().st_size)})")
    else:
        dir_path = PROJECT_ROOT / "dist" / "Fotoalbum"
        exe_path = dir_path / "Fotoalbum.exe"
        if dir_path.is_dir():
            total = sum(p.stat().st_size for p in dir_path.rglob("*") if p.is_file())
            print(f"Built {exe_path} (bundle total {_format_size(total)})")


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser for ``scripts/build_exe.py``."""
    parser = argparse.ArgumentParser(
        description="Build standalone Windows EXE bundles for Fotoalbum."
    )
    parser.add_argument(
        "--mode",
        choices=("onedir", "onefile", "both"),
        default="onedir",
        help="PyInstaller bundle mode (default: onedir).",
    )
    parser.add_argument(
        "--skip-help",
        action="store_true",
        help="Do not require or regenerate Fotoalbum-Hilfe.html.",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Pass --clean to PyInstaller to discard cached analysis data.",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Validate build inputs and version metadata without running PyInstaller.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Validate prerequisites, generate Windows version info, and build EXEs."""
    args = build_parser().parse_args(argv)
    version = _load_app_version()
    if not _ensure_prerequisites(skip_help=args.skip_help, check_only=args.check_only):
        return 1

    version_text = render_version_info(version)
    pyinstaller_installed = importlib.util.find_spec("PyInstaller") is not None

    if args.check_only:
        print(f"Version: {version} -> {parse_version_tuple(version)}")
        print(f"Spec: {SPEC_PATH}")
        print(f"Icon: {ICON_PATH}")
        if not args.skip_help:
            print(f"Help HTML (DE): {HELP_HTML_PATH}")
            print(f"Help HTML (EN): {HELP_EN_HTML_PATH}")
        if pyinstaller_installed:
            print("PyInstaller: installed")
        else:
            print(
                "PyInstaller: NOT installed "
                f"(install with: {sys.executable} -m pip install --retries 0 "
                "-r requirements-build.txt)"
            )
        return 0

    if not pyinstaller_installed:
        print(
            "PyInstaller is not installed in this environment.\n"
            f"Run: {sys.executable} -m pip install --retries 0 "
            "-r requirements-build.txt",
            file=sys.stderr,
        )
        return 2

    VERSION_INFO_PATH.parent.mkdir(parents=True, exist_ok=True)
    VERSION_INFO_PATH.write_text(version_text, encoding="utf-8")

    modes = ("onedir", "onefile") if args.mode == "both" else (args.mode,)
    for mode in modes:
        _run_pyinstaller(mode, clean=args.clean)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
