"""Red-bordered Settings Danger Zone card and double-confirmation reset dialog."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .i18n import Translator
from .styles import DANGER_BUTTON_STYLE, DANGER_PANEL_STYLE


class DangerZonePanel(QFrame):
    """Highlight irreversible reset actions in Settings."""

    reset_requested = Signal()

    def __init__(
        self,
        translator: Translator,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the Danger Zone card with warning text and reset button."""
        super().__init__(parent)
        self.setObjectName("dangerPanel")
        self.setStyleSheet(DANGER_PANEL_STYLE)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self._busy = False

        self.title_label: QLabel = QLabel()
        self.title_label.setStyleSheet("color: #991b1b; font-weight: bold;")
        self.hint_label: QLabel = QLabel()
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("color: #7f1d1d;")

        self.reset_button: QPushButton = QPushButton()
        self.reset_button.setStyleSheet(DANGER_BUTTON_STYLE)
        self.reset_button.setSizePolicy(
            QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed
        )
        self.reset_button.clicked.connect(self.reset_requested.emit)

        button_row = QHBoxLayout()
        button_row.addWidget(self.reset_button)
        button_row.addStretch()

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)
        root.addWidget(self.title_label)
        root.addWidget(self.hint_label)
        root.addLayout(button_row)

        self.retranslate_ui(translator)

    def set_busy(self, busy: bool) -> None:
        """Disable the reset button while a background sync is running."""
        self._busy = busy
        self.reset_button.setEnabled(not busy)

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh Danger Zone heading, warning text, and button label."""
        self.title_label.setText(translator.t("label.danger_zone_section"))
        self.hint_label.setText(translator.t("label.danger_zone_hint"))
        self.reset_button.setText(translator.t("button.reset_databases"))


def confirm_reset_databases(parent: QWidget, translator: Translator) -> bool:
    """Require two explicit confirmations (both defaulting to No) before reset."""
    first = QMessageBox.warning(
        parent,
        translator.t("dialog.reset_step1_title"),
        translator.t("dialog.reset_step1_body"),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    if first != QMessageBox.StandardButton.Yes:
        return False

    second = QMessageBox.critical(
        parent,
        translator.t("dialog.reset_step2_title"),
        translator.t("dialog.reset_step2_body"),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return second == QMessageBox.StandardButton.Yes
