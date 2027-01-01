"""Layout builder for :class:`SinglePictureView` navigation and image canvas."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .styles import (
    BACK_BUTTON_STYLE,
    DANGER_BUTTON_STYLE,
    FAVORITE_BUTTON_STYLE,
    SECONDARY_BUTTON_STYLE,
)

CANVAS_STYLE: str = "background-color: #eef2f7; border-radius: 6px;"
MISSING_NOTICE_STYLE: str = (
    "background-color: #fffbeb; border: 2px solid #d97706; border-radius: 6px; "
    "color: #78350f; padding: 24px; font-weight: bold;"
)


@dataclass(frozen=True, slots=True)
class SingleViewerWidgets:
    """Typed widget handles owned by :class:`SinglePictureView`."""

    back_button: QPushButton
    favorite_button: QPushButton
    delete_button: QPushButton
    prev_button: QPushButton
    next_button: QPushButton
    info_label: QLabel
    image_label: QLabel


def build_single_viewer_ui(parent: QWidget) -> SingleViewerWidgets:
    """Build the Back/Info/Delete/Prev/Next bar and centered image canvas."""
    back_button = QPushButton()
    back_button.setStyleSheet(BACK_BUTTON_STYLE)
    favorite_button = QPushButton()
    favorite_button.setCheckable(True)
    favorite_button.setStyleSheet(FAVORITE_BUTTON_STYLE)
    delete_button = QPushButton()
    delete_button.setStyleSheet(DANGER_BUTTON_STYLE)
    delete_button.setVisible(False)
    prev_button = QPushButton()
    prev_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    next_button = QPushButton()
    next_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    info_label = QLabel()
    info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    info_label.setWordWrap(True)

    image_label = QLabel()
    image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    image_label.setWordWrap(True)
    image_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
    image_label.setStyleSheet(CANVAS_STYLE)
    image_label.setMinimumSize(320, 220)

    top = QHBoxLayout()
    top.setSpacing(10)
    top.addWidget(back_button)
    top.addWidget(info_label, stretch=1)
    top.addWidget(favorite_button)
    top.addWidget(delete_button)
    top.addWidget(prev_button)
    top.addWidget(next_button)

    root = QVBoxLayout(parent)
    root.setContentsMargins(0, 0, 0, 0)
    root.setSpacing(8)
    root.addLayout(top)
    root.addWidget(image_label, stretch=1)

    return SingleViewerWidgets(
        back_button=back_button,
        favorite_button=favorite_button,
        delete_button=delete_button,
        prev_button=prev_button,
        next_button=next_button,
        info_label=info_label,
        image_label=image_label,
    )
