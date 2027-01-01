"""Tests verifying German and English standalone offline HTML help guides."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QWidget

from fotoalbum import __version__
from fotoalbum.ui.help_dialog import default_help_html_path, show_help_dialog
from fotoalbum.ui.i18n import Translator
from scripts.build_standalone_help import build_standalone_help_html

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class StandaloneHelpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_german_html_embeds_screenshots_and_has_no_external_urls(self) -> None:
        html_doc = build_standalone_help_html(
            PROJECT_ROOT / "docs" / "images",
            version=__version__,
            language="de",
        )
        self.assertTrue(html_doc.startswith("<!DOCTYPE html>"))
        self.assertIn('lang="de"', html_doc)
        self.assertNotIn("http://", html_doc)
        self.assertNotIn("https://", html_doc)
        self.assertEqual(html_doc.count("data:image/png;base64,"), 6)
        for heading in (
            "Willkommen bei Fotoalbum",
            "100 % privat",
            "Bilder-Ordner auswählen und Bilder laden",
            "Reiter „Bildbetrachter“",
            "Ein Foto ganz groß ansehen",
            "Reiter „Alben“",
            "Reiter „Personen“",
            "Reiter „Diashow“",
            "Alle Bilder anzeigen",
            "Mindest-Gesichtsgröße",
            "Nach links",
            "Welche Einstellung wofür?",
            "Speicherort der Datenbank",
            "Alben aus Unterordnern",
            "Fortschrittsbalken",
            "Keine Angst – häufige Fragen",
        ):
            self.assertIn(heading, html_doc)
        self.assertNotIn("Mindestgröße", html_doc)

    def test_english_html_embeds_screenshots_and_has_no_external_urls(self) -> None:
        html_doc = build_standalone_help_html(
            PROJECT_ROOT / "docs" / "images",
            version=__version__,
            language="en",
        )
        self.assertTrue(html_doc.startswith("<!DOCTYPE html>"))
        self.assertIn('lang="en"', html_doc)
        self.assertNotIn("http://", html_doc)
        self.assertNotIn("https://", html_doc)
        self.assertEqual(html_doc.count("data:image/png;base64,"), 6)
        for heading in (
            "Welcome to Fotoalbum",
            "100% private",
            "Choose picture folders and load photos",
            "“Viewer” tab (blue)",
            "View a photo full-size",
            "“Albums” tab (warm amber)",
            "“People” tab (teal)",
            "“Slideshow” tab (purple)",
            "existing album",
            "Min. face size",
            "Left / looser",
            "Practical examples",
            "Database folder",
            "Albums from subfolders",
            "progress bar",
            "Don’t worry — frequently asked questions",
        ):
            self.assertIn(heading, html_doc)

    def test_unsupported_language_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            build_standalone_help_html(
                PROJECT_ROOT / "docs" / "images",
                version=__version__,
                language="fr",
            )

    def test_generated_standalone_files_exist_in_project_root(self) -> None:
        for filename, lang_attr in (
            ("Fotoalbum-Hilfe.html", 'lang="de"'),
            ("Fotoalbum-Help.html", 'lang="en"'),
        ):
            output_path = PROJECT_ROOT / filename
            self.assertTrue(output_path.is_file(), f"Missing {output_path}")
            content = output_path.read_text(encoding="utf-8")
            self.assertTrue(content.startswith("<!DOCTYPE html>"))
            self.assertIn(lang_attr, content)
            self.assertIn(f"Version {__version__}", content)

    def test_help_dialog_switches_file_with_active_language(self) -> None:
        self.assertEqual(default_help_html_path("de").name, "Fotoalbum-Hilfe.html")
        self.assertEqual(default_help_html_path("en").name, "Fotoalbum-Help.html")
        parent = QWidget()
        try:
            with patch("fotoalbum.ui.help_dialog.HtmlHelpDialog") as mock_dialog:
                show_help_dialog(parent, Translator(language="de"))
                self.assertEqual(
                    mock_dialog.call_args.args[0].name, "Fotoalbum-Hilfe.html"
                )
                show_help_dialog(parent, Translator(language="en"))
                self.assertEqual(
                    mock_dialog.call_args.args[0].name, "Fotoalbum-Help.html"
                )
        finally:
            parent.deleteLater()


if __name__ == "__main__":
    unittest.main()
