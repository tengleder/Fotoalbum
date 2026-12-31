"""Settings card for selecting the folder holding the SQLite databases."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .i18n import Translator
from .styles import PANEL_STYLE, SECONDARY_BUTTON_STYLE

_PATH_EDIT_STYLE = (
    "QLineEdit { background-color: #ffffff; border: 1px solid #cbd5e0; "
    "border-radius: 4px; padding: 6px 8px; }"
)


class DatabaseFolderPanel(QFrame):
    """Display and change the folder storing catalog and thumbnail databases."""

    data_dir_changed = Signal(object)

    def __init__(
        self,
        translator: Translator,
        *,
        initial_data_dir: Path,
        default_data_dir: Path,
        dialog_pause_callback: Callable[[bool], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the database folder selector card."""
        super().__init__(parent)
        self.setObjectName("panel")
        self.setStyleSheet(PANEL_STYLE)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self._translator = translator
        self._default_dir = default_data_dir
        self._current_dir = initial_data_dir
        self._dialog_pause_callback = dialog_pause_callback
        self._busy = False

        self.title_label: QLabel = QLabel()
        self.title_label.setStyleSheet("font-weight: bold;")
        self.hint_label: QLabel = QLabel()
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("color: #4a5568;")

        self.path_edit: QLineEdit = QLineEdit()
        self.path_edit.setReadOnly(True)
        self.path_edit.setStyleSheet(_PATH_EDIT_STYLE)

        self.choose_button: QPushButton = QPushButton()
        self.choose_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.reset_button: QPushButton = QPushButton()
        self.reset_button.setStyleSheet(SECONDARY_BUTTON_STYLE)

        self._build_layout()
        self._connect_signals()
        self.set_data_dir(initial_data_dir)
        self.retranslate_ui(translator)

    def _build_layout(self) -> None:
        path_row = QHBoxLayout()
        path_row.setSpacing(10)
        path_row.addWidget(self.path_edit, stretch=1)
        path_row.addWidget(self.choose_button)
        path_row.addWidget(self.reset_button)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)
        root.addWidget(self.title_label)
        root.addWidget(self.hint_label)
        root.addLayout(path_row)

    def _connect_signals(self) -> None:
        self.choose_button.clicked.connect(self._choose_folder)
        self.reset_button.clicked.connect(self._reset_to_default)

    def _sync_reset_enabled(self) -> None:
        is_default = self._current_dir.resolve() == self._default_dir.resolve()
        self.reset_button.setEnabled((not self._busy) and (not is_default))

    def current_data_dir(self) -> Path:
        """Return the currently displayed database folder path."""
        return self._current_dir

    def set_data_dir(self, data_dir: Path) -> None:
        """Display ``data_dir`` and update tooltip and reset button state."""
        self._current_dir = data_dir
        text = str(data_dir)
        self.path_edit.setText(text)
        self.path_edit.setToolTip(text)
        self._sync_reset_enabled()

    def set_busy(self, busy: bool) -> None:
        """Disable folder changes while a background library sync is active."""
        self._busy = busy
        self.choose_button.setEnabled(not busy)
        self.path_edit.setEnabled(not busy)
        self._sync_reset_enabled()

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh all labels and button texts in the active language."""
        self._translator = translator
        self.title_label.setText(translator.t("label.database_section"))
        self.hint_label.setText(translator.t("label.database_hint"))
        self.choose_button.setText(translator.t("button.choose_database_folder"))
        self.reset_button.setText(translator.t("button.reset_database_folder"))

    def _choose_folder(self) -> None:
        if self._current_dir.is_dir():
            start_dir = str(self._current_dir)
        elif (
            self._current_dir.parent != self._current_dir
            and self._current_dir.parent.is_dir()
        ):
            start_dir = str(self._current_dir.parent)
        else:
            start_dir = ""
        if self._dialog_pause_callback is not None:
            self._dialog_pause_callback(True)
        try:
            chosen = QFileDialog.getExistingDirectory(
                self,
                self._translator.t("dialog.choose_database_folder_title"),
                start_dir,
                QFileDialog.Option.ShowDirsOnly
                | QFileDialog.Option.DontResolveSymlinks,
            )
        finally:
            if self._dialog_pause_callback is not None:
                self._dialog_pause_callback(False)
        if chosen:
            self.data_dir_changed.emit(Path(chosen))

    def _reset_to_default(self) -> None:
        self.data_dir_changed.emit(self._default_dir)
