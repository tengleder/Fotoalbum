"""Tests for frozen-safe runtime paths, icon assets, and EXE build helpers."""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from fotoalbum.application import runtime_paths
from fotoalbum.ui.help_dialog import default_help_html_path
from fotoalbum.ui.i18n import LOCALES_DIR

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _load_build_exe_module() -> object:
    script_path = PROJECT_ROOT / "scripts" / "build_exe.py"
    spec = importlib.util.spec_from_file_location("fotoalbum_build_exe", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RuntimePathsTests(unittest.TestCase):
    def test_source_mode_defaults(self) -> None:
        with mock.patch.object(sys, "frozen", False, create=True):
            self.assertFalse(runtime_paths.is_frozen())
            self.assertEqual(runtime_paths.resource_base_dir(), PROJECT_ROOT)
            self.assertEqual(runtime_paths.default_data_dir(), PROJECT_ROOT / "data")
            self.assertEqual(
                runtime_paths.default_app_icon_path(),
                PROJECT_ROOT / "assets" / "fotoalbum.ico",
            )
            self.assertEqual(LOCALES_DIR, PROJECT_ROOT / "fotoalbum" / "ui" / "locales")
            self.assertTrue((LOCALES_DIR / "de.json").is_file())
            self.assertTrue((LOCALES_DIR / "en.json").is_file())
            self.assertEqual(
                default_help_html_path(), PROJECT_ROOT / "Fotoalbum-Hilfe.html"
            )

    def test_frozen_meipass_resource_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle_dir = Path(tmp) / "_MEI1234"
            bundle_dir.mkdir()
            with (
                mock.patch.object(sys, "frozen", True, create=True),
                mock.patch.object(sys, "_MEIPASS", str(bundle_dir), create=True),
            ):
                self.assertTrue(runtime_paths.is_frozen())
                self.assertEqual(runtime_paths.resource_base_dir(), bundle_dir)
                self.assertEqual(
                    runtime_paths.resource_path("Fotoalbum-Hilfe.html"),
                    bundle_dir / "Fotoalbum-Hilfe.html",
                )
                self.assertEqual(
                    runtime_paths.default_app_icon_path(),
                    bundle_dir / "assets" / "fotoalbum.ico",
                )

    def test_frozen_without_meipass_falls_back_to_executable_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exe_dir = Path(tmp) / "Fotoalbum"
            exe_dir.mkdir()
            fake_exe = exe_dir / "Fotoalbum.exe"
            with (
                mock.patch.object(sys, "frozen", True, create=True),
                mock.patch.object(sys, "_MEIPASS", None, create=True),
                mock.patch.object(sys, "executable", str(fake_exe)),
            ):
                self.assertEqual(runtime_paths.resource_base_dir(), exe_dir.resolve())

    def test_frozen_default_data_dir_windows_localappdata(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            local_app_data = Path(tmp) / "LocalAppData"
            with (
                mock.patch.object(sys, "frozen", True, create=True),
                mock.patch.object(sys, "platform", "win32"),
                mock.patch.dict(
                    os.environ, {"LOCALAPPDATA": str(local_app_data)}, clear=False
                ),
            ):
                self.assertEqual(
                    runtime_paths.default_data_dir(),
                    local_app_data / "Fotoalbum" / "data",
                )

    def test_frozen_default_data_dir_windows_without_localappdata(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp)
            env_without = {k: v for k, v in os.environ.items() if k != "LOCALAPPDATA"}
            with (
                mock.patch.object(sys, "frozen", True, create=True),
                mock.patch.object(sys, "platform", "win32"),
                mock.patch.dict(os.environ, env_without, clear=True),
                mock.patch.object(Path, "home", return_value=fake_home),
            ):
                self.assertEqual(
                    runtime_paths.default_data_dir(),
                    fake_home / "AppData" / "Local" / "Fotoalbum" / "data",
                )

    def test_frozen_default_data_dir_non_windows(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp)
            with (
                mock.patch.object(sys, "frozen", True, create=True),
                mock.patch.object(sys, "platform", "linux"),
                mock.patch.object(Path, "home", return_value=fake_home),
            ):
                self.assertEqual(
                    runtime_paths.default_data_dir(),
                    fake_home / ".fotoalbum" / "data",
                )

    def test_generated_icon_assets_are_valid(self) -> None:
        png_path = PROJECT_ROOT / "assets" / "fotoalbum.png"
        ico_path = PROJECT_ROOT / "assets" / "fotoalbum.ico"
        self.assertTrue(png_path.is_file())
        self.assertTrue(ico_path.is_file())
        with Image.open(png_path) as png_image:
            self.assertEqual(png_image.size, (256, 256))
        with Image.open(ico_path) as ico_image:
            sizes = ico_image.info.get("sizes")
            self.assertIsNotNone(sizes)
            assert sizes is not None
            self.assertIn((16, 16), sizes)
            self.assertIn((256, 256), sizes)

    def test_build_exe_version_helpers(self) -> None:
        build_exe = _load_build_exe_module()
        parse_version_tuple = build_exe.parse_version_tuple  # type: ignore[attr-defined]
        render_version_info = build_exe.render_version_info  # type: ignore[attr-defined]

        self.assertEqual(parse_version_tuple("2.5.2"), (2, 5, 2, 0))
        self.assertEqual(parse_version_tuple("2.6.0-rc1"), (2, 6, 0, 0))
        self.assertEqual(parse_version_tuple("3.1"), (3, 1, 0, 0))
        with self.assertRaises(ValueError):
            parse_version_tuple("invalid")

        metadata = render_version_info("2.5.2")
        self.assertIn("filevers=(2, 5, 2, 0)", metadata)
        self.assertIn("prodvers=(2, 5, 2, 0)", metadata)
        self.assertIn('StringStruct("OriginalFilename", "Fotoalbum.exe")', metadata)
        self.assertIn('StringStruct("ProductName", "Fotoalbum")', metadata)


if __name__ == "__main__":
    unittest.main()
