"""Toolbox-Verwaltung in der GUI: Status, Tool-Prüfung, Bauen/Update/Refresh mit
Rückweg (datierte Tags). Der Build streamt live in das Log-Feld dieses Dialogs."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QPushButton,
    QVBoxLayout,
)

from .. import tool_registry
from ..backend import docker_backend, emba_backend
from ..backend.runner import CallRunner, ProcRunner
from ..i18n import tr
from .safety import guard
from .widgets import Card, Combo, label


class ToolboxDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("tb.title"))
        self.setModal(False)
        self.resize(920, 680)
        self._proc: ProcRunner | None = None
        # Mehrere Hintergrund-Aufrufe können gleichzeitig laufen (Status, Prüfen,
        # Verify …). Jeder wird in der Liste gehalten, bis sein QThread fertig ist
        # (S3: kein Überschreiben eines noch laufenden Workers; S4: fertige werden
        # über das finished-Signal wieder entfernt).
        self._workers: list[CallRunner] = []
        self._status_busy = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(14)

        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setProperty("mono", True)
        card = Card()
        card.body.addWidget(self.status)
        lay.addWidget(card)

        # Rückweg-Auswahl
        rb = QHBoxLayout()
        self.cmb_tags = Combo()
        self.btn_rollback = QPushButton(tr("tb.rollback"))
        self.btn_rollback.clicked.connect(self._rollback)
        rb.addWidget(QLabel("↩"))
        rb.addWidget(self.cmb_tags, 1)
        rb.addWidget(self.btn_rollback)
        lay.addLayout(rb)

        # Sidecar-Images (ZAP, EMBA): eigenständig, per docker pull bezogen
        lay.addWidget(label(tr("tb.sidecars"), "head"))
        sc = QHBoxLayout()
        self.cmb_sidecar = Combo()
        for s in docker_backend.SIDECARS:
            self.cmb_sidecar.addItem(s["label"], s["key"])
        self.btn_sc_pull = QPushButton(tr("tb.sc.pull"))
        self.btn_sc_verify = QPushButton(tr("tb.sc.verify"))
        self.btn_sc_pull.clicked.connect(self._pull_sidecar)
        self.btn_sc_verify.clicked.connect(self._verify_sidecar)
        sc.addWidget(self.cmb_sidecar, 1)
        sc.addWidget(self.btn_sc_pull)
        sc.addWidget(self.btn_sc_verify)
        lay.addLayout(sc)

        # Aktions-Knöpfe
        row = QHBoxLayout()
        self.btn_status = QPushButton(tr("tb.status.refresh"))
        self.btn_check = QPushButton(tr("tb.check"))
        self.btn_build = QPushButton(tr("tb.build"))
        self.btn_update = QPushButton(tr("tb.update"))
        self.btn_refresh = QPushButton(tr("tb.refresh"))
        self.btn_cancel = QPushButton(tr("tb.cancel"))
        self.btn_cancel.setEnabled(False)
        self.btn_status.clicked.connect(self.refresh_status)
        self.btn_check.clicked.connect(self._check_tools)
        self.btn_build.clicked.connect(lambda: self._build("build"))
        self.btn_update.clicked.connect(lambda: self._build("update"))
        self.btn_refresh.clicked.connect(lambda: self._build("refresh"))
        self.btn_cancel.clicked.connect(self._cancel)
        for b in (self.btn_status, self.btn_check, self.btn_build,
                  self.btn_refresh, self.btn_update, self.btn_cancel):
            row.addWidget(b)
        lay.addLayout(row)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setProperty("mono", True)
        lay.addWidget(self.log, 1)

        # Kein Knopf reagiert auf Enter: „Zurücksetzen auf …" stünde sonst vorn.
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)

        self.refresh_status()

    # --------------------------------------------------------- Worker-Verwaltung ----
    def _track(self, w: CallRunner) -> None:
        """Referenz auf einen Worker halten, bis sein QThread fertig ist (S3/S4)."""
        self._workers.append(w)
        w.finished.connect(lambda: self._untrack(w))

    def _untrack(self, w: CallRunner) -> None:
        try:
            self._workers.remove(w)
        except ValueError:
            pass

    # ------------------------------------------------------------------ Status ----
    @guard
    def refresh_status(self) -> None:
        """Status einsammeln — die docker-Abfragen laufen im Hintergrund (S1),
        damit ein langsamer/wedged Daemon den UI-Thread nie einfriert."""
        if self._status_busy:
            return
        self._status_busy = True
        self.status.setText("… Status wird abgefragt …")
        w = CallRunner(self._gather_status)
        w.done.connect(self._apply_status)
        w.failed.connect(self._status_failed)
        self._track(w)
        w.start()

    @staticmethod
    def _gather_status() -> dict:
        """Läuft im Worker-Thread: alle (potenziell blockierenden) docker-Abfragen."""
        return {
            "tags": docker_backend.image_tags(),
            "sidecars": docker_backend.sidecar_status(),
            "feeds": emba_backend.feed_status(),
        }

    @guard
    def _apply_status(self, data) -> None:
        """Läuft im UI-Thread: nur Widgets füllen, keine docker-Aufrufe."""
        self._status_busy = False
        tags = data["tags"]
        self.cmb_tags.clear()
        if not tags:
            self.status.setText(tr("tb.status.none"))
        else:
            lines = [f"{t['tag']:12} {t['size']:>9}  {t['created']}" for t in tags]
            latest = next((t for t in tags if t["tag"] == "latest"), None)
            head = f"secsuite-toolbox — aktiv: {latest['tag'] if latest else '—'}"
            self.status.setText(head + "\n" + "\n".join(lines))
            for t in tags:
                if t["tag"] != "latest":
                    self.cmb_tags.addItem(t["tag"])
        # Sidecar-Status anhängen
        sc_lines = []
        for s in data["sidecars"]:
            mark = f"✓ {s['size']}" if s["present"] else "— " + tr("tb.sc.absent")
            sc_lines.append(f"{s['label']:30} {mark}")
        # EMBA-CVE-Feeds (für den CVE-Abgleich)
        feed_lines = [f"  EMBA-Feed {f['name']:22} {'✓' if f['present'] else '—'}"
                      for f in data["feeds"]]
        if sc_lines or feed_lines:
            cur = self.status.text()
            self.status.setText(cur + "\n\n" + tr("tb.sidecars") + ":\n"
                                + "\n".join(sc_lines + feed_lines))

    def _status_failed(self, err) -> None:
        self._status_busy = False
        self.status.setText(f"[Fehler] {err}")

    # ------------------------------------------------------------- Tools prüfen ----
    @guard
    def _check_tools(self) -> None:
        self._append(tr("tb.checking"))
        bins = []
        for t in tool_registry.all_tools():
            if t.is_sidecar:          # ZAP/EMBA liegen in eigenen Images, nicht in der Toolbox
                continue
            if t.binary and t.binary not in bins:
                bins.append(t.binary)
        w = CallRunner(docker_backend.check_tools, bins)
        w.done.connect(self._check_done)
        w.failed.connect(lambda e: self._append(f"[Fehler] {e}"))
        self._track(w)
        w.start()

    @guard
    def _check_done(self, result) -> None:
        present, missing = result
        self._append(f"{len(present)} {tr('tb.present')}, {len(missing)} {tr('tb.missing')}")
        if missing:
            self._append(f"  {tr('tb.missing')}: {', '.join(missing)}")

    # ----------------------------------------------------------------- Sidecars ----
    @guard
    def _pull_sidecar(self) -> None:
        key = self.cmb_sidecar.currentData()
        sc = next((s for s in docker_backend.SIDECARS if s["key"] == key), None)
        if sc is None:
            return
        if QMessageBox.question(self, tr("tb.title"), tr("tb.sc.pull.warn")) != QMessageBox.Yes:
            return
        self._set_busy(True)
        self._append(f"\n===== docker pull {sc['image']} =====")
        self._proc = ProcRunner(docker_backend.pull_argv(sc["image"]))
        self._proc.line.connect(self._append)
        self._proc.done.connect(self._build_done)
        self._proc.start()

    @guard
    def _verify_sidecar(self) -> None:
        key = self.cmb_sidecar.currentData()
        self._append(f"[verify {key} …]")
        w = CallRunner(docker_backend.verify_sidecar, key)
        w.done.connect(
            lambda r: self._append(("✓ " if r[0] else "✗ ") + str(r[1])))
        w.failed.connect(lambda e: self._append(f"[Fehler] {e}"))
        self._track(w)
        w.start()

    # -------------------------------------------------------------------- Build ----
    @guard
    def _build(self, mode: str) -> None:
        if mode == "update":
            if QMessageBox.question(self, tr("tb.title"), tr("tb.update.warn")) != QMessageBox.Yes:
                return
        self._set_busy(True)
        self._append(f"\n===== build.sh {mode} =====")
        self._proc = ProcRunner(docker_backend.build_script_argv(mode))
        self._proc.line.connect(self._append)
        self._proc.done.connect(self._build_done)
        self._proc.start()

    @guard
    def _build_done(self, rc: int) -> None:
        self._append(f"[{tr('tb.done')} — rc={rc}]")
        self._set_busy(False)
        self.refresh_status()

    @guard
    def _cancel(self) -> None:
        if self._proc:
            self._proc.cancel()
            self._append("[abgebrochen]")

    @guard
    def _rollback(self) -> None:
        tag = self.cmb_tags.currentText().strip()
        if not tag:
            return
        if QMessageBox.question(
                self, tr("tb.title"),
                f"secsuite-toolbox:latest auf {tag} zurücksetzen?") != QMessageBox.Yes:
            return
        w = CallRunner(
            lambda: __import__("subprocess").run(
                ["docker", "tag", f"{docker_backend.IMAGE_REPO}:{tag}",
                 f"{docker_backend.IMAGE_REPO}:latest"], check=True, timeout=30))
        w.done.connect(lambda _r: (self._append(f"[latest -> {tag}]"), self.refresh_status()))
        w.failed.connect(lambda e: self._append(f"[Fehler] {e}"))
        self._track(w)
        w.start()

    # ------------------------------------------------------------------- Helfer ----
    def _set_busy(self, busy: bool) -> None:
        for b in (self.btn_build, self.btn_update, self.btn_refresh,
                  self.btn_check, self.btn_rollback, self.btn_status,
                  self.btn_sc_pull, self.btn_sc_verify):
            b.setEnabled(not busy)
        self.btn_cancel.setEnabled(busy)
        if busy:
            self.setWindowTitle(tr("tb.building"))
        else:
            self.setWindowTitle(tr("tb.title"))

    def _append(self, text: str) -> None:
        self.log.appendPlainText(text)

    def closeEvent(self, event) -> None:
        # Kein QThread darf das Fenster überleben (sonst „QThread: Destroyed while
        # thread is still running"). Erst den Build/Stream stoppen, dann alle
        # Hintergrund-Worker abwarten (S2).
        try:
            if self._proc and self._proc.isRunning():
                self._proc.cancel()
                self._proc.wait(5000)
            for w in list(self._workers):
                if w.isRunning():
                    w.wait(5000)
        except Exception as exc:  # noqa: BLE001 — Schließen darf nie scheitern
            import sys
            sys.stderr.write(f"[SecSuite] Toolbox closeEvent: {exc}\n")
        super().closeEvent(event)
