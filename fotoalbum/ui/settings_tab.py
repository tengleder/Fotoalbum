"""Settings tab hosting folder management, DB path, display, and deletion."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.application.config import DEFAULT_DATA_DIR

from .backup_panel import BackupRestorePanel
from .danger_zone_panel import DangerZonePanel
from .database_folder_bar import DatabaseFolderPanel
from .folder_bar import FolderSelectionPanel
from .i18n import SUPPORTED_LANGUAGES, Translator
from .styles import (
    DEFAULT_FONT_POINT_SIZE,
    MAX_FONT_POINT_SIZE,
    MIN_FONT_POINT_SIZE,
    PANEL_STYLE,
    SETTINGS_TAB_STYLE,
    clamp_font_size,
)

_MAX_CONTENT_WIDTH = 960


class SettingsTab(QWidget):
    """Group folders, database path, language, font scaling, and delete flag."""

    language_changed = Signal(str)
    font_size_changed = Signal(int)
    data_dir_changed = Signal(object)
    allow_deletion_changed = Signal(bool)
    backup_requested = Signal()
    restore_requested = Signal()
    reset_databases_requested = Signal()

    def __init__(
        self,
        translator: Translator,
        *,
        initial_folders: tuple[Path, ...] = (),
        initial_font_size: int = DEFAULT_FONT_POINT_SIZE,
        initial_data_dir: Path = DEFAULT_DATA_DIR,
        default_data_dir: Path = DEFAULT_DATA_DIR,
        initial_allow_deletion: bool = False,
        dialog_pause_callback: Callable[[bool], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the Settings tab cards inside a bounded scroll area."""
        super().__init__(parent)
        self.setObjectName("settingsTab")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(SETTINGS_TAB_STYLE)
        self.folder_panel: FolderSelectionPanel = FolderSelectionPanel(
            translator,
            initial_folders=initial_folders,
            dialog_pause_callback=dialog_pause_callback,
        )
        self.database_panel: DatabaseFolderPanel = DatabaseFolderPanel(
            translator,
            initial_data_dir=initial_data_dir,
            default_data_dir=default_data_dir,
            dialog_pause_callback=dialog_pause_callback,
        )

        self.display_frame: QFrame = QFrame()
        self.display_frame.setObjectName("panel")
        self.display_frame.setStyleSheet(PANEL_STYLE)
        self.display_frame.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum
        )
        self.display_title_label: QLabel = QLabel()
        self.display_title_label.setStyleSheet("font-weight: bold;")

        self.language_label: QLabel = QLabel()
        self.language_selector: QComboBox = QComboBox()
        self.language_selector.setFixedWidth(220)
        for code in SUPPORTED_LANGUAGES:
            self.language_selector.addItem(translator.t(f"language.{code}"), code)
        idx = self.language_selector.findData(translator.language)
        if idx >= 0:
            self.language_selector.setCurrentIndex(idx)

        clamped_size = clamp_font_size(initial_font_size)
        self.font_size_label: QLabel = QLabel()
        self.font_size_slider: QSlider = QSlider(Qt.Orientation.Horizontal)
        self.font_size_slider.setRange(MIN_FONT_POINT_SIZE, MAX_FONT_POINT_SIZE)
        self.font_size_slider.setValue(clamped_size)
        self.font_size_slider.setFixedWidth(220)
        self.font_size_spinbox: QSpinBox = QSpinBox()
        self.font_size_spinbox.setRange(MIN_FONT_POINT_SIZE, MAX_FONT_POINT_SIZE)
        self.font_size_spinbox.setValue(clamped_size)
        self.font_size_spinbox.setSuffix(" pt")
        self.font_size_hint_label: QLabel = QLabel()
        self.font_size_hint_label.setWordWrap(True)
        self.font_size_hint_label.setStyleSheet("color: #4a5568;")

        self.deletion_frame: QFrame = QFrame()
        self.deletion_frame.setObjectName("panel")
        self.deletion_frame.setStyleSheet(PANEL_STYLE)
        self.deletion_frame.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum
        )
        self.deletion_title_label: QLabel = QLabel()
        self.deletion_title_label.setStyleSheet("font-weight: bold;")
        self.allow_deletion_checkbox: QCheckBox = QCheckBox()
        self.allow_deletion_checkbox.setChecked(initial_allow_deletion)
        self.allow_deletion_hint_label: QLabel = QLabel()
        self.allow_deletion_hint_label.setWordWrap(True)
        self.allow_deletion_hint_label.setStyleSheet("color: #9b2c2c;")
        self.backup_panel: BackupRestorePanel = BackupRestorePanel(translator)
        self.danger_zone_panel: DangerZonePanel = DangerZonePanel(translator)

        self._build_layout()
        self._connect_signals()
        self.retranslate_ui(translator)

    def _build_layout(self) -> None:
        font_row = QHBoxLayout()
        font_row.setSpacing(10)
        font_row.addWidget(self.font_size_slider)
        font_row.addWidget(self.font_size_spinbox)
        font_row.addStretch()

        form = QFormLayout()
        form.setVerticalSpacing(12)
        form.setHorizontalSpacing(14)
        form.addRow(self.language_label, self.language_selector)
        form.addRow(self.font_size_label, font_row)

        display_layout = QVBoxLayout(self.display_frame)
        display_layout.setContentsMargins(16, 14, 16, 14)
        display_layout.setSpacing(10)
        display_layout.addWidget(self.display_title_label)
        display_layout.addLayout(form)
        display_layout.addWidget(self.font_size_hint_label)

        deletion_layout = QVBoxLayout(self.deletion_frame)
        deletion_layout.setContentsMargins(16, 14, 16, 14)
        deletion_layout.setSpacing(8)
        deletion_layout.addWidget(self.deletion_title_label)
        deletion_layout.addWidget(self.allow_deletion_checkbox)
        deletion_layout.addWidget(self.allow_deletion_hint_label)

        content = QWidget()
        content.setMaximumWidth(_MAX_CONTENT_WIDTH)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(8, 10, 8, 10)
        content_layout.setSpacing(14)
        content_layout.addWidget(self.folder_panel)
        content_layout.addWidget(self.database_panel)
        content_layout.addWidget(self.display_frame)
        content_layout.addWidget(self.deletion_frame)
        content_layout.addWidget(self.backup_panel)
        content_layout.addWidget(self.danger_zone_panel)
        content_layout.addStretch()

        wrapper = QWidget()
        wrapper_layout = QHBoxLayout(wrapper)
        wrapper_layout.setContentsMargins(0, 0, 0, 0)
        wrapper_layout.addWidget(content, stretch=1)
        wrapper_layout.addStretch()

        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(wrapper)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(scroll)

    def _connect_signals(self) -> None:
        self.database_panel.data_dir_changed.connect(self.data_dir_changed.emit)
        self.language_selector.currentIndexChanged.connect(self._on_language_changed)
        self.font_size_slider.valueChanged.connect(self._on_font_slider_changed)
        self.font_size_spinbox.valueChanged.connect(self._on_font_spinbox_changed)
        self.allow_deletion_checkbox.toggled.connect(self.allow_deletion_changed.emit)
        self.backup_panel.backup_requested.connect(self.backup_requested.emit)
        self.backup_panel.restore_requested.connect(self.restore_requested.emit)
        self.danger_zone_panel.reset_requested.connect(
            self.reset_databases_requested.emit
        )

    def set_allow_deletion(self, allowed: bool) -> None:
        """Sync the deletion checkbox from persisted settings without signals."""
        self.allow_deletion_checkbox.blockSignals(True)
        self.allow_deletion_checkbox.setChecked(allowed)
        self.allow_deletion_checkbox.blockSignals(False)

    def _on_language_changed(self) -> None:
        code = self.language_selector.currentData()
        if isinstance(code, str):
            self.language_changed.emit(code)

    def _on_font_slider_changed(self, value: int) -> None:
        if self.font_size_spinbox.value() != value:
            self.font_size_spinbox.setValue(value)
        self.font_size_changed.emit(value)

    def _on_font_spinbox_changed(self, value: int) -> None:
        if self.font_size_slider.value() != value:
            self.font_size_slider.setValue(value)
        self.font_size_changed.emit(value)

    def set_busy(self, busy: bool) -> None:
        """Disable editable folder and database controls during a library sync."""
        self.folder_panel.set_busy(busy)
        self.database_panel.set_busy(busy)
        self.backup_panel.set_busy(busy)
        self.danger_zone_panel.set_busy(busy)

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh all settings labels in the active language."""
        self.folder_panel.retranslate_ui(translator)
        self.database_panel.retranslate_ui(translator)
        self.backup_panel.retranslate_ui(translator)
        self.danger_zone_panel.retranslate_ui(translator)
        self.display_title_label.setText(translator.t("label.display_section"))
        self.language_label.setText(translator.t("label.language"))
        self.font_size_label.setText(translator.t("label.font_size"))
        self.font_size_hint_label.setText(translator.t("label.font_size_hint"))
        self.deletion_title_label.setText(translator.t("label.deletion_section"))
        self.allow_deletion_checkbox.setText(
            translator.t("checkbox.allow_picture_deletion")
        )
        self.allow_deletion_hint_label.setText(
            translator.t("label.allow_picture_deletion_hint")
        )
