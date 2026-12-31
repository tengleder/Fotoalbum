"""Unit tests for pure presentation state formatting and live re-translation."""

from __future__ import annotations

import unittest

from fotoalbum.ui.i18n import Translator
from fotoalbum.ui.view_state import MainWindowState


class MainWindowStateTests(unittest.TestCase):
    def test_initial_state_renders_german_and_english(self) -> None:
        state = MainWindowState()
        translator = Translator(language="de")
        self.assertIn("Bereit.", state.render_status(translator))

        translator.set_language("en")
        self.assertIn("Ready.", state.render_status(translator))

    def test_filtered_and_error_states_retranslate(self) -> None:
        state = MainWindowState()
        state.set_status("status.filtered", {"count": 12})
        translator = Translator(language="de")
        self.assertEqual(
            state.render_status(translator), "12 Bilder im gewählten Zeitraum."
        )
        translator.set_language("en")
        self.assertEqual(
            state.render_status(translator), "12 pictures in the selected date range."
        )

        state.set_error("error.invalid_date_range")
        self.assertIn("start date", state.render_status(translator))
        translator.set_language("de")
        self.assertIn("Startdatum", state.render_status(translator))


if __name__ == "__main__":
    unittest.main()
