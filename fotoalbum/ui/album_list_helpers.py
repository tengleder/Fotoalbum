"""Helpers filling and searching the album list of the Albums tab."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLineEdit, QListWidget, QListWidgetItem

from fotoalbum.domain.models import Album

_FILTER_PROPERTY = "albumFilterText"


def filter_album_list(list_widget: QListWidget, text: str) -> None:
    """Show only albums whose name contains ``text`` and remember the filter."""
    list_widget.setProperty(_FILTER_PROPERTY, text)
    needle = text.strip().casefold()
    for row in range(list_widget.count()):
        item = list_widget.item(row)
        name = str(item.data(Qt.ItemDataRole.ToolTipRole) or "")
        item.setHidden(needle not in name.casefold())
    current = list_widget.currentItem()
    if current is not None and not current.isHidden():
        list_widget.scrollToItem(current)


def connect_album_search(search_edit: QLineEdit, list_widget: QListWidget) -> None:
    """Filter ``list_widget`` while typing into ``search_edit``."""
    search_edit.textChanged.connect(lambda text: filter_album_list(list_widget, text))


def populate_album_list(
    list_widget: QListWidget,
    albums: tuple[Album, ...],
    selected_album_id: int | None,
) -> None:
    """Populate the album list preserving the selected album and the search."""
    list_widget.clear()
    selected_row = -1
    for row, album in enumerate(albums):
        item = QListWidgetItem(f"{album.name} ({album.picture_count})")
        item.setData(Qt.ItemDataRole.UserRole, album.album_id)
        item.setToolTip(album.name)
        list_widget.addItem(item)
        if album.album_id == selected_album_id:
            selected_row = row
    if selected_row >= 0:
        list_widget.setCurrentRow(selected_row)
    elif albums:
        list_widget.setCurrentRow(0)
    filter_album_list(list_widget, str(list_widget.property(_FILTER_PROPERTY) or ""))
