"""Hauptfenster der Security Suite.

Oben die Modell-/ARTEX-Leiste, darunter die Reiter Netz/Web/Firmware und ein
Ergebnis-/Log-Reiter. Läufe gehen immer durch das Autorisierungs-Gate.
"""
from __future__ import annotations

import datetime
import os

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication, QDialogButtonBox, QDialog, QFileDialog, QHBoxLayout, QLabel,
    QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QTabWidget, QVBoxLayout,
    QWidget,
)

from .. import __app_name__, __version__
from ..backend import ai_analysis, artex_backend, authz, ki_backend, parsers
from ..backend.runner import CallRunner as _Worker, ScanRunner
from .toolbox_dialog import ToolboxDialog
from ..i18n import get_language, set_language, tr
from ..models import INTENSITY_LABEL, Category, Intensity
from ..settings import Settings
from ..theme import apply_theme
from .model_bar import ModelBar
from .scan_panel import ScanPanel


class AuthzDialog(QDialog):
    def __init__(self, targets, max_int: Intensity, intrusive: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("authz.title"))
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("authz.body")))
        tl = QLabel("• " + "\n• ".join(targets) if targets else "—")
        tl.setStyleSheet("font-family: monospace;")
        lay.addWidget(tl)
        de, _ = INTENSITY_LABEL[max_int]
        lay.addWidget(QLabel(f"Max. Intensität: {de}"))
        if intrusive:
            w = QLabel("⚠ " + tr("authz.intrusive"))
            w.setWordWrap(True)
            w.setStyleSheet("color: #d08; font-weight: bold;")
            lay.addWidget(w)
        bb = QDialogButtonBox()
        ok = bb.addButton(tr("authz.ok"), QDialogButtonBox.AcceptRole)
        bb.addButton(tr("authz.cancel"), QDialogButtonBox.RejectRole)
        ok.setDefault(True)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self._settings = Settings()
        self._runner: ScanRunner | None = None
        self._workers: list[_Worker] = []
        self._last_outdir: str | None = None
        self._last_summary: str = ""
        self._toolbox_dlg: ToolboxDialog | None = None
        self.setWindowTitle(f"{__app_name__} {__version__}")
        self.resize(1100, 820)

        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)

        self.bar = ModelBar(self._settings.model())
        self.bar.modelChanged.connect(self._on_model_changed)
        self.bar.artexStart.connect(self._artex_start)
        self.bar.artexStop.connect(self._artex_stop)
        self.bar.artexOpen.connect(artex_backend.open_panel)
        self.bar.toolboxRequested.connect(self._open_toolbox)
        self.bar.themeToggled.connect(self._toggle_theme)
        self.bar.langToggled.connect(self._toggle_lang)
        outer.addWidget(self.bar)

        self.tabs = QTabWidget()
        self.panel_net = ScanPanel(Category.NET)
        self.panel_web = ScanPanel(Category.WEB)
        self.panel_fw = ScanPanel(Category.FIRMWARE)
        for p in (self.panel_net, self.panel_web, self.panel_fw):
            p.runRequested.connect(lambda _p=p: self._on_run(_p))
            p.analyzeRequested.connect(self._on_analyze)
        self.panel_web.artexRunRequested.connect(self._on_artex_web_run)
        self.tabs.addTab(self.panel_net, tr("tab.net"))
        self.tabs.addTab(self.panel_web, tr("tab.web"))
        self.tabs.addTab(self.panel_fw, tr("tab.fw"))
        self.tabs.addTab(self._build_results(), tr("tab.results"))
        outer.addWidget(self.tabs, 1)

        self.statusBar().showMessage(tr("status.ready"))

    # ----------------------------------------------------- Ergebnis-/Log-Reiter ----
    def _build_results(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setStyleSheet("font-family: monospace;")
        lay.addWidget(self.log, 1)
        row = QHBoxLayout()
        self.btn_cancel = QPushButton(tr("scan.stop"))
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel)
        b_analyze = QPushButton(tr("scan.analyze"))
        b_analyze.clicked.connect(self._on_analyze)
        b_copy = QPushButton(tr("log.copy"))
        b_copy.clicked.connect(lambda: QApplication.clipboard().setText(self.log.toPlainText()))
        b_save = QPushButton(tr("log.save"))
        b_save.clicked.connect(self._save_log)
        row.addWidget(self.btn_cancel)
        row.addStretch(1)
        row.addWidget(b_analyze)
        row.addWidget(b_copy)
        row.addWidget(b_save)
        lay.addLayout(row)
        return w

    def _append(self, text: str) -> None:
        self.log.appendPlainText(text)

    def _save_log(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, tr("log.save"),
            f"secsuite-{datetime.datetime.now():%Y%m%d-%H%M}.log")
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.log.toPlainText())

    # --------------------------------------------------------- Worker-Verwaltung ----
    def _track(self, w: _Worker) -> None:
        """Referenz auf einen Hintergrund-Worker halten, bis sein QThread fertig
        ist — sonst drohte GC des laufenden QThread (S4). Fertige entfernen sich
        über das finished-Signal selbst, damit die Liste nicht unbegrenzt wächst."""
        self._workers.append(w)
        w.finished.connect(lambda: self._untrack(w))

    def _untrack(self, w: _Worker) -> None:
        try:
            self._workers.remove(w)
        except ValueError:
            pass

    # ---------------------------------------------------------------- Lauf-Flow ----
    def _on_run(self, panel: ScanPanel) -> None:
        items, firmware, err = panel.collect_items()
        if err:
            QMessageBox.warning(self, __app_name__, err)
            return
        targets = authz.all_targets(items)
        dlg = AuthzDialog(targets or ([firmware] if firmware else []),
                          authz.max_intensity(items), authz.has_intrusive(items), self)
        if dlg.exec() != QDialog.Accepted:
            return

        base = self._settings.output_dir() or os.path.expanduser("~/SecSuite-Ergebnisse")
        outdir = os.path.join(base, f"{datetime.datetime.now():%Y%m%d-%H%M%S}-{panel.category.value}")
        os.makedirs(outdir, exist_ok=True)

        self.tabs.setCurrentIndex(3)
        self._append(f"\n===== Lauf {panel.category.value} — {outdir} =====")
        self._runner = ScanRunner(items, outdir, firmware)
        self._runner.line.connect(self._append)
        self._runner.item_started.connect(lambda n: self.statusBar().showMessage(f"{tr('status.running')} {n}"))
        self._runner.item_finished.connect(lambda n, rc: self._append(f"[fertig: {n} (rc={rc})]"))
        self._runner.all_done.connect(self._run_finished)
        self.btn_cancel.setEnabled(True)
        self._set_run_enabled(False)
        self._runner.start()

    def _run_finished(self, outdir: str) -> None:
        self._last_outdir = outdir
        self.btn_cancel.setEnabled(False)
        self._set_run_enabled(True)
        self.statusBar().showMessage(f"{tr('status.done')} — {outdir}")
        self._append(f"[alle Läufe fertig — Ausgaben in {outdir}]")
        # Befund-Übersicht automatisch verdichten (Hintergrund)
        self._append(f"\n----- {tr('summary.running')} -----")
        w = _Worker(parsers.summarize_run, outdir)
        w.done.connect(self._summary_done)
        w.failed.connect(lambda e: self._append(f"[Übersicht-Fehler] {e}"))
        self._track(w)
        w.start()

    def _summary_done(self, summary: str) -> None:
        self._last_summary = summary or ""
        self._append(f"\n===== {tr('summary.header')} =====\n{summary}")

    def _cancel(self) -> None:
        if self._runner:
            self._runner.cancel()
            self.statusBar().showMessage("Abgebrochen")

    def _set_run_enabled(self, on: bool) -> None:
        for p in (self.panel_net, self.panel_web, self.panel_fw):
            p.btn_run.setEnabled(on)

    # ------------------------------------------------------------- KI-Auswertung ----
    def _on_analyze(self) -> None:
        text = self.log.toPlainText().strip()
        if not text:
            QMessageBox.information(self, __app_name__, "Noch keine Ausgabe zum Auswerten.")
            return
        if not ki_backend.ki_running():
            QMessageBox.warning(self, __app_name__,
                                "Der Router 'ki' läuft nicht — bitte zuerst ein Modell/ARTEX starten.")
            return
        model = self.bar.current_model()
        self.tabs.setCurrentIndex(3)
        self._append(f"\n----- KI-Auswertung ({model}) läuft … -----")
        self.statusBar().showMessage(tr("status.running"))
        context = (f"Verdichtete Befund-Übersicht aus den Werkzeug-Ausgaben:\n{self._last_summary}"
                   if self._last_summary else "")
        w = _Worker(ai_analysis.analyze, text, model, context)
        w.done.connect(lambda res: (self._append(res), self.statusBar().showMessage(tr("status.done"))))
        w.failed.connect(lambda e: self._append(f"[KI-Fehler] {e}"))
        self._track(w)
        w.start()

    # ---------------------------------------------------------------- Modell/ARTEX ----
    def _on_model_changed(self, key: str) -> None:
        self._settings.set_model(key)
        self.statusBar().showMessage(f"Modell gewählt: {ki_backend.MODEL_LABELS.get(key, key)}")
        if artex_backend.artex_running():
            w = _Worker(artex_backend.set_active_model, key)
            w.done.connect(lambda r: self.statusBar().showMessage(str(r[1])))
            w.failed.connect(lambda e: self.statusBar().showMessage(f"ARTEX-Profil: {e}"))
            self._track(w)
            w.start()

    def _on_artex_web_run(self) -> None:
        urls = self.panel_web.targets()
        if not urls:
            QMessageBox.warning(self, __app_name__, tr("web.artex.notarget"))
            return
        if not artex_backend.artex_running():
            QMessageBox.warning(self, __app_name__, tr("web.artex.notrunning"))
            return
        goal = artex_backend.web_task_goal(urls)
        QApplication.clipboard().setText(goal)
        artex_backend.open_tasks_page()
        self.statusBar().showMessage("ARTEX-Task-Seite geöffnet, Auftrag in der Zwischenablage")
        QMessageBox.information(self, tr("web.artex.title"), tr("web.artex.done") + goal)

    def _open_toolbox(self) -> None:
        if self._toolbox_dlg is None:
            self._toolbox_dlg = ToolboxDialog(self)
        self._toolbox_dlg.refresh_status()
        self._toolbox_dlg.show()
        self._toolbox_dlg.raise_()
        self._toolbox_dlg.activateWindow()

    def _artex_start(self) -> None:
        self.statusBar().showMessage("ARTEX startet …")
        w = _Worker(artex_backend.start)
        w.done.connect(lambda r: self.statusBar().showMessage("ARTEX läuft" if r[0] else f"ARTEX-Start: {r[1]}"))
        w.failed.connect(lambda e: self.statusBar().showMessage(f"ARTEX-Start: {e}"))
        self._track(w)
        w.start()

    def _artex_stop(self) -> None:
        self.statusBar().showMessage("ARTEX stoppt …")
        w = _Worker(artex_backend.stop)
        w.done.connect(lambda r: self.statusBar().showMessage("ARTEX gestoppt" if r[0] else f"ARTEX-Stop: {r[1]}"))
        w.failed.connect(lambda e: self.statusBar().showMessage(f"ARTEX-Stop: {e}"))
        self._track(w)
        w.start()

    # ------------------------------------------------------------- Theme/Sprache ----
    def _toggle_theme(self) -> None:
        dark = not self._settings.dark()
        self._settings.set_dark(dark)
        apply_theme(QApplication.instance(), dark)

    def _toggle_lang(self) -> None:
        new = "en" if get_language() == "de" else "de"
        set_language(new)
        self._settings.set_language(new)
        self.bar.retranslate()
        self.tabs.setTabText(0, tr("tab.net"))
        self.tabs.setTabText(1, tr("tab.web"))
        self.tabs.setTabText(2, tr("tab.fw"))
        self.tabs.setTabText(3, tr("tab.results"))
        QMessageBox.information(self, __app_name__,
                               "Sprache umgestellt. Felder-Beschriftungen vollständig erst nach Neustart.")

    # ---------------------------------------------------------------------- Close ----
    def closeEvent(self, event) -> None:
        # Beim Schließen darf kein QThread das Fenster überleben (sonst Absturz
        # „QThread: Destroyed while thread is still running"). Erst den Lauf
        # abbrechen und abwarten, dann den Toolbox-Dialog schließen (wartet seine
        # eigenen Worker ab), zuletzt alle übrigen Hintergrund-Worker (S2).
        if self._runner and self._runner.isRunning():
            self._runner.cancel()
            self._runner.wait(15000)
        if self._toolbox_dlg is not None:
            self._toolbox_dlg.close()
        for w in list(self._workers):
            if w.isRunning():
                w.wait(5000)
        super().closeEvent(event)
