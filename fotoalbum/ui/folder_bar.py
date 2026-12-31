"""Compact panel for managing one or more source picture folders."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .i18n import Translator
from .styles import PANEL_STYLE, PRIMARY_BUTTON_STYLE, SECONDARY_BUTTON_STYLE


class FolderSelectionPanel(QFrame):
    """Allow users to add/remove folders and start loading pictures."""

    load_requested = Signal()

    def __init__(
        self,
        translator: Translator,
        initial_folders: tuple[Path, ...] = (),
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the folder list and action buttons."""
        super().__init__(parent)
        self.setObjectName("panel")
        self.setStyleSheet(PANEL_STYLE)
        self._translator = translator

        self.folders_label: QLabel = QLabel()
        self.folder_list: QListWidget = QListWidget()
        self.folder_list.setMaximumHeight(78)
        self.add_button: QPushButton = QPushButton()
        self.add_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.remove_button: QPushButton = QPushButton()
        self.remove_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.recursive_checkbox: QCheckBox = QCheckBox()
        self.recursive_checkbox.setChecked(True)
        self.load_button: QPushButton = QPushButton()
        self.load_button.setMinimumHeight(36)
        self.load_button.setStyleSheet(PRIMARY_BUTTON_STYLE)

        self.set_folders(initial_folders)
        self._build_layout()
        self._connect_signals()
        self.retranslate_ui(translator)

    def _build_layout(self) -> None:
        list_row = QHBoxLayout()
        list_row.setSpacing(10)
        list_row.addWidget(self.folder_list, stretch=1)

        side_buttons = QVBoxLayout()
        side_buttons.setSpacing(6)
        side_buttons.addWidget(self.add_button)
        side_buttons.addWidget(self.remove_button)
        side_buttons.addStretch()
        list_row.addLayout(side_buttons)

        bottom_row = QHBoxLayout()
        bottom_row.addWidget(self.recursive_checkbox)
        bottom_row.addStretch()
        bottom_row.addWidget(self.load_button)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(6)
        root.addWidget(self.folders_label)
        root.addLayout(list_row)
        root.addLayout(bottom_row)

    def _connect_signals(self) -> None:
        self.add_button.clicked.connect(self._choose_folder)
        self.remove_button.clicked.connect(self._remove_selected)
        self.load_button.clicked.connect(self.load_requested.emit)

    def selected_folders(self) -> tuple[str, ...]:
        """Return all folder path strings currently listed."""
        return tuple(
            self.folder_list.item(i).text() for i in range(self.folder_list.count())
        )

    def set_folders(self, folders: tuple[Path, ...]) -> None:
        """Replace the displayed folder list."""
        self.folder_list.clear()
        for folder in folders:
            self.folder_list.addItem(str(folder))

    def set_busy(self, busy: bool) -> None:
        """Disable folder editing controls while a background sync is running."""
        for widget in (
            self.folder_list,
            self.add_button,
            self.remove_button,
            self.recursive_checkbox,
            self.load_button,
        ):
            widget.setEnabled(not busy)

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh all labels and button texts in the active language."""
        self._translator = translator
        self.folders_label.setText(translator.t("label.folders"))
        self.add_button.setText(translator.t("button.add_folder"))
        self.remove_button.setText(translator.t("button.remove_folder"))
        self.recursive_checkbox.setText(translator.t("checkbox.include_subfolders"))
        self.load_button.setText(translator.t("button.scan"))

    def _choose_folder(self) -> None:
        current = self.selected_folders()
        start_dir = current[-1] if current else ""
        chosen = QFileDialog.getExistingDirectory(
            self,
            self._translator.t("dialog.choose_folder_title"),
            start_dir,
        )
        if chosen and chosen.casefold() not in {p.casefold() for p in current}:
            self.folder_list.addItem(chosen)

    def _remove_selected(self) -> None:
        for item in self.folder_list.selectedItems():
            self.folder_list.takeItem(self.folder_list.row(item))
