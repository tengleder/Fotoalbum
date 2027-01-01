"""Source selector and optional deletion bar for the Bildbetrachter tab."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.domain.models import FAVORITES_ALBUM_NAME, Album, PictureItem

from .i18n import Translator
from .styles import (
    DANGER_BUTTON_STYLE,
    FAVORITE_BUTTON_STYLE,
    SECONDARY_BUTTON_STYLE,
    TOGGLE_DELETE_BUTTON_STYLE,
)

_VIEWER_BAR_STYLE = (
    "QFrame#panel { background-color: #dcebfb; border: 2px solid #1d5fa7; "
    "border-radius: 8px; }"
)
_VIEWER_BADGE_STYLE = (
    "QLabel { background-color: #1d5fa7; color: #ffffff; font-weight: bold; "
    "border-radius: 4px; padding: 4px 10px; }"
)
_VIEWER_COMBO_STYLE = (
    "QComboBox { border: 2px solid #1d5fa7; border-radius: 4px; "
    "background-color: #ffffff; color: #1e3a8a; font-weight: bold; padding: 4px 8px; }"
)


class ViewerSourceBar(QFrame):
    """Switch between All pictures and albums, plus optional delete row."""

    source_changed = Signal(object)
    favorites_requested = Signal()
    delete_mode_toggled = Signal(bool)
    delete_selected_requested = Signal()
    delete_cancelled = Signal()

    def __init__(
        self,
        translator: Translator,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the blue Viewer banner, source picker, and delete row."""
        super().__init__(parent)
        self.setObjectName("panel")
        self.setStyleSheet(_VIEWER_BAR_STYLE)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self._translator = translator
        self._albums: tuple[Album, ...] = ()
        self._selected_album_id: int | None = None
        self._delete_allowed = False
        self._marked_count = 0
        self._updating = False

        self.badge_label: QLabel = QLabel()
        self.badge_label.setStyleSheet(_VIEWER_BADGE_STYLE)
        self.title_label: QLabel = QLabel()
        self.title_label.setStyleSheet("color: #1e3a8a; font-weight: bold;")
        self.source_combo: QComboBox = QComboBox()
        self.source_combo.setMinimumWidth(260)
        self.source_combo.setStyleSheet(_VIEWER_COMBO_STYLE)

        self.show_all_button: QPushButton = QPushButton()
        self.show_all_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.show_all_button.setSizePolicy(
            QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed
        )
        self.show_all_button.setEnabled(False)

        self.favorites_button: QPushButton = QPushButton()
        self.favorites_button.setStyleSheet(FAVORITE_BUTTON_STYLE)
        self.favorites_button.setEnabled(False)

        self.delete_row_widget: QWidget = QWidget()
        self.delete_row_widget.setVisible(False)
        self.select_delete_button: QPushButton = QPushButton()
        self.select_delete_button.setCheckable(True)
        self.select_delete_button.setStyleSheet(TOGGLE_DELETE_BUTTON_STYLE)
        self.select_delete_button.setSizePolicy(
            QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed
        )
        self.delete_selected_button: QPushButton = QPushButton()
        self.delete_selected_button.setStyleSheet(DANGER_BUTTON_STYLE)
        self.delete_selected_button.setSizePolicy(
            QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed
        )
        self.delete_selected_button.setEnabled(False)
        self.cancel_delete_button: QPushButton = QPushButton()
        self.cancel_delete_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.cancel_delete_button.setSizePolicy(
            QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed
        )
        self.cancel_delete_button.setVisible(False)

        self.delete_hint_label: QLabel = QLabel()
        self.delete_hint_label.setWordWrap(True)
        self.delete_hint_label.setStyleSheet("color: #991b1b; font-weight: bold;")
        self.delete_hint_label.setVisible(False)

        self._build_layout()
        self._connect_signals()
        self.set_albums((), None)
        self.retranslate_ui(translator)

    def _build_layout(self) -> None:
        source_row = QHBoxLayout()
        source_row.setSpacing(10)
        source_row.addWidget(self.badge_label)
        source_row.addWidget(self.title_label)
        source_row.addWidget(self.source_combo)
        source_row.addWidget(self.show_all_button)
        source_row.addWidget(self.favorites_button)
        source_row.addStretch()

        delete_row = QHBoxLayout(self.delete_row_widget)
        delete_row.setContentsMargins(0, 2, 0, 0)
        delete_row.setSpacing(10)
        delete_row.addWidget(self.select_delete_button)
        delete_row.addWidget(self.delete_selected_button)
        delete_row.addWidget(self.cancel_delete_button)
        delete_row.addStretch()

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(6)
        root.addLayout(source_row)
        root.addWidget(self.delete_row_widget)
        root.addWidget(self.delete_hint_label)

    def _connect_signals(self) -> None:
        self.source_combo.currentIndexChanged.connect(self._on_combo_changed)
        self.show_all_button.clicked.connect(self._on_show_all_clicked)
        self.favorites_button.clicked.connect(self.favorites_requested.emit)
        self.select_delete_button.toggled.connect(self._on_delete_mode_toggled)
        self.delete_selected_button.clicked.connect(self.delete_selected_requested.emit)
        self.cancel_delete_button.clicked.connect(self.delete_cancelled.emit)

    def selected_album_id(self) -> int | None:
        """Return the selected album ID to view, or ``None`` for All pictures."""
        data = self.source_combo.currentData()
        return data if isinstance(data, int) else None

    def set_albums(
        self,
        albums: tuple[Album, ...],
        selected_album_id: int | None,
    ) -> None:
        """Populate source dropdown without emitting feedback signals."""
        self._albums = albums
        self._selected_album_id = selected_album_id
        self._updating = True
        try:
            self.source_combo.clear()
            self.source_combo.addItem(self._translator.t("viewer.all_pictures"), None)
            selected_index = 0
            for idx, album in enumerate(albums, start=1):
                label = f"{album.name} ({album.picture_count})"
                self.source_combo.addItem(label, album.album_id)
                if (
                    selected_album_id is not None
                    and album.album_id == selected_album_id
                ):
                    selected_index = idx
            self.source_combo.setCurrentIndex(selected_index)
        finally:
            self._updating = False
        self._selected_album_id = self.selected_album_id()
        self.show_all_button.setEnabled(self._selected_album_id is not None)
        fav_key = FAVORITES_ALBUM_NAME.casefold()
        self.favorites_button.setEnabled(
            any(a.name.casefold() == fav_key for a in albums)
        )

    def set_delete_allowed(self, allowed: bool) -> None:
        """Show or hide the optional deletion row based on Settings flag."""
        self._delete_allowed = allowed
        self.delete_row_widget.setVisible(allowed)
        if not allowed:
            self.set_delete_mode(False)
            self.set_marked_count(0)

    def set_delete_mode(self, active: bool) -> None:
        """Toggle the multi-select deletion controls without signal recursion."""
        effective = active and self._delete_allowed
        self.select_delete_button.blockSignals(True)
        self.select_delete_button.setChecked(effective)
        self.select_delete_button.blockSignals(False)
        self.cancel_delete_button.setVisible(effective)
        self.delete_hint_label.setVisible(effective)
        self._update_delete_button_state()

    def set_marked_count(self, count: int) -> None:
        """Update the count label and enabled state on Delete selected."""
        self._marked_count = max(0, count)
        self._update_delete_button_state()

    def _update_delete_button_state(self) -> None:
        t = self._translator.t
        active = self._delete_allowed and self.select_delete_button.isChecked()
        self.delete_selected_button.setEnabled(active and self._marked_count > 0)
        label = (
            t("button.delete_selected_count", count=self._marked_count)
            if self._marked_count > 0
            else t("button.delete_selected")
        )
        self.delete_selected_button.setText(label)
        self.delete_selected_button.updateGeometry()

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh all viewer bar labels, buttons, and dropdown items."""
        self._translator = translator
        self.badge_label.setText(translator.t("viewer.badge"))
        self.title_label.setText(translator.t("label.viewer_source"))
        self.show_all_button.setText(translator.t("button.show_all_pictures"))
        self.show_all_button.updateGeometry()
        self.favorites_button.setText(translator.t("button.show_favorites"))
        self.select_delete_button.setText(translator.t("button.select_to_delete"))
        self.select_delete_button.updateGeometry()
        self.cancel_delete_button.setText(translator.t("button.cancel"))
        self.cancel_delete_button.updateGeometry()
        self.delete_hint_label.setText(translator.t("viewer.delete_hint"))
        self._update_delete_button_state()
        self.set_albums(self._albums, self._selected_album_id)

    def _on_combo_changed(self) -> None:
        if self._updating:
            return
        album_id = self.selected_album_id()
        self._selected_album_id = album_id
        self.show_all_button.setEnabled(album_id is not None)
        self.source_changed.emit(album_id)

    def _on_show_all_clicked(self) -> None:
        if self.source_combo.currentIndex() != 0:
            self.source_combo.setCurrentIndex(0)

    def _on_delete_mode_toggled(self, checked: bool) -> None:
        effective = checked and self._delete_allowed
        self.cancel_delete_button.setVisible(effective)
        self.delete_hint_label.setVisible(effective)
        self._update_delete_button_state()
        self.delete_mode_toggled.emit(effective)


def confirm_delete_pictures(
    parent: QWidget,
    translator: Translator,
    pictures: Sequence[PictureItem],
) -> bool:
    """Warn the user about permanent no-undo deletion (default button: No)."""
    count = len(pictures)
    names = [p.file_name for p in pictures[:3]]
    if count > 3:
        names.append(f"... (+{count - 3})")
    preview = "\n".join(f"• {name}" for name in names)
    reply = QMessageBox.warning(
        parent,
        translator.t("dialog.delete_pictures_title"),
        translator.t("dialog.delete_pictures_body", count=count, preview=preview),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return reply == QMessageBox.StandardButton.Yes
