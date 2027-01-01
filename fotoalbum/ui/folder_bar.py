"""Clean card panel for managing one or more source picture folders."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.application.config import default_pictures_dir
from fotoalbum.domain.reference_check import normalize_path_key

from .i18n import Translator
from .styles import (
    PANEL_STYLE,
    PRIMARY_BUTTON_STYLE,
    PROGRESS_BAR_STYLE,
    SECONDARY_BUTTON_STYLE,
)

_LIST_STYLE = (
    "QListWidget { background-color: #ffffff; border: 1px solid #cbd5e0; "
    "border-radius: 4px; padding: 4px; }"
)


def _safe_start_dir(current_folders: tuple[str, ...]) -> str:
    """Choose a responsive start folder instead of entering a huge archive."""
    if not current_folders:
        return ""
    last = Path(current_folders[-1])
    if last.parent != last and last.parent.is_dir():
        return str(last.parent)
    return str(last) if last.is_dir() else ""


class FolderSelectionPanel(QFrame):
    """Allow users to add/remove folders, start loading, and monitor progress."""

    load_requested = Signal()
    cancel_requested = Signal()

    def __init__(
        self,
        translator: Translator,
        initial_folders: tuple[Path, ...] = (),
        *,
        dialog_pause_callback: Callable[[bool], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the folder list, helper text, actions, and progress bar."""
        super().__init__(parent)
        self.setObjectName("panel")
        self.setStyleSheet(PANEL_STYLE)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self._translator = translator
        self._dialog_pause_callback = dialog_pause_callback
        self._busy = False

        self.folders_label: QLabel = QLabel()
        self.folders_label.setStyleSheet("font-weight: bold;")
        self.folders_hint_label: QLabel = QLabel()
        self.folders_hint_label.setWordWrap(True)
        self.folders_hint_label.setStyleSheet("color: #4a5568;")

        self.folder_list: QListWidget = QListWidget()
        self.folder_list.setFixedHeight(132)
        self.folder_list.setStyleSheet(_LIST_STYLE)

        self.recursive_checkbox: QCheckBox = QCheckBox()
        self.recursive_checkbox.setChecked(True)

        self.add_button: QPushButton = QPushButton()
        self.add_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.add_default_pictures_button: QPushButton = QPushButton()
        self.add_default_pictures_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.remove_button: QPushButton = QPushButton()
        self.remove_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.load_button: QPushButton = QPushButton()
        self.load_button.setMinimumHeight(38)
        self.load_button.setStyleSheet(PRIMARY_BUTTON_STYLE)

        self.progress_container: QWidget = QWidget()
        self.progress_container.setVisible(False)
        self.progress_label: QLabel = QLabel()
        self.progress_label.setWordWrap(True)
        self.progress_label.setStyleSheet("color: #1a365d; font-weight: bold;")
        self.progress_bar: QProgressBar = QProgressBar()
        self.progress_bar.setStyleSheet(PROGRESS_BAR_STYLE)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setRange(0, 0)
        self.cancel_button: QPushButton = QPushButton()
        self.cancel_button.setStyleSheet(SECONDARY_BUTTON_STYLE)

        self.set_folders(initial_folders)
        self._build_layout()
        self._connect_signals()
        self._sync_remove_enabled()
        self.retranslate_ui(translator)

    def _build_layout(self) -> None:
        button_row = QHBoxLayout()
        button_row.setSpacing(10)
        button_row.addWidget(self.add_button)
        button_row.addWidget(self.add_default_pictures_button)
        button_row.addWidget(self.remove_button)
        button_row.addStretch()
        button_row.addWidget(self.load_button)

        progress_bar_row = QHBoxLayout()
        progress_bar_row.setSpacing(10)
        progress_bar_row.addWidget(self.progress_bar, stretch=1)
        progress_bar_row.addWidget(self.cancel_button)

        progress_layout = QVBoxLayout(self.progress_container)
        progress_layout.setContentsMargins(0, 4, 0, 0)
        progress_layout.setSpacing(6)
        progress_layout.addWidget(self.progress_label)
        progress_layout.addLayout(progress_bar_row)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)
        root.addWidget(self.folders_label)
        root.addWidget(self.folders_hint_label)
        root.addWidget(self.folder_list)
        root.addWidget(self.recursive_checkbox)
        root.addLayout(button_row)
        root.addWidget(self.progress_container)

    def _connect_signals(self) -> None:
        self.folder_list.itemSelectionChanged.connect(self._sync_remove_enabled)
        self.add_button.clicked.connect(self._choose_folder)
        self.add_default_pictures_button.clicked.connect(
            self._add_default_pictures_folder
        )
        self.remove_button.clicked.connect(self._remove_selected)
        self.load_button.clicked.connect(self.load_requested.emit)
        self.cancel_button.clicked.connect(self.cancel_requested.emit)

    def _sync_remove_enabled(self) -> None:
        has_selection = bool(self.folder_list.selectedItems())
        self.remove_button.setEnabled((not self._busy) and has_selection)
        pic_dir = default_pictures_dir()
        existing = {normalize_path_key(Path(p)) for p in self.selected_folders()}
        can_add_default = (
            (not self._busy)
            and pic_dir.is_dir()
            and normalize_path_key(pic_dir) not in existing
        )
        self.add_default_pictures_button.setEnabled(can_add_default)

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
        self._sync_remove_enabled()

    def set_progress(
        self,
        completed: int,
        total: int,
        status_text: str,
        bar_format: str,
    ) -> None:
        """Update inline scan/index status text and progress bar display."""
        self.progress_label.setText(status_text)
        if total <= 0:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, total)
            self.progress_bar.setValue(completed)
        self.progress_bar.setFormat(bar_format)

    def set_busy(self, busy: bool) -> None:
        """Toggle folder controls and inline progress display during sync."""
        self._busy = busy
        for widget in (
            self.folder_list,
            self.add_button,
            self.recursive_checkbox,
            self.load_button,
        ):
            widget.setEnabled(not busy)
        self.progress_container.setVisible(busy)
        if busy:
            self.progress_bar.setRange(0, 0)
        self._sync_remove_enabled()

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh all labels and button texts in the active language."""
        self._translator = translator
        self.folders_label.setText(translator.t("label.folders_section"))
        self.folders_hint_label.setText(translator.t("label.folders_hint"))
        self.add_button.setText(translator.t("button.add_folder"))
        self.add_default_pictures_button.setText(
            translator.t("button.add_default_pictures_folder")
        )
        self.remove_button.setText(translator.t("button.remove_folder"))
        self.recursive_checkbox.setText(translator.t("checkbox.include_subfolders"))
        self.load_button.setText(translator.t("button.scan"))
        self.cancel_button.setText(translator.t("button.cancel"))

    def _choose_folder(self) -> None:
        current = self.selected_folders()
        start_dir = _safe_start_dir(current)
        if self._dialog_pause_callback is not None:
            self._dialog_pause_callback(True)
        try:
            chosen = QFileDialog.getExistingDirectory(
                self,
                self._translator.t("dialog.choose_folder_title"),
                start_dir,
                QFileDialog.Option.ShowDirsOnly
                | QFileDialog.Option.DontResolveSymlinks,
            )
        finally:
            if self._dialog_pause_callback is not None:
                self._dialog_pause_callback(False)
        if chosen:
            normalized = Path(chosen)
            existing = {normalize_path_key(Path(p)) for p in current}
            if normalize_path_key(normalized) not in existing:
                self.folder_list.addItem(str(normalized))
                self._sync_remove_enabled()

    def _add_default_pictures_folder(self) -> None:
        pic_dir = default_pictures_dir()
        if not pic_dir.is_dir():
            return
        existing = {normalize_path_key(Path(p)) for p in self.selected_folders()}
        if normalize_path_key(pic_dir) not in existing:
            self.folder_list.addItem(str(pic_dir))
            self._sync_remove_enabled()

    def _remove_selected(self) -> None:
        for item in self.folder_list.selectedItems():
            self.folder_list.takeItem(self.folder_list.row(item))
        self._sync_remove_enabled()
