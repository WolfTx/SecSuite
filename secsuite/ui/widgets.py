"""Bausteine der Oberfläche: Symbole, Schalter, Karten, Adress-Chips.

Symbole und Schalter werden gezeichnet statt als Bilddateien geladen. So bleiben
sie in jeder Skalierung scharf und folgen dem Farbsatz aus theme.py.
"""
from __future__ import annotations

import re

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QKeySequence, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QLayout,
    QLineEdit, QPushButton, QSizePolicy, QStyle, QStyleOptionComboBox, QStylePainter,
    QToolButton, QVBoxLayout, QWidget,
)

from ..i18n import tr
from ..theme import tok
from .safety import guard

# Linien-Symbole im 24er-Raster. Befehle: M L H V C Z (absolut, wie SVG),
# dazu E = Ellipse (Mitte x, Mitte y, Radius x, Radius y).
_ICONS = {
    "shield": "M12 3 L20 6 V12 C20 17 16 20 12 21 C8 20 4 17 4 12 V6 Z",
    "net": "M12 6 V12 M5 18 V15 H19 V18 M12 12 V15 M10 3 H14 V6 H10 Z M3 18 H7 V21 H3 Z M17 18 H21 V21 H17 Z",
    "web": "E12 12 9 9 M3 12 H21 E12 12 4 9",
    "chip": "M7 7 H17 V17 H7 Z M10 3 V7 M14 3 V7 M10 17 V21 M14 17 V21 M3 10 H7 M3 14 H7 M17 10 H21 M17 14 H21",
    "log": "M5 3 H15 L19 7 V21 H5 Z M9 12 H15 M9 16 H15",
    "panel": "M4 5 H20 V16 H4 Z M9 20 H15",
    "prompt": "M4 17 L10 12 L4 7 M12 18 H20",
    "box": "M4 8 H20 V19 H4 Z M9 8 V5 H15 V8 M4 13 H20",
    "sliders": "M4 7 H20 M4 12 H20 M4 17 H20 M9 5 V9 M15 10 V14 M8 15 V19",
    "play": "M7 4 L19 12 L7 20 Z",
    "stop": "M6 6 H18 V18 H6 Z",
    "spark": "M12 3 L14 10 L21 12 L14 14 L12 21 L10 14 L3 12 L10 10 Z",
    "refresh": "M20 5 V10 H15 M20 10 C18 6 15 4 12 4 C7 4 4 8 4 12 C4 16 7 20 12 20 C15 20 18 18 19 15",
    "close": "M6 6 L18 18 M18 6 L6 18",
    "contrast": "E12 12 9 9 M12 3 V21 M12 8 H20 M12 12 H21 M12 16 H20",
    "size": "M3 19 L8 6 L13 19 M5 15 H11 M15 19 L18 11 L21 19 M16 17 H20",
    "file": "M6 3 H14 L18 7 V21 H6 Z M14 3 V7 H18",
    # Fragezeichen im Kreis — für die Hilfe-Knöpfe neben Optionen.
    "help": "E12 12 9 9 M9 9.5 C9 6.3 15.2 6.5 14.4 10.3 C14 12.1 12 12 12 14.2 M12 16.4 L12 17.2",
    "update": "M20 5 V10 H15 M20 10 C18 6 15 4 12 4 C7 4 4 8 4 12 M12 8 V12 L15 14 M4 19 V14 H9",
}


def _path(name: str) -> QPainterPath:
    path = QPainterPath()
    toks = re.findall(r"[MLHVCZE]|-?\d+(?:\.\d+)?", _ICONS[name])
    i, x, y = 0, 0.0, 0.0
    while i < len(toks):
        cmd = toks[i]
        i += 1
        n = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "Z": 0, "E": 4}[cmd]
        a = [float(v) for v in toks[i:i + n]]
        i += n
        if cmd == "M":
            x, y = a
            path.moveTo(x, y)
        elif cmd == "L":
            x, y = a
            path.lineTo(x, y)
        elif cmd == "H":
            x = a[0]
            path.lineTo(x, y)
        elif cmd == "V":
            y = a[0]
            path.lineTo(x, y)
        elif cmd == "C":
            path.cubicTo(*a)
            x, y = a[4], a[5]
        elif cmd == "Z":
            path.closeSubpath()
        else:
            path.addEllipse(QPointF(a[0], a[1]), a[2], a[3])
    return path


def icon_pixmap(name: str, color: str, size: int = 18) -> QPixmap:
    """Symbol als Pixmap, vierfach aufgelöst (scharf bis 400 % Skalierung)."""
    ratio = 4
    pm = QPixmap(size * ratio, size * ratio)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size * ratio / 24, size * ratio / 24)
    pen = QPen(tok(color), 2)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.drawPath(_path(name))
    p.end()
    pm.setDevicePixelRatio(ratio)
    return pm


def make_icon(name: str, color: str = "fg", checked: str | None = None) -> QIcon:
    ic = QIcon()
    ic.addPixmap(icon_pixmap(name, color), QIcon.Normal, QIcon.Off)
    ic.addPixmap(icon_pixmap(name, "faint"), QIcon.Disabled, QIcon.Off)
    if checked:
        ic.addPixmap(icon_pixmap(name, checked), QIcon.Normal, QIcon.On)
    return ic


def label(text: str = "", role: str = "") -> QLabel:
    w = QLabel(text)
    if role:
        w.setProperty("role", role)
    return w


def separator() -> QFrame:
    w = QFrame()
    w.setProperty("sep", True)
    w.setFixedHeight(1)
    return w


def set_prop(w: QWidget, name: str, value) -> None:
    """Dynamische Eigenschaft setzen und das Stylesheet neu anwenden."""
    if w.property(name) == value:
        return
    w.setProperty(name, value)
    w.style().unpolish(w)
    w.style().polish(w)


class ThemedButton(QPushButton):
    """Knopf mit gezeichnetem Symbol, das beim Hell/Dunkel-Wechsel mitgeht."""

    def __init__(self, text: str = "", icon: str = "", kind: str = "", parent=None) -> None:
        super().__init__(parent)
        self._icon_name = icon
        self._kind = kind
        self.setText(text)
        if kind:
            self.setProperty("kind", kind)
        self.restyle()

    def setText(self, text: str) -> None:
        # Etwas Luft zwischen Symbol und Text (das Stylesheet kennt dafür nichts).
        super().setText(f" {text}" if self._icon_name else text)

    def set_look(self, icon: str, kind: str) -> None:
        self._icon_name, self._kind = icon, kind
        set_prop(self, "kind", kind)
        self.restyle()

    def restyle(self) -> None:
        if self._icon_name:
            self.setIcon(make_icon(self._icon_name, "onacc" if self._kind == "primary" else "fg"))
            self.setIconSize(QSize(16, 16))


class NavButton(QPushButton):
    def __init__(self, text: str, icon: str, checkable: bool = False, parent=None) -> None:
        super().__init__("  " + text, parent)
        self._icon_name = icon
        self.setProperty("nav", True)
        self.setCheckable(checkable)
        self.setIconSize(QSize(18, 18))
        self.restyle()

    def set_label(self, text: str) -> None:
        self.setText("  " + text)

    def restyle(self) -> None:
        self.setIcon(make_icon(self._icon_name, "dim", "acc"))


class IconButton(QToolButton):
    def __init__(self, icon: str, tip: str = "", parent=None) -> None:
        super().__init__(parent)
        self._icon_name = icon
        self.setProperty("icononly", True)
        self.setIconSize(QSize(16, 16))
        self.set_tip(tip)
        self.restyle()

    def set_tip(self, tip: str) -> None:
        self.setToolTip(tip)
        self.setAccessibleName(tip)

    def restyle(self) -> None:
        self.setIcon(make_icon(self._icon_name, "dim"))


class HelpPopover(QFrame):
    """Kleines Hilfefenster neben einer Option. Zeigt Titel + Erklärung in der
    aktuellen Sprache und optional einen „mehr…"-Link ins ausführliche Handbuch.
    Als Qt.Popup schließt es sich beim Klick nach außen von selbst."""

    def __init__(self, title: str, body: str, doc: str = "", parent=None) -> None:
        super().__init__(parent, Qt.Popup)
        self.setProperty("help", True)
        self.setMaximumWidth(380)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(6)
        if title:
            t = QLabel(title)
            t.setProperty("role", "head")
            t.setWordWrap(True)
            v.addWidget(t)
        if body:
            b = QLabel(body)
            b.setWordWrap(True)
            b.setTextFormat(Qt.PlainText)
            v.addWidget(b)
        if doc:
            link = QLabel(f'<a href="#more">{tr("help.more")}</a>')
            link.setTextFormat(Qt.RichText)
            link.setOpenExternalLinks(False)
            link.linkActivated.connect(lambda _h=0, d=doc: self._more(d))
            v.addWidget(link)

    def _more(self, doc: str) -> None:
        self.close()
        from .help_view import open_help_doc   # spät, um Import-Zyklen zu meiden
        open_help_doc(doc)

    def popup_at(self, global_pos: QPoint) -> None:
        self.adjustSize()
        self.move(global_pos)
        self.show()


class HelpButton(QToolButton):
    """Rundes „?" neben einer Option; öffnet beim Klick ein HelpPopover.

    `source` ist entweder ein Schlüssel in i18n._HELP (für GUI-Bausteine, immer in
    der aktuellen Sprache aufgelöst) oder ein fertiges Tupel ``(titel, text, doc)``
    (z. B. aus dem Werkzeug-Katalog, beim Bau in der aktuellen Sprache erzeugt)."""

    def __init__(self, source, parent=None) -> None:
        super().__init__(parent)
        self._source = source
        self.setProperty("help", True)
        self.setCursor(Qt.PointingHandCursor)
        self.setIconSize(QSize(15, 15))
        self.setFocusPolicy(Qt.TabFocus)
        self.setToolTip(tr("help.tip"))
        self.setAccessibleName(tr("help.tip"))
        self.restyle()
        self.clicked.connect(self._show)

    def restyle(self) -> None:
        self.setIcon(make_icon("help", "dim"))

    def _resolve(self) -> tuple[str, str, str]:
        if isinstance(self._source, str):
            from ..i18n import help_text
            got = help_text(self._source)
            return got or ("", self._source, "")
        title, body, *rest = self._source
        return title, body, (rest[0] if rest else "")

    @guard
    def _show(self) -> None:
        title, body, doc = self._resolve()
        pop = HelpPopover(title, body, doc, self.window())
        pop.popup_at(self.mapToGlobal(QPoint(0, self.height() + 4)))


class Switch(QCheckBox):
    """Ein/Aus-Schalter. Verhält sich wie QCheckBox, nur anders gezeichnet."""

    def __init__(self, name: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setAccessibleName(name)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(38, 22)

    def sizeHint(self) -> QSize:
        return QSize(38, 22)

    def hitButton(self, pos: QPoint) -> bool:
        return self.rect().contains(pos)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.isChecked()
        if not self.isEnabled():
            p.setOpacity(0.5)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(tok("fg"), 1.5) if self.hasFocus() else Qt.NoPen)
        p.setBrush(tok("acc" if on else "off"))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setPen(Qt.NoPen)
        p.setBrush(tok("onacc" if on else "knob"))
        d = r.height() - 6
        p.drawEllipse(QRectF(r.right() - d - 3 if on else r.left() + 3, r.top() + 3, d, d))
        p.end()


class Combo(QComboBox):
    """Auswahlfeld mit gezeichnetem Pfeil. Das Mausrad verstellt es nur, wenn es
    den Fokus hat, damit Scrollen durch die Liste keine Option verändert."""

    def __init__(self, small: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.StrongFocus)
        if small:
            self.setProperty("small", True)

    def wheelEvent(self, event) -> None:
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()

    def showPopup(self) -> None:
        fm = self.fontMetrics()
        need = max((fm.horizontalAdvance(self.itemText(i)) for i in range(self.count())),
                   default=0)
        self.view().setMinimumWidth(max(self.width(), need + 48))
        super().showPopup()

    def paintEvent(self, _event) -> None:
        opt = QStyleOptionComboBox()
        self.initStyleOption(opt)
        p = QStylePainter(self)
        p.drawComplexControl(QStyle.CC_ComboBox, opt)
        opt.currentText = self.fontMetrics().elidedText(
            opt.currentText, Qt.ElideRight, max(0, self.width() - 46))
        p.drawControl(QStyle.CE_ComboBoxLabel, opt)
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(tok("dim" if self.isEnabled() else "faint"), 1.6)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        x, y = self.width() - 18, self.height() / 2
        p.drawPolyline([QPointF(x - 4, y - 2), QPointF(x, y + 2), QPointF(x + 4, y - 2)])
        p.end()


class ElideLabel(QLabel):
    """Einzeiliger Text, der mit … gekürzt wird. Voller Text im Tooltip."""

    def __init__(self, text: str = "", role: str = "", parent=None) -> None:
        super().__init__(parent)
        self._full = ""
        self.setTextFormat(Qt.PlainText)
        if role:
            self.setProperty("role", role)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.set_full(text)

    def set_full(self, text: str) -> None:
        self._full = text
        self._refresh()

    def _refresh(self) -> None:
        short = self.fontMetrics().elidedText(self._full, Qt.ElideRight, max(0, self.width()))
        self.setText(short)
        self.setToolTip(self._full if short != self._full else "")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._refresh()

    def minimumSizeHint(self) -> QSize:
        return QSize(40, super().minimumSizeHint().height())


class Dot(QWidget):
    def __init__(self, color: str = "faint", parent=None) -> None:
        super().__init__(parent)
        self._color = color
        self.setFixedSize(8, 8)

    def set_color(self, color: str) -> None:
        self._color = color
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(tok(self._color))
        p.drawEllipse(self.rect())
        p.end()


class Card(QFrame):
    """Karte mit optionaler Überschrift. Inhalt kommt in `body`."""

    def __init__(self, title: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setProperty("card", True)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(16, 14, 16, 14)
        self.body.setSpacing(10)
        self.head = QHBoxLayout()
        self.head.setSpacing(8)
        if title:
            self.head.addWidget(label(title, "head"))
            self.head.addStretch(1)
            self.body.addLayout(self.head)


class FlowLayout(QLayout):
    """Ordnet Elemente nebeneinander an und bricht bei Bedarf um."""

    def __init__(self, spacing: int = 8) -> None:
        super().__init__()
        self._items: list = []
        self._gap = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, i: int):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i: int):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._arrange(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._arrange(rect, True)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for it in self._items:
            size = size.expandedTo(it.minimumSize())
        return size

    def _arrange(self, rect: QRect, apply: bool) -> int:
        x, y, line = rect.x(), rect.y(), 0
        for it in self._items:
            hint = it.sizeHint()
            w = min(hint.width(), max(rect.width(), it.minimumSize().width()))
            if x > rect.x() and x + w > rect.x() + rect.width():
                x, y, line = rect.x(), y + line + self._gap, 0
            if apply:
                it.setGeometry(QRect(x, y, w, hint.height()))
            x += w + self._gap
            line = max(line, hint.height())
        return y + line - rect.y()


class _Chip(QFrame):
    def __init__(self, text: str, on_edit, on_remove) -> None:
        super().__init__()
        self.text = text
        self.setProperty("chip", True)
        self.setFixedHeight(30)
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 0, 8, 0)
        h.setSpacing(6)
        shown = self.fontMetrics().elidedText(text, Qt.ElideMiddle, 210)
        # „&" wäre in Knopftexten ein Tastenkürzel, in URLs kommt es häufig vor.
        b = QPushButton(shown.replace("&", "&&"))
        b.setProperty("chiptext", True)
        b.setToolTip(f"{text}\n{tr('targets.edit')}")
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda: on_edit(self))
        x = QToolButton()
        x.setProperty("chiptext", True)
        x.setIcon(make_icon("close", "dim"))
        x.setIconSize(QSize(12, 12))
        x.setToolTip(tr("targets.remove"))
        x.setAccessibleName(f"{tr('targets.remove')}: {text}")
        x.setCursor(Qt.PointingHandCursor)
        x.clicked.connect(lambda: on_remove(self))
        self._x = x
        h.addWidget(b)
        h.addWidget(x)

    def restyle(self) -> None:
        self._x.setIcon(make_icon("close", "dim"))


class _PasteEdit(QLineEdit):
    """Zeilenfeld, das mehrzeiliges Einfügen als mehrere Ziele weitergibt."""

    pastedMany = Signal(str)

    def keyPressEvent(self, event) -> None:
        if event.matches(QKeySequence.Paste):
            text = QApplication.clipboard().text()
            if len(text.split()) > 1:
                self.pastedMany.emit(text)
                return
        super().keyPressEvent(event)


class TargetInput(QWidget):
    """Zieladressen als Chips. Enter übernimmt; mehrere Ziele dürfen durch
    Leerraum oder Zeilenumbruch getrennt eingefügt werden."""

    def __init__(self, placeholder: str, parent=None) -> None:
        super().__init__(parent)
        self._chips: list[_Chip] = []
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)
        self._holder = QWidget()
        self._flow = FlowLayout()
        self._holder.setLayout(self._flow)
        self._holder.hide()
        v.addWidget(self._holder)
        self.edit = _PasteEdit()
        self.edit.setPlaceholderText(placeholder)
        self.edit.setAccessibleName(placeholder)
        self.edit.returnPressed.connect(self.commit)
        self.edit.pastedMany.connect(self.add)
        v.addWidget(self.edit)
        hint = label(tr("targets.hint"), "small")
        hint.setWordWrap(True)
        v.addWidget(hint)

    @guard
    def add(self, text: str) -> None:
        for t in text.split():
            if any(c.text == t for c in self._chips):
                continue
            chip = _Chip(t, self._edit_chip, self._remove_chip)
            self._chips.append(chip)
            self._flow.addWidget(chip)
        self._refresh()

    @guard
    def commit(self) -> None:
        self.add(self.edit.text())
        self.edit.clear()

    @guard
    def _remove_chip(self, chip: _Chip) -> None:
        if chip in self._chips:
            self._chips.remove(chip)
            self._flow.removeWidget(chip)
            chip.hide()
            chip.deleteLater()
        self._refresh()

    @guard
    def _edit_chip(self, chip: _Chip) -> None:
        self.commit()                      # Angefangenes nicht verlieren
        text = chip.text
        self._remove_chip(chip)
        self.edit.setText(text)
        self.edit.setFocus()

    def _refresh(self) -> None:
        self._holder.setVisible(bool(self._chips))
        self._flow.invalidate()
        self._holder.updateGeometry()

    def targets(self) -> list[str]:
        """Alle Ziele. Noch nicht mit Enter übernommener Text zählt mit."""
        self.commit()
        return [c.text for c in self._chips]

    def restyle(self) -> None:
        for c in self._chips:
            c.restyle()
