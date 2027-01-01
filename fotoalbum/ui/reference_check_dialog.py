"""Localized dialogs and warning banner for changed image references."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from fotoalbum.domain.reference_check import ReferenceCheckResult

from .i18n import Translator
from .styles import PRIMARY_BUTTON_STYLE

_BANNER_STYLE = (
    "QFrame#warningBanner { background-color: #fffbeb; "
    "border: 1px solid #d97706; border-radius: 6px; }"
)


def format_reference_changes(
    result: ReferenceCheckResult,
    translator: Translator,
) -> str:
    """Format non-zero reference mismatches as a plain-language bullet list."""
    lines: list[str] = []
    if result.missing_folders:
        joined = ", ".join(str(path) for path in result.missing_folders)
        lines.append(f"• {translator.t('references.missing_folders', folders=joined)}")
    if result.folders_changed:
        lines.append(f"• {translator.t('references.folders_changed')}")
    if result.added_files > 0:
        lines.append(
            f"• {translator.t('references.added_files', count=result.added_files)}"
        )
    if result.removed_files > 0:
        lines.append(
            f"• {translator.t('references.removed_files', count=result.removed_files)}"
        )
    if result.modified_files > 0:
        msg = translator.t("references.modified_files", count=result.modified_files)
        lines.append(f"• {msg}")
    return "\n".join(lines)


def prompt_reference_update(
    parent: QWidget,
    result: ReferenceCheckResult,
    translator: Translator,
) -> bool:
    """Ask the user whether to update the catalog after reference changes."""
    bullets = format_reference_changes(result, translator)
    body = (
        f"{translator.t('dialog.references_changed_intro')}\n\n"
        f"{bullets}\n\n"
        f"{translator.t('dialog.references_changed_question')}"
    )
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowTitle(translator.t("dialog.references_changed_title"))
    box.setText(body)
    update_button = box.addButton(
        translator.t("button.update_database"),
        QMessageBox.ButtonRole.AcceptRole,
    )
    box.addButton(
        translator.t("button.skip_update"),
        QMessageBox.ButtonRole.RejectRole,
    )
    box.setDefaultButton(update_button)
    box.exec()
    return box.clickedButton() is update_button


def show_originals_unavailable_warning(
    parent: QWidget,
    translator: Translator,
) -> None:
    """Warn that original images may be unavailable if the update is rejected."""
    QMessageBox.warning(
        parent,
        translator.t("dialog.originals_warning_title"),
        translator.t("dialog.originals_warning_body"),
    )


def confirm_clear_catalog(parent: QWidget, translator: Translator) -> bool:
    """Ask confirmation before clearing the catalog when no folders remain."""
    reply = QMessageBox.warning(
        parent,
        translator.t("dialog.clear_catalog_title"),
        translator.t("dialog.clear_catalog_body"),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return reply == QMessageBox.StandardButton.Yes


class ReferenceWarningBanner(QFrame):
    """Persistent amber banner offering a one-click update after rejection."""

    update_requested = Signal()

    def __init__(
        self,
        translator: Translator,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the hidden warning banner with message and action button."""
        super().__init__(parent)
        self.setObjectName("warningBanner")
        self.setStyleSheet(_BANNER_STYLE)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.setVisible(False)

        self.message_label: QLabel = QLabel()
        self.message_label.setWordWrap(True)
        self.message_label.setStyleSheet("color: #92400e; font-weight: bold;")

        self.update_button: QPushButton = QPushButton()
        self.update_button.setStyleSheet(PRIMARY_BUTTON_STYLE)
        self.update_button.clicked.connect(self.update_requested.emit)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(12)
        layout.addWidget(self.message_label, stretch=1)
        layout.addWidget(self.update_button)

        self.retranslate_ui(translator)

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh banner text and button label in the active language."""
        self.message_label.setText(translator.t("banner.originals_warning"))
        self.update_button.setText(translator.t("button.update_now"))
