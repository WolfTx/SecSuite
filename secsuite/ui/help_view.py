"""Hilfe-Handbuch anzeigen (die ausführliche Doku zu den Optionen).

Das Handbuch liegt als Markdown unter ``docs/HELP.<lang>.md`` und wird hier in
der aktuellen Sprache gerendert. Der „mehr…"-Link eines Hilfe-Popovers öffnet
dieses Fenster und springt zur passenden Überschrift (Textsuche, robust ohne
Anker). Ein einziges Fenster wird wiederverwendet.
"""
from __future__ import annotations

import os

from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QTextBrowser, QVBoxLayout,
)

from .. import config
from ..i18n import get_language, tr

_viewer: "DocViewer | None" = None


def _help_path() -> str:
    """Pfad zum Handbuch in der aktuellen Sprache; fällt auf die andere zurück."""
    lang = get_language()
    base = os.path.join(config.ROOT, "docs")
    for name in (f"HELP.{lang}.md", "HELP.en.md", "HELP.de.md"):
        p = os.path.join(base, name)
        if os.path.isfile(p):
            return p
    return ""


class DocViewer(QDialog):
    """Scrollbares Fenster mit dem gerenderten Hilfe-Handbuch."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("help.title"))
        self.setModal(False)
        self.resize(860, 720)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(True)
        lay.addWidget(self.view, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.reject)
        bb.accepted.connect(self.accept)
        lay.addWidget(bb)
        self.reload()

    def reload(self) -> None:
        """Handbuch (neu) laden — folgt einem Sprachwechsel."""
        self.setWindowTitle(tr("help.title"))
        path = _help_path()
        if not path:
            self.view.setPlainText(tr("help.missing"))
            return
        try:
            with open(path, encoding="utf-8") as fh:
                self.view.setMarkdown(fh.read())
        except OSError as exc:
            self.view.setPlainText(f"{tr('help.missing')}\n{exc}")

    def scroll_to(self, heading: str) -> None:
        """Zur Überschrift springen (Textsuche — kein Anker nötig)."""
        if not heading:
            return
        self.view.moveCursor(QTextCursor.Start)
        if self.view.find(heading):
            cur = self.view.textCursor()
            cur.movePosition(QTextCursor.StartOfLine)
            self.view.setTextCursor(cur)
            self.view.ensureCursorVisible()


def open_help_doc(heading: str = "") -> None:
    """Das Handbuch zeigen (ein Fenster, wiederverwendet) und optional zur
    Überschrift ``heading`` springen."""
    global _viewer
    if _viewer is None:
        _viewer = DocViewer()
    _viewer.reload()                 # Sprache könnte gewechselt haben
    _viewer.show()
    _viewer.raise_()
    _viewer.activateWindow()
    if heading:
        _viewer.scroll_to(heading)
