"""Dialoge: LLM-Parameter (ki/gufo) und strix-Lauf.

ParamsDialog zeigt je nach Engine die passenden Felder; leer = Profil-/
Modellvorgabe. StrixDialog sammelt Ziel/Modus/Profil/Turns für einen strix-Lauf.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QVBoxLayout, QWidget,
)

from ..i18n import help_text, tr
from .widgets import Combo, HelpButton


def _with_help(widget: QWidget, help_key: str) -> QWidget:
    """Feld mit einem „?"-Knopf daneben versehen (nur wenn es dazu Hilfe gibt)."""
    if not help_text(help_key):
        return widget
    row = QWidget()
    h = QHBoxLayout(row)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(6)
    h.addWidget(widget, 1)
    h.addWidget(HelpButton(help_key))
    return row

# (key, Beschriftung, Art, Auswahl) — Art: "text" | "int" | "choice"
_KI_FIELDS = [
    ("ctx", "Kontextgröße", "int", None),
    ("reasoning", "Denktiefe", "choice",
     [("", "(Profil)"), ("minimal", "minimal"), ("low", "low"),
      ("medium", "medium"), ("high", "high")]),
    ("temp", "Temperatur", "text", None),
    ("top_p", "Top-p", "text", None),
    ("top_k", "Top-k", "int", None),
    ("min_p", "Min-p", "text", None),
    ("seed", "Seed", "int", None),
]

_GUFO_FIELDS = [
    ("ctx", "Kontextgröße", "int", None),
    ("think", "Denkmodus", "choice",
     [("", "(Standard)"), ("on", "an"), ("off", "aus"), ("auto", "auto")]),
    ("reasoning", "Denktiefe", "choice",
     [("", "(Standard)"), ("minimal", "minimal"), ("low", "low"),
      ("medium", "medium"), ("high", "high")]),
    ("temp", "Temperatur", "text", None),
    ("top_p", "Top-p", "text", None),
    ("top_k", "Top-k", "int", None),
    ("max_tok", "Max. Tokens", "int", None),
    ("seed", "Seed", "int", None),
    ("spec", "Spekulativ", "choice",
     [("", "(Standard)"), ("mtp", "MTP"), ("off", "aus")]),
]


class ParamsDialog(QDialog):
    """Parameter für die gewählte Engine. Leere Felder = Profil-/Modellvorgabe."""

    def __init__(self, engine: str, params: dict | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("params.title"))
        self.setMinimumWidth(440)
        self._getters: dict[str, callable] = {}
        self._widgets: dict[str, object] = {}
        cur = params or {}

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(14)
        hint = QLabel(tr("params.hint"))
        hint.setWordWrap(True)
        lay.addWidget(hint)
        form = QFormLayout()
        form.setVerticalSpacing(10)
        form.setHorizontalSpacing(14)
        lay.addLayout(form)

        fields = _GUFO_FIELDS if engine == "gufo" else _KI_FIELDS
        for key, label, kind, choices in fields:
            val = str(cur.get(key, "")).strip()
            if kind == "choice":
                w = Combo()
                for data, text in choices:
                    w.addItem(text, data)
                idx = w.findData(val)
                w.setCurrentIndex(idx if idx >= 0 else 0)
                self._getters[key] = w.currentData
            else:
                w = QLineEdit(val)
                w.setPlaceholderText(tr("params.default"))
                self._getters[key] = w.text
            self._widgets[key] = w
            form.addRow(label + ":", _with_help(w, f"param.{key}"))

        # gufo: Denktiefe ist unwirksam, wenn der Denkmodus „aus" ist.
        if engine == "gufo" and "think" in self._widgets and "reasoning" in self._widgets:
            think = self._widgets["think"]
            effort = self._widgets["reasoning"]

            def _sync() -> None:
                effort.setEnabled(think.currentData() != "off")
            think.currentIndexChanged.connect(lambda _i: _sync())
            _sync()

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def values(self) -> dict:
        return {k: str(g()).strip() for k, g in self._getters.items() if str(g()).strip()}


class StrixDialog(QDialog):
    """strix-Lauf konfigurieren: Ziel, Modus, strix-Profil, Turn-Grenze."""

    def __init__(self, profiles, default_profile: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("strix.title"))
        self.setMinimumWidth(740)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(14)
        hint = QLabel(tr("strix.hint"))
        hint.setWordWrap(True)
        lay.addWidget(hint)
        form = QFormLayout()
        form.setVerticalSpacing(10)
        form.setHorizontalSpacing(14)
        lay.addLayout(form)

        self.ed_target = QLineEdit()
        self.ed_target.setPlaceholderText("https://ziel.example  ·  /pfad/zum/repo  ·  192.0.2.10")
        form.addRow(tr("strix.target") + ":", _with_help(self.ed_target, "strix.target"))

        # Profil-Combo: data = Router-Profilname direkt. Kein Profil konfiguriert
        # → ein Eintrag „(Wrapper-Standard)" mit leerem Wert.
        self.cmb_profile = Combo()
        if profiles:
            for prof, label in profiles:
                self.cmb_profile.addItem(label, prof)
            idx = self.cmb_profile.findData(default_profile)
            if idx >= 0:
                self.cmb_profile.setCurrentIndex(idx)
        else:
            self.cmb_profile.addItem(tr("strix.profile.default"), "")
        form.addRow(tr("strix.model") + ":", _with_help(self.cmb_profile, "strix.profile"))

        self.cmb_mode = Combo()
        self.cmb_mode.addItems(["quick", "standard", "deep"])
        form.addRow(tr("strix.mode") + ":", _with_help(self.cmb_mode, "strix.mode"))

        self.ed_turns = QLineEdit("40")
        self.ed_turns.setToolTip(tr("strix.turns.tip"))
        form.addRow(tr("strix.turns") + ":", _with_help(self.ed_turns, "strix.turns"))

        bb = QDialogButtonBox()
        ok = bb.addButton(tr("strix.ok"), QDialogButtonBox.AcceptRole)
        bb.addButton(tr("strix.cancel"), QDialogButtonBox.RejectRole)
        ok.setDefault(True)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def target(self) -> str:
        return self.ed_target.text().strip()

    def profile(self) -> str:
        return self.cmb_profile.currentData() or ""

    def mode(self) -> str:
        return self.cmb_mode.currentText()

    def max_turns(self) -> int:
        try:
            return max(0, int(self.ed_turns.text().strip()))
        except ValueError:
            return 0


class XalgorixDialog(QDialog):
    """Xalgorix-Lauf konfigurieren: Ziel, ki-Profil, lokale Ziele erlauben.

    Keine Modus-/Turn-Felder: Xalgorix fährt immer die volle 22-Phasen-Methodik inkl. des
    separaten Verifiers. Die Blind-Vuln-Prüfung (OOB, öffentlicher Interactsh) ist
    standardmäßig an, lässt sich aber im Dialog abschalten.
    """

    def __init__(self, profiles, default_profile: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("xalgorix.title"))
        self.setMinimumWidth(740)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(14)
        hint = QLabel(tr("xalgorix.hint"))
        hint.setWordWrap(True)
        lay.addWidget(hint)
        form = QFormLayout()
        form.setVerticalSpacing(10)
        form.setHorizontalSpacing(14)
        lay.addLayout(form)

        self.ed_target = QLineEdit()
        self.ed_target.setPlaceholderText("https://ziel.example  ·  https://api.example")
        form.addRow(tr("xalgorix.target") + ":", _with_help(self.ed_target, "xalgorix.target"))

        # Profil-Combo: data = ki-Profilname direkt. Kein Profil konfiguriert → ein Eintrag
        # „(Standard)" mit leerem Wert (dann sendet xalgorix openai/default an den Router).
        self.cmb_profile = Combo()
        if profiles:
            for prof, label in profiles:
                self.cmb_profile.addItem(label, prof)
            idx = self.cmb_profile.findData(default_profile)
            if idx >= 0:
                self.cmb_profile.setCurrentIndex(idx)
        else:
            self.cmb_profile.addItem(tr("xalgorix.profile.default"), "")
        form.addRow(tr("xalgorix.model") + ":", _with_help(self.cmb_profile, "xalgorix.profile"))

        self.chk_local = QCheckBox(tr("xalgorix.local"))
        self.chk_local.setToolTip(tr("xalgorix.local.tip"))
        form.addRow("", _with_help(self.chk_local, "xalgorix.local"))

        self.chk_oob = QCheckBox(tr("xalgorix.oob"))
        self.chk_oob.setChecked(True)   # Standard: OOB an (volle Abdeckung)
        self.chk_oob.setToolTip(tr("xalgorix.oob.tip"))
        form.addRow("", _with_help(self.chk_oob, "xalgorix.oob"))

        bb = QDialogButtonBox()
        ok = bb.addButton(tr("xalgorix.ok"), QDialogButtonBox.AcceptRole)
        bb.addButton(tr("xalgorix.cancel"), QDialogButtonBox.RejectRole)
        ok.setDefault(True)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def target(self) -> str:
        return self.ed_target.text().strip()

    def profile(self) -> str:
        return self.cmb_profile.currentData() or ""

    def allow_local(self) -> bool:
        return self.chk_local.isChecked()

    def oob(self) -> bool:
        return self.chk_oob.isChecked()
