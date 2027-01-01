"""Dialog for selecting an export destination folder and showing export results."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.application.album_export import (
    is_valid_folder_name,
    sanitize_folder_name,
)
from fotoalbum.domain.models import AlbumExportResult

from .i18n import Translator
from .styles import (
    ALBUM_PRIMARY_BUTTON_STYLE,
    ALBUM_TAB_STYLE,
    DEFAULT_FONT_POINT_SIZE,
    SECONDARY_BUTTON_STYLE,
    apply_readable_font,
)

_INPUT_STYLE = (
    "QLineEdit { background-color: #ffffff; border: 1px solid #d97706; "
    "border-radius: 4px; padding: 6px 8px; }"
)


class AlbumExportDialog(QDialog):
    """Prompt for a parent folder and subfolder name (defaulting to album name)."""

    def __init__(
        self,
        *,
        album_name: str,
        picture_count: int,
        translator: Translator,
        initial_parent_dir: Path | None = None,
        font_point_size: int = DEFAULT_FONT_POINT_SIZE,
        dialog_pause_callback: Callable[[bool], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the warm-amber album export destination dialog."""
        super().__init__(parent)
        self.setObjectName("albumExportDialog")
        self.setStyleSheet(ALBUM_TAB_STYLE)
        self.setMinimumWidth(max(580, font_point_size * 44))
        self._translator = translator
        self._dialog_pause_callback = dialog_pause_callback
        self._parent_dir: Path | None = (
            initial_parent_dir
            if initial_parent_dir is not None and initial_parent_dir.is_dir()
            else None
        )
        t = translator.t
        self.setWindowTitle(t("dialog.export_album_title"))

        self.header_label = QLabel(
            t("album.header_count", name=album_name, count=picture_count)
        )
        self.header_label.setStyleSheet("color: #78350f; font-weight: bold;")
        self.hint_label = QLabel(t("dialog.export_album_hint"))
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("color: #92400e;")

        parent_label = QLabel(t("dialog.export_parent_label"))
        parent_label.setStyleSheet("color: #78350f; font-weight: bold;")
        self.parent_edit = QLineEdit()
        self.parent_edit.setReadOnly(True)
        self.parent_edit.setPlaceholderText(t("dialog.export_parent_placeholder"))
        self.parent_edit.setStyleSheet(_INPUT_STYLE)
        if self._parent_dir is not None:
            self.parent_edit.setText(str(self._parent_dir))

        self.choose_folder_button = QPushButton(t("button.choose_export_folder"))
        self.choose_folder_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.choose_folder_button.setAutoDefault(False)
        self.choose_folder_button.clicked.connect(self._choose_parent_folder)

        parent_row = QHBoxLayout()
        parent_row.setSpacing(8)
        parent_row.addWidget(self.parent_edit, stretch=1)
        parent_row.addWidget(self.choose_folder_button)

        name_label = QLabel(t("dialog.export_folder_name_label"))
        name_label.setStyleSheet("color: #78350f; font-weight: bold;")
        self.folder_name_edit = QLineEdit(sanitize_folder_name(album_name))
        self.folder_name_edit.setStyleSheet(_INPUT_STYLE)
        self.folder_name_edit.textChanged.connect(self._update_state)

        self.preview_label = QLabel()
        self.preview_label.setWordWrap(True)
        self.exists_note_label = QLabel(t("dialog.export_folder_exists_note"))
        self.exists_note_label.setWordWrap(True)
        self.exists_note_label.setStyleSheet("color: #b45309;")
        self.exists_note_label.setVisible(False)

        self.cancel_button = QPushButton(t("button.cancel"))
        self.cancel_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.cancel_button.setAutoDefault(False)
        self.cancel_button.clicked.connect(self.reject)

        self.export_button = QPushButton(t("button.export"))
        self.export_button.setStyleSheet(ALBUM_PRIMARY_BUTTON_STYLE)
        self.export_button.setDefault(True)
        self.export_button.clicked.connect(self.accept)

        button_row = QHBoxLayout()
        button_row.addWidget(self.cancel_button)
        button_row.addStretch()
        button_row.addWidget(self.export_button)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)
        root.addWidget(self.header_label)
        root.addWidget(self.hint_label)
        root.addWidget(parent_label)
        root.addLayout(parent_row)
        root.addWidget(name_label)
        root.addWidget(self.folder_name_edit)
        root.addWidget(self.preview_label)
        root.addWidget(self.exists_note_label)
        root.addLayout(button_row)

        apply_readable_font(self, font_point_size)
        self._update_state()
        (
            self.choose_folder_button
            if self._parent_dir is None
            else self.export_button
        ).setFocus()

    def selected_parent_dir(self) -> Path | None:
        """Return the chosen parent directory, or ``None`` if unset."""
        return self._parent_dir

    def selected_target_dir(self) -> Path | None:
        """Return ``parent_dir / folder_name`` when valid, else ``None``."""
        if self._parent_dir is None:
            return None
        folder_name = self.folder_name_edit.text().strip()
        if not is_valid_folder_name(folder_name):
            return None
        return self._parent_dir / folder_name

    def _choose_parent_folder(self) -> None:
        start_dir = str(self._parent_dir) if self._parent_dir is not None else ""
        if self._dialog_pause_callback is not None:
            self._dialog_pause_callback(True)
        try:
            chosen = QFileDialog.getExistingDirectory(
                self,
                self._translator.t("dialog.export_choose_folder_title"),
                start_dir,
                QFileDialog.Option.ShowDirsOnly
                | QFileDialog.Option.DontResolveSymlinks,
            )
        finally:
            if self._dialog_pause_callback is not None:
                self._dialog_pause_callback(False)
        if chosen:
            self._parent_dir = Path(chosen)
            self.parent_edit.setText(str(self._parent_dir))
            self._update_state()

    def _update_state(self) -> None:
        t = self._translator.t
        folder_name = self.folder_name_edit.text().strip()
        valid_name = is_valid_folder_name(folder_name)
        target = self.selected_target_dir()
        if not valid_name:
            self.preview_label.setStyleSheet("color: #b91c1c; font-weight: bold;")
            self.preview_label.setText(t("dialog.export_invalid_folder_name"))
            self.exists_note_label.setVisible(False)
            self.export_button.setEnabled(False)
            return
        self.preview_label.setStyleSheet("color: #78350f;")
        if target is None:
            self.preview_label.setText(t("dialog.export_choose_parent_hint"))
            self.exists_note_label.setVisible(False)
            self.export_button.setEnabled(False)
            return
        self.preview_label.setText(t("dialog.export_preview_path", path=str(target)))
        has_existing = False
        try:
            has_existing = target.is_dir() and any(target.iterdir())
        except OSError:
            has_existing = False
        self.exists_note_label.setVisible(has_existing)
        self.export_button.setEnabled(True)


def run_export_album_dialog(
    *,
    album_name: str,
    picture_count: int,
    translator: Translator,
    initial_parent_dir: Path | None,
    font_point_size: int,
    dialog_pause_callback: Callable[[bool], None] | None,
    parent: QWidget,
) -> tuple[Path, Path] | None:
    """Open :class:`AlbumExportDialog` and return ``(parent_dir, target_dir)``."""
    dialog = AlbumExportDialog(
        album_name=album_name,
        picture_count=picture_count,
        translator=translator,
        initial_parent_dir=initial_parent_dir,
        font_point_size=font_point_size,
        dialog_pause_callback=dialog_pause_callback,
        parent=parent,
    )
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    parent_dir = dialog.selected_parent_dir()
    target_dir = dialog.selected_target_dir()
    if parent_dir is None or target_dir is None:
        return None
    return (parent_dir, target_dir)


def show_export_result_dialog(
    parent: QWidget,
    translator: Translator,
    album_name: str,
    result: AlbumExportResult,
) -> None:
    """Show a summary dialog with an optional Open folder button after export."""
    t = translator.t
    is_partial = result.skipped_count > 0
    body_key = "dialog.export_partial_body" if is_partial else "dialog.export_done_body"
    params: dict[str, object] = {
        "copied": result.copied_count,
        "name": album_name,
        "path": str(result.target_dir),
    }
    if is_partial:
        params["skipped"] = result.skipped_count
    box = QMessageBox(parent)
    box.setWindowTitle(t("dialog.export_done_title"))
    box.setIcon(
        QMessageBox.Icon.Warning if is_partial else QMessageBox.Icon.Information
    )
    box.setText(t(body_key, **params))
    ok_btn = box.addButton(QMessageBox.StandardButton.Ok)
    open_btn: QPushButton | None = None
    if result.target_dir.is_dir():
        open_btn = box.addButton(
            t("button.open_export_folder"), QMessageBox.ButtonRole.ActionRole
        )
    box.setDefaultButton(ok_btn)
    box.exec()
    if open_btn is not None and box.clickedButton() is open_btn:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(result.target_dir)))
