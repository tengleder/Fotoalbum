"""Tests verifying the standalone offline German HTML help guide."""

from __future__ import annotations

import unittest
from pathlib import Path

from fotoalbum import __version__
from scripts.build_standalone_help import build_standalone_help_html

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class StandaloneHelpTests(unittest.TestCase):
    def test_html_embeds_all_screenshots_and_has_no_external_urls(self) -> None:
        html_doc = build_standalone_help_html(
            PROJECT_ROOT / "docs" / "images",
            version=__version__,
        )
        self.assertTrue(html_doc.startswith("<!DOCTYPE html>"))
        self.assertIn('lang="de"', html_doc)
        self.assertNotIn("http://", html_doc)
        self.assertNotIn("https://", html_doc)
        self.assertEqual(html_doc.count("data:image/png;base64,"), 4)
        for heading in (
            "Willkommen bei Fotoalbum",
            "Bilder-Ordner auswählen und Bilder laden",
            "Reiter „Bildbetrachter“",
            "Ein Foto ganz groß ansehen",
            "Reiter „Alben“",
            "Speicherort der Datenbank",
            "Alben aus Unterordnern",
            "Keine Angst – häufige Fragen",
        ):
            self.assertIn(heading, html_doc)

    def test_generated_standalone_file_exists_in_project_root(self) -> None:
        output_path = PROJECT_ROOT / "Fotoalbum-Hilfe.html"
        self.assertTrue(output_path.is_file(), f"Missing {output_path}")
        content = output_path.read_text(encoding="utf-8")
        self.assertTrue(content.startswith("<!DOCTYPE html>"))
        self.assertIn(f"Version {__version__}", content)


if __name__ == "__main__":
    unittest.main()
