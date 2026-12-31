"""Toolbar controlling 4:3 picture size, full-window toggle, and item count."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QWidget

from .gallery_delegate import DEFAULT_TILE_WIDTH, MAX_TILE_WIDTH, MIN_TILE_WIDTH
from .i18n import Translator
from .styles import SECONDARY_BUTTON_STYLE

_SIZE_STEP = 20


class PreviewToolbar(QWidget):
    """Provide Smaller/Slider/Larger/Full-window picture size controls."""

    tile_width_changed = Signal(int)
    full_window_toggled = Signal(bool)

    def __init__(
        self,
        translator: Translator,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize zoom buttons, slider, full-window toggle, and count."""
        super().__init__(parent)
        self.size_label: QLabel = QLabel()
        self.smaller_button: QPushButton = QPushButton()
        self.smaller_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.size_slider: QSlider = QSlider(Qt.Orientation.Horizontal)
        self.size_slider.setRange(MIN_TILE_WIDTH, MAX_TILE_WIDTH)
        self.size_slider.setValue(DEFAULT_TILE_WIDTH)
        self.size_slider.setFixedWidth(180)
        self.larger_button: QPushButton = QPushButton()
        self.larger_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.full_window_button: QPushButton = QPushButton()
        self.full_window_button.setCheckable(True)
        self.full_window_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.count_label: QLabel = QLabel()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self.size_label)
        layout.addWidget(self.smaller_button)
        layout.addWidget(self.size_slider)
        layout.addWidget(self.larger_button)
        layout.addWidget(self.full_window_button)
        layout.addStretch()
        layout.addWidget(self.count_label)

        self.smaller_button.clicked.connect(lambda: self._step_slider(-_SIZE_STEP))
        self.larger_button.clicked.connect(lambda: self._step_slider(_SIZE_STEP))
        self.size_slider.valueChanged.connect(self._on_slider_changed)
        self.full_window_button.toggled.connect(self.full_window_toggled.emit)
        self.retranslate_ui(translator)

    def _step_slider(self, delta: int) -> None:
        if self.full_window_button.isChecked():
            self.full_window_button.setChecked(False)
        self.size_slider.setValue(self.size_slider.value() + delta)

    def _on_slider_changed(self, value: int) -> None:
        if self.full_window_button.isChecked():
            self.full_window_button.setChecked(False)
        self.tile_width_changed.emit(value)

    def set_count_text(self, text: str) -> None:
        """Update the right-aligned picture count label."""
        self.count_label.setText(text)

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh labels in the active language."""
        self.size_label.setText(translator.t("label.tile_size"))
        self.smaller_button.setText(translator.t("button.size_smaller"))
        self.larger_button.setText(translator.t("button.size_larger"))
        self.full_window_button.setText(translator.t("button.size_full"))
