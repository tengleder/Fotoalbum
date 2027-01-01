"""Embedded HTML help viewer and large accessible About dialog."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from fotoalbum import __version__
from fotoalbum.application.runtime_paths import resource_path

from .i18n import Translator
from .styles import (
    DEFAULT_FONT_POINT_SIZE,
    PRIMARY_BUTTON_STYLE,
    SECONDARY_BUTTON_STYLE,
    apply_readable_font,
)

AUTHOR_NAME: str = "Thomas Engleder"
GITHUB_URL: str = "https://github.com/tengleder/Fotoalbum"


def default_help_html_path(language: str = "de") -> Path:
    """Return the bundled offline HTML help path for ``language``."""
    filename = "Fotoalbum-Help.html" if language == "en" else "Fotoalbum-Hilfe.html"
    return resource_path(filename)


def _create_html_view(help_path: Path) -> QWidget:
    """Return a ``QWebEngineView`` on desktop, or ``QTextBrowser`` offscreen."""
    if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
        try:
            from PySide6.QtWebEngineWidgets import QWebEngineView

            web_view = QWebEngineView()
            web_view.load(QUrl.fromLocalFile(str(help_path)))
            return web_view
        except Exception:
            pass
    browser = QTextBrowser()
    browser.setOpenExternalLinks(False)
    browser.setHtml(help_path.read_text(encoding="utf-8"))
    return browser


class HtmlHelpDialog(QDialog):
    """Display the localized offline HTML user guide inside the Fotoalbum app."""

    def __init__(
        self,
        help_path: Path,
        translator: Translator,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the embedded HTML viewer sized relative to ``parent``."""
        super().__init__(parent)
        self._help_path = help_path
        self.setWindowTitle(translator.t("help.title"))
        if parent is not None and parent.width() > 0 and parent.height() > 0:
            self.resize(
                max(880, round(parent.width() * 0.80)),
                max(620, round(parent.height() * 0.80)),
            )
        else:
            self.resize(1020, 740)

        title_label = QLabel(translator.t("help.title"))
        title_label.setStyleSheet("font-weight: bold; color: #1e3a8a;")

        self.open_browser_button = QPushButton(
            translator.t("button.open_help_in_browser")
        )
        self.open_browser_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.open_browser_button.clicked.connect(self._open_in_browser)

        self.close_button = QPushButton(translator.t("button.close_dialog"))
        self.close_button.setStyleSheet(PRIMARY_BUTTON_STYLE)
        self.close_button.clicked.connect(self.accept)

        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)
        top_bar.addWidget(title_label, stretch=1)
        top_bar.addWidget(self.open_browser_button)
        top_bar.addWidget(self.close_button)

        self.viewer: QWidget = _create_html_view(help_path)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)
        root.addLayout(top_bar)
        root.addWidget(self.viewer, stretch=1)

    def _open_in_browser(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._help_path)))


class AboutDialog(QDialog):
    """Spacious About dialog showing version, author, license, and GitHub."""

    def __init__(
        self,
        translator: Translator,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the large readable About dialog."""
        super().__init__(parent)
        self.setWindowTitle(translator.t("about.title"))
        self.setMinimumSize(680, 320)
        self.resize(700, 340)

        font_pt = (
            max(DEFAULT_FONT_POINT_SIZE, parent.font().pointSize())
            if parent is not None and parent.font().pointSize() > 0
            else DEFAULT_FONT_POINT_SIZE + 1
        )

        self.body_label = QLabel()
        self.body_label.setTextFormat(Qt.TextFormat.RichText)
        self.body_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextBrowserInteraction
        )
        self.body_label.setOpenExternalLinks(True)
        self.body_label.setWordWrap(True)
        self.body_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
        )
        self.body_label.setText(
            translator.t(
                "about.body",
                version=__version__,
                author=AUTHOR_NAME,
                url=GITHUB_URL,
            )
        )

        self.close_button = QPushButton(translator.t("button.close_dialog"))
        self.close_button.setStyleSheet(PRIMARY_BUTTON_STYLE)
        self.close_button.clicked.connect(self.accept)

        button_row = QHBoxLayout()
        button_row.addStretch()
        button_row.addWidget(self.close_button)

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 22)
        root.setSpacing(18)
        root.addWidget(self.body_label, stretch=1)
        root.addLayout(button_row)
        apply_readable_font(self, font_pt)


def show_help_dialog(
    parent: QWidget,
    translator: Translator,
    *,
    help_html_path: Path | None = None,
) -> None:
    """Open the embedded HTML help viewer, falling back to a plain dialog."""
    path = (
        help_html_path
        if help_html_path is not None
        else default_help_html_path(translator.language)
    )
    if not path.is_file() and help_html_path is None and translator.language != "de":
        path = default_help_html_path("de")
    if path.is_file():
        HtmlHelpDialog(path, translator, parent=parent).exec()
        return
    QMessageBox.information(
        parent,
        translator.t("help.title"),
        translator.t("help.body"),
    )


def show_about_dialog(parent: QWidget, translator: Translator) -> None:
    """Display the spacious localized About dialog."""
    AboutDialog(translator, parent=parent).exec()
