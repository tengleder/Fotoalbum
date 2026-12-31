"""Settings tab hosting folder management, language, and font-size controls."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .folder_bar import FolderSelectionPanel
from .i18n import SUPPORTED_LANGUAGES, Translator
from .styles import (
    DEFAULT_FONT_POINT_SIZE,
    MAX_FONT_POINT_SIZE,
    MIN_FONT_POINT_SIZE,
    PANEL_STYLE,
    clamp_font_size,
)


class SettingsTab(QWidget):
    """Group folders, language selection, and accessible font scaling (10–16 pt)."""

    language_changed = Signal(str)
    font_size_changed = Signal(int)

    def __init__(
        self,
        translator: Translator,
        *,
        initial_folders: tuple[Path, ...] = (),
        initial_font_size: int = DEFAULT_FONT_POINT_SIZE,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the Settings tab widgets and signals."""
        super().__init__(parent)
        self.folder_panel: FolderSelectionPanel = FolderSelectionPanel(
            translator, initial_folders=initial_folders
        )

        self.display_frame: QFrame = QFrame()
        self.display_frame.setObjectName("panel")
        self.display_frame.setStyleSheet(PANEL_STYLE)
        self.display_title_label: QLabel = QLabel()
        self.display_title_label.setStyleSheet("font-weight: bold;")

        self.language_label: QLabel = QLabel()
        self.language_selector: QComboBox = QComboBox()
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
        display_layout.setContentsMargins(14, 12, 14, 12)
        display_layout.setSpacing(10)
        display_layout.addWidget(self.display_title_label)
        display_layout.addLayout(form)
        display_layout.addWidget(self.font_size_hint_label)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 10, 8, 10)
        root.setSpacing(14)
        root.addWidget(self.folder_panel)
        root.addWidget(self.display_frame)
        root.addStretch()

    def _connect_signals(self) -> None:
        self.language_selector.currentIndexChanged.connect(self._on_language_changed)
        self.font_size_slider.valueChanged.connect(self._on_font_slider_changed)
        self.font_size_spinbox.valueChanged.connect(self._on_font_spinbox_changed)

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

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh all settings labels in the active language."""
        self.folder_panel.retranslate_ui(translator)
        self.display_title_label.setText(translator.t("label.display_section"))
        self.language_label.setText(translator.t("label.language"))
        self.font_size_label.setText(translator.t("label.font_size"))
        self.font_size_hint_label.setText(translator.t("label.font_size_hint"))
