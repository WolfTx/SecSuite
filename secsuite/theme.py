"""Erscheinungsbild: Farbsätze (dunkel/hell) und das daraus gebaute Stylesheet.

Alle Farben stehen hier an einer Stelle. Selbst gezeichnete Bausteine
(ui/widgets.py) holen sie über `tok()`, Standard-Widgets über das Stylesheet.
"""
from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

DARK = {
    "bg": "#0e1117", "side": "#12161e", "card": "#161b24", "field": "#0e1117",
    "line": "#242c39", "btn": "#1e2531", "btnh": "#28303d",
    "fg": "#e8ecf3", "dim": "#8b96a7", "faint": "#657084",
    "acc": "#4cc2ff", "acch": "#7ad2ff", "onacc": "#07131c",
    "sel": "#152733", "nav": "#1b2a38", "off": "#2a3342", "knob": "#8b96a7",
    "passive": "#a5b4fc", "safe": "#4ade80", "active": "#4cc2ff",
    "aggressive": "#fbbf24", "intrusive": "#fb7185",
}
LIGHT = {
    "bg": "#f3f5f8", "side": "#ffffff", "card": "#ffffff", "field": "#f7f9fb",
    "line": "#dbe1e9", "btn": "#ffffff", "btnh": "#eaf0f5",
    "fg": "#17202b", "dim": "#566273", "faint": "#7d8896",
    "acc": "#0a78b8", "acch": "#0b88d1", "onacc": "#ffffff",
    "sel": "#e4f2fb", "nav": "#e1eff9", "off": "#c3ccd7", "knob": "#ffffff",
    "passive": "#4f46e5", "safe": "#15803d", "active": "#0a6fb0",
    "aggressive": "#a15c07", "intrusive": "#be123c",
}

_current = DARK


def tok(name: str) -> QColor:
    """Farbe aus dem gerade aktiven Farbsatz."""
    return QColor(_current[name])


def _rgba(name: str, alpha: float) -> str:
    c = tok(name)
    return f"rgba({c.red()},{c.green()},{c.blue()},{int(alpha * 255)})"


def _stylesheet() -> str:
    t = _current
    levels = "\n".join(
        f'QLabel[level="{lv}"] {{ color:{t[lv]}; background:{_rgba(lv, 0.15)}; }}'
        for lv in ("passive", "safe", "active", "aggressive", "intrusive"))
    return f"""
* {{ font-size:13px; color:{t['fg']}; }}
QMainWindow, QDialog, QMessageBox {{ background:{t['bg']}; }}
QToolTip {{ background:{t['card']}; color:{t['fg']}; border:1px solid {t['line']}; padding:5px; }}
QLabel {{ background:transparent; }}
QLabel[role="title"] {{ font-size:24px; font-weight:600; }}
QLabel[role="brand"] {{ font-size:15px; font-weight:600; }}
QLabel[role="head"] {{ font-size:15px; font-weight:600; }}
QLabel[role="strong"] {{ font-weight:600; }}
QLabel[role="dim"] {{ color:{t['dim']}; }}
QLabel[role="small"] {{ color:{t['dim']}; font-size:11px; }}
QLabel[role="warn"] {{ color:{t['intrusive']}; font-weight:600; }}
QLabel[mono="true"], QPlainTextEdit[mono="true"] {{ font-family:"Noto Sans Mono","DejaVu Sans Mono","Consolas","Menlo",monospace; font-size:12px; }}
QLabel[level] {{ border-radius:12px; font-size:11px; font-weight:600; }}
{levels}

QFrame[card="true"] {{ background:{t['card']}; border:1px solid {t['line']}; border-radius:14px; }}
QFrame[inset="true"] {{ background:{t['bg']}; border:1px solid {t['line']}; border-radius:14px; }}
QFrame[sep="true"] {{ background:{t['line']}; border:none; }}
QFrame#sidebar {{ background:{t['side']}; border:none; border-right:1px solid {t['line']}; }}
QFrame[chip="true"] {{ background:{t['btn']}; border:1px solid {t['line']}; border-radius:15px; }}

QPushButton, QToolButton {{ background:{t['btn']}; border:1px solid {t['line']}; border-radius:10px; padding:8px 14px; }}
QPushButton:hover, QToolButton:hover {{ background:{t['btnh']}; }}
QPushButton:focus, QToolButton:focus {{ border-color:{t['acc']}; }}
QPushButton:disabled, QToolButton:disabled {{ color:{t['faint']}; }}
QPushButton[kind="primary"], QPushButton:default {{ background:{t['acc']}; border-color:{t['acc']}; color:{t['onacc']}; }}
QPushButton[kind="primary"] {{ font-weight:600; }}
QPushButton[kind="primary"]:hover, QPushButton:default:hover {{ background:{t['acch']}; }}
QPushButton[kind="primary"]:focus {{ border-color:{t['fg']}; }}
QPushButton[kind="primary"]:disabled {{ background:{t['off']}; border-color:{t['off']}; color:{t['faint']}; }}
QToolButton[icononly="true"] {{ padding:6px; border-radius:8px; }}
QToolButton::menu-indicator, QPushButton::menu-indicator {{ image:none; width:0; }}
QPushButton[nav="true"] {{ background:transparent; border:1px solid transparent; color:{t['dim']}; text-align:left; padding:10px 12px; }}
QPushButton[nav="true"]:hover {{ background:{t['btn']}; }}
QPushButton[nav="true"]:focus {{ border-color:{t['line']}; }}
QPushButton[nav="true"]:checked {{ background:{t['nav']}; color:{t['fg']}; font-weight:600; }}
QPushButton[nav="true"]:disabled {{ color:{t['faint']}; }}
QPushButton[tile="true"] {{ background:{t['side']}; }}
QPushButton[tile="true"]:hover {{ background:{t['btn']}; }}
QPushButton[tile="true"]:checked {{ background:{t['sel']}; border-color:{t['acc']}; }}
QPushButton[chiptext="true"], QToolButton[chiptext="true"] {{ background:transparent; border:none; padding:0; }}
QPushButton[chiptext="true"]:hover {{ color:{t['acc']}; }}

QComboBox, QLineEdit {{ background:{t['btn']}; border:1px solid {t['line']}; border-radius:10px; padding:7px 12px; selection-background-color:{t['acc']}; selection-color:{t['onacc']}; }}
QLineEdit {{ background:{t['field']}; }}
QComboBox:focus, QLineEdit:focus, QPlainTextEdit:focus {{ border-color:{t['acc']}; }}
QComboBox:disabled, QLineEdit:disabled {{ color:{t['faint']}; }}
QComboBox[small="true"], QLineEdit[small="true"] {{ border-radius:8px; padding:4px 9px; font-size:12px; }}
QComboBox::drop-down {{ border:none; width:26px; }}
QComboBox::down-arrow {{ image:none; }}
QComboBox QAbstractItemView, QMenu {{ background:{t['card']}; border:1px solid {t['line']}; padding:4px; outline:0; }}
QComboBox QAbstractItemView::item {{ min-height:30px; padding:0 8px; border-radius:6px; }}
QComboBox QAbstractItemView::item:selected, QMenu::item:selected {{ background:{t['nav']}; color:{t['fg']}; }}
QMenu::item {{ padding:8px 22px 8px 14px; border-radius:6px; }}
QMenu::item:disabled {{ color:{t['faint']}; }}
QPlainTextEdit, QTextEdit {{ background:{t['field']}; border:1px solid {t['line']}; border-radius:12px; padding:8px; selection-background-color:{t['acc']}; selection-color:{t['onacc']}; }}
QPlainTextEdit[role="dim"] {{ color:{t['dim']}; }}
QFrame[card="true"] QPlainTextEdit {{ border:none; }}

QProgressBar {{ background:{t['off']}; border:none; border-radius:3px; }}
QProgressBar::chunk {{ background:{t['acc']}; border-radius:3px; }}
QProgressBar[full="true"]::chunk {{ background:{t['aggressive']}; }}

QScrollArea, QScrollArea > QWidget > QWidget {{ background:transparent; border:none; }}
QScrollBar:vertical {{ background:transparent; width:10px; margin:0; }}
QScrollBar:horizontal {{ background:transparent; height:10px; margin:0; }}
QScrollBar::handle {{ background:{t['off']}; border-radius:5px; min-height:30px; min-width:30px; }}
QScrollBar::handle:hover {{ background:{t['faint']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width:0; height:0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background:transparent; }}

QStatusBar {{ background:{t['side']}; border-top:1px solid {t['line']}; color:{t['dim']}; }}
QStatusBar::item {{ border:none; }}
QStatusBar QLabel {{ color:{t['dim']}; }}
"""


def apply_theme(app: QApplication, dark: bool) -> None:
    """Farbsatz wählen und auf die ganze Anwendung legen. Fusion als Grundlage,
    damit es auf jeder Plattform gleich aussieht."""
    global _current
    _current = DARK if dark else LIGHT
    if app.style().objectName().lower() != "fusion":
        app.setStyle("Fusion")
    pal = QPalette()
    for role, name in (
            (QPalette.Window, "bg"), (QPalette.WindowText, "fg"), (QPalette.Base, "field"),
            (QPalette.AlternateBase, "card"), (QPalette.Text, "fg"), (QPalette.Button, "btn"),
            (QPalette.ButtonText, "fg"), (QPalette.ToolTipBase, "card"),
            (QPalette.ToolTipText, "fg"), (QPalette.Highlight, "acc"),
            (QPalette.HighlightedText, "onacc"), (QPalette.Link, "acc"),
            (QPalette.PlaceholderText, "faint")):
        pal.setColor(role, tok(name))
    app.setPalette(pal)
    app.setStyleSheet(_stylesheet())
