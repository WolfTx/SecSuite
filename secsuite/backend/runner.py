"""Führt die ausgewählten Scans nacheinander in der Docker-Toolbox aus und streamt
die Ausgabe live an die GUI (QThread + Signals).

Template-Expansion eines Tools (siehe models.py):
  - enthält das command-Token `{targets}`  -> ein Lauf, alle Ziele auf einmal
  - enthält es `{target}`                   -> ein Lauf je Ziel
  - enthält es `{iface}`                    -> zusätzlich ein Lauf je Interface
  - `{options}` -> die aktivierten Optionswerte,  `{outdir}`->/out, `{outfile}`->/out/<id>…
  - `{firmware}` -> /fw/<Dateiname>
"""
from __future__ import annotations

import os
import select
import shlex
import subprocess
import threading
import time

from PySide6.QtCore import QThread, Signal

from ..models import NEED_PRIVILEGED, Category, ScanItem
from . import docker_backend, emba_backend
from .cmdbuild import expand


def _pump_process_output(proc, is_cancelled, emit_line) -> None:
    """Streamt stdout eines Prozesses zeilenweise an ``emit_line``.

    Erkennt den Prozess-Tod **aktiv** (select-Timeout + ``poll()``): bricht ab,
    sobald der Prozess beendet ist UND keine Daten mehr anliegen — auch wenn das
    Schreibende der Pipe von einem anderen Prozess (oder vom Elternprozess selbst)
    offen gehalten wird und daher nie ein echtes EOF kommt. Reagiert außerdem im
    0,5-s-Takt auf ``is_cancelled()``. Bytes-Lesen über den rohen fd, damit keine
    Daten in einem Text-Puffer hängen bleiben.
    """
    stdout = proc.stdout
    if stdout is None:
        return
    fd = stdout.fileno()
    buf = b""

    def flush_complete() -> None:
        nonlocal buf
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            emit_line(line.decode("utf-8", "replace"))

    while not is_cancelled():
        try:
            ready, _, _ = select.select([fd], [], [], 0.5)
        except (OSError, ValueError):
            break
        if ready:
            try:
                chunk = os.read(fd, 65536)
            except OSError:
                break
            if not chunk:                   # echtes EOF
                break
            buf += chunk
            flush_complete()
        elif proc.poll() is not None:       # keine Daten + Prozess tot -> fertig
            break

    # Nicht-blockierender Rest-Drain (auch wenn das Schreibende offen bleibt).
    try:
        while True:
            ready, _, _ = select.select([fd], [], [], 0)
            if not ready:
                break
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            buf += chunk
    except (OSError, ValueError):
        pass
    flush_complete()
    if buf:
        emit_line(buf.decode("utf-8", "replace"))


def _reap(proc, grace: float = 10.0) -> None:
    """Prozess sicher einsammeln; notfalls hart beenden, nie unbegrenzt warten."""
    try:
        proc.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
        except Exception:  # noqa: BLE001
            pass
        try:
            proc.wait(timeout=5)
        except Exception:  # noqa: BLE001
            pass


class CallRunner(QThread):
    """Führt einen Python-Aufruf im Hintergrund aus (done=Ergebnis / failed=Fehlertext)."""
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, *args, parent=None) -> None:
        super().__init__(parent)
        self._fn, self._args = fn, args

    def run(self) -> None:
        try:
            self.done.emit(self._fn(*self._args))
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))


class StreamRunner(QThread):
    """Streamt einen Generator ``fn(*args)`` an die GUI.

    Der Generator liefert ``(kind, text)``-Paare: ``"content"`` ist Antworttext
    (Signal ``chunk``), alles andere gilt als Fortschritt/Denken (Signal
    ``status`` mit einem gedrosselten Zähler, damit nicht pro Token ein Signal
    fliegt). Für die streamende KI-Auswertung.
    """
    chunk = Signal(str)
    status = Signal(str)
    reason = Signal(str)      # Denk-Text (reasoning) gebündelt, für die Live-Ansicht
    stat = Signal(dict)       # Live-Messwerte (llama.cpp timings + Wanduhr)
    done = Signal()
    failed = Signal(str)

    def __init__(self, fn, *args, parent=None) -> None:
        super().__init__(parent)
        self._fn, self._args = fn, args

    def run(self) -> None:
        t0 = time.monotonic()
        ttft = None
        reason_chars = last_reason = 0
        reason_buf = ""
        last_stat_emit = 0.0
        last_tm: dict | None = None
        try:
            for kind, payload in self._fn(*self._args):
                now = time.monotonic()
                if kind == "content":
                    if reason_buf:          # erst den Rest des Denk-Texts nachreichen
                        self.reason.emit(reason_buf)
                        reason_buf = ""
                    if ttft is None:
                        ttft = now - t0
                    self.chunk.emit(payload)
                elif kind == "stat":
                    if ttft is None:
                        ttft = now - t0
                    last_tm = payload
                    if now - last_stat_emit >= 0.4:       # drosseln
                        last_stat_emit = now
                        d = dict(payload)
                        d["_elapsed"] = now - t0
                        d["_ttft"] = ttft
                        self.stat.emit(d)
                else:   # reason: Denk-Text live (gebündelt) + gedrosselter Zähler
                    reason_chars += len(payload)
                    reason_buf += payload
                    if len(reason_buf) >= 80:
                        self.reason.emit(reason_buf)
                        reason_buf = ""
                    if reason_chars - last_reason >= 200:
                        last_reason = reason_chars
                        self.status.emit(f"KI denkt … ({reason_chars} Zeichen)")
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))
            return
        if reason_buf:                   # letzten Denk-Text-Rest nachreichen
            self.reason.emit(reason_buf)
        if last_tm is not None:          # finale, exakte Werte nachreichen
            d = dict(last_tm)
            d["_elapsed"] = time.monotonic() - t0
            d["_ttft"] = ttft or 0.0
            d["_final"] = True
            self.stat.emit(d)
        self.done.emit()


class ProcRunner(QThread):
    """Führt ein einzelnes Kommando aus und streamt dessen Ausgabe (z. B. Toolbox-Build)."""
    line = Signal(str)
    done = Signal(int)

    def __init__(self, argv: list[str], cwd: str | None = None, parent=None) -> None:
        super().__init__(parent)
        self._argv = argv
        self._cwd = cwd
        self._proc: subprocess.Popen | None = None
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True
        if self._proc and self._proc.poll() is None:
            try:
                self._proc.terminate()
            except Exception:  # noqa: BLE001
                pass

    def run(self) -> None:
        try:
            self._proc = subprocess.Popen(
                self._argv, cwd=self._cwd, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT)
        except Exception as exc:  # noqa: BLE001
            self.line.emit(f"[Fehler] {exc}")
            self.done.emit(1)
            return
        if self._cancel:                    # abgebrochen, bevor der Prozess lief
            self._proc.terminate()
        _pump_process_output(self._proc, lambda: self._cancel, self.line.emit)
        _reap(self._proc)
        self.done.emit(self._proc.returncode or 0)


class ScanRunner(QThread):
    line = Signal(str)
    item_started = Signal(str)
    item_finished = Signal(str, int)
    all_done = Signal(str)

    def __init__(self, items: list[ScanItem], outdir: str,
                 firmware_path: str | None = None, parent=None) -> None:
        super().__init__(parent)
        self._items = items
        self._outdir = outdir
        self._fw = firmware_path
        self._cancel = False
        self._proc: subprocess.Popen | None = None
        self._emba_container: str | None = None
        self._timed_out = False

    def cancel(self) -> None:
        self._cancel = True
        # EMBA läuft in einem benannten Container; den docker-run-Client zu beenden
        # stoppt ihn NICHT — darum gezielt stoppen. ABER nicht-blockierend: `docker
        # stop` kann (privilegierter Container) lange dauern und würde sonst den
        # aufrufenden UI-Thread einfrieren (S1/S2). Der Pump bricht ohnehin im
        # 0,5-s-Takt über `self._cancel` ab.
        name = self._emba_container
        if name:
            threading.Thread(target=emba_backend.stop, args=(name,),
                             daemon=True).start()
        if self._proc and self._proc.poll() is None:
            try:
                self._proc.terminate()
            except Exception:  # noqa: BLE001
                pass

    def _emit(self, text: str) -> None:
        self.line.emit(text.rstrip("\n"))

    def _stream(self, proc, logfh) -> None:
        """stdout live an die GUI und ins Master-Log; erkennt Prozess-Tod aktiv."""
        def on_line(text: str) -> None:
            self._emit(text)
            logfh.write(text + "\n")
        _pump_process_output(proc, lambda: self._cancel, on_line)

    def _emba_timeout_s(self, item: ScanItem) -> int:
        """Zeitlimit des EMBA-Laufs in Sekunden (aus Option, sonst Default). 0 = aus."""
        val = item.option_values.get("timeout_min", emba_backend.DEFAULT_TIMEOUT_MIN)
        try:
            minutes = int(val)
        except (TypeError, ValueError):
            minutes = emba_backend.DEFAULT_TIMEOUT_MIN
        return max(0, minutes) * 60

    def _emba_jtr_timeout_s(self, item: ScanItem) -> int:
        """John-the-Ripper-Zeitbudget (S109) in Sekunden aus Option 'crack_min'.

        0/fehlt = kein Budget (bei Cracking-Profilen bleibt dann EMBAs 1-h-Default;
        bei den statischen Profilen ohne S109 ohnehin wirkungslos)."""
        val = item.option_values.get("crack_min", 0)
        try:
            minutes = int(val)
        except (TypeError, ValueError):
            minutes = 0
        return max(0, minutes) * 60

    def _emba_timeout_fire(self, secs: int) -> None:
        """Wächter: nach Ablauf den EMBA-Container hart stoppen (löst stdout-EOF aus)."""
        self._timed_out = True
        self.line.emit(
            f"[EMBA-Zeitlimit {secs // 60} min erreicht — Container wird gestoppt …]")
        try:
            emba_backend.stop(self._emba_container or emba_backend.CONTAINER_NAME)
        except Exception:  # noqa: BLE001
            pass

    def run(self) -> None:  # noqa: C901
        # Ausgabeziel vorbereiten. Scheitert das, bricht der Lauf sauber ab —
        # aber all_done MUSS feuern, sonst bleibt die GUI im „läuft"-Zustand hängen.
        try:
            os.makedirs(self._outdir, exist_ok=True)
            logfh = open(os.path.join(self._outdir, "secsuite.log"),
                         "a", encoding="utf-8")
        except Exception as exc:  # noqa: BLE001
            self.line.emit(f"[Fehler] Ausgabeordner/Log nicht nutzbar: {exc}")
            self.all_done.emit(self._outdir)
            return
        try:
            for item in self._items:
                if self._cancel:
                    break
                tool = item.tool
                self.item_started.emit(tool.name)
                net_host = tool.category == Category.NET
                privileged = NEED_PRIVILEGED in tool.needs
                image = tool.image or docker_backend.IMAGE
                extra_opts = list(tool.docker_opts) if tool.docker_opts else None
                rc_total = 0

                # Argv-Liste bestimmen: eigener EMBA-Pfad oder Standard-Runner.
                if tool.engine == "emba":
                    if not self._fw:
                        self._emit("[Fehler] EMBA braucht eine Firmware-Datei.")
                        self.item_finished.emit(tool.name, 1)
                        continue
                    profile = item.option_values.get("profile") or emba_backend.DEFAULT_PROFILE
                    jtr_s = self._emba_jtr_timeout_s(item)   # John-Zeitbudget (S109)
                    emba_backend.remove_stale()          # Reste (per Prefix) best effort weg
                    name = emba_backend.unique_container_name()   # eindeutig je Lauf (S5)
                    self._emba_container = name
                    argvs = [emba_backend.run_argv(
                        self._fw, self._outdir, profile, name=name,
                        jtr_timeout_s=jtr_s)]
                else:
                    self._emba_container = None
                    argvs = [
                        docker_backend.run_argv(
                            inner, self._outdir, firmware=self._fw,
                            net_host=net_host, privileged=privileged,
                            image=image, extra_opts=extra_opts)
                        for inner in expand(item, self._fw)
                    ]

                for argv in argvs:
                    if self._cancel:
                        break
                    header = f"\n$ {' '.join(shlex.quote(a) for a in argv)}\n"
                    self._emit(header)
                    logfh.write(header)
                    logfh.flush()
                    try:
                        self._proc = subprocess.Popen(
                            argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                    except Exception as exc:  # noqa: BLE001
                        self._emit(f"[Fehler] {exc}")
                        rc_total = 1
                        continue
                    # EMBA-Wächter: kann in Emulation/Cracking hängen bleiben und dann
                    # ohne Fortschritt endlos weiterlaufen. Nach dem Zeitlimit hart stoppen.
                    watchdog = None
                    if tool.engine == "emba":
                        self._timed_out = False
                        secs = self._emba_timeout_s(item)
                        if secs > 0:
                            watchdog = threading.Timer(
                                secs, self._emba_timeout_fire, [secs])
                            watchdog.daemon = True
                            watchdog.start()
                    self._stream(self._proc, logfh)
                    if watchdog is not None:
                        watchdog.cancel()
                    _reap(self._proc)
                    rc = self._proc.returncode or 0
                    if self._timed_out:
                        rc = rc or 124
                        self._emit(
                            "[EMBA nach Zeitlimit abgebrochen — die statische Analyse bis "
                            "zum Abbruch liegt im Ausgabeordner vor.]")
                    rc_total = rc_total or rc
                    logfh.flush()

                # EMBA-Logs dem Host-Benutzer zurückgeben (auch nach Abbruch) und
                # den Containernamen wieder freigeben.
                if tool.engine == "emba":
                    ok, msg = emba_backend.restore_ownership(self._outdir)
                    self._emit(f"[EMBA-Rechte: {'ok' if ok else 'Fehler'} — {msg}]")
                    self._emba_container = None

                self.item_finished.emit(tool.name, rc_total)
        except Exception as exc:  # noqa: BLE001 — ein Lauf darf den Thread nie still sterben lassen
            self.line.emit(f"[Fehler im Scan-Lauf] {exc}")
        finally:
            try:
                logfh.close()
            except Exception:  # noqa: BLE001
                pass
            self.all_done.emit(self._outdir)
