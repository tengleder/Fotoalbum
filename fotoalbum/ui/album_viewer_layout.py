"""Layout builder for :class:`AlbumViewerTab` sidebar, header, and viewer stack."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .gallery_delegate import PictureTileDelegate
from .gallery_model import PictureGalleryModel
from .gallery_view_factory import create_gallery_list_view
from .i18n import Translator
from .preview_toolbar import PreviewToolbar
from .single_picture_view import SinglePictureView
from .styles import PANEL_STYLE, PRIMARY_BUTTON_STYLE, SECONDARY_BUTTON_STYLE

_LIST_STYLE = (
    "QListWidget { background-color: #ffffff; border: 1px solid #cbd5e0; "
    "border-radius: 4px; padding: 4px; }"
)


@dataclass(frozen=True, slots=True)
class AlbumViewerWidgets:
    """Typed widget handles owned by :class:`AlbumViewerTab`."""

    albums_title_label: QLabel
    album_list: QListWidget
    new_album_button: QPushButton
    generate_from_folders_button: QPushButton
    set_default_button: QPushButton
    rename_button: QPushButton
    delete_button: QPushButton
    album_header_label: QLabel
    add_pictures_button: QPushButton
    remove_picture_button: QPushButton
    toolbar: PreviewToolbar
    list_view: QListView
    single_view: SinglePictureView
    empty_label: QLabel
    stack: QStackedWidget


def build_album_viewer_ui(
    parent: QWidget,
    translator: Translator,
    model: PictureGalleryModel,
    delegate: PictureTileDelegate,
) -> AlbumViewerWidgets:
    """Assemble the left album sidebar and right picture grid/viewer area."""
    albums_title_label = QLabel()
    albums_title_label.setStyleSheet("font-weight: bold;")
    album_list = QListWidget()
    album_list.setStyleSheet(_LIST_STYLE)

    new_album_button = QPushButton()
    new_album_button.setStyleSheet(PRIMARY_BUTTON_STYLE)
    generate_from_folders_button = QPushButton()
    generate_from_folders_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    set_default_button = QPushButton()
    set_default_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    rename_button = QPushButton()
    rename_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    delete_button = QPushButton()
    delete_button.setStyleSheet(SECONDARY_BUTTON_STYLE)

    album_header_label = QLabel()
    album_header_label.setStyleSheet("font-weight: bold;")
    album_header_label.setWordWrap(True)
    add_pictures_button = QPushButton()
    add_pictures_button.setStyleSheet(PRIMARY_BUTTON_STYLE)
    remove_picture_button = QPushButton()
    remove_picture_button.setStyleSheet(SECONDARY_BUTTON_STYLE)

    toolbar = PreviewToolbar(translator)
    list_view = create_gallery_list_view(model, delegate)
    single_view = SinglePictureView(translator)
    empty_label = QLabel()
    empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    empty_label.setWordWrap(True)
    empty_label.setStyleSheet("color: #4a5568; padding: 24px;")

    stack = QStackedWidget()
    stack.addWidget(empty_label)
    stack.addWidget(list_view)
    stack.addWidget(single_view)

    sidebar = QFrame()
    sidebar.setObjectName("panel")
    sidebar.setStyleSheet(PANEL_STYLE)
    sidebar.setFixedWidth(290)
    side_layout = QVBoxLayout(sidebar)
    side_layout.setContentsMargins(12, 12, 12, 12)
    side_layout.setSpacing(8)
    side_layout.addWidget(albums_title_label)
    side_layout.addWidget(album_list, stretch=1)
    side_layout.addWidget(new_album_button)
    side_layout.addWidget(generate_from_folders_button)
    side_layout.addWidget(set_default_button)
    side_layout.addWidget(rename_button)
    side_layout.addWidget(delete_button)

    header = QFrame()
    header.setObjectName("panel")
    header.setStyleSheet(PANEL_STYLE)
    header_layout = QHBoxLayout(header)
    header_layout.setContentsMargins(12, 10, 12, 10)
    header_layout.setSpacing(10)
    header_layout.addWidget(album_header_label, stretch=1)
    header_layout.addWidget(add_pictures_button)
    header_layout.addWidget(remove_picture_button)

    right = QVBoxLayout()
    right.setContentsMargins(0, 0, 0, 0)
    right.setSpacing(8)
    right.addWidget(header)
    right.addWidget(toolbar)
    right.addWidget(stack, stretch=1)

    root = QHBoxLayout(parent)
    root.setContentsMargins(6, 8, 6, 6)
    root.setSpacing(12)
    root.addWidget(sidebar)
    root.addLayout(right, stretch=1)

    return AlbumViewerWidgets(
        albums_title_label=albums_title_label,
        album_list=album_list,
        new_album_button=new_album_button,
        generate_from_folders_button=generate_from_folders_button,
        set_default_button=set_default_button,
        rename_button=rename_button,
        delete_button=delete_button,
        album_header_label=album_header_label,
        add_pictures_button=add_pictures_button,
        remove_picture_button=remove_picture_button,
        toolbar=toolbar,
        list_view=list_view,
        single_view=single_view,
        empty_label=empty_label,
        stack=stack,
    )
