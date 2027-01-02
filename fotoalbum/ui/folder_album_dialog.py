"""Preview dialog selecting folder albums to create or to delete."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStyleFactory,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.application.folder_album_service import SuggestedAlbum
from fotoalbum.domain.folder_albums import (
    DEFAULT_MIN_PICTURES,
    AlbumSuggestion,
    CleanupCandidate,
    FolderKind,
)

from .i18n import Translator
from .styles import (
    ALBUM_PRIMARY_BUTTON_STYLE,
    ALBUM_TAB_STYLE,
    DANGER_BUTTON_STYLE,
    SECONDARY_BUTTON_STYLE,
    apply_readable_font,
)

_TREE_STYLE = (
    "QTreeWidget { background-color: #ffffff; border: 1px solid #eab308; "
    "border-radius: 4px; }"
    "QTreeWidget::item { padding: 3px; }"
    "QTreeWidget::item:hover { background-color: #fef3c7; }"
)


@dataclass(frozen=True, slots=True)
class PreviewRow:
    """One selectable album of the preview."""

    name: str
    picture_count: int
    info: str
    selectable_by_size: bool
    checked: bool
    always_selected: bool = False


class FolderAlbumDialog(QDialog):
    """List albums with checkboxes, search, and bulk selection."""

    def __init__(
        self,
        rows: Sequence[PreviewRow],
        translator: Translator,
        *,
        mode: str,
        font_point_size: int,
        parent: QWidget | None = None,
    ) -> None:
        """Build the preview; ``mode`` is ``"create"`` or ``"cleanup"``."""
        super().__init__(parent)
        t = translator.t
        self._translator, self._rows = translator, tuple(rows)
        self.setObjectName("albumDialog")
        self.setStyleSheet(ALBUM_TAB_STYLE)
        self.setWindowTitle(t(f"folder_albums.{mode}_title"))
        self.resize(900, 640)

        hint = QLabel(t(f"folder_albums.{mode}_hint"))
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #92400e; font-weight: bold;")
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(t("album.search_placeholder"))
        self.search_edit.setClearButtonEnabled(True)
        self.min_label = QLabel(t("folder_albums.min_pictures"))
        self.min_spinbox = QSpinBox()
        self.min_spinbox.setRange(1, 999)
        self.min_spinbox.setValue(DEFAULT_MIN_PICTURES)
        self.min_label.setVisible(mode == "create")
        self.min_spinbox.setVisible(mode == "create")

        self.tree = QTreeWidget()
        self.tree.setStyleSheet(_TREE_STYLE)
        # The Windows 11 style does not draw checked boxes inside styled lists.
        self._tree_style = QStyleFactory.create("Fusion")
        self.tree.setStyle(self._tree_style)
        self.tree.setRootIsDecorated(False)
        self.tree.setUniformRowHeights(True)
        self.tree.setHeaderLabels(
            [
                t("folder_albums.column_album"),
                t("folder_albums.column_pictures"),
                t("folder_albums.column_info"),
            ]
        )
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self._items: list[QTreeWidgetItem] = []
        for row in self._rows:
            item = QTreeWidgetItem([row.name, str(row.picture_count), row.info])
            item.setToolTip(0, row.name)
            item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
            self._set_checked(item, row.checked)
            self._items.append(item)
        self.tree.addTopLevelItems(self._items)

        self.all_button = QPushButton(t("button.select_all"))
        self.none_button = QPushButton(t("button.select_none"))
        self.cancel_button = QPushButton(t("button.cancel"))
        for button in (self.all_button, self.none_button, self.cancel_button):
            button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.summary_label = QLabel()
        self.summary_label.setStyleSheet("color: #78350f; font-weight: bold;")
        self.apply_button = QPushButton(t(f"folder_albums.{mode}_apply"))
        self.apply_button.setStyleSheet(
            DANGER_BUTTON_STYLE if mode == "cleanup" else ALBUM_PRIMARY_BUTTON_STYLE
        )

        top, bottom = QHBoxLayout(), QHBoxLayout()
        top.addWidget(self.search_edit, stretch=1)
        for widget in (
            self.min_label,
            self.min_spinbox,
            self.all_button,
            self.none_button,
        ):
            top.addWidget(widget)
        bottom.addWidget(self.cancel_button)
        bottom.addStretch()
        bottom.addWidget(self.summary_label)
        bottom.addWidget(self.apply_button)
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)
        root.addWidget(hint)
        root.addLayout(top)
        root.addWidget(self.tree, stretch=1)
        root.addLayout(bottom)

        self.search_edit.textChanged.connect(self._filter)
        self.min_spinbox.valueChanged.connect(self._select_by_size)
        self.all_button.clicked.connect(lambda: self._check_visible(True))
        self.none_button.clicked.connect(lambda: self._check_visible(False))
        self._pressed_state: Qt.CheckState | None = None
        self.tree.itemPressed.connect(self._remember_state)
        self.tree.itemClicked.connect(self._toggle_row)
        self.tree.itemChanged.connect(lambda *_args: self._update_summary())
        self.cancel_button.clicked.connect(self.reject)
        self.apply_button.clicked.connect(self.accept)
        self._update_summary()
        apply_readable_font(self, font_point_size)

    @staticmethod
    def _set_checked(item: QTreeWidgetItem, checked: bool) -> None:
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        item.setCheckState(0, state)

    def _remember_state(self, item: QTreeWidgetItem, _column: int) -> None:
        self._pressed_state = item.checkState(0)

    def _toggle_row(self, item: QTreeWidgetItem, _column: int) -> None:
        """Let a click anywhere in the row toggle it, not only on the box."""
        if item.checkState(0) == self._pressed_state:
            self._set_checked(item, self._pressed_state != Qt.CheckState.Checked)

    def selected_indexes(self) -> tuple[int, ...]:
        """Return the row numbers of all checked albums, also hidden ones."""
        return tuple(
            index
            for index, item in enumerate(self._items)
            if item.checkState(0) == Qt.CheckState.Checked
        )

    def _filter(self, text: str) -> None:
        needle = text.strip().casefold()
        for row, item in zip(self._rows, self._items, strict=True):
            item.setHidden(needle not in row.name.casefold())

    def _check_visible(self, checked: bool) -> None:
        self.tree.blockSignals(True)
        for item in self._items:
            if not item.isHidden():
                self._set_checked(item, checked)
        self.tree.blockSignals(False)
        self._update_summary()

    def _select_by_size(self, minimum: int) -> None:
        self.tree.blockSignals(True)
        for row, item in zip(self._rows, self._items, strict=True):
            large_enough = row.selectable_by_size and row.picture_count >= minimum
            self._set_checked(item, row.always_selected or large_enough)
        self.tree.blockSignals(False)
        self._update_summary()

    def _update_summary(self) -> None:
        selected = len(self.selected_indexes())
        self.summary_label.setText(
            self._translator.t(
                "folder_albums.selected", selected=selected, total=len(self._rows)
            )
        )
        self.apply_button.setEnabled(selected > 0)


def choose_albums_to_create(
    parent: QWidget,
    translator: Translator,
    suggestions: Sequence[SuggestedAlbum],
    font_point_size: int,
) -> tuple[AlbumSuggestion, ...]:
    """Show the creation preview and return the selected suggestions."""
    t = translator.t
    rows = [
        PreviewRow(
            name=item.suggestion.name,
            picture_count=len(item.suggestion.picture_ids),
            info=t("folder_albums.info_existing", count=item.missing_count)
            if item.exists
            else t(
                f"folder_albums.info_{item.suggestion.kind.value}",
                count=item.suggestion.folder_count,
            ),
            selectable_by_size=item.suggestion.is_recommended(1),
            checked=item.suggestion.is_recommended(),
            always_selected=item.suggestion.kind is FolderKind.MONTH,
        )
        for item in suggestions
    ]
    dialog = FolderAlbumDialog(
        rows, translator, mode="create", font_point_size=font_point_size, parent=parent
    )
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return ()
    return tuple(suggestions[index].suggestion for index in dialog.selected_indexes())


def choose_albums_to_delete(
    parent: QWidget,
    translator: Translator,
    candidates: Sequence[CleanupCandidate],
    font_point_size: int,
) -> tuple[CleanupCandidate, ...]:
    """Show the clean-up preview, ask for confirmation, and return the choice.

    Preselected albums come first, so that they can be checked without scrolling
    past the others; both parts keep their alphabetical order.
    """
    t = translator.t
    candidates = sorted(candidates, key=lambda item: not item.recommended)
    rows = [
        PreviewRow(
            name=item.album.name,
            picture_count=item.album.picture_count,
            info=t(f"folder_albums.reason_{item.reason.value}"),
            selectable_by_size=item.recommended,
            checked=item.recommended,
        )
        for item in candidates
    ]
    dialog = FolderAlbumDialog(
        rows, translator, mode="cleanup", font_point_size=font_point_size, parent=parent
    )
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return ()
    chosen = tuple(candidates[index] for index in dialog.selected_indexes())
    reply = QMessageBox.question(
        parent,
        t("folder_albums.cleanup_title"),
        t("folder_albums.cleanup_confirm", count=len(chosen)),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return chosen if reply == QMessageBox.StandardButton.Yes else ()
