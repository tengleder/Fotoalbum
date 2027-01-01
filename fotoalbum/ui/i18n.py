"""Android-style JSON localization loader and runtime translator."""

from __future__ import annotations

import json
from pathlib import Path

from fotoalbum.application.runtime_paths import resource_path

DEFAULT_LANGUAGE: str = "de"
"""Default user-interface language code (German)."""

SUPPORTED_LANGUAGES: tuple[str, ...] = ("de", "en")
"""Language codes available as separate JSON dictionaries."""

LOCALES_DIR: Path = resource_path("fotoalbum", "ui", "locales")
"""Directory containing per-language UTF-8 JSON dictionaries."""


def load_dictionary(
    language: str,
    locales_dir: Path = LOCALES_DIR,
) -> dict[str, str]:
    """Load and validate one language dictionary from disk.

    Args:
        language: Language code listed in :data:`SUPPORTED_LANGUAGES`.
        locales_dir: Directory containing ``<language>.json`` dictionary files.

    Returns:
        Mapping of translation keys to non-empty localized text strings.

    Raises:
        ValueError: If ``language`` is unsupported or the JSON payload is
            malformed or contains non-string / empty entries.
        FileNotFoundError: If the dictionary file does not exist.
    """
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(
            f"Unsupported language {language!r}; expected one of {SUPPORTED_LANGUAGES}."
        )

    dictionary_path = locales_dir / f"{language}.json"
    raw = json.loads(dictionary_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Dictionary {dictionary_path} must be a JSON object.")

    result: dict[str, str] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"Invalid entry in {dictionary_path}: key={key!r}, value={value!r}."
            )
        result[key] = value
    return result


class Translator:
    """Resolve UI text from separate per-language JSON dictionaries.

    Follows an Android ``strings.xml``-style key lookup pattern using UTF-8 JSON
    files under :data:`LOCALES_DIR`, allowing instant runtime language switching
    without restarting the application.
    """

    def __init__(
        self,
        language: str = DEFAULT_LANGUAGE,
        *,
        locales_dir: Path = LOCALES_DIR,
    ) -> None:
        """Load all supported dictionaries and activate ``language``.

        Args:
            language: Initial active language code (defaults to ``"de"``).
            locales_dir: Directory containing ``<language>.json`` files.

        Raises:
            ValueError: If ``language`` is not in :data:`SUPPORTED_LANGUAGES`.
        """
        self._dictionaries: dict[str, dict[str, str]] = {
            code: load_dictionary(code, locales_dir=locales_dir)
            for code in SUPPORTED_LANGUAGES
        }
        self._language: str = DEFAULT_LANGUAGE
        self.set_language(language)

    @property
    def language(self) -> str:
        """Return the currently active language code."""
        return self._language

    def set_language(self, language: str) -> None:
        """Switch the active UI language.

        Args:
            language: Language code listed in :data:`SUPPORTED_LANGUAGES`.

        Raises:
            ValueError: If ``language`` is not supported.
        """
        if language not in self._dictionaries:
            raise ValueError(
                f"Unsupported language {language!r}; "
                f"expected one of {SUPPORTED_LANGUAGES}."
            )
        self._language = language

    def translate(self, key: str, **params: object) -> str:
        """Look up and optionally format a localized string by key.

        Args:
            key: Dictionary key (for example, ``"button.scan"``).
            **params: Optional keyword placeholders applied with ``str.format``.

        Returns:
            Localized text string for the active language.

        Raises:
            KeyError: If ``key`` is not present in the active dictionary.
        """
        template = self._dictionaries[self._language][key]
        if params:
            return template.format(**params)
        return template

    def t(self, key: str, **params: object) -> str:
        """Alias for :meth:`translate` for concise UI call sites."""
        return self.translate(key, **params)
