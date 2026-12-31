"""Pure presentation state enabling instant live UI re-translation."""

from __future__ import annotations

from dataclasses import dataclass, field

from .i18n import Translator


@dataclass
class MainWindowState:
    """Track active status and error keys independently of Qt widgets.

    Attributes:
        status_key: Active dictionary key for the status bar label.
        status_params: Format parameters paired with ``status_key``.
        last_error_key: Active localized error key, if the last action failed.
    """

    status_key: str = "status.ready"
    status_params: dict[str, object] = field(default_factory=dict)
    last_error_key: str | None = None

    def set_status(
        self,
        key: str,
        params: dict[str, object] | None = None,
    ) -> None:
        """Record a new status translation key and optional format values."""
        self.status_key = key
        self.status_params = dict(params) if params is not None else {}
        if key not in {"status.error", "status.wait_before_close"}:
            self.last_error_key = None

    def set_error(self, error_key: str) -> None:
        """Store a localized error key for status rendering."""
        self.last_error_key = error_key
        self.status_key = "status.error"
        self.status_params = {}

    def render_status(self, translator: Translator) -> str:
        """Render the current status message in the translator's active language."""
        if self.status_key == "status.error" and self.last_error_key is not None:
            reason = translator.t(self.last_error_key)
            return translator.t("status.error", reason=reason)
        return translator.t(self.status_key, **self.status_params)
