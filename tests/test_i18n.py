"""Tests for Android-style JSON language dictionaries and runtime Translator."""

from __future__ import annotations

import string
import unittest

from fotoalbum.ui.i18n import (
    DEFAULT_LANGUAGE,
    SUPPORTED_LANGUAGES,
    Translator,
    load_dictionary,
)


def _format_fields(template: str) -> set[str]:
    return {
        field_name
        for _, field_name, _, _ in string.Formatter().parse(template)
        if field_name is not None
    }


class LocalizationTests(unittest.TestCase):
    def test_dictionaries_share_identical_keys_and_placeholders(self) -> None:
        dictionaries = {code: load_dictionary(code) for code in SUPPORTED_LANGUAGES}
        reference = dictionaries["de"]
        for month in range(1, 13):
            self.assertIn(f"month.{month}", reference)

        for code, current in dictionaries.items():
            self.assertEqual(
                set(current.keys()),
                set(reference.keys()),
                f"Key mismatch between 'de' and {code!r}",
            )
            for key, value in current.items():
                self.assertTrue(value.strip(), f"Empty value for {key!r} in {code!r}")
                self.assertEqual(
                    _format_fields(value),
                    _format_fields(reference[key]),
                    f"Placeholder mismatch for {key!r} in {code!r}",
                )

    def test_translator_defaults_to_german_and_switches_live(self) -> None:
        translator = Translator()
        self.assertEqual(translator.language, DEFAULT_LANGUAGE)
        self.assertEqual(translator.t("button.scan"), "Bilder laden")
        self.assertEqual(translator.t("month.3"), "Mär")

        translator.set_language("en")
        self.assertEqual(translator.t("button.scan"), "Load pictures")
        self.assertEqual(translator.t("month.3"), "Mar")

    def test_unsupported_language_and_missing_key_raise(self) -> None:
        with self.assertRaises(ValueError):
            Translator(language="fr")
        translator = Translator()
        with self.assertRaises(ValueError):
            translator.set_language("es")
        with self.assertRaises(KeyError):
            translator.t("nonexistent.key")


if __name__ == "__main__":
    unittest.main()
