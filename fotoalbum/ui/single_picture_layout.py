"""Layout builder for :class:`SinglePictureView` navigation and image canvas."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPixmap, QTransform
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.domain.metadata_models import normalize_rotation_deg
from fotoalbum.domain.models import PictureItem

from .gallery_model import format_picture_date
from .i18n import Translator
from .picture_info_panel import PictureInfoPanel
from .styles import (
    BACK_BUTTON_STYLE,
    DANGER_BUTTON_STYLE,
    FAVORITE_BUTTON_STYLE,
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
    info_button: QPushButton
    rotate_button: QPushButton
    favorite_button: QPushButton
    delete_button: QPushButton
    prev_button: QPushButton
    next_button: QPushButton
    info_label: QLabel
    image_label: QLabel
    info_panel: PictureInfoPanel


def rotate_pixmap(pixmap: QPixmap, degrees: int) -> QPixmap:
    """Return ``pixmap`` rotated clockwise by ``degrees`` (no-op for ``0``)."""
    angle = degrees % 360
    if angle == 0 or pixmap.isNull():
        return pixmap
    return pixmap.transformed(
        QTransform().rotate(angle),
        Qt.TransformationMode.SmoothTransformation,
    )


def format_single_viewer_caption(
    picture: PictureItem,
    index: int,
    total: int,
    translator: Translator,
) -> str:
    """Format filename, localized date, and position string for the caption row."""
    date_str = format_picture_date(picture, translator.language)
    pos_str = translator.t("viewer.position", current=index + 1, total=total)
    return f"{picture.file_name}  —  {date_str}  ({pos_str})"


def clean_rotations(rotations: dict[int, int]) -> dict[int, int]:
    """Return normalized non-zero ``{picture_id: rotation_deg}`` mappings."""
    cleaned: dict[int, int] = {}
    for pic_id, raw_deg in rotations.items():
        deg = normalize_rotation_deg(raw_deg)
        if deg != 0:
            cleaned[pic_id] = deg
    return cleaned


def logical_canvas_size(label: QWidget) -> QSize:
    """Return logical drawable viewport dimensions inside ``label``."""
    sz = label.size()
    return QSize(max(400, sz.width() - 8), max(300, sz.height() - 8))


def physical_canvas_size(label: QWidget, dpr: float) -> QSize:
    """Return physical HiDPI pixel dimensions inside ``label``."""
    scale = max(1.0, dpr)
    logical = logical_canvas_size(label)
    return QSize(round(logical.width() * scale), round(logical.height() * scale))


def original_cache_key(picture: PictureItem, target: QSize, rot: int) -> str:
    """Build cache key uniquely identifying path, mtime, rotation, and size."""
    return f"{picture.path}|{picture.mtime_ns}|{rot}|{target.width()}x{target.height()}"


def sync_favorite_button(
    button: QPushButton,
    picture: PictureItem | None,
    favorite_ids: frozenset[int],
    translator: Translator,
) -> None:
    """Update checkable heart button enabled/checked/text state."""
    enabled = picture is not None and picture.picture_id is not None
    is_fav = enabled and picture is not None and picture.picture_id in favorite_ids
    button.blockSignals(True)
    button.setEnabled(enabled)
    button.setChecked(is_fav)
    key = "button.favorite_remove" if is_fav else "button.favorite_add"
    button.setText(translator.t(key))
    button.blockSignals(False)


_COMPACT_NAV_STYLE: str = (
    "QPushButton { padding: 7px 10px; min-width: 76px; "
    "border: 1px solid #cbd5e0; border-radius: 4px; background-color: #ffffff; }"
    "QPushButton:hover { background-color: #edf2f7; }"
    "QPushButton:checked { background-color: #1d5fa7; color: #ffffff; "
    "border-color: #1e40af; }"
    "QPushButton:disabled { color: #a0aec0; background-color: #f7fafc; }"
)


def build_single_viewer_ui(
    parent: QWidget, translator: Translator
) -> SingleViewerWidgets:
    """Build the navigation bar, image canvas, and hidden Info & Note panel."""
    back_button = QPushButton()
    back_button.setStyleSheet(BACK_BUTTON_STYLE)
    info_button = QPushButton()
    info_button.setCheckable(True)
    info_button.setStyleSheet(_COMPACT_NAV_STYLE)
    rotate_button = QPushButton()
    rotate_button.setStyleSheet(_COMPACT_NAV_STYLE)
    favorite_button = QPushButton()
    favorite_button.setCheckable(True)
    favorite_button.setStyleSheet(FAVORITE_BUTTON_STYLE)
    delete_button = QPushButton()
    delete_button.setStyleSheet(DANGER_BUTTON_STYLE)
    delete_button.setVisible(False)
    prev_button = QPushButton()
    prev_button.setStyleSheet(_COMPACT_NAV_STYLE)
    next_button = QPushButton()
    next_button.setStyleSheet(_COMPACT_NAV_STYLE)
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
    top.setSpacing(6)
    top.addWidget(back_button)
    top.addStretch(1)
    top.addWidget(info_button)
    top.addWidget(rotate_button)
    top.addWidget(favorite_button)
    top.addWidget(delete_button)
    top.addWidget(prev_button)
    top.addWidget(next_button)

    info_panel = PictureInfoPanel(translator)
    info_panel.setVisible(False)
    content = QHBoxLayout()
    content.setSpacing(8)
    content.addWidget(image_label, stretch=1)
    content.addWidget(info_panel)

    root = QVBoxLayout(parent)
    root.setContentsMargins(0, 0, 0, 0)
    root.setSpacing(8)
    root.addLayout(top)
    root.addWidget(info_label)
    root.addLayout(content, stretch=1)

    return SingleViewerWidgets(
        back_button=back_button,
        info_button=info_button,
        rotate_button=rotate_button,
        favorite_button=favorite_button,
        delete_button=delete_button,
        prev_button=prev_button,
        next_button=next_button,
        info_label=info_label,
        image_label=image_label,
        info_panel=info_panel,
    )
