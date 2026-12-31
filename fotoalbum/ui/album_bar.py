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
        """Initialize album selector dropdown, create/view buttons, and hint."""
        super().__init__(parent)
        self.setObjectName("panel")
        self.setStyleSheet(PANEL_STYLE)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self._translator = translator
        self._albums: tuple[Album, ...] = ()
        self._active_album_id: int | None = None
        self._updating = False

        self.title_label: QLabel = QLabel()
        self.title_label.setStyleSheet("font-weight: bold;")
        self.album_combo: QComboBox = QComboBox()
        self.album_combo.setMinimumWidth(240)
        self.new_album_button: QPushButton = QPushButton()
        self.new_album_button.setStyleSheet(PRIMARY_BUTTON_STYLE)
        self.view_album_button: QPushButton = QPushButton()
        self.view_album_button.setStyleSheet(SECONDARY_BUTTON_STYLE)

        self.hint_label: QLabel = QLabel()
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("color: #276749; font-weight: bold;")
        self.hint_label.setVisible(False)

        self._build_layout()
        self._connect_signals()
        self.set_albums((), None)
        self.retranslate_ui(translator)

    def _build_layout(self) -> None:
        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        top_row.addWidget(self.title_label)
        top_row.addWidget(self.album_combo)
        top_row.addWidget(self.new_album_button)
        top_row.addWidget(self.view_album_button)
        top_row.addStretch()

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 8, 12, 8)
        root.setSpacing(6)
        root.addLayout(top_row)
        root.addWidget(self.hint_label)

    def _connect_signals(self) -> None:
        self.album_combo.currentIndexChanged.connect(self._on_combo_changed)
        self.new_album_button.clicked.connect(self.create_album_requested.emit)
        self.view_album_button.clicked.connect(self._on_view_clicked)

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
        has_active = self.selected_album_id() is not None
        self.view_album_button.setEnabled(has_active)
        self.hint_label.setVisible(has_active)

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh all labels and dropdown text in the active language."""
        self._translator = translator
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
        has_active = album_id is not None
        self.view_album_button.setEnabled(has_active)
        self.hint_label.setVisible(has_active)
        self.active_album_changed.emit(album_id)

    def _on_view_clicked(self) -> None:
        album_id = self.selected_album_id()
        if album_id is not None:
            self.open_album_requested.emit(album_id)
