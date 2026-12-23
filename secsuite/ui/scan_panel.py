"""Ein Konfigurations-Panel je Aufgabentyp (Netz / Web / Firmware).

Links Ziele, Interfaces oder Datei, rechts die gruppierte Tool-Auswahl mit
Optionen, unten die Aktionsknöpfe. `collect_items()` liefert die geplanten Läufe.
"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from .. import tool_registry
from ..backend.net_interfaces import enumerate_interfaces
from ..i18n import pick, tr
from ..models import (
    INTENSITY_LABEL, NEED_HOST, NEED_URL, Category, ScanItem,
)
from .safety import guard
from .widgets import (
    Card, Combo, Dot, ElideLabel, FlowLayout, HelpButton, IconButton, Switch,
    TargetInput, ThemedButton, label, separator,
)

_TILE_H, _TILE_GAP = 58, 8

# Welcher Handbuch-Abschnitt (docs/HELP.<lang>.md) zum Bereich gehört — Ziel des
# „mehr…"-Links im Hilfe-Popover eines Werkzeugs.
_AREA_DOC = {
    Category.NET: ("Lokales Netz", "Local network"),
    Category.WEB: ("Webseite", "Website"),
    Category.FIRMWARE: ("Firmware", "Firmware"),
}


class IfaceTile(QPushButton):
    """Ein Interface als anklickbare Kachel (Mehrfachauswahl)."""

    def __init__(self, iface, parent=None) -> None:
        super().__init__(parent)
        self.iface_name = iface.name
        self.setProperty("tile", True)
        self.setCheckable(True)
        self.setFixedHeight(_TILE_H)
        self.setAccessibleName(iface.name)
        v4 = [a for a in iface.addrs if ":" not in a]
        addr = (v4 or iface.addrs or [tr("iface.noaddr" if iface.is_up else "iface.down")])[0]
        kind = tr("iface.home") if iface.protected else tr(f"iface.kind.{iface.kind}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(3)
        row = QHBoxLayout()
        row.setSpacing(8)
        dot, name = Dot("safe" if iface.is_up else "faint"), ElideLabel(iface.name, "strong")
        row.addWidget(dot)
        row.addWidget(name, 1)
        sub = ElideLabel(f"{kind} · {addr}", "dim")
        lay.addLayout(row)
        lay.addWidget(sub)
        for w in (dot, name, sub):      # Klicks gehören der Kachel
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        tip = [f"{iface.name} ({iface.state})", *iface.addrs]
        note = pick(iface.note_de, iface.note_en)
        self.setToolTip("\n".join(tip + ([note] if note else [])))


class _Option(QWidget):
    """Hülle einer Option. Schluckt Klicks, damit sie nicht die Prüfung umschalten."""

    def mousePressEvent(self, event) -> None:
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        event.accept()


class ToolRow(QWidget):
    """Eine Prüfung: Schalter, Name, Beschreibung, Optionen, Intensität."""

    def __init__(self, tool, parent=None) -> None:
        super().__init__(parent)
        self.switch = Switch(tool.name)
        self.switch.setChecked(tool.default_enabled)
        self.getters: dict = {}
        desc = pick(tool.desc_de, tool.desc_en)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 8, 0, 8)
        outer.setSpacing(8)
        h = QHBoxLayout()
        h.setSpacing(16)
        h.addWidget(self.switch)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addWidget(ElideLabel(tool.name))
        if desc:
            texts.addWidget(ElideLabel(desc, "small"))
        h.addLayout(texts, 1)
        outer.addLayout(h)

        opts = [self._option(o) for o in tool.options]
        # Eine kurze Option passt neben den Namen. Sonst eigene Zeile, damit die
        # Beschreibung lesbar bleibt.
        if opts and (len(opts) > 1 or len(pick(tool.options[0].label_de,
                                               tool.options[0].label_en)) > 18):
            box = QWidget()
            flow = FlowLayout(12)
            box.setLayout(flow)
            for w in opts:
                flow.addWidget(w)
            wrap = QHBoxLayout()
            wrap.setContentsMargins(54, 0, 0, 0)
            wrap.addWidget(box, 1)
            outer.addLayout(wrap)
        else:
            for w in opts:
                h.addWidget(w)

        # Tool-Hilfe („?"): ausführlicher Text, sonst die Kurzbeschreibung; der
        # „mehr…"-Link springt in den Handbuch-Abschnitt des Bereichs.
        tool_help = pick(tool.help_de, tool.help_en) or desc
        h.addWidget(HelpButton((tool.name, tool_help, pick(*_AREA_DOC[tool.category]))))

        pill = QLabel(pick(*INTENSITY_LABEL[tool.intensity]))
        pill.setProperty("level", tool.intensity.value)
        pill.setAlignment(Qt.AlignCenter)
        pill.setFixedSize(84, 24)
        h.addWidget(pill)
        tip = desc or tool.name
        if tool.doc_url:
            tip += f"\n{tool.doc_url}"
        self.setToolTip(tip)

    def _option(self, opt) -> QWidget:
        w = _Option()
        w.setMinimumHeight(30)
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        text = pick(opt.label_de, opt.label_en)
        h.addWidget(label(text, "small"))
        if opt.kind == "flag":
            field = Switch(text)
            field.setChecked(bool(opt.default))
            getter = field.isChecked
        elif opt.kind == "choice":
            field = Combo(small=True)
            for value, lab in opt.choices:
                field.addItem(lab, value)
            idx = field.findData(opt.default)
            if idx >= 0:
                field.setCurrentIndex(idx)
            getter = field.currentData
        else:                                   # text | int
            value = str(opt.default)
            field = QLineEdit(value)
            field.setProperty("small", True)
            field.setFixedWidth(84 if len(value) <= 8 else 190)
            field.setCursorPosition(0)
            getter = field.text
        field.setAccessibleName(text)
        help_text = pick(opt.help_de, opt.help_en)
        if help_text:
            w.setToolTip(help_text)
        h.addWidget(field)
        if help_text:
            h.addWidget(HelpButton((text, help_text, "")))
        self.getters[opt.key] = getter
        return w

    def mouseReleaseEvent(self, event) -> None:
        # Klick auf Name oder Beschreibung schaltet mit um.
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.switch.toggle()
        super().mouseReleaseEvent(event)


class ScanPanel(QWidget):
    runRequested = Signal()
    analyzeRequested = Signal()
    artexRunRequested = Signal()   # nur Web: Ziel als ARTEX-Task übergeben

    def __init__(self, category: Category, parent=None) -> None:
        super().__init__(parent)
        self.category = category
        self._tool_checks: dict[str, Switch] = {}
        self._opt_getters: dict[str, dict] = {}   # tool_id -> {opt_key: callable}
        self._tiles: list[IfaceTile] = []
        self._tiles_box: QVBoxLayout | None = None
        self._show_all: Switch | None = None
        self._target_input: TargetInput | None = None
        self._fw_edit: QLineEdit | None = None
        self._scn = None                          # Web: Szenario-Auswahl
        self._lvl = None                          # Web: Stufen-Auswahl
        self._themed: list = []                   # Bausteine mit Symbolen

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)
        cols = QHBoxLayout()
        cols.setSpacing(16)
        left = self._build_config()
        left.setFixedWidth(318)
        cols.addWidget(left)
        cols.addWidget(self._build_tools(), 1)
        root.addLayout(cols, 1)
        root.addLayout(self._build_actions())
        self._update_count()

    # -------------------------------------------------- Konfiguration (links) ----
    def _build_config(self) -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)
        if self.category == Category.NET:
            lay.addWidget(self._build_ifaces())
        if self.category == Category.FIRMWARE:
            lay.addWidget(self._build_firmware())
            lay.addStretch(1)
            return box

        net = self.category == Category.NET
        card = Card(tr("net.targets.title" if net else "web.targets.title"))
        self._target_input = TargetInput(tr("net.targets.add" if net else "web.targets.add"))
        self._themed.append(self._target_input)
        scroll = self._scroll(self._target_input)
        card.body.addWidget(scroll, 1)
        lay.addWidget(card, 1)

        if self.category == Category.WEB:
            lay.addWidget(self._build_web_profile())
            artex = Card(tr("web.artex"))
            text = label(tr("web.artex.tip"), "dim")
            text.setWordWrap(True)
            self.btn_artex = ThemedButton(tr("web.artex.btn"), "panel")
            self.btn_artex.clicked.connect(self.artexRunRequested)
            self._themed.append(self.btn_artex)
            artex.body.addWidget(text)
            artex.body.addWidget(self.btn_artex)
            lay.addWidget(artex)
        return box

    @staticmethod
    def _scroll(inner: QWidget) -> QScrollArea:
        """Bereich mit eigener Bildlaufleiste, Inhalt oben ausgerichtet."""
        holder = QWidget()
        v = QVBoxLayout(holder)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(inner)
        v.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(holder)
        return scroll

    def _build_ifaces(self) -> Card:
        card = Card(tr("net.iface.title"))
        btn = IconButton("refresh", tr("net.iface.refresh"))
        btn.clicked.connect(self.refresh_interfaces)
        self._themed.append(btn)
        card.head.addWidget(btn)
        inner = QWidget()
        self._tiles_box = QVBoxLayout(inner)
        self._tiles_box.setContentsMargins(0, 0, 0, 0)
        self._tiles_box.setSpacing(_TILE_GAP)
        self._tiles_scroll = self._scroll(inner)
        card.body.addWidget(self._tiles_scroll)
        row = QHBoxLayout()
        self._show_all = Switch(tr("net.iface.showall"))
        self._show_all.toggled.connect(self.refresh_interfaces)
        row.addWidget(self._show_all)
        row.addWidget(label(tr("net.iface.showall"), "dim"), 1)
        card.body.addLayout(row)
        self.refresh_interfaces()
        return card

    def _build_firmware(self) -> Card:
        card = Card(tr("fw.title"))
        self._fw_edit = QLineEdit()
        self._fw_edit.setPlaceholderText(tr("fw.hint"))
        self._fw_edit.textChanged.connect(self._fw_edit.setToolTip)
        btn = ThemedButton(tr("fw.file.pick"), "file")
        btn.clicked.connect(self._pick_firmware)
        self._themed.append(btn)
        card.body.addWidget(self._fw_edit)
        card.body.addWidget(btn)
        return card

    def _build_web_profile(self) -> Card:
        """Zwei Auswahlfelder — Szenario (welche Prüfgruppen) und Stufe (wie intensiv)
        — plus „anwenden". Setzt die Tool-Auswahl; Intrusives bleibt außen vor."""
        card = Card(tr("web.profile.title"))
        card.head.addWidget(HelpButton((
            tr("web.profile.title"),
            pick(
                "Profile wählen passende Prüfungen vor. „Szenario“ bestimmt, WELCHE "
                "Prüfgruppen infrage kommen (Allgemein, statische Seite, CMS/WordPress, "
                "API). „Stufe“ bestimmt, WIE intensiv: Schnell = nur passiv/sanft, "
                "Standard = empfohlene aktive Prüfungen, Gründlich = alle nicht-"
                "intrusiven. Intrusive Prüfungen (z. B. sqlmap) werden nie automatisch "
                "gewählt — die tickst du bewusst selbst an. „Profil anwenden“ "
                "überschreibt die aktuelle Auswahl.",
                "Profiles preselect suitable checks. The scenario sets WHICH check "
                "groups apply (general, static site, CMS/WordPress, API). The level "
                "sets HOW intense: Quick = passive/safe only, Standard = recommended "
                "active checks, Thorough = all non-intrusive. Intrusive checks (e.g. "
                "sqlmap) are never auto-selected — you tick those deliberately. "
                "Apply profile overwrites the current selection."),
            pick("Webseite", "Website"))))
        self._scn = Combo(small=True)
        for key, (de, en), _g in tool_registry.WEB_SCENARIOS:
            self._scn.addItem(pick(de, en), key)
        self._lvl = Combo(small=True)
        for key, (de, en) in tool_registry.WEB_LEVELS:
            self._lvl.addItem(pick(de, en), key)
        self._lvl.setCurrentIndex(1)              # „Standard" als sinnvoller Default
        for lab_key, combo in (("web.profile.scenario", self._scn),
                               ("web.profile.level", self._lvl)):
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(label(tr(lab_key), "small"))
            row.addWidget(combo, 1)
            card.body.addLayout(row)
        btn = ThemedButton(tr("web.profile.apply"))
        btn.clicked.connect(self._apply_web_profile)
        self._themed.append(btn)
        card.body.addWidget(btn)
        return card

    @guard
    def _apply_web_profile(self) -> None:
        if self._scn is None or self._lvl is None:
            return
        ids = tool_registry.web_profile_ids(self._scn.currentData(), self._lvl.currentData())
        for tid, chk in self._tool_checks.items():
            chk.setChecked(tid in ids)

    @guard
    def refresh_interfaces(self) -> None:
        if self._tiles_box is None:
            return
        checked = set(self._ifaces())
        for t in self._tiles:
            self._tiles_box.removeWidget(t)
            t.hide()
            t.deleteLater()
        self._tiles = []
        show_all = bool(self._show_all and self._show_all.isChecked())
        for iface in enumerate_interfaces(show_all=show_all):
            tile = IfaceTile(iface)
            tile.setChecked(iface.name in checked)
            self._tiles.append(tile)
            self._tiles_box.addWidget(tile)
        n = max(1, len(self._tiles))
        self._tiles_scroll.setFixedHeight(min(n, 4) * (_TILE_H + _TILE_GAP) - _TILE_GAP)

    @guard
    def _pick_firmware(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, tr("fw.file.pick"))
        if path and self._fw_edit is not None:
            self._fw_edit.setText(path)

    # --------------------------------------------------- Tool-Auswahl (rechts) ----
    def _build_tools(self) -> QWidget:
        inner = QWidget()
        vbox = QVBoxLayout(inner)
        vbox.setContentsMargins(0, 0, 6, 0)
        vbox.setSpacing(16)
        for group in tool_registry.groups_for(self.category):
            card = Card(group)
            card.body.setSpacing(0)
            first = True
            for tool in tool_registry.tools_for(self.category):
                if tool.group != group:
                    continue
                if not first:
                    card.body.addWidget(separator())
                first = False
                row = ToolRow(tool)
                row.switch.toggled.connect(self._update_count)
                self._tool_checks[tool.id] = row.switch
                self._opt_getters[tool.id] = row.getters
                card.body.addWidget(row)
            vbox.addWidget(card)
        return self._scroll(inner)

    # --------------------------------------------------------- Aktionen (unten) ----
    def _build_actions(self) -> QHBoxLayout:
        h = QHBoxLayout()
        h.setSpacing(10)
        self._count = label("", "dim")
        h.addWidget(self._count)
        h.addStretch(1)
        b_rec = ThemedButton(tr("scan.recommended"))
        b_all = ThemedButton(tr("scan.selectall"))
        b_none = ThemedButton(tr("scan.selectnone"))
        b_rec.clicked.connect(self._set_recommended)
        b_all.clicked.connect(lambda: self._set_all(True))
        b_none.clicked.connect(lambda: self._set_all(False))
        self.btn_analyze = ThemedButton(tr("scan.analyze"), "spark")
        self.btn_run = ThemedButton(tr("scan.run"), "play", "primary")
        self.btn_analyze.clicked.connect(self.analyzeRequested)
        self.btn_run.clicked.connect(self.runRequested)
        self._themed += [self.btn_analyze, self.btn_run]
        for b in (b_rec, b_all, b_none):
            h.addWidget(b)
        h.addSpacing(10)
        h.addWidget(self.btn_analyze)
        h.addWidget(self.btn_run)
        return h

    @guard
    def _update_count(self) -> None:
        n = sum(c.isChecked() for c in self._tool_checks.values())
        self._count.setText(tr("scan.count.one") if n == 1 else tr("scan.count").format(n=n))

    @guard
    def _set_all(self, state: bool) -> None:
        for chk in self._tool_checks.values():
            chk.setChecked(state)

    @guard
    def _set_recommended(self) -> None:
        for tool in tool_registry.tools_for(self.category):
            self._tool_checks[tool.id].setChecked(tool.default_enabled)

    def restyle(self) -> None:
        for w in self._themed:
            w.restyle()

    # --------------------------------------------------------------- Auslesen ----
    def _targets(self) -> list[str]:
        return self._target_input.targets() if self._target_input is not None else []

    def targets(self) -> list[str]:
        """Öffentlich: die eingegebenen Ziele (für den ARTEX-Lauf)."""
        return self._targets()

    def _ifaces(self) -> list[str]:
        return [t.iface_name for t in self._tiles if t.isChecked()]

    def firmware_path(self) -> str | None:
        if self._fw_edit is None:
            return None
        p = self._fw_edit.text().strip()
        return p or None

    def collect_items(self) -> tuple[list[ScanItem], str | None, str]:
        """(items, firmware_path, error) — error != '' heißt: nicht startbar."""
        selected = [t for t in tool_registry.tools_for(self.category)
                    if self._tool_checks[t.id].isChecked()]
        if not selected:
            return [], None, tr("need.selection")

        targets = self._targets()
        ifaces = self._ifaces()
        fw = self.firmware_path()

        needs_target = any(NEED_HOST in t.needs or NEED_URL in t.needs for t in selected)
        if needs_target and not targets:
            return [], None, tr("need.target")
        if self.category == Category.NET and any(
                "{iface}" in "".join(t.command) for t in selected) and not ifaces:
            return [], None, tr("need.iface")
        if self.category == Category.FIRMWARE:
            if not fw:
                return [], None, tr("need.firmware")
            if not os.path.isfile(fw):
                return [], None, f"{tr('need.firmware')} ({fw})"

        items: list[ScanItem] = []
        for tool in selected:
            vals = {k: g() for k, g in self._opt_getters[tool.id].items()}
            t_targets = targets if (NEED_HOST in tool.needs or NEED_URL in tool.needs) else []
            items.append(ScanItem(tool=tool, option_values=vals,
                                  targets=t_targets, ifaces=ifaces))
        return items, fw, ""
