"""Side panel showing picture details and an editable note in full-size view."""

from __future__ import annotations

import re
from typing import Any

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QHideEvent, QImageIOHandler, QImageReader, QShowEvent
from PySide6.QtWidgets import (
    QFormLayout,
    QFrame,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.application.image_decoding import (
    needs_extra_decoder,
    read_extra_image_size,
)
from fotoalbum.domain.cloud_files import is_cloud_only_file
from fotoalbum.domain.models import DateSource, PictureItem

from .backup_panel import format_byte_size
from .i18n import Translator

INFO_PANEL_STYLE: str = (
    "QFrame#infoPanel { background-color: #f7fbff; border: 1px solid #bfdbfe; "
    "border-radius: 6px; }"
    "QScrollArea, QWidget#infoDetails { background: transparent; border: none; }"
)
SAVE_NOTE_BUTTON_STYLE: str = (
    "QPushButton { background-color: #1d5fa7; color: white; "
    "border: 1px solid #1e40af; border-radius: 4px; padding: 7px 16px; "
    "font-weight: bold; }"
    "QPushButton:hover { background-color: #2563eb; }"
    "QPushButton:disabled { background-color: #cbd5e1; border-color: #cbd5e1; }"
)
INFO_FIELDS: tuple[str, ...] = (
    "file_name",
    "folder",
    "date",
    "file_size",
    "resolution",
    "rotation",
    "albums",
)
_UNSPACED_FIELDS: frozenset[str] = frozenset({"file_name", "folder"})


def breakable(text: str) -> str:
    """Allow line breaks after path and name separators in text without spaces."""
    return re.sub(r"([\\/_.-])", "\\1\u200b", text)


def format_taken_at(picture: PictureItem, translator: Translator) -> str:
    """Return localized capture date/time including its source (camera or file)."""
    fmt = "%d.%m.%Y %H:%M" if translator.language == "de" else "%Y-%m-%d %H:%M"
    is_exif = picture.date_source == DateSource.EXIF
    key = "info.date_exif" if is_exif else "info.date_file"
    return translator.t(key, date=picture.taken_at.strftime(fmt))


def read_pixel_size(picture: PictureItem) -> tuple[int, int] | None:
    """Read upright (EXIF-aware) dimensions from the header of local files."""
    path = picture.path
    if is_cloud_only_file(path) or not path.is_file():
        return None
    if needs_extra_decoder(path):
        return read_extra_image_size(path)
    reader = QImageReader(str(path))
    size = reader.size()
    if not size.isValid() or size.isEmpty():
        return None
    if reader.transformation() & QImageIOHandler.Transformation.TransformationRotate90:
        size.transpose()
    return (size.width(), size.height())


class PictureInfoPanel(QFrame):
    """Display name, folder, date, size, rotation, albums, and a personal note."""

    note_save_requested = Signal(object, str)
    refresh_requested = Signal()

    def __init__(self, translator: Translator, parent: QWidget | None = None) -> None:
        """Build the read-only detail form and the note editor."""
        super().__init__(parent)
        self.setObjectName("infoPanel")
        self.setStyleSheet(INFO_PANEL_STYLE)
        self.setFixedWidth(340)
        self._translator = translator
        self._picture: PictureItem | None = None
        self._saved_note = ""
        self._rotation = 0
        self._album_names: tuple[str, ...] = ()
        self._pixel_size: tuple[int, int] | None = None

        self.title_label = QLabel()
        self.title_label.setStyleSheet("color: #1e3a8a; font-weight: bold;")
        details = QWidget()
        details.setObjectName("infoDetails")
        form = QFormLayout(details)
        form.setContentsMargins(0, 0, 0, 0)
        form.setVerticalSpacing(5)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(details)
        self._captions: dict[str, QLabel] = {}
        self.values: dict[str, QLabel] = {}
        for key in INFO_FIELDS:
            caption, value = QLabel(), QLabel()
            caption.setStyleSheet("color: #475569; font-weight: bold;")
            caption.setAlignment(Qt.AlignmentFlag.AlignTop)
            value.setWordWrap(True)
            form.addRow(caption, value)
            self._captions[key], self.values[key] = caption, value

        self.note_label = QLabel()
        self.note_label.setStyleSheet("color: #1e3a8a; font-weight: bold;")
        self.note_edit = QPlainTextEdit()
        self.note_edit.setMinimumHeight(70)
        self.save_button = QPushButton()
        self.save_button.setStyleSheet(SAVE_NOTE_BUTTON_STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)
        layout.addWidget(self.title_label)
        layout.addWidget(scroll, stretch=2)
        layout.addWidget(self.note_label)
        layout.addWidget(self.note_edit, stretch=1)
        layout.addWidget(self.save_button)
        self.save_button.clicked.connect(self.save_note)
        self.retranslate_ui(translator)

    @property
    def current_picture(self) -> PictureItem | None:
        """Return the picture whose details are currently displayed."""
        return self._picture

    def is_dirty(self) -> bool:
        """Return ``True`` when the note editor contains unsaved changes."""
        return (
            self._picture is not None
            and self._picture.picture_id is not None
            and self.note_edit.toPlainText() != self._saved_note
        )

    def save_note(self) -> bool:
        """Request persisting the note; it stays dirty until confirmed as saved."""
        if self._picture is None or self._picture.picture_id is None:
            return False
        self.note_save_requested.emit(self._picture, self.note_edit.toPlainText())
        return True

    def confirm_note_saved(self, note: str) -> None:
        """Mark ``note`` as persisted so it is no longer treated as unsaved."""
        self._saved_note = note

    def flush_pending_note(self) -> None:
        """Save unsaved note changes automatically (e.g., before navigating)."""
        if self.is_dirty():
            self.save_note()

    def show_details(
        self,
        picture: PictureItem,
        *,
        rotation_deg: int,
        album_names: tuple[str, ...],
        note: str,
    ) -> None:
        """Show ``picture`` details; auto-save pending edits of another picture."""
        same = self._picture is not None and self._picture.path == picture.path
        keep_edit = same and self.is_dirty()
        if not same:
            self.flush_pending_note()
        self._picture, self._rotation = picture, rotation_deg
        self._album_names = album_names
        self._pixel_size = read_pixel_size(picture)
        if not keep_edit:
            self.note_edit.setPlainText(note)
            self._saved_note = self.note_edit.toPlainText()
        editable = picture.picture_id is not None
        self.note_edit.setEnabled(editable)
        self.save_button.setEnabled(editable)
        self._render_values()

    def clear_details(self) -> None:
        """Drop the picture and any unsaved text (e.g., after a database switch)."""
        self._picture, self._pixel_size = None, None
        self._rotation, self._album_names, self._saved_note = 0, (), ""
        self.note_edit.clear()
        self.note_edit.setEnabled(False)
        self.save_button.setEnabled(False)
        self._render_values()

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802
        """Request fresh details, which may have changed in another tab."""
        super().showEvent(event)
        self.refresh_requested.emit()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802
        """Auto-save when closing the panel, view, tab, or window."""
        self.flush_pending_note()
        super().hideEvent(event)

    def set_rotation(self, rotation_deg: int) -> None:
        """Update the displayed rotation angle without touching the note."""
        self._rotation = rotation_deg
        self._render_values()

    def set_album_names(self, album_names: tuple[str, ...]) -> None:
        """Update the displayed album membership list."""
        self._album_names = album_names
        self._render_values()

    def _render_values(self) -> None:
        pic, t = self._picture, self._translator.t
        if pic is None:
            for label in self.values.values():
                label.setText("")
                label.setToolTip("")
            return
        size = self._pixel_size
        texts = {
            "file_name": pic.file_name,
            "folder": str(pic.path.parent),
            "date": format_taken_at(pic, self._translator),
            "file_size": format_byte_size(pic.file_size_bytes),
            "resolution": (
                t("info.resolution_value", width=size[0], height=size[1])
                if size is not None
                else t("info.unknown")
            ),
            "rotation": f"{self._rotation}°",
            "albums": ", ".join(self._album_names) or t("info.no_albums"),
        }
        for key, text in texts.items():
            unspaced = key in _UNSPACED_FIELDS
            self.values[key].setText(breakable(text) if unspaced else text)
            self.values[key].setToolTip(text if unspaced else "")

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh captions, placeholder, buttons, and values in the new language."""
        self._translator = translator
        t = translator.t
        self.title_label.setText(t("info.title"))
        for key, caption in self._captions.items():
            caption.setText(t(f"info.{key}"))
        self.note_label.setText(t("info.note_label"))
        self.note_edit.setPlaceholderText(t("info.note_placeholder"))
        self.save_button.setText(t("button.save_note"))
        self.save_button.setToolTip(t("tooltip.save_note"))
        self._render_values()


class _CanvasResizeWatcher(QObject):
    """Reload the crisp original whenever the image canvas changes size."""

    def __init__(self, view: Any) -> None:
        super().__init__(view)
        self._view = view

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.Resize:
            self._view.reload_for_canvas_resize()
        return False


def bind_info_panel(view: Any) -> None:
    """Wire the Info & Note toggle, navigation refresh, auto-save, and resizes."""
    panel: PictureInfoPanel = view.info_panel

    def request() -> None:
        if panel.isVisible() and view.current_picture is not None:
            view.info_requested.emit(view.current_picture)

    view.info_button.toggled.connect(panel.setVisible)
    panel.refresh_requested.connect(request)
    view.index_changed.connect(lambda _idx: request())
    # Save before the picture (and its database row) can be deleted.
    view.delete_requested.connect(lambda _pic: panel.flush_pending_note())
    panel.note_save_requested.connect(view.note_save_requested.emit)
    view.image_label.installEventFilter(_CanvasResizeWatcher(view))
