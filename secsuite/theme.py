"""Hell/Dunkel-Palette."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication


def apply_theme(app: QApplication, dark: bool) -> None:
    pal = QPalette()
    if dark:
        bg = QColor(32, 34, 37)
        base = QColor(24, 26, 28)
        text = QColor(224, 224, 224)
        hl = QColor(40, 120, 200)
        pal.setColor(QPalette.Window, bg)
        pal.setColor(QPalette.WindowText, text)
        pal.setColor(QPalette.Base, base)
        pal.setColor(QPalette.AlternateBase, bg)
        pal.setColor(QPalette.Text, text)
        pal.setColor(QPalette.Button, bg)
        pal.setColor(QPalette.ButtonText, text)
        pal.setColor(QPalette.ToolTipBase, base)
        pal.setColor(QPalette.ToolTipText, text)
        pal.setColor(QPalette.Highlight, hl)
        pal.setColor(QPalette.HighlightedText, Qt.white)
        pal.setColor(QPalette.Link, QColor(90, 170, 255))
        pal.setColor(QPalette.PlaceholderText, QColor(140, 140, 140))
    else:
        pal = app.style().standardPalette()
    app.setPalette(pal)
