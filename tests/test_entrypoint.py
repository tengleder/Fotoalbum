"""Tests for the composition root and CLI argument parsing."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from fotoalbum import __version__


class EntrypointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_main_module_imports_without_side_effects(self) -> None:
        import main

        self.assertTrue(callable(main.main))
        self.assertTrue(callable(main.create_main_window))

    def test_version_flag_prints_version_and_exits_zero(self) -> None:
        import main

        buffer = io.StringIO()
        with redirect_stdout(buffer), self.assertRaises(SystemExit) as context:
            main.main(["--version"])
        self.assertEqual(context.exception.code, 0)
        self.assertIn(__version__, buffer.getvalue())

    def test_create_main_window_defaults_to_german_and_accepts_english(self) -> None:
        import main

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            window_de = main.create_main_window(data_dir=data_dir, load_cached=False)
            self.assertEqual(window_de.folder_panel.load_button.text(), "Bilder laden")
            window_de.close()

            window_en = main.create_main_window(
                language="en", data_dir=data_dir, load_cached=False
            )
            self.assertEqual(window_en.folder_panel.load_button.text(), "Load pictures")
            window_en.close()


if __name__ == "__main__":
    unittest.main()
