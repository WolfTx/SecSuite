"""Skills-Seite: ein strix-Skill-Playbook ohne das strix-Framework anwenden.

Links Ziel und optionaler Kontext, rechts die durchsuchbare, nach Kategorie
gruppierte Skill-Liste. ``collect()`` liefert die gewählten Skill-IDs plus Ziel/
Kontext; das Hauptfenster lädt die Playbook-Texte und schickt sie über die lokale
Engine (``ai_analysis.advise_stream``) — dasselbe KI-Muster wie bei der
Web-Auswertung, nur mit strix-Wissen als Anleitung.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLineEdit, QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget,
)

from ..backend import skills_backend
from ..i18n import pick, tr
from .safety import guard
from .widgets import (
    Card, ElideLabel, HelpButton, Switch, ThemedButton, label, separator,
)


def _cat_label(cat: str) -> str:
    """Anzeigename einer Kategorie; unbekannte fallen lesbar zurück."""
    key = f"skillcat.{cat}"
    txt = tr(key)
    return txt if txt != key else cat.replace("_", " ").capitalize()


class _SkillRow(QWidget):
    """Ein Skill: Schalter, Name, Kurzbeschreibung, Hilfe (voller Text)."""

    def __init__(self, skill: skills_backend.Skill, on_toggle, parent=None) -> None:
        super().__init__(parent)
        self.skill = skill
        desc = skill.description
        self.switch = Switch(skill.name)
        self.switch.toggled.connect(lambda on: on_toggle(skill.id, on))
        # Für die Suche: Name + Beschreibung klein geschrieben.
        self.haystack = f"{skill.name} {desc}".lower()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 8, 0, 8)
        outer.setSpacing(4)
        h = QHBoxLayout()
        h.setSpacing(16)
        h.addWidget(self.switch)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addWidget(ElideLabel(skill.name, "strong"))
        if desc:
            texts.addWidget(ElideLabel(desc, "small"))
        h.addLayout(texts, 1)
        if desc:
            h.addWidget(HelpButton((skill.name, desc, "")))
        outer.addLayout(h)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.switch.toggle()
        super().mouseReleaseEvent(event)


class SkillsPanel(QWidget):
    runRequested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._rows: list[_SkillRow] = []
        self._cards: list[tuple[Card, list[_SkillRow]]] = []
        self._checks: dict[str, Switch] = {}
        self._themed: list = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)
        cols = QHBoxLayout()
        cols.setSpacing(16)
        left = self._build_config()
        left.setFixedWidth(318)
        cols.addWidget(left)
        cols.addWidget(self._build_list(), 1)
        root.addLayout(cols, 1)
        root.addLayout(self._build_actions())
        self._update_count()

    # -------------------------------------------------- Konfiguration (links) ----
    def _build_config(self) -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        tcard = Card(tr("skills.target.title"))
        self._target = QLineEdit()
        self._target.setPlaceholderText(tr("skills.target.hint"))
        self._target.textChanged.connect(self._target.setToolTip)
        tcard.body.addWidget(self._target)
        lay.addWidget(tcard)

        ccard = Card(tr("skills.context.title"))
        self._context = QPlainTextEdit()
        self._context.setPlaceholderText(tr("skills.context.hint"))
        self._context.setMinimumHeight(150)
        ccard.body.addWidget(self._context)
        lay.addWidget(ccard, 1)

        note = label(tr("skills.note"), "dim")
        note.setWordWrap(True)
        lay.addWidget(note)
        return box

    # --------------------------------------------------- Skill-Liste (rechts) ----
    def _build_list(self) -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        self._search = QLineEdit()
        self._search.setPlaceholderText(tr("skills.search"))
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._filter)
        lay.addWidget(self._search)

        inner = QWidget()
        vbox = QVBoxLayout(inner)
        vbox.setContentsMargins(0, 0, 6, 0)
        vbox.setSpacing(16)
        if not skills_backend.available():
            hint = label(tr("skills.unavailable"), "dim")
            hint.setWordWrap(True)
            vbox.addWidget(hint)
        for cat, skills in skills_backend.by_category():
            card = Card(_cat_label(cat))
            card.body.setSpacing(0)
            rows: list[_SkillRow] = []
            first = True
            for sk in skills:
                if not first:
                    card.body.addWidget(separator())
                first = False
                row = _SkillRow(sk, self._on_toggle)
                self._checks[sk.id] = row.switch
                self._rows.append(row)
                rows.append(row)
                card.body.addWidget(row)
            self._cards.append((card, rows))
            vbox.addWidget(card)
        vbox.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)
        return box

    # --------------------------------------------------------- Aktionen (unten) ----
    def _build_actions(self) -> QHBoxLayout:
        h = QHBoxLayout()
        h.setSpacing(10)
        self._count = label("", "dim")
        h.addWidget(self._count)
        h.addStretch(1)
        self.btn_reset = ThemedButton(tr("skills.reset"))
        self.btn_reset.clicked.connect(self._clear)
        self.btn_apply = ThemedButton(tr("skills.run"), "spark", "primary")
        self.btn_apply.clicked.connect(self.runRequested)
        self._themed += [self.btn_reset, self.btn_apply]
        h.addWidget(self.btn_reset)
        h.addWidget(self.btn_apply)
        return h

    # --------------------------------------------------------------- Verhalten ----
    @guard
    def _on_toggle(self, sid: str, on: bool) -> None:
        if on and len(self.selected()) > skills_backend.MAX_SELECT:
            self._checks[sid].setChecked(False)      # löst erneut _on_toggle(False) aus
            self._count.setText(tr("skills.cap").format(n=skills_backend.MAX_SELECT))
            return
        self._update_count()

    @guard
    def _filter(self, text: str) -> None:
        needle = text.strip().lower()
        for card, rows in self._cards:
            any_shown = False
            for row in rows:
                show = needle in row.haystack
                row.setVisible(show)
                any_shown = any_shown or show
            card.setVisible(any_shown)

    @guard
    def _clear(self) -> None:
        for chk in self._checks.values():
            chk.setChecked(False)

    @guard
    def _update_count(self) -> None:
        n = len(self.selected())
        if n == 0:
            self._count.setText(tr("skills.count.none"))
        elif n == 1:
            self._count.setText(tr("skills.count.one"))
        else:
            self._count.setText(tr("skills.count").format(n=n))

    def restyle(self) -> None:
        for w in self._themed:
            w.restyle()

    # --------------------------------------------------------------- Auslesen ----
    def selected(self) -> list[str]:
        """Gewählte Skill-IDs in Katalog-Reihenfolge."""
        return [r.skill.id for r in self._rows if r.switch.isChecked()]

    def target(self) -> str:
        return self._target.text().strip()

    def context_text(self) -> str:
        return self._context.toPlainText().strip()

    def collect(self) -> tuple[list[str], str, str, str]:
        """(skill_ids, target, context, error) — error != '' heißt: nicht startbar."""
        ids = self.selected()
        if not ids:
            return [], "", "", tr("skills.need.skill")
        target = self.target()
        ctx = self.context_text()
        if not target and not ctx:
            return [], "", "", tr("skills.need.target")
        return ids, target, ctx, ""
