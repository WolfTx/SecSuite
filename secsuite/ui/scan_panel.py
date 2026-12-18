"""Ein Konfigurations-Panel je Aufgabentyp (Netz / Web / Firmware).

Oben die Ziel-/Interface-/Datei-Eingabe, darunter die gruppierte Tool-Auswahl mit
Optionen, unten die Aktionsknöpfe. `collect_items()` liefert die geplanten Läufe.
"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from .. import tool_registry
from ..backend.net_interfaces import enumerate_interfaces
from ..i18n import tr
from ..models import (
    NEED_FIRMWARE, NEED_HOST, NEED_URL, Category, INTENSITY_LABEL, ScanItem,
)


class ScanPanel(QWidget):
    runRequested = Signal()
    analyzeRequested = Signal()
    artexRunRequested = Signal()   # nur Web: Ziel als ARTEX-Task übergeben

    def __init__(self, category: Category, parent=None) -> None:
        super().__init__(parent)
        self.category = category
        self._tool_checks: dict[str, QCheckBox] = {}
        self._opt_getters: dict[str, dict] = {}   # tool_id -> {opt_key: callable}
        self._iface_list: QListWidget | None = None
        self._show_all: QCheckBox | None = None
        self._targets_edit: QPlainTextEdit | None = None
        self._fw_edit: QLineEdit | None = None

        root = QVBoxLayout(self)
        root.addWidget(self._build_config())
        root.addWidget(self._build_tools(), 1)
        root.addLayout(self._build_actions())

    # -------------------------------------------------- Konfiguration (oben) ----
    def _build_config(self) -> QWidget:
        box = QGroupBox()
        lay = QVBoxLayout(box)

        if self.category == Category.NET:
            head = QHBoxLayout()
            head.addWidget(QLabel(tr("net.iface")))
            head.addStretch(1)
            self._show_all = QCheckBox(tr("net.iface.showall"))
            self._show_all.toggled.connect(self.refresh_interfaces)
            head.addWidget(self._show_all)
            btn_ref = QPushButton(tr("net.iface.refresh"))
            btn_ref.clicked.connect(self.refresh_interfaces)
            head.addWidget(btn_ref)
            lay.addLayout(head)

            self._iface_list = QListWidget()
            self._iface_list.setMaximumHeight(130)
            lay.addWidget(self._iface_list)
            self.refresh_interfaces()

            lay.addWidget(QLabel(tr("net.targets")))
            self._targets_edit = QPlainTextEdit()
            self._targets_edit.setPlaceholderText("192.168.178.0/24\n10.0.0.5")
            self._targets_edit.setMaximumHeight(90)
            lay.addWidget(self._targets_edit)

        elif self.category == Category.WEB:
            lay.addWidget(QLabel(tr("web.target")))
            self._targets_edit = QPlainTextEdit()
            self._targets_edit.setPlaceholderText("https://example.com\nhttps://example.com:8443")
            self._targets_edit.setMaximumHeight(90)
            lay.addWidget(self._targets_edit)

        else:  # FIRMWARE
            row = QHBoxLayout()
            row.addWidget(QLabel(tr("fw.file")))
            self._fw_edit = QLineEdit()
            row.addWidget(self._fw_edit, 1)
            btn = QPushButton(tr("fw.file.pick"))
            btn.clicked.connect(self._pick_firmware)
            row.addWidget(btn)
            lay.addLayout(row)

        return box

    def refresh_interfaces(self) -> None:
        if self._iface_list is None:
            return
        checked = {self._iface_list.item(i).data(Qt.UserRole)
                   for i in range(self._iface_list.count())
                   if self._iface_list.item(i).checkState() == Qt.Checked}
        self._iface_list.clear()
        show_all = bool(self._show_all and self._show_all.isChecked())
        for iface in enumerate_interfaces(show_all=show_all):
            addr = ", ".join(iface.addrs) or "—"
            note = f"  · {iface.note_de}" if iface.note_de else ""
            text = f"{iface.name}  [{iface.kind}/{iface.state}]  {addr}{note}"
            item = QListWidgetItem(text)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setData(Qt.UserRole, iface.name)
            item.setCheckState(Qt.Checked if iface.name in checked else Qt.Unchecked)
            if iface.protected:
                item.setToolTip(tr("iface.protected"))
            self._iface_list.addItem(item)

    def _pick_firmware(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, tr("fw.file.pick"))
        if path and self._fw_edit is not None:
            self._fw_edit.setText(path)

    # ---------------------------------------------------- Tool-Auswahl (Mitte) ----
    def _build_tools(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        vbox = QVBoxLayout(inner)
        vbox.addWidget(QLabel(tr("scan.select")))

        for group in tool_registry.groups_for(self.category):
            gb = QGroupBox(group)
            gl = QVBoxLayout(gb)
            for tool in tool_registry.tools_for(self.category):
                if tool.group != group:
                    continue
                gl.addWidget(self._tool_row(tool))
            vbox.addWidget(gb)
        vbox.addStretch(1)
        scroll.setWidget(inner)
        return scroll

    def _tool_row(self, tool) -> QWidget:
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(2, 1, 2, 1)
        de, _ = INTENSITY_LABEL[tool.intensity]
        chk = QCheckBox(f"{tool.name}   [{de}]")
        chk.setChecked(tool.default_enabled)
        tip = tool.desc_de or tool.name
        if tool.doc_url:
            tip += f"\n{tool.doc_url}"
        chk.setToolTip(tip)
        self._tool_checks[tool.id] = chk
        h.addWidget(chk)

        self._opt_getters[tool.id] = {}
        for opt in tool.options:
            w, getter = self._option_widget(opt)
            self._opt_getters[tool.id][opt.key] = getter
            h.addWidget(QLabel(opt.label_de + ":"))
            h.addWidget(w)
        h.addStretch(1)
        return row

    def _option_widget(self, opt):
        if opt.kind == "flag":
            w = QCheckBox()
            w.setChecked(bool(opt.default))
            return w, w.isChecked
        if opt.kind == "choice":
            w = QComboBox()
            for value, label in opt.choices:
                w.addItem(label, value)
            idx = w.findData(opt.default)
            if idx >= 0:
                w.setCurrentIndex(idx)
            return w, w.currentData
        # text | int
        w = QLineEdit(str(opt.default))
        w.setMaximumWidth(160)
        return w, w.text

    # --------------------------------------------------------- Aktionen (unten) ----
    def _build_actions(self) -> QHBoxLayout:
        h = QHBoxLayout()
        b_all = QPushButton(tr("scan.selectall"))
        b_none = QPushButton(tr("scan.selectnone"))
        b_rec = QPushButton(tr("scan.recommended"))
        b_all.clicked.connect(lambda: self._set_all(True))
        b_none.clicked.connect(lambda: self._set_all(False))
        b_rec.clicked.connect(self._set_recommended)
        for b in (b_rec, b_all, b_none):
            h.addWidget(b)
        h.addStretch(1)
        if self.category == Category.WEB:
            self.btn_artex = QPushButton(tr("web.artex"))
            self.btn_artex.setToolTip(tr("web.artex.tip"))
            self.btn_artex.clicked.connect(self.artexRunRequested)
            h.addWidget(self.btn_artex)
        self.btn_run = QPushButton(tr("scan.run"))
        self.btn_analyze = QPushButton(tr("scan.analyze"))
        self.btn_run.clicked.connect(self.runRequested)
        self.btn_analyze.clicked.connect(self.analyzeRequested)
        h.addWidget(self.btn_analyze)
        h.addWidget(self.btn_run)
        return h

    def _set_all(self, state: bool) -> None:
        for chk in self._tool_checks.values():
            chk.setChecked(state)

    def _set_recommended(self) -> None:
        for tool in tool_registry.tools_for(self.category):
            self._tool_checks[tool.id].setChecked(tool.default_enabled)

    # --------------------------------------------------------------- Auslesen ----
    def _targets(self) -> list[str]:
        if self._targets_edit is None:
            return []
        return [ln.strip() for ln in self._targets_edit.toPlainText().splitlines() if ln.strip()]

    def targets(self) -> list[str]:
        """Öffentlich: die eingegebenen Ziele (für den ARTEX-Lauf)."""
        return self._targets()

    def _ifaces(self) -> list[str]:
        if self._iface_list is None:
            return []
        return [self._iface_list.item(i).data(Qt.UserRole)
                for i in range(self._iface_list.count())
                if self._iface_list.item(i).checkState() == Qt.Checked]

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
