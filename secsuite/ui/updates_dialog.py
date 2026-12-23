"""Updates & Frameworks in der GUI: Stand prüfen, gezielt aktualisieren/neu bauen.

Spiegelt das Muster des Toolbox-Dialogs: die (teils blockierenden) Prüf- und
docker-/git-Aufrufe laufen im Hintergrund (CallRunner), das Anwenden streamt live
(ProcRunner) in das Log-Feld. Prüfen ist jederzeit möglich; das Anwenden ist immer
ein bewusster Klick. ki/gufo/strix werden in local-AI verwaltet (nur Anzeige).
"""
from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget,
)

from ..backend import updates
from ..backend.runner import CallRunner, ProcRunner
from ..i18n import tr
from .safety import guard
from .widgets import Card, Dot, ElideLabel, HelpButton, Switch, ThemedButton, label

# Zustand -> (Punktfarbe, i18n-Schlüssel)
_STATE = {
    "current": ("safe", "upd.state.current"),
    "behind": ("aggressive", "upd.state.behind"),
    "missing": ("intrusive", "upd.state.missing"),
    "unknown": ("faint", "upd.state.unknown"),
}


class UpdatesDialog(QDialog):
    def __init__(self, settings, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self.setWindowTitle(tr("upd.title"))
        self.setModal(False)
        self.resize(900, 680)
        self._workers: list[CallRunner] = []
        self._proc: ProcRunner | None = None
        self._checking = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        # Kopf: prüfen + automatisch + zuletzt geprüft
        head = QHBoxLayout()
        head.setSpacing(10)
        self.btn_check = ThemedButton(tr("upd.check"), "refresh", "primary")
        self.btn_check.clicked.connect(lambda: self.check(net=True))
        head.addWidget(self.btn_check)
        head.addWidget(HelpButton("updates"))
        head.addStretch(1)
        self.sw_auto = Switch(tr("upd.auto"))
        self.sw_auto.setChecked(self._settings.auto_update_check())
        self.sw_auto.toggled.connect(self._toggle_auto)
        head.addWidget(self.sw_auto)
        head.addWidget(label(tr("upd.auto"), "small"))
        lay.addLayout(head)
        self.lbl_last = label("", "small")
        self._refresh_last()
        lay.addWidget(self.lbl_last)

        # Komponenten-Liste (wird nach jeder Prüfung neu aufgebaut)
        card = Card()
        self._rows_box = QVBoxLayout()
        self._rows_box.setSpacing(0)
        card.body.addLayout(self._rows_box)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        holder = QWidget()
        hv = QVBoxLayout(holder)
        hv.setContentsMargins(0, 0, 0, 0)
        hv.addWidget(card)
        hv.addStretch(1)
        scroll.setWidget(holder)
        lay.addWidget(scroll, 1)

        # Log (Anwenden streamt hierher)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setProperty("mono", True)
        self.log.setMaximumHeight(220)
        lay.addWidget(self.log)

        # Beim Öffnen zuerst schnell lokal prüfen (keine Netz-Last ungefragt).
        self.check(net=False)

    # --------------------------------------------------------- Worker-Verwaltung ----
    def _track(self, w: CallRunner) -> None:
        self._workers.append(w)
        w.finished.connect(lambda: self._untrack(w))

    def _untrack(self, w: CallRunner) -> None:
        try:
            self._workers.remove(w)
        except ValueError:
            pass

    # ------------------------------------------------------------------- Prüfen ----
    @guard
    def check(self, net: bool = True) -> None:
        if self._checking:
            return
        self._checking = True
        self.btn_check.setEnabled(False)
        self._set_placeholder(tr("upd.checking"))
        w = CallRunner(updates.check_all, net)
        w.done.connect(lambda rows: self._checked(rows, net))
        w.failed.connect(self._check_failed)
        self._track(w)
        w.start()

    @guard
    def _checked(self, rows, net: bool) -> None:
        self._checking = False
        self.btn_check.setEnabled(True)
        self._build_rows(rows)
        if net:
            self._settings.set_last_update_check(time.time())
            self._refresh_last()

    def _check_failed(self, err) -> None:
        self._checking = False
        self.btn_check.setEnabled(True)
        self._set_placeholder(f"[Fehler] {err}")

    def _clear_rows(self) -> None:
        while self._rows_box.count():
            it = self._rows_box.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    def _set_placeholder(self, text: str) -> None:
        self._clear_rows()
        self._rows_box.addWidget(label(text, "dim"))

    def _build_rows(self, rows) -> None:
        self._clear_rows()
        for r in rows:
            self._rows_box.addWidget(self._row(r))

    def _row(self, r: dict) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(2, 7, 2, 7)
        h.setSpacing(10)
        color, st_key = _STATE.get(r.get("state", "unknown"), ("faint", "upd.state.unknown"))
        h.addWidget(Dot(color))
        name = ElideLabel(r.get("label", r.get("key", "")), "strong")
        name.setFixedWidth(200)
        # ElideLabel hat horizontal QSizePolicy.Ignored; damit zeichnet das Layout die
        # feste Breite zwar, ignoriert sie aber beim Setzen der Folgespalte — die
        # Version landet dann über dem Namen. Fixed erzwingt die 200 px auch in der
        # Positionsrechnung (Elision über die feste Breite bleibt erhalten).
        name.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        h.addWidget(name)
        inst = r.get("installed", "") or "—"
        av = r.get("available", "")
        ver = ElideLabel(inst + (f"   →   {av}" if av else ""), "dim")
        h.addWidget(ver, 1)
        st = label(tr(st_key), "small")
        st.setFixedWidth(120)
        h.addWidget(st)
        if r.get("external"):
            h.addWidget(label(tr("upd.external"), "small"))
        else:
            btn = ThemedButton(tr("upd.apply"))
            btn.clicked.connect(lambda _c=False, k=r.get("key", ""): self._apply(k))
            h.addWidget(btn)
        if r.get("note"):
            w.setToolTip(r["note"])
        return w

    # ------------------------------------------------------------------ Anwenden ----
    @guard
    def _apply(self, key: str) -> None:
        if not key or self._proc is not None:
            return
        if QMessageBox.question(self, tr("upd.title"), tr("upd.apply.warn")) != QMessageBox.Yes:
            return
        self._set_busy(True)
        self.log.appendPlainText(f"\n===== update: {key} =====")
        self._proc = ProcRunner(updates.apply_argv(key))
        self._proc.line.connect(self.log.appendPlainText)
        self._proc.done.connect(self._apply_done)
        self._proc.start()

    @guard
    def _apply_done(self, rc: int) -> None:
        self.log.appendPlainText(f"[{tr('tb.done')} — rc={rc}]")
        self._proc = None
        self._set_busy(False)
        self.check(net=False)      # Stände nach dem Anwenden schnell (lokal) auffrischen

    def _set_busy(self, busy: bool) -> None:
        self.btn_check.setEnabled(not busy)
        for w in self.findChildren(ThemedButton):
            if w is not self.btn_check:
                w.setEnabled(not busy)
        self.setWindowTitle(tr("tb.building") if busy else tr("upd.title"))

    # --------------------------------------------------------------------- Rest ----
    @guard
    def _toggle_auto(self, on: bool) -> None:
        self._settings.set_auto_update_check(bool(on))

    def _refresh_last(self) -> None:
        ts = self._settings.last_update_check()
        when = tr("upd.never") if ts <= 0 else time.strftime("%Y-%m-%d %H:%M", time.localtime(ts))
        self.lbl_last.setText(tr("upd.last").format(when=when))

    def closeEvent(self, event) -> None:
        # Kein QThread darf das Fenster überleben (sonst Qt-Absturz). Erst den
        # laufenden Prozess stoppen, dann alle Hintergrund-Worker abwarten.
        try:
            if self._proc and self._proc.isRunning():
                self._proc.cancel()
                self._proc.wait(5000)
            for w in list(self._workers):
                if w.isRunning():
                    w.wait(5000)
        except Exception as exc:  # noqa: BLE001
            import sys
            sys.stderr.write(f"[SecSuite] Updates closeEvent: {exc}\n")
        super().closeEvent(event)
