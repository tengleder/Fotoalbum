"""Layout builder for the calm-teal People (Personen) face-detection tab."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.domain.face_models import (
    DEFAULT_MIN_FACE_SIZE_PCT,
    MAX_FACE_SIZE_PCT,
    MAX_FACES_SLIDER_ANY,
    MIN_FACE_SIZE_PCT,
)

from .i18n import Translator
from .preview_panel import PicturePreviewPanel
from .styles import (
    DEFAULT_FONT_POINT_SIZE,
    PEOPLE_PANEL_STYLE,
    PEOPLE_PRIMARY_BUTTON_STYLE,
    SECONDARY_BUTTON_STYLE,
)
from .thumbnail_loader import AsyncThumbnailLoader

_PEOPLE_COMBO_STYLE = (
    "QComboBox { border: 2px solid #0f766e; border-radius: 4px; "
    "background-color: #ffffff; color: #115e59; font-weight: bold; padding: 4px 8px; }"
)


@dataclass(frozen=True, slots=True)
class PeopleTabWidgets:
    """Typed widget handles owned by :class:`PeopleTab`."""

    badge_label: QLabel
    scan_button: QPushButton
    save_album_button: QPushButton
    summary_label: QLabel
    album_filter_label: QLabel
    album_filter_combo: QComboBox
    show_all_albums_button: QPushButton
    min_size_label: QLabel
    min_size_slider: QSlider
    min_size_value_label: QLabel
    max_faces_label: QLabel
    max_faces_slider: QSlider
    max_faces_value_label: QLabel
    strictness_label: QLabel
    strictness_combo: QComboBox
    filter_hint_label: QLabel
    preview_panel: PicturePreviewPanel


def build_people_tab_ui(
    parent: QWidget,
    loader: AsyncThumbnailLoader,
    translator: Translator,
    *,
    font_point_size: int = DEFAULT_FONT_POINT_SIZE,
) -> PeopleTabWidgets:
    """Assemble the top filter card and live preview grid for ``PeopleTab``."""
    badge_label = QLabel()
    badge_label.setStyleSheet(
        "color: #0f766e; font-weight: bold; letter-spacing: 0.5px;"
    )
    scan_button = QPushButton()
    scan_button.setStyleSheet(PEOPLE_PRIMARY_BUTTON_STYLE)
    save_album_button = QPushButton()
    save_album_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    save_album_button.setEnabled(False)

    summary_label = QLabel()
    summary_label.setWordWrap(True)
    summary_label.setStyleSheet("color: #115e59; font-weight: bold;")

    album_filter_label = QLabel()
    album_filter_label.setStyleSheet("color: #115e59; font-weight: bold;")
    album_filter_combo = QComboBox()
    album_filter_combo.setMinimumWidth(240)
    album_filter_combo.setStyleSheet(_PEOPLE_COMBO_STYLE)
    show_all_albums_button = QPushButton()
    show_all_albums_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    show_all_albums_button.setEnabled(False)

    min_size_label = QLabel()
    min_size_slider = QSlider(Qt.Orientation.Horizontal)
    min_size_slider.setRange(MIN_FACE_SIZE_PCT, MAX_FACE_SIZE_PCT)
    min_size_slider.setValue(DEFAULT_MIN_FACE_SIZE_PCT)
    min_size_slider.setMinimumWidth(140)
    min_size_value_label = QLabel()
    min_size_value_label.setMinimumWidth(46)

    max_faces_label = QLabel()
    max_faces_slider = QSlider(Qt.Orientation.Horizontal)
    max_faces_slider.setRange(1, MAX_FACES_SLIDER_ANY)
    max_faces_slider.setValue(MAX_FACES_SLIDER_ANY)
    max_faces_slider.setMinimumWidth(140)
    max_faces_value_label = QLabel()
    max_faces_value_label.setMinimumWidth(68)

    strictness_label = QLabel()
    strictness_combo = QComboBox()
    strictness_combo.setMinimumWidth(120)
    strictness_combo.addItem("", "loose")
    strictness_combo.addItem("", "normal")
    strictness_combo.addItem("", "strict")
    strictness_combo.setCurrentIndex(1)

    header_row = QHBoxLayout()
    header_row.setSpacing(10)
    header_row.addWidget(badge_label)
    header_row.addWidget(summary_label, stretch=1)
    header_row.addWidget(scan_button)
    header_row.addWidget(save_album_button)

    album_row = QHBoxLayout()
    album_row.setSpacing(10)
    album_row.addWidget(album_filter_label)
    album_row.addWidget(album_filter_combo)
    album_row.addWidget(show_all_albums_button)
    album_row.addStretch()

    filter_row = QHBoxLayout()
    filter_row.setSpacing(10)
    filter_row.addWidget(min_size_label)
    filter_row.addWidget(min_size_slider)
    filter_row.addWidget(min_size_value_label)
    filter_row.addSpacing(14)
    filter_row.addWidget(max_faces_label)
    filter_row.addWidget(max_faces_slider)
    filter_row.addWidget(max_faces_value_label)
    filter_row.addSpacing(14)
    filter_row.addWidget(strictness_label)
    filter_row.addWidget(strictness_combo)
    filter_row.addStretch()

    filter_hint_label = QLabel()
    filter_hint_label.setWordWrap(True)
    filter_hint_label.setStyleSheet("color: #334155;")

    panel = QFrame(parent)
    panel.setObjectName("panel")
    panel.setStyleSheet(PEOPLE_PANEL_STYLE)
    panel_layout = QVBoxLayout(panel)
    panel_layout.setContentsMargins(12, 10, 12, 10)
    panel_layout.setSpacing(8)
    panel_layout.addLayout(header_row)
    panel_layout.addLayout(album_row)
    panel_layout.addLayout(filter_row)
    panel_layout.addWidget(filter_hint_label)

    preview_panel = PicturePreviewPanel(
        loader, translator, font_point_size=font_point_size
    )

    root = QVBoxLayout(parent)
    root.setContentsMargins(6, 8, 6, 6)
    root.setSpacing(8)
    root.addWidget(panel)
    root.addWidget(preview_panel, stretch=1)

    return PeopleTabWidgets(
        badge_label=badge_label,
        scan_button=scan_button,
        save_album_button=save_album_button,
        summary_label=summary_label,
        album_filter_label=album_filter_label,
        album_filter_combo=album_filter_combo,
        show_all_albums_button=show_all_albums_button,
        min_size_label=min_size_label,
        min_size_slider=min_size_slider,
        min_size_value_label=min_size_value_label,
        max_faces_label=max_faces_label,
        max_faces_slider=max_faces_slider,
        max_faces_value_label=max_faces_value_label,
        strictness_label=strictness_label,
        strictness_combo=strictness_combo,
        filter_hint_label=filter_hint_label,
        preview_panel=preview_panel,
    )
