"""Settings card and dialogs for full multi-part ``.tar`` backup and restore."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.domain.models import (
    BackupArchiveInfo,
    FullBackupResult,
    RestoreBackupResult,
)

from .i18n import Translator
from .styles import PANEL_STYLE, PRIMARY_BUTTON_STYLE, SECONDARY_BUTTON_STYLE


def format_byte_size(num_bytes: int) -> str:
    """Format byte count into a human-readable KB/MB/GB string."""
    size = float(max(0, num_bytes))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024.0 or unit == "TB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} TB"


class BackupRestorePanel(QFrame):
    """Settings card offering full uncompressed ``.tar`` backup and restore."""

    backup_requested = Signal()
    restore_requested = Signal()

    def __init__(
        self,
        translator: Translator,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the Backup & Restore Settings card."""
        super().__init__(parent)
        self.setObjectName("panel")
        self.setStyleSheet(PANEL_STYLE)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.title_label = QLabel()
        self.title_label.setStyleSheet("font-weight: bold;")
        self.hint_label = QLabel()
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("color: #4a5568;")

        self.backup_button = QPushButton()
        self.backup_button.setStyleSheet(PRIMARY_BUTTON_STYLE)
        self.backup_button.clicked.connect(self.backup_requested.emit)
        self.restore_button = QPushButton()
        self.restore_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.restore_button.clicked.connect(self.restore_requested.emit)

        button_row = QHBoxLayout()
        button_row.setSpacing(10)
        button_row.addWidget(self.backup_button)
        button_row.addWidget(self.restore_button)
        button_row.addStretch()

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)
        root.addWidget(self.title_label)
        root.addWidget(self.hint_label)
        root.addLayout(button_row)
        self.retranslate_ui(translator)

    def set_busy(self, busy: bool) -> None:
        """Disable backup/restore actions while another job is running."""
        self.backup_button.setEnabled(not busy)
        self.restore_button.setEnabled(not busy)

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh headings, hints, and button labels in the active language."""
        self.title_label.setText(translator.t("label.backup_section"))
        self.hint_label.setText(translator.t("label.backup_hint"))
        self.backup_button.setText(translator.t("button.create_backup"))
        self.restore_button.setText(translator.t("button.restore_backup"))


def warn_insufficient_disk_space(
    parent: QWidget,
    translator: Translator,
    needed_bytes: int,
    free_bytes: int,
) -> None:
    """Inform the user that the target drive does not have enough free space."""
    QMessageBox.warning(
        parent,
        translator.t("dialog.backup_space_title"),
        translator.t(
            "dialog.backup_space_body",
            needed=format_byte_size(needed_bytes),
            free=format_byte_size(free_bytes),
        ),
    )


def confirm_restore_backup(
    parent: QWidget,
    translator: Translator,
    info: BackupArchiveInfo,
    target_parent_dir: Path,
) -> bool:
    """Ask confirmation before extracting pictures and replacing the catalog."""
    body = translator.t(
        "dialog.restore_confirm_body",
        created_at=info.created_at or "—",
        pictures=info.picture_count,
        albums=info.album_count,
        parts=info.part_count,
        size=format_byte_size(info.estimated_bytes),
        target=str(target_parent_dir),
    )
    reply = QMessageBox.question(
        parent,
        translator.t("dialog.restore_confirm_title"),
        body,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return reply == QMessageBox.StandardButton.Yes


def _show_done_with_open_folder(
    parent: QWidget,
    translator: Translator,
    *,
    title: str,
    body: str,
    folder_to_open: Path,
    warning: bool = False,
) -> None:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setIcon(QMessageBox.Icon.Warning if warning else QMessageBox.Icon.Information)
    box.setText(body)
    ok_btn = box.addButton(QMessageBox.StandardButton.Ok)
    open_btn: QPushButton | None = None
    if folder_to_open.is_dir():
        open_btn = box.addButton(
            translator.t("button.open_export_folder"),
            QMessageBox.ButtonRole.ActionRole,
        )
    box.setDefaultButton(ok_btn)
    box.exec()
    if open_btn is not None and box.clickedButton() is open_btn:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder_to_open)))


def show_backup_result_dialog(
    parent: QWidget,
    translator: Translator,
    result: FullBackupResult,
) -> None:
    """Display backup summary with an optional Open folder button."""
    is_partial = result.skipped_count > 0
    key = "dialog.backup_partial_body" if is_partial else "dialog.backup_done_body"
    params: dict[str, object] = {
        "copied": result.backed_up_pictures,
        "parts": result.part_count,
        "size": format_byte_size(result.archive_size_bytes),
        "path": str(result.archive_path),
    }
    if is_partial:
        params["skipped"] = result.skipped_count
    _show_done_with_open_folder(
        parent,
        translator,
        title=translator.t("dialog.backup_done_title"),
        body=translator.t(key, **params),
        folder_to_open=result.archive_path.parent,
        warning=is_partial,
    )


def show_restore_result_dialog(
    parent: QWidget,
    translator: Translator,
    result: RestoreBackupResult,
) -> None:
    """Display restore summary with an optional Open folder button."""
    _show_done_with_open_folder(
        parent,
        translator,
        title=translator.t("dialog.restore_done_title"),
        body=translator.t(
            "dialog.restore_done_body",
            pictures=result.restored_pictures,
            albums=result.restored_albums,
            path=str(result.restore_dir),
        ),
        folder_to_open=result.restore_dir,
    )
