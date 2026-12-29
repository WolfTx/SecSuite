"""Hauptfenster der Security Suite.

Links die Seitenleiste (Bereiche, Dienste, Engine), rechts Kopfzeile und der
gewählte Bereich: Netz, Web, Firmware oder Ergebnisse. Läufe gehen immer durch
das Autorisierungs-Gate.
"""
from __future__ import annotations

import datetime
import os
import re
import time

from PySide6.QtCore import QTimer
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication, QDialogButtonBox, QDialog, QFileDialog, QHBoxLayout,
    QMainWindow, QMessageBox, QPlainTextEdit, QStackedWidget, QVBoxLayout, QWidget,
)

from .. import __app_name__, __version__
from ..backend import (
    ai_analysis, artex_backend, authz, gufo_backend, ki_backend, parsers,
    skills_backend, strix_backend, system_info, updates, xalgorix_backend,
)
from ..backend.runner import CallRunner as _Worker, ProcRunner, ScanRunner, StreamRunner
from .toolbox_dialog import ToolboxDialog
from .updates_dialog import UpdatesDialog
from .dialogs import ParamsDialog, StrixDialog, XalgorixDialog
from .. import config
from ..i18n import get_language, pick, set_language, tr
from ..models import INTENSITY_LABEL, Category, Intensity
from ..settings import Settings
from ..theme import apply_theme
from .model_bar import ModelBar
from .safety import guard
from .scan_panel import ScanPanel
from .skills_panel import SkillsPanel
from .sidebar import Sidebar
from .widgets import ThemedButton, label

PAGE_SKILLS = 3
PAGE_RESULTS = 4
# (Titel, Untertitel) je Bereich, Reihenfolge wie in der Seitenleiste
_PAGES = (("tab.net", "page.net"), ("tab.web", "page.web"),
          ("tab.fw", "page.fw"), ("tab.skills", "page.skills"),
          ("tab.results", "page.results"))

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def _engine_start_job(engine: str, model: str, params: dict, stop_other: bool):
    """Hintergrund: ggf. die andere Engine stoppen, dann die gewählte starten.
    ki-Start bringt nur den Router hoch (Modell lädt beim ersten Request);
    gufo-Start lädt das gewählte Modell direkt."""
    msgs: list[str] = []
    if stop_other:
        ok, m = (ki_backend.stop() if engine == "gufo" else gufo_backend.stop())
        msgs.append(m)
    if engine == "gufo":
        ok, m = gufo_backend.start(model, params)
    else:
        ok, m = ki_backend.start(params)
    msgs.append(m)
    return ok, " | ".join(x for x in msgs if x)


def _strix_prepare_job(profile: str, stop_gufo: bool):
    """Hintergrund: gufo ggf. stoppen, ki starten, Profil vorladen (strix nutzt ki)."""
    msgs: list[str] = []
    if stop_gufo:
        ok, m = gufo_backend.stop()
        msgs.append(f"gufo: {m}")
    ok, m = ki_backend.start()
    msgs.append(m)
    if profile and ki_backend.ki_controllable():
        ok2, m2 = ki_backend.preload_profile(profile)
        msgs.append(f"laden {profile}: {'ok' if ok2 else m2}")
    return ki_backend.ki_running(), " | ".join(x for x in msgs if x)


def _xalgorix_prepare_job(profile: str, stop_gufo: bool):
    """Hintergrund: gufo ggf. stoppen, ki starten, Profil vorladen (Xalgorix nutzt ki).
    Dieselbe Vorbereitung wie bei strix — beide sprechen den ki-Router an."""
    return _strix_prepare_job(profile, stop_gufo)


def _xalgorix_cleanup_job(outdir, name) -> str:
    """Hintergrund-Nachlauf eines Xalgorix-Laufs (blockierende docker-Aufrufe, darum NICHT
    auf dem GUI-Thread): Dateirechte der Ausgabe zurückgeben und Container-Reste entfernen.
    Rückgabe = die Rechte-Meldung (vom done-Slot in den Log getragen)."""
    msg = ""
    if outdir:
        ok, m = xalgorix_backend.restore_ownership(outdir)
        msg = f"[Xalgorix-Rechte: {'ok' if ok else 'Fehler'} — {m}]"
    if name:
        xalgorix_backend.remove_stale(name)
    return msg


def _artex_model_job(key: str):
    """Hintergrund: Modell in ARTEX umstellen, falls ARTEX läuft (sonst None)."""
    return artex_backend.set_active_model(key) if artex_backend.artex_running() else None


def _status_job(engine: str):
    """Hintergrund: läuft die Engine, und wie voll ist der Grafikspeicher?"""
    running = gufo_backend.gufo_running() if engine == "gufo" else ki_backend.ki_running()
    return engine, running, system_info.gpu_memory()


class AuthzDialog(QDialog):
    def __init__(self, targets, max_int: Intensity, intrusive: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("authz.title"))
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)
        body = label(tr("authz.body"))
        body.setWordWrap(True)
        lay.addWidget(body)
        tl = label("• " + "\n• ".join(targets) if targets else "—")
        tl.setProperty("mono", True)
        lay.addWidget(tl)
        lay.addWidget(label(f"Max. Intensität: {pick(*INTENSITY_LABEL[max_int])}", "strong"))
        if intrusive:
            w = label("⚠ " + tr("authz.intrusive"), "warn")
            w.setWordWrap(True)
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
        self._last_summary_dir: str | None = None   # zu welchem Lauf _last_summary gehört
        self._telem_model: str = ""                  # Modell des aktuellen KI-Laufs
        self._telem_ctx: int | None = None           # Slot-Kontext (Token) des Modells
        self._toolbox_dlg: ToolboxDialog | None = None
        self._updates_dlg: UpdatesDialog | None = None
        self._engine = "ki"
        self._params: dict[str, dict] = {"ki": {}, "gufo": {}}
        self._strix: ProcRunner | None = None
        self._strix_no = 0             # laufende Nummer der strix-Starts
        self._strix_prep = 0           # Nummer des Starts in Vorbereitung, 0 = keiner
        self._strix_argerror = False   # strix-Lauf scheiterte an einem Argument-/Zielfehler
        self._xalgorix: ProcRunner | None = None
        self._xalgorix_no = 0          # laufende Nummer der Xalgorix-Starts
        self._xalgorix_prep = 0        # Nummer des Starts in Vorbereitung, 0 = keiner
        self._xalgorix_container: str | None = None   # Containername des laufenden Scans
        self._xalgorix_outdir: str | None = None      # Ausgabeordner des laufenden Scans
        self._closing = False
        self.setWindowTitle(f"{__app_name__} {__version__}")
        self.resize(1280, 860)
        self._restart = False
        self._polling = False
        self._chosen: dict[str, str] = {}      # zuletzt gewähltes Modell je Engine

        central = QWidget()
        self.setCentralWidget(central)
        outer = QHBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scale = self._settings.scale()
        self.side = Sidebar(config.ui_scale() if scale is None else scale)
        self.side.pageRequested.connect(self._goto)
        self.side.engineChanged.connect(self._on_engine_changed)
        self.side.startRequested.connect(self._engine_start)
        self.side.stopRequested.connect(self._engine_stop)
        self.side.strixRequested.connect(self._open_strix)
        self.side.xalgorixRequested.connect(self._open_xalgorix)
        self.side.artexStart.connect(self._artex_start)
        self.side.artexStop.connect(self._artex_stop)
        self.side.artexOpen.connect(self._artex_open)
        self.side.toolboxRequested.connect(self._open_toolbox)
        self.side.updatesRequested.connect(self._open_updates)
        self.side.helpRequested.connect(self._open_help)
        self.side.themeToggled.connect(self._toggle_theme)
        self.side.langToggled.connect(self._toggle_lang)
        self.side.scaleChosen.connect(self._set_scale)
        outer.addWidget(self.side)

        main = QVBoxLayout()
        main.setContentsMargins(22, 20, 22, 16)
        main.setSpacing(18)
        self.bar = ModelBar(self._settings.model())
        self.bar.modelChanged.connect(self._on_model_changed)
        self.bar.paramsRequested.connect(self._open_params)
        main.addWidget(self.bar)

        self.pages = QStackedWidget()
        self.panel_net = ScanPanel(Category.NET)
        self.panel_web = ScanPanel(Category.WEB)
        self.panel_fw = ScanPanel(Category.FIRMWARE)
        self._panels = (self.panel_net, self.panel_web, self.panel_fw)
        for p in self._panels:
            p.runRequested.connect(lambda _p=p: self._on_run(_p))
            p.analyzeRequested.connect(self._on_analyze)
            self.pages.addWidget(p)
        self.panel_web.artexRunRequested.connect(self._on_artex_web_run)
        self.panel_skills = SkillsPanel()                 # Seite 3: strix-Skills via KI
        self.panel_skills.runRequested.connect(self._on_skill_run)
        self.pages.addWidget(self.panel_skills)
        self.pages.addWidget(self._build_results())       # Seite 4
        main.addWidget(self.pages, 1)
        outer.addLayout(main, 1)

        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().showMessage(tr("status.ready"))
        self._goto(0)

        # Engine-Zustand und Speicher laufend anzeigen (Abfrage im Hintergrund).
        self._timer = QTimer(self)
        self._timer.setInterval(3000)
        self._timer.timeout.connect(self._poll)
        self._timer.start()
        self._poll()

        # Update-Prüfung automatisch (nur melden, nie anwenden) — selten und nur,
        # wenn in den Updates aktiviert. Beim Start höchstens einmal täglich.
        self._upd_timer = QTimer(self)
        self._upd_timer.setInterval(6 * 60 * 60 * 1000)   # 6 h
        self._upd_timer.timeout.connect(self._auto_update_check)
        self._upd_timer.start()
        QTimer.singleShot(8000, self._auto_update_check_startup)

    # ------------------------------------------------------ Bereiche und Status ----
    @guard
    def _goto(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        self.side.set_page(index)
        self.bar.set_title(*(tr(k) for k in _PAGES[index]))

    @guard
    def _poll(self) -> None:
        if self._polling:
            return
        self._polling = True
        w = _Worker(_status_job, self._engine)
        w.done.connect(self._poll_done)
        w.failed.connect(self._poll_failed)
        self._track(w)
        w.start()

    @guard
    def _poll_done(self, result) -> None:
        self._polling = False
        engine, running, memory = result
        if engine == self._engine:       # Engine wurde inzwischen nicht gewechselt
            self.side.set_status(running, memory)

    def _poll_failed(self, _err) -> None:
        self._polling = False

    def _engine_settled(self) -> None:
        """Start/Stop ist durch: Knopf freigeben und Zustand sofort nachlesen."""
        self.side.set_busy("")
        self._poll()

    def _scan_running(self) -> bool:
        return bool(self._runner and self._runner.isRunning())

    def _strix_running(self) -> bool:
        """strix läuft oder wird gerade vorbereitet."""
        return bool(self._strix_prep) or bool(self._strix and self._strix.isRunning())

    def _xalgorix_running(self) -> bool:
        """Xalgorix läuft oder wird gerade vorbereitet."""
        return bool(self._xalgorix_prep) or bool(self._xalgorix and self._xalgorix.isRunning())

    def _agent_running(self) -> bool:
        """Ein LLM-Agent (strix oder Xalgorix) nutzt gerade den ki-Router."""
        return self._strix_running() or self._xalgorix_running()

    # ----------------------------------------------------------------- Ergebnisse ----
    def _build_results(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)
        # Live-Telemetrie des Modells (tok/s, Kontext …) — füllt sich bei der KI-Auswertung.
        self.telem_live = label("")
        self.telem_live.setProperty("mono", True)
        self.telem_live.setProperty("chip", True)
        self.telem_live.setVisible(False)
        lay.addWidget(self.telem_live)
        # Denkprozess (Reasoning) — füllt sich live bei der KI-Auswertung, einklappbar.
        # Qwen4 „denkt" bei hohem reasoning-effort erst lange; so sieht man, dass etwas
        # passiert, statt vor einem leeren Log zu warten.
        self._reason_open = True
        self._reason_shown = False
        self.reason_head = ThemedButton("", "spark")
        self.reason_head.clicked.connect(self._toggle_reason)
        self.reason_head.setVisible(False)
        _rh = QHBoxLayout()                    # links ausrichten, nicht über die volle Breite
        _rh.setContentsMargins(0, 0, 0, 0)
        _rh.addWidget(self.reason_head)
        _rh.addStretch(1)
        lay.addLayout(_rh)
        self.reason_view = QPlainTextEdit()
        self.reason_view.setReadOnly(True)
        self.reason_view.setProperty("mono", True)
        self.reason_view.setProperty("role", "dim")
        self.reason_view.setMaximumHeight(150)
        self.reason_view.setVisible(False)
        lay.addWidget(self.reason_view)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setProperty("mono", True)
        self.log.setPlaceholderText(tr("log.empty"))
        lay.addWidget(self.log, 1)
        # Messungen der Sitzung (eine Zeile je KI-Lauf) — zum Vergleichen der Modelle.
        self.telem_head = label(tr("telem.header"))
        self.telem_head.setProperty("small", True)
        self.telem_head.setVisible(False)
        lay.addWidget(self.telem_head)
        self.telem_hist = QPlainTextEdit()
        self.telem_hist.setReadOnly(True)
        self.telem_hist.setProperty("mono", True)
        self.telem_hist.setMaximumHeight(130)
        self.telem_hist.setVisible(False)
        lay.addWidget(self.telem_hist)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.btn_cancel = ThemedButton(tr("scan.stop"), "stop")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel)
        self.btn_copy = ThemedButton(tr("log.copy"))
        self.btn_copy.clicked.connect(self._copy_log)
        self.btn_save = ThemedButton(tr("log.save"), "file")
        self.btn_save.clicked.connect(self._save_log)
        self.btn_log_analyze = ThemedButton(tr("scan.analyze"), "spark", "primary")
        self.btn_log_analyze.clicked.connect(self._on_analyze)
        row.addWidget(self.btn_cancel)
        row.addStretch(1)
        for b in (self.btn_copy, self.btn_save, self.btn_log_analyze):
            row.addWidget(b)
        lay.addLayout(row)
        return w

    @guard
    def _copy_log(self) -> None:
        QApplication.clipboard().setText(self.log.toPlainText())

    def _append(self, text: str) -> None:
        self.log.appendPlainText(text)

    def _append_ansi(self, text: str) -> None:
        """Wie _append, aber entfernt ANSI-Escapes (strix/rich färbt die Ausgabe)."""
        self.log.appendPlainText(_ANSI_RE.sub("", text))

    def _append_inline(self, text: str) -> None:
        """Text ans Ende anhängen OHNE neue Zeile — für gestreamte KI-Antwort."""
        c = self.log.textCursor()
        c.movePosition(QTextCursor.End)
        c.insertText(text)
        self.log.setTextCursor(c)
        self.log.ensureCursorVisible()

    # --------------------------------------------------------- Denkprozess (live) ----
    def _reason_reset(self) -> None:
        """Vor einer KI-Auswertung: Denk-Ansicht leeren und verstecken (sie taucht
        erst auf, wenn wirklich Denk-Token kommen — Modelle ohne Reasoning zeigen sie
        gar nicht)."""
        self.reason_view.clear()
        self._reason_open = True
        self._reason_shown = False
        self.reason_view.setVisible(False)
        self.reason_head.setVisible(False)

    @guard
    def _toggle_reason(self) -> None:
        self._reason_open = not self._reason_open
        self.reason_view.setVisible(self._reason_open)
        self.reason_head.setText(("▾ " if self._reason_open else "▸ ") + tr("reason.header"))

    def _append_reason(self, text: str) -> None:
        if not self._reason_shown:                    # erster Denk-Token -> einblenden
            self._reason_shown = True
            self.reason_head.setVisible(True)
            self.reason_view.setVisible(True)
            self._reason_open = True
            self.reason_head.setText("▾ " + tr("reason.header"))
        c = self.reason_view.textCursor()
        c.movePosition(QTextCursor.End)
        c.insertText(text)
        self.reason_view.setTextCursor(c)
        self.reason_view.ensureCursorVisible()

    def _reason_done(self) -> None:
        """Nach der Auswertung den Denk-Text einklappen (bleibt per Kopf abrufbar);
        kam gar kein Denk-Text, ganz ausblenden."""
        if self.reason_view.toPlainText().strip():
            self._reason_open = False
            self.reason_view.setVisible(False)
            self.reason_head.setText("▸ " + tr("reason.header"))
        else:
            self.reason_head.setVisible(False)
            self.reason_view.setVisible(False)

    @guard
    def _save_log(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, tr("log.save"),
            f"secsuite-{datetime.datetime.now():%Y%m%d-%H%M}.log")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.log.toPlainText())
        except OSError as exc:
            QMessageBox.warning(self, __app_name__, f"Konnte nicht speichern:\n{exc}")
            return
        self.statusBar().showMessage(f"Log gespeichert: {path}")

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
    @guard
    def _on_run(self, panel: ScanPanel) -> None:
        if self._scan_running():
            QMessageBox.information(self, __app_name__, "Es läuft bereits ein Scan.")
            return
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
        try:
            os.makedirs(outdir, exist_ok=True)
        except OSError as exc:
            QMessageBox.warning(self, __app_name__,
                                f"Ausgabeordner nicht anlegbar:\n{outdir}\n{exc}")
            return

        self._goto(PAGE_RESULTS)
        self._append(f"\n===== {tr('log.run')} {panel.category.value} — {outdir} =====")
        self._runner = ScanRunner(items, outdir, firmware)
        # EMBA/Tools färben ihre Ausgabe mit ANSI — über _append_ansi strippen,
        # sonst steht der Log-Bereich voller Escape-Codes (unlesbares „Protokoll").
        self._runner.line.connect(self._append_ansi)
        self._runner.item_started.connect(lambda n: self.statusBar().showMessage(f"{tr('status.running')} {n}"))
        self._runner.item_finished.connect(lambda n, rc: self._append(f"[fertig: {n} (rc={rc})]"))
        self._runner.all_done.connect(self._run_finished)
        self._track(self._runner)
        self.btn_cancel.setEnabled(True)
        self._set_run_enabled(False)
        self._runner.start()

    @guard
    def _run_finished(self, outdir: str) -> None:
        self._last_outdir = outdir
        self._last_summary = ""           # alte Übersicht gehört zum vorigen Lauf
        self._last_summary_dir = None
        # Der Thread läuft hier gerade aus; ein paralleler Agentenlauf bleibt abbrechbar.
        self.btn_cancel.setEnabled(self._agent_running())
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

    @guard
    def _summary_done(self, summary: str) -> None:
        self._last_summary = summary or ""
        self._last_summary_dir = self._last_outdir      # Übersicht gehört zu diesem Lauf
        self._append(f"\n===== {tr('summary.header')} =====\n{summary}")

    @guard
    def _cancel(self) -> None:
        if self._scan_running():
            self._runner.cancel()
        if self._strix_prep:            # Modell lädt noch: strix gar nicht erst starten
            self._strix_prep = 0
            self._append("[strix-Start abgebrochen]")
        elif self._strix_running():
            self._strix.cancel()
        if self._xalgorix_prep:         # Modell lädt noch: Xalgorix gar nicht erst starten
            self._xalgorix_prep = 0
            self._append("[Xalgorix-Start abgebrochen]")
        elif self._xalgorix_running():
            self._xalgorix_stop_container()   # benannter Container: docker stop, sonst läuft er weiter
            self._xalgorix.cancel()
        self.btn_cancel.setEnabled(
            self._scan_running() or self._strix_running() or self._xalgorix_running())
        self.statusBar().showMessage("Abgebrochen")

    def _set_run_enabled(self, on: bool) -> None:
        for p in self._panels:
            p.btn_run.setEnabled(on)

    # --------------------------------------------------------- Modell-Telemetrie ----
    @staticmethod
    def _fmt_tok(n) -> str:
        n = int(n or 0)
        return f"{n / 1000:.1f}k" if n >= 1000 else str(n)

    def _slot_ctx(self) -> int | None:
        """Kontextfenster pro Slot (Token) des aktiven Modells — best effort aus
        profile.ini (ki: ctx-size / parallel), sonst None."""
        try:
            if self._engine == "ki":
                prof = ki_backend.profile_for(self.bar.current_model())
                ini = os.path.join(ki_backend.KI_DIR, "profile.ini")
                ctx = par = None
                in_block = False
                with open(ini, encoding="utf-8") as fh:
                    for line in fh:
                        s = line.strip()
                        if s.startswith("[") and s.endswith("]"):
                            in_block = s[1:-1] == prof
                        elif in_block and not s.startswith(";") and "=" in s:
                            k, _, v = s.partition("=")
                            if k.strip() == "ctx-size":
                                ctx = int(v.strip())
                            elif k.strip() == "parallel":
                                par = int(v.strip())
                return ctx // max(1, par or 1) if ctx else None
            v = self._params.get("gufo", {}).get("ctx")
            return int(v) if v else None
        except Exception:  # noqa: BLE001
            return None

    def _telem_reset(self, model: str) -> None:
        self._telem_model = model
        self._telem_ctx = self._slot_ctx()
        self.telem_live.setText(tr("telem.measuring"))
        self.telem_live.setVisible(True)

    @guard
    def _telem_update(self, d: dict) -> None:
        dec = d.get("predicted_per_second") or 0.0
        pre = d.get("prompt_per_second") or 0.0
        gen = int(d.get("predicted_n") or 0)
        used = int(d.get("prompt_n") or 0) + gen + int(d.get("cache_n") or 0)
        ttft = d.get("_ttft") or 0.0
        el = d.get("_elapsed") or 0.0
        ctx_s = (f"{self._fmt_tok(used)}/{self._fmt_tok(self._telem_ctx)}"
                 if self._telem_ctx else self._fmt_tok(used))
        parts = [f"▶ {dec:.1f} tok/s", f"{self._fmt_tok(gen)} {tr('telem.tokens')}",
                 f"{tr('telem.context')} {ctx_s}", f"Prefill {pre:.0f} tok/s"]
        dn, da = d.get("draft_n"), d.get("draft_n_accepted")
        if dn:
            parts.append(f"MTP {100 * (da or 0) / dn:.0f}%")
        parts += [f"TTFT {ttft:.1f}s", f"{el:.0f}s"]
        self.telem_live.setText("   ·   ".join(parts))
        if d.get("_final"):
            mtp = f" · MTP {100 * (da or 0) / dn:.0f}%" if dn else ""
            ts = datetime.datetime.now().strftime("%H:%M")
            self.telem_head.setVisible(True)
            self.telem_hist.setVisible(True)
            self.telem_hist.appendPlainText(
                f"{(self._telem_model or '?')[:24]:<24} {dec:5.1f} t/s dec · "
                f"{pre:4.0f} t/s pre · {self._fmt_tok(gen)} {tr('telem.tokens')} · "
                f"ctx {self._fmt_tok(used)}{mtp} · TTFT {ttft:.1f}s · {el:.0f}s · {ts}")

    # ------------------------------------------------------------- KI-Auswertung ----
    def _engine_running(self, engine: str | None = None) -> bool:
        engine = engine or self._engine
        return gufo_backend.gufo_running() if engine == "gufo" else ki_backend.ki_running()

    def _active_model_endpoint(self) -> tuple[str, str]:
        """(Modellname beim Endpoint, Endpoint-URL) der aktiven Engine."""
        key = self.bar.current_model()
        if self._engine == "gufo":
            return gufo_backend.model_name(key), gufo_backend.GUFO_ENDPOINT
        return ki_backend.profile_for(key), ki_backend.KI_ENDPOINT

    @guard
    def _on_analyze(self) -> None:
        if self._agent_running():
            # Der Router hält nur ein Modell: Eine Auswertung mit einem anderen Profil
            # würde dem laufenden Agenten (strix/Xalgorix) das Modell wegnehmen.
            QMessageBox.information(self, __app_name__, tr("busy.agent.analyze"))
            return
        # Firmware (EMBA): der rohe Konsolenlog ist ~1 MB und großteils Fortschritt —
        # er sprengt das Kontextfenster und die Befunde (in der Mitte) fallen beim
        # Kürzen weg. Darum geht die verdichtete, strukturierte Übersicht an die KI.
        # Netz/Web: der Log-Text selbst ist kompakt genug und trägt die Details.
        is_fw = bool(self._last_outdir and
                     os.path.isdir(os.path.join(self._last_outdir, "emba")))
        # Übersicht nur verwenden, wenn sie zum aktuellen Lauf gehört (nicht zum vorigen).
        summary = (self._last_summary
                   if self._last_summary_dir == self._last_outdir else "")
        if is_fw:
            # Für Firmware NIE das riesige Rohlog senden. Fehlt die Übersicht noch
            # (Verdichtung läuft/scheiterte) oder gehört sie zum vorigen Lauf, hier
            # synchron erzeugen (~2000 Zeichen, <1 s) statt das 1-MB-Log zu schicken.
            payload = summary or parsers.emba_digest(
                os.path.join(self._last_outdir, "emba"))
            context = ""
        else:
            payload = self.log.toPlainText().strip()
            context = (f"Verdichtete Befund-Übersicht aus den Werkzeug-Ausgaben:\n{summary}"
                       if summary else "")
        if not payload:
            QMessageBox.information(self, __app_name__, "Noch keine Ausgabe zum Auswerten.")
            return
        if not self._engine_running():
            QMessageBox.warning(self, __app_name__,
                                f"Die Engine ({self._engine}) läuft nicht. Bitte links unten starten.")
            return
        model_name, endpoint = self._active_model_endpoint()
        self._goto(PAGE_RESULTS)
        self._append(f"\n----- KI-Auswertung ({self._engine}: {model_name}) -----\n")
        self.statusBar().showMessage("KI denkt …")
        # Gestreamt: Qwen4 „denkt" bei reasoning-effort=high erst lange (hier ~2 min),
        # bevor Antworttext kommt. Ohne Stream wirkt die GUI minutenlang eingefroren —
        # genau das „hat nie geklappt"-Gefühl. Denk-Fortschritt in die Statusleiste,
        # die Antwort live in den Log.
        self._telem_reset(model_name)
        self._reason_reset()
        sr = StreamRunner(ai_analysis.analyze_stream, payload, model_name, context, endpoint)
        sr.status.connect(self.statusBar().showMessage)
        sr.reason.connect(self._append_reason)
        sr.chunk.connect(self._append_inline)
        sr.stat.connect(self._telem_update)
        sr.done.connect(self._reason_done)
        sr.done.connect(lambda: (self._append("\n"), self.statusBar().showMessage(tr("status.done"))))
        sr.failed.connect(lambda e: (self._append(f"\n[KI-Fehler] {e}"), self._reason_done()))
        self._track(sr)
        sr.start()

    @guard
    def _on_skill_run(self) -> None:
        """Ein strix-Skill-Playbook über die lokale Engine auf das Ziel anwenden —
        ohne das strix-Framework (wie die Web-KI-Auswertung, nur mit strix-Wissen
        als Anleitung). Streamt wie :meth:`_on_analyze` in den Log."""
        if self._agent_running():
            # Der Router hält nur ein Modell — eine KI-Anwendung mit anderem Profil
            # würde dem laufenden Agenten (strix/Xalgorix) das Modell wegnehmen.
            QMessageBox.information(self, __app_name__, tr("busy.agent.analyze"))
            return
        ids, target, ctx, err = self.panel_skills.collect()
        if err:
            QMessageBox.warning(self, __app_name__, err)
            return
        if not self._engine_running():
            QMessageBox.warning(self, __app_name__,
                                f"Die Engine ({self._engine}) läuft nicht. Bitte links unten starten.")
            return
        names, bodies = [], []
        for sid in ids:
            body = skills_backend.load_body(sid)
            if not body:
                continue
            sk = skills_backend.find(sid)
            nm = sk.name if sk else sid
            names.append(nm)
            bodies.append(f"## {nm}\n\n{body}")
        if not bodies:
            QMessageBox.warning(self, __app_name__, tr("skills.need.skill"))
            return
        task = (f"Ziel: {target}\n\n" if target else "")
        if ctx:
            task += f"Vorhandene Ausgaben / Kontext:\n{ctx}"
        task = task.strip() or target
        model_name, endpoint = self._active_model_endpoint()
        self._goto(PAGE_RESULTS)
        self._append(f"\n----- {tr('skills.header.run')} ({', '.join(names)}) — "
                     f"{self._engine}: {model_name} -----\n")
        self.statusBar().showMessage("KI denkt …")
        self._telem_reset(model_name)
        self._reason_reset()
        sr = StreamRunner(ai_analysis.advise_stream, ", ".join(names),
                          "\n\n---\n\n".join(bodies), task, model_name, endpoint)
        sr.status.connect(self.statusBar().showMessage)
        sr.reason.connect(self._append_reason)
        sr.chunk.connect(self._append_inline)
        sr.stat.connect(self._telem_update)
        sr.done.connect(self._reason_done)
        sr.done.connect(lambda: (self._append("\n"), self.statusBar().showMessage(tr("status.done"))))
        sr.failed.connect(lambda e: (self._append(f"\n[KI-Fehler] {e}"), self._reason_done()))
        self._track(sr)
        sr.start()

    # ---------------------------------------------------------------- Modell/ARTEX ----
    @guard
    def _on_engine_changed(self, engine: str) -> None:
        self._engine = engine
        self.side.set_status(False, None)
        self.bar.set_engine(engine, self._chosen.get(engine) or self._settings.model())
        self._poll()
        self.statusBar().showMessage(
            f"Engine: {engine}" + (" (ARTEX nur mit ki)" if engine == "gufo" else ""))

    @guard
    def _on_model_changed(self, key: str) -> None:
        if not key:
            return
        self._chosen[self._engine] = key
        if self._engine != "gufo":
            self._settings.set_model(key)
        labels = gufo_backend.MODEL_LABELS if self._engine == "gufo" else ki_backend.MODEL_LABELS
        self.statusBar().showMessage(f"Modell gewählt: {labels.get(key, key)}")
        if self._engine == "ki":
            w = _Worker(_artex_model_job, key)
            w.done.connect(lambda r: r and self.statusBar().showMessage(str(r[1])))
            w.failed.connect(lambda e: self.statusBar().showMessage(f"ARTEX-Profil: {e}"))
            self._track(w)
            w.start()

    # ---------------------------------------------------------- Engine starten ----
    @guard
    def _engine_start(self) -> None:
        engine = self._engine
        model = self.bar.current_model()
        other = "ki" if engine == "gufo" else "gufo"
        stop_other = self._engine_running(other)
        if stop_other and QMessageBox.question(
                self, __app_name__,
                f"Die andere Engine ({other}) läuft noch. Erst {other} stoppen und dann "
                f"{engine} starten? (Nur ein großes Modell zugleich.)"
                ) != QMessageBox.StandardButton.Yes:
            return
        params = self._params.get(engine, {})
        self._goto(PAGE_RESULTS)
        extra = (f" ({model})" if engine == "gufo" else "")
        self._append(f"\n[{engine} startet{extra} … {'— lädt Modell, kann dauern' if engine == 'gufo' else ''}]")
        if params:
            self._append("  Parameter: " + ", ".join(f"{k}={v}" for k, v in params.items()))
        self.statusBar().showMessage(f"{engine} startet …")
        self.side.set_busy("starting")
        w = _Worker(_engine_start_job, engine, model, params, stop_other)
        w.done.connect(lambda r: (
            self._append(f"[{engine}: {'läuft' if r[0] else 'Start fehlgeschlagen'}] {r[1]}"),
            self.statusBar().showMessage(f"{engine} läuft" if r[0] else f"{engine}-Start fehlgeschlagen")))
        w.failed.connect(lambda e: self._append(f"[{engine}-Start-Fehler] {e}"))
        w.done.connect(lambda _r: self._engine_settled())
        w.failed.connect(lambda _e: self._engine_settled())
        self._track(w)
        w.start()

    @guard
    def _engine_stop(self) -> None:
        engine = self._engine
        if engine == "ki" and self._agent_running() and QMessageBox.question(
                self, __app_name__, tr("busy.agent.stop")) != QMessageBox.StandardButton.Yes:
            return
        self.statusBar().showMessage(f"{engine} stoppt …")
        self.side.set_busy("stopping")
        fn = gufo_backend.stop if engine == "gufo" else ki_backend.stop
        w = _Worker(fn)
        w.done.connect(lambda r: (
            self._append(f"[{engine}: {'gestoppt' if r[0] else 'Stop?'}] {r[1]}"),
            self.statusBar().showMessage(f"{engine} gestoppt" if r[0] else f"{engine}-Stop: {r[1]}")))
        w.failed.connect(lambda e: self._append(f"[{engine}-Stop-Fehler] {e}"))
        w.done.connect(lambda _r: self._engine_settled())
        w.failed.connect(lambda _e: self._engine_settled())
        self._track(w)
        w.start()

    @guard
    def _open_params(self) -> None:
        engine = self._engine
        dlg = ParamsDialog(engine, self._params.get(engine, {}), self)
        if dlg.exec() != QDialog.Accepted:
            return
        self._params[engine] = dlg.values()
        shown = ", ".join(f"{k}={v}" for k, v in self._params[engine].items()) or "Vorgabe"
        note = " — beim nächsten Start der Engine wirksam"
        self.statusBar().showMessage(f"Parameter ({engine}): {shown}{note}")

    # ------------------------------------------------------------------- strix ----
    @guard
    def _open_strix(self) -> None:
        if not strix_backend.available():
            QMessageBox.warning(self, __app_name__,
                                "strix ist nicht konfiguriert (paths.strix_dir + Wrapper strix-ki).")
            return
        if self._agent_running():
            # Der Router hält nur ein Modell: ein zweiter Agent (strix/Xalgorix) würde dem
            # laufenden sein Modell wegnehmen und den Lauf abbrechen.
            QMessageBox.information(self, __app_name__, tr("busy.agent.run"))
            return
        dlg = StrixDialog(strix_backend.STRIX_PROFILES,
                          strix_backend.STRIX_DEFAULT_PROFILE, self)
        if dlg.exec() != QDialog.Accepted:
            return
        target, profile, mode, turns = dlg.target(), dlg.profile(), dlg.mode(), dlg.max_turns()
        if not target:
            QMessageBox.warning(self, __app_name__, "Bitte ein Ziel angeben.")
            return
        if QMessageBox.question(self, tr("strix.title"),
                                strix_backend.authz_text(target, profile, mode)
                                ) != QMessageBox.StandardButton.Yes:
            return
        stop_gufo = gufo_backend.gufo_running()
        if stop_gufo and QMessageBox.question(
                self, __app_name__,
                "gufo läuft noch — strix braucht den ki-Router. gufo stoppen und ki starten?"
                ) != QMessageBox.StandardButton.Yes:
            return
        self._goto(PAGE_RESULTS)
        self._append(f"\n===== strix-Lauf — Ziel {target} · Profil {profile} · Modus {mode} "
                     f"· Turns {turns or 'Standard'} =====")
        self._append("[bereite ki vor (Router starten + Profil laden, kann beim ersten Mal dauern) …]")
        self.statusBar().showMessage("strix: ki wird vorbereitet …")
        self._strix_no += 1
        no = self._strix_prep = self._strix_no
        w = _Worker(_strix_prepare_job, profile, stop_gufo)
        w.done.connect(lambda r: self._strix_prepared(no, r, target, mode, profile, turns))
        w.failed.connect(lambda e: self._strix_prep_failed(no, e))
        self.btn_cancel.setEnabled(True)
        self._track(w)
        w.start()

    @guard
    def _strix_prepared(self, no: int, result, target: str, mode: str, profile: str, turns: int) -> None:
        if self._closing or no != self._strix_prep:
            return      # abgebrochen, Fenster zu oder schon ein anderer Start dran
        self._strix_prep = 0
        self.btn_cancel.setEnabled(self._scan_running())
        ok, msg = result
        self._append(f"[ki: {'bereit' if ok else 'nicht erreichbar'}] {msg}")
        if not ok:
            self._append("[strix abgebrochen — ki nicht erreichbar]")
            self.statusBar().showMessage("strix abgebrochen (ki nicht erreichbar)")
            return
        argv = strix_backend.run_argv(target, mode, profile, max_turns=turns)
        self._append("$ " + " ".join(argv))
        self._strix_argerror = False
        self._strix = ProcRunner(argv, cwd=strix_backend.STRIX_DIR)
        self._strix.line.connect(self._append_ansi)
        self._strix.line.connect(self._strix_watch)
        self._strix.done.connect(self._strix_done)
        self._track(self._strix)
        self.btn_cancel.setEnabled(True)
        self.statusBar().showMessage("strix läuft …")
        self._strix.start()

    @guard
    def _strix_prep_failed(self, no: int, err: str) -> None:
        if no != self._strix_prep:
            return
        self._strix_prep = 0
        self.btn_cancel.setEnabled(self._scan_running())
        self._append(f"[strix-Vorbereitung Fehler] {err}")
        self.statusBar().showMessage("strix abgebrochen (Vorbereitung fehlgeschlagen)")

    def _strix_watch(self, line: str) -> None:
        # strix nutzt Exit 2 sowohl für „Fund gefunden" als auch (über argparse)
        # für einen Argument-/Zielfehler. An diesen Zeilen erkennen wir Letzteres.
        if "usage: strix" in line or "strix: error:" in line:
            self._strix_argerror = True

    @guard
    def _strix_done(self, rc: int) -> None:
        self.btn_cancel.setEnabled(self._scan_running())
        if self._strix_argerror:
            note = " — ungültiges Ziel/Argument, kein Lauf"
        elif rc == 2:
            note = " (Fund vorhanden)"
        elif rc not in (0, 130):      # 0 = sauber, 130 = abgebrochen (Strg-C/Cancel)
            note = " — mit Fehler beendet"
        else:
            note = ""
        self._append(f"[strix fertig — rc={rc}{note}]")
        self.statusBar().showMessage(f"strix fertig (rc={rc}{note})")
        self._strix = None

    # ---------------------------------------------------------------- Xalgorix ----
    @guard
    def _open_xalgorix(self) -> None:
        ok_av, msg_av = xalgorix_backend.available()
        if not ok_av:
            QMessageBox.warning(
                self, __app_name__,
                f"Xalgorix ist nicht bereit: {msg_av}.\n\nDas Image wird im Toolbox-Dialog "
                f"im Abschnitt Sidecars geholt ({xalgorix_backend.IMAGE}).")
            return
        if self._agent_running():
            # Der Router hält nur ein Modell: ein zweiter Agent (strix/Xalgorix) würde dem
            # laufenden sein Modell wegnehmen und den Lauf abbrechen.
            QMessageBox.information(self, __app_name__, tr("busy.agent.run"))
            return
        dlg = XalgorixDialog(xalgorix_backend.XALGORIX_PROFILES,
                             xalgorix_backend.XALGORIX_DEFAULT_PROFILE, self)
        if dlg.exec() != QDialog.Accepted:
            return
        target, profile, allow_local = dlg.target(), dlg.profile(), dlg.allow_local()
        oob = dlg.oob()
        if not target:
            QMessageBox.warning(self, __app_name__, "Bitte ein Ziel angeben.")
            return
        if QMessageBox.question(self, tr("xalgorix.title"),
                                xalgorix_backend.authz_text(target, profile, oob)
                                ) != QMessageBox.StandardButton.Yes:
            return
        stop_gufo = gufo_backend.gufo_running()
        if stop_gufo and QMessageBox.question(
                self, __app_name__,
                "gufo läuft noch — Xalgorix braucht den ki-Router. gufo stoppen und ki starten?"
                ) != QMessageBox.StandardButton.Yes:
            return
        self._goto(PAGE_RESULTS)
        self._append(f"\n===== Xalgorix-Lauf — Ziel {target} · Profil {profile or '(Standard)'}"
                     f" · {'lokale Ziele erlaubt' if allow_local else 'nur externe Ziele'}"
                     f" · OOB {'an' if oob else 'aus'} =====")
        self._append("[bereite ki vor (Router starten + Profil laden, kann beim ersten Mal dauern) …]")
        self.statusBar().showMessage("Xalgorix: ki wird vorbereitet …")
        self._xalgorix_no += 1
        no = self._xalgorix_prep = self._xalgorix_no
        w = _Worker(_xalgorix_prepare_job, profile, stop_gufo)
        w.done.connect(lambda r: self._xalgorix_prepared(no, r, target, profile, allow_local, oob))
        w.failed.connect(lambda e: self._xalgorix_prep_failed(no, e))
        self.btn_cancel.setEnabled(True)
        self._track(w)
        w.start()

    @guard
    def _xalgorix_prepared(self, no: int, result, target: str, profile: str,
                           allow_local: bool, oob: bool = True) -> None:
        if self._closing or no != self._xalgorix_prep:
            return      # abgebrochen, Fenster zu oder schon ein anderer Start dran
        self._xalgorix_prep = 0
        self.btn_cancel.setEnabled(self._scan_running())
        ok, msg = result
        self._append(f"[ki: {'bereit' if ok else 'nicht erreichbar'}] {msg}")
        if not ok:
            self._append("[Xalgorix abgebrochen — ki nicht erreichbar]")
            self.statusBar().showMessage("Xalgorix abgebrochen (ki nicht erreichbar)")
            return
        base = self._settings.output_dir() or os.path.expanduser("~/SecSuite-Ergebnisse")
        outdir = os.path.join(base, f"{datetime.datetime.now():%Y%m%d-%H%M%S}-xalgorix")
        try:
            os.makedirs(outdir, exist_ok=True)
        except OSError as exc:
            self._append(f"[Xalgorix abgebrochen — Ausgabeordner nicht anlegbar: {exc}]")
            self.statusBar().showMessage("Xalgorix abgebrochen (Ausgabeordner)")
            return
        self._xalgorix_outdir = outdir
        xalgorix_backend.remove_stale()          # Reste (per Prefix) best effort weg
        name = xalgorix_backend.unique_container_name()
        self._xalgorix_container = name
        argv = xalgorix_backend.run_argv(target, outdir, profile, name=name,
                                         allow_local=allow_local, oob=oob)
        self._append(f"[Ausgabe: {os.path.join(outdir, 'xalgorix')}]")
        self._append("$ " + " ".join(argv))
        self._xalgorix = ProcRunner(argv)
        self._xalgorix.line.connect(self._append_ansi)
        self._xalgorix.done.connect(self._xalgorix_done)
        self._track(self._xalgorix)
        self.btn_cancel.setEnabled(True)
        self.statusBar().showMessage("Xalgorix läuft …")
        self._xalgorix.start()

    @guard
    def _xalgorix_prep_failed(self, no: int, err: str) -> None:
        if no != self._xalgorix_prep:
            return
        self._xalgorix_prep = 0
        self.btn_cancel.setEnabled(self._scan_running())
        self._append(f"[Xalgorix-Vorbereitung Fehler] {err}")
        self.statusBar().showMessage("Xalgorix abgebrochen (Vorbereitung fehlgeschlagen)")

    def _xalgorix_stop_container(self) -> None:
        """Den laufenden Xalgorix-Container stoppen (nicht blockierend). Das Beenden des
        docker-run-Clients allein stoppt den benannten Container nicht."""
        import threading
        name = self._xalgorix_container
        if name:
            threading.Thread(target=xalgorix_backend.stop, args=(name,),
                             daemon=True).start()

    @guard
    def _xalgorix_done(self, rc: int) -> None:
        self.btn_cancel.setEnabled(self._scan_running())
        note = "" if rc in (0, 130) else " — mit Fehler/Abbruch beendet"
        self._append(f"[Xalgorix fertig — rc={rc}{note}]")
        outdir = self._xalgorix_outdir
        name = self._xalgorix_container
        self._xalgorix_container = None
        self._xalgorix = None
        if outdir:
            self._last_outdir = outdir
            self._append(f"[Bericht/Funde unter {os.path.join(outdir, 'xalgorix')}]")
        self.statusBar().showMessage(f"Xalgorix fertig (rc={rc})")
        # Aufräumen blockiert (restore_ownership: chown über Root-Container, Timeout 180 s;
        # remove_stale: docker rm) — NICHT auf dem GUI-Thread (EMBA räumt im Worker-Thread
        # auf). In einem Worker erledigen; die Rechte-Meldung trägt der done-Slot (GUI) nach.
        if outdir or name:
            cr = _Worker(_xalgorix_cleanup_job, outdir, name)
            cr.done.connect(lambda m: self._append(m) if m else None)
            self._track(cr)
            cr.start()

    @guard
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

    @guard
    def _open_help(self) -> None:
        from .help_view import open_help_doc
        open_help_doc()

    @guard
    def _open_updates(self) -> None:
        if self._updates_dlg is None:
            self._updates_dlg = UpdatesDialog(self._settings, self)
        self._updates_dlg.show()
        self._updates_dlg.raise_()
        self._updates_dlg.activateWindow()

    def _auto_update_check_startup(self) -> None:
        """Beim Start höchstens einmal täglich prüfen (wenn aktiviert)."""
        last = self._settings.last_update_check()
        if last and time.time() - last < 20 * 3600:
            return
        self._auto_update_check()

    @guard
    def _auto_update_check(self) -> None:
        if self._closing or not self._settings.auto_update_check():
            return
        w = _Worker(updates.check_all, True)
        w.done.connect(self._auto_update_done)
        w.failed.connect(lambda _e: None)
        self._track(w)
        w.start()

    @guard
    def _auto_update_done(self, rows) -> None:
        self._settings.set_last_update_check(time.time())
        n = updates.count_behind(rows)
        self.side.set_updates_badge(n)
        if n > 0:
            self.statusBar().showMessage(tr("upd.auto.found").format(n=n))

    @guard
    def _open_toolbox(self) -> None:
        if self._toolbox_dlg is None:
            self._toolbox_dlg = ToolboxDialog(self)
            # Nach dem Schließen die Xalgorix-Verfügbarkeit neu prüfen: das Image könnte
            # gerade im Toolbox-Dialog gezogen worden sein (sonst bliebe der Knopf bis zum
            # Neustart verborgen).
            self._toolbox_dlg.finished.connect(lambda _=0: self.side.refresh_xalgorix())
        self._toolbox_dlg.refresh_status()
        self._toolbox_dlg.show()
        self._toolbox_dlg.raise_()
        self._toolbox_dlg.activateWindow()

    @guard
    def _artex_open(self) -> None:
        artex_backend.open_panel()

    @guard
    def _artex_start(self) -> None:
        self.statusBar().showMessage("ARTEX startet …")
        w = _Worker(artex_backend.start)
        w.done.connect(lambda r: self.statusBar().showMessage("ARTEX läuft" if r[0] else f"ARTEX-Start: {r[1]}"))
        w.failed.connect(lambda e: self.statusBar().showMessage(f"ARTEX-Start: {e}"))
        self._track(w)
        w.start()

    @guard
    def _artex_stop(self) -> None:
        self.statusBar().showMessage("ARTEX stoppt …")
        w = _Worker(artex_backend.stop)
        w.done.connect(lambda r: self.statusBar().showMessage("ARTEX gestoppt" if r[0] else f"ARTEX-Stop: {r[1]}"))
        w.failed.connect(lambda e: self.statusBar().showMessage(f"ARTEX-Stop: {e}"))
        self._track(w)
        w.start()

    # ------------------------------------------------------------- Theme/Sprache ----
    @guard
    def _toggle_theme(self) -> None:
        dark = not self._settings.dark()
        self._settings.set_dark(dark)
        apply_theme(QApplication.instance(), dark)
        for w in (self.side, self.bar, *self._panels, self.panel_skills,
                  self.btn_cancel, self.btn_save, self.btn_log_analyze, self.reason_head):
            w.restyle()

    @guard
    def _toggle_lang(self) -> None:
        new = "en" if get_language() == "de" else "de"
        set_language(new)
        self._settings.set_language(new)
        self.bar.retranslate()
        self.side.retranslate()
        self._goto(self.pages.currentIndex())
        self._offer_restart(tr("view.lang.done"))

    @guard
    def _set_scale(self, scale: float) -> None:
        self._settings.set_scale(scale)
        self.side.set_scale(scale)
        self._offer_restart(tr("view.scale.done"))

    def _offer_restart(self, message: str) -> None:
        if self._scan_running() or self._agent_running():
            QMessageBox.information(self, __app_name__,
                                    f"{message}\n\n{tr('view.restart.busy')}")
            return
        if QMessageBox.question(self, __app_name__,
                                f"{message}\n\n{tr('view.restart.ask')}"
                                ) == QMessageBox.StandardButton.Yes:
            self._restart = True
            self.close()

    def threads_running(self) -> bool:
        """Läuft nach dem Schließen noch ein Hintergrund-Aufruf (z. B. ein langer
        Engine-Start)? Dann darf Qt die Thread-Objekte nicht mehr abbauen."""
        extra = []
        if self._toolbox_dlg is not None:
            extra = [*self._toolbox_dlg._workers, self._toolbox_dlg._proc]
        if self._updates_dlg is not None:
            extra += [*self._updates_dlg._workers, self._updates_dlg._proc]
        probe = getattr(self.side, "_xalgorix_probe", None)
        return any(w is not None and w.isRunning()
                   for w in [*self._workers, self._runner, self._strix,
                             self._xalgorix, probe, *extra])

    def restart_requested(self) -> bool:
        return self._restart

    # ---------------------------------------------------------------------- Close ----
    def closeEvent(self, event) -> None:
        # Beim Schließen darf kein QThread das Fenster überleben (sonst Absturz
        # „QThread: Destroyed while thread is still running"). Erst den Lauf
        # abbrechen und abwarten, dann den Toolbox-Dialog schließen (wartet seine
        # eigenen Worker ab), zuletzt alle übrigen Hintergrund-Worker (S2).
        try:
            self._closing = True        # ab jetzt startet nichts mehr nach
            self._timer.stop()
            self._upd_timer.stop()
            if self._runner and self._runner.isRunning():
                self._runner.cancel()
                self._runner.wait(15000)
            if self._strix and self._strix.isRunning():
                self._strix.cancel()
                self._strix.wait(10000)
            if self._xalgorix and self._xalgorix.isRunning():
                self._xalgorix_stop_container()   # Container stoppen, sonst läuft er weiter
                self._xalgorix.cancel()
                self._xalgorix.wait(10000)
            probe = getattr(self.side, "_xalgorix_probe", None)
            if probe is not None and probe.isRunning():
                probe.wait(16000)   # Verfügbarkeits-Probe (docker images) abwarten
            if self._toolbox_dlg is not None:
                self._toolbox_dlg.close()
            if self._updates_dlg is not None:
                self._updates_dlg.close()
            deadline = time.monotonic() + 5
            for w in list(self._workers):
                if w.isRunning():
                    w.wait(max(1, int(1000 * (deadline - time.monotonic()))))
        except Exception as exc:  # noqa: BLE001 — Schließen darf nie scheitern
            import sys
            sys.stderr.write(f"[SecSuite] closeEvent: {exc}\n")
        super().closeEvent(event)
