"""Compact bar for selecting the active default album on the Pictures tab."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.domain.models import Album

from .i18n import Translator
from .styles import PANEL_STYLE, PRIMARY_BUTTON_STYLE, SECONDARY_BUTTON_STYLE

_ACTIVE_PANEL_STYLE = (
    "QFrame#panel { background-color: #dcfce7; border: 3px solid #15803d; "
    "border-radius: 8px; }"
)
_ACTIVE_BADGE_STYLE = (
    "QLabel { background-color: #15803d; color: #ffffff; font-weight: bold; "
    "border-radius: 4px; padding: 4px 10px; }"
)
_ACTIVE_COMBO_STYLE = (
    "QComboBox { border: 2px solid #15803d; border-radius: 4px; "
    "background-color: #ffffff; color: #14532d; font-weight: bold; padding: 4px 8px; }"
)


class ActiveAlbumBar(QFrame):
    """Choose the default album for one-click photo adding in the preview grid."""

    active_album_changed = Signal(object)
    create_album_requested = Signal()
    open_album_requested = Signal(int)

    def __init__(
        self,
        translator: Translator,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize album selector dropdown, status badge, buttons, and hint."""
        super().__init__(parent)
        self.setObjectName("panel")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self._translator = translator
        self._albums: tuple[Album, ...] = ()
        self._active_album_id: int | None = None
        self._updating = False

        self.active_badge_label: QLabel = QLabel()
        self.active_badge_label.setStyleSheet(_ACTIVE_BADGE_STYLE)
        self.active_badge_label.setVisible(False)
        self.title_label: QLabel = QLabel()
        self.title_label.setStyleSheet("font-weight: bold;")
        self.album_combo: QComboBox = QComboBox()
        self.album_combo.setMinimumWidth(250)
        self.new_album_button: QPushButton = QPushButton()
        self.new_album_button.setStyleSheet(PRIMARY_BUTTON_STYLE)
        self.view_album_button: QPushButton = QPushButton()
        self.view_album_button.setStyleSheet(SECONDARY_BUTTON_STYLE)

        self.hint_label: QLabel = QLabel()
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("color: #14532d; font-weight: bold;")
        self.hint_label.setVisible(False)

        self._build_layout()
        self._connect_signals()
        self.set_albums((), None)
        self.retranslate_ui(translator)

    def _build_layout(self) -> None:
        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        top_row.addWidget(self.active_badge_label)
        top_row.addWidget(self.title_label)
        top_row.addWidget(self.album_combo)
        top_row.addWidget(self.new_album_button)
        top_row.addWidget(self.view_album_button)
        top_row.addStretch()

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(6)
        root.addLayout(top_row)
        root.addWidget(self.hint_label)

    def _connect_signals(self) -> None:
        self.album_combo.currentIndexChanged.connect(self._on_combo_changed)
        self.new_album_button.clicked.connect(self.create_album_requested.emit)
        self.view_album_button.clicked.connect(self._on_view_clicked)

    def _apply_active_visuals(self, has_active: bool) -> None:
        self.setStyleSheet(_ACTIVE_PANEL_STYLE if has_active else PANEL_STYLE)
        self.active_badge_label.setVisible(has_active)
        self.title_label.setStyleSheet(
            "color: #14532d; font-weight: bold;" if has_active else "font-weight: bold;"
        )
        self.album_combo.setStyleSheet(_ACTIVE_COMBO_STYLE if has_active else "")
        self.view_album_button.setEnabled(has_active)
        self.hint_label.setVisible(has_active)

    def selected_album_id(self) -> int | None:
        """Return the currently selected active album ID, or ``None``."""
        data = self.album_combo.currentData()
        return data if isinstance(data, int) else None

    def set_albums(
        self,
        albums: tuple[Album, ...],
        active_album_id: int | None,
    ) -> None:
        """Populate the dropdown and sync active album state without feedback."""
        self._albums = albums
        self._active_album_id = active_album_id
        self._updating = True
        try:
            self.album_combo.clear()
            self.album_combo.addItem(self._translator.t("album.none_selected"), None)
            selected_index = 0
            for idx, album in enumerate(albums, start=1):
                label = f"{album.name} ({album.picture_count})"
                self.album_combo.addItem(label, album.album_id)
                if active_album_id is not None and album.album_id == active_album_id:
                    selected_index = idx
            self.album_combo.setCurrentIndex(selected_index)
        finally:
            self._updating = False
        self._apply_active_visuals(self.selected_album_id() is not None)

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh all labels and dropdown text in the active language."""
        self._translator = translator
        self.active_badge_label.setText(translator.t("album.active_badge"))
        self.title_label.setText(translator.t("label.active_album"))
        self.new_album_button.setText(translator.t("button.new_album"))
        self.view_album_button.setText(translator.t("button.view_album"))
        self.hint_label.setText(translator.t("album.click_hint"))
        self.set_albums(self._albums, self._active_album_id)

    def _on_combo_changed(self) -> None:
        if self._updating:
            return
        album_id = self.selected_album_id()
        self._active_album_id = album_id
        self._apply_active_visuals(album_id is not None)
        self.active_album_changed.emit(album_id)

    def _on_view_clicked(self) -> None:
        album_id = self.selected_album_id()
        if album_id is not None:
            self.open_album_requested.emit(album_id)
