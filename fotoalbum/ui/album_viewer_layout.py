"""Layout builder for :class:`AlbumViewerTab` sidebar, header, and viewer stack."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.domain.models import Album

from .album_list_helpers import connect_album_search
from .gallery_delegate import PictureTileDelegate
from .gallery_model import PictureGalleryModel
from .gallery_view_factory import create_gallery_list_view
from .i18n import Translator
from .preview_toolbar import PreviewToolbar
from .single_picture_view import SinglePictureView
from .styles import (
    ALBUM_PANEL_STYLE,
    ALBUM_PRIMARY_BUTTON_STYLE,
    SECONDARY_BUTTON_STYLE,
)

_LIST_STYLE = (
    "QListWidget { background-color: #ffffff; border: 1px solid #eab308; "
    "border-radius: 4px; padding: 4px; }"
    "QListWidget::item:selected { background-color: #fef3c7; color: #78350f; "
    "font-weight: bold; }"
)
_ALBUM_BADGE_STYLE = (
    "QLabel { background-color: #b45309; color: #ffffff; font-weight: bold; "
    "border-radius: 4px; padding: 4px 10px; }"
)
_ALBUM_HEADER_STYLE = (
    "QFrame#panel { background-color: #fef3c7; border: 2px solid #b45309; "
    "border-radius: 8px; }"
)


@dataclass(frozen=True, slots=True)
class AlbumViewerWidgets:
    """Typed widget handles owned by :class:`AlbumViewerTab`."""

    editor_badge_label: QLabel
    albums_title_label: QLabel
    search_edit: QLineEdit
    album_list: QListWidget
    new_album_button: QPushButton
    generate_from_folders_button: QPushButton
    clean_up_button: QPushButton
    rename_button: QPushButton
    export_button: QPushButton
    delete_button: QPushButton
    album_header_label: QLabel
    selection_hint_label: QLabel
    add_pictures_button: QPushButton
    remove_picture_button: QPushButton
    undo_remove_button: QPushButton
    toolbar: PreviewToolbar
    list_view: QListView
    single_view: SinglePictureView
    empty_label: QLabel
    stack: QStackedWidget

    def idle_only_buttons(self) -> tuple[QPushButton, ...]:
        """Return buttons locked while folder albums are being processed."""
        return (
            self.new_album_button,
            self.generate_from_folders_button,
            self.clean_up_button,
        )


def build_album_viewer_ui(
    parent: QWidget,
    translator: Translator,
    model: PictureGalleryModel,
    delegate: PictureTileDelegate,
) -> AlbumViewerWidgets:
    """Assemble the warm-amber left album sidebar and right editing area."""
    editor_badge_label = QLabel()
    editor_badge_label.setStyleSheet(_ALBUM_BADGE_STYLE)
    albums_title_label = QLabel()
    albums_title_label.setStyleSheet("color: #78350f; font-weight: bold;")
    album_list = QListWidget()
    album_list.setStyleSheet(_LIST_STYLE)
    search_edit = QLineEdit()
    search_edit.setClearButtonEnabled(True)
    connect_album_search(search_edit, album_list)

    new_album_button = QPushButton()
    new_album_button.setStyleSheet(ALBUM_PRIMARY_BUTTON_STYLE)
    generate_from_folders_button = QPushButton()
    generate_from_folders_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    clean_up_button = QPushButton()
    clean_up_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    rename_button = QPushButton()
    rename_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    export_button = QPushButton()
    export_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    delete_button = QPushButton()
    delete_button.setStyleSheet(SECONDARY_BUTTON_STYLE)

    album_header_label = QLabel()
    album_header_label.setStyleSheet("color: #78350f; font-weight: bold;")
    album_header_label.setWordWrap(True)
    selection_hint_label = QLabel()
    selection_hint_label.setWordWrap(True)
    selection_hint_label.setStyleSheet("color: #92400e;")
    add_pictures_button = QPushButton()
    add_pictures_button.setStyleSheet(ALBUM_PRIMARY_BUTTON_STYLE)
    remove_picture_button = QPushButton()
    remove_picture_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    undo_remove_button = QPushButton()
    undo_remove_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    undo_remove_button.setEnabled(False)

    toolbar = PreviewToolbar(translator)
    list_view = create_gallery_list_view(model, delegate)
    single_view = SinglePictureView(translator)
    empty_label = QLabel()
    empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    empty_label.setWordWrap(True)
    empty_label.setStyleSheet("color: #78350f; padding: 24px;")

    stack = QStackedWidget()
    stack.addWidget(empty_label)
    stack.addWidget(list_view)
    stack.addWidget(single_view)

    sidebar = QFrame()
    sidebar.setObjectName("panel")
    sidebar.setStyleSheet(ALBUM_PANEL_STYLE)
    sidebar.setFixedWidth(290)
    side_layout = QVBoxLayout(sidebar)
    side_layout.setContentsMargins(12, 12, 12, 12)
    side_layout.setSpacing(8)
    side_layout.addWidget(albums_title_label)
    side_layout.addWidget(search_edit)
    side_layout.addWidget(album_list, stretch=1)
    side_layout.addWidget(new_album_button)
    side_layout.addWidget(generate_from_folders_button)
    side_layout.addWidget(clean_up_button)
    side_layout.addWidget(rename_button)
    side_layout.addWidget(export_button)
    side_layout.addWidget(delete_button)

    header = QFrame()
    header.setObjectName("panel")
    header.setStyleSheet(_ALBUM_HEADER_STYLE)
    header_title_row = QHBoxLayout()
    header_title_row.setSpacing(10)
    header_title_row.addWidget(editor_badge_label)
    header_title_row.addWidget(album_header_label, stretch=1)
    header_buttons = QHBoxLayout()
    header_buttons.setSpacing(10)
    header_buttons.addWidget(add_pictures_button)
    header_buttons.addWidget(remove_picture_button)
    header_buttons.addWidget(undo_remove_button)
    header_buttons.addStretch()
    header_layout = QVBoxLayout(header)
    header_layout.setContentsMargins(12, 10, 12, 10)
    header_layout.setSpacing(8)
    header_layout.addLayout(header_title_row)
    header_layout.addLayout(header_buttons)
    header_layout.addWidget(selection_hint_label)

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
        editor_badge_label=editor_badge_label,
        albums_title_label=albums_title_label,
        search_edit=search_edit,
        album_list=album_list,
        new_album_button=new_album_button,
        generate_from_folders_button=generate_from_folders_button,
        clean_up_button=clean_up_button,
        rename_button=rename_button,
        export_button=export_button,
        delete_button=delete_button,
        album_header_label=album_header_label,
        selection_hint_label=selection_hint_label,
        add_pictures_button=add_pictures_button,
        remove_picture_button=remove_picture_button,
        undo_remove_button=undo_remove_button,
        toolbar=toolbar,
        list_view=list_view,
        single_view=single_view,
        empty_label=empty_label,
        stack=stack,
    )


def apply_album_widgets_retranslate(
    widgets: AlbumViewerWidgets,
    translator: object,
) -> None:
    """Refresh static sidebar and header widget labels from a translator."""
    from .i18n import Translator

    assert isinstance(translator, Translator)
    t = translator.t
    widgets.editor_badge_label.setText(t("album.editor_badge"))
    widgets.albums_title_label.setText(t("label.my_albums"))
    widgets.new_album_button.setText(t("button.new_album"))
    widgets.generate_from_folders_button.setText(t("button.albums_from_subfolders"))
    widgets.clean_up_button.setText(t("button.clean_up_albums"))
    widgets.clean_up_button.setToolTip(t("tooltip.clean_up_albums"))
    widgets.search_edit.setPlaceholderText(t("album.search_placeholder"))
    widgets.rename_button.setText(t("button.rename_album"))
    widgets.export_button.setText(t("button.export_album"))
    widgets.delete_button.setText(t("button.delete_album"))
    widgets.add_pictures_button.setText(t("button.add_to_album"))
    widgets.undo_remove_button.setText(t("button.undo_remove"))
    widgets.toolbar.retranslate_ui(translator)
    widgets.single_view.retranslate_ui(translator)


def update_album_viewer_texts(
    widgets: AlbumViewerWidgets,
    translator: Translator,
    current_album: Album | None,
    picture_count: int,
) -> None:
    """Refresh album header, empty state, hint, and toolbar count labels."""
    t = translator.t
    if current_album is None:
        widgets.album_header_label.setText(t("tab.albums"))
        widgets.empty_label.setText(t("album.empty_no_albums"))
    else:
        widgets.album_header_label.setText(
            t("album.header_count", name=current_album.name, count=picture_count)
        )
        widgets.empty_label.setText(t("album.empty_no_pictures"))
    widgets.selection_hint_label.setText(t("album.remove_hint"))
    widgets.toolbar.set_count_text(t("preview.count", count=picture_count))


def connect_album_signals(
    coord: object,
    viewer_bar: object,
    tab: object,
) -> None:
    """Connect Viewer bar and Albums tab signals to :class:`AlbumCoordinator`."""
    from typing import Any

    c: Any = coord
    vb: Any = viewer_bar
    t: Any = tab
    for sig, slot in (
        (vb.source_changed, c.set_viewer_album),
        (t.album_selected, c._on_tab_album_selected),
        (t.create_album_requested, c.create_album),
        (t.generate_from_folders_requested, c.generate_albums_from_subfolders),
        (t._widgets.clean_up_button.clicked, lambda: c._subfolder_gen.start_clean_up()),
        (t.rename_album_requested, c.rename_album),
        (t.export_album_requested, c.export_album),
        (t.delete_album_requested, c.delete_album),
        (t.add_pictures_requested, c.open_add_pictures_dialog),
        (t.remove_pictures_requested, c.remove_pictures_from_album),
        (t.undo_remove_requested, c.undo_last_removal),
    ):
        sig.connect(slot)
