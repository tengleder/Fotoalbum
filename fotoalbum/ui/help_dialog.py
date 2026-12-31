"""Plain-language help dialog presenter for the desktop interface."""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QWidget

from .i18n import Translator


def show_help_dialog(parent: QWidget, translator: Translator) -> None:
    """Display the localized plain-language help message box.

    Args:
        parent: Parent widget centering the modal dialog.
        translator: Active dictionary translator supplying localized help copy.
    """
    QMessageBox.information(
        parent,
        translator.t("help.title"),
        translator.t("help.body"),
    )
