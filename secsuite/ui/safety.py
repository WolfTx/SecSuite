"""Absicherung der GUI gegen Abstürze durch Anwenderaktionen.

Zwei Mechanismen, die zusammen dafür sorgen, dass keine Bedienung die App beendet:

  * ``guard`` — Dekorator für GUI-Slots (Button-Handler, Signal-Callbacks). Fängt
    JEDE Ausnahme des Slots ab, zeigt sie als Dialog und lässt sie NICHT in den
    Qt/C++-Aufrufpfad zurückschlagen. Genau dort beendet PySide6 den Prozess, wenn
    eine Python-Ausnahme bis zur Event-Schleife durchschlägt — der Dekorator
    unterbricht das, die Anwendung bleibt bedienbar.

  * ``install_excepthook`` — letzte Auffanglinie: unbehandelte Ausnahmen im
    Haupt-Thread (und in reinen Python-Threads) landen in einem Dialog bzw. auf
    stderr statt in einem stillen Absturz.

Der Fehlerpfad selbst wirft nie erneut (doppelte Absicherung), damit die Rettung
nicht ihrerseits zum Absturz wird.
"""
from __future__ import annotations

import functools
import inspect
import sys
import threading
import traceback


def _format(exc: BaseException) -> str:
    return "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))


def _report(exc: BaseException, context: str = "", *, gui: bool = True) -> None:
    """Fehler protokollieren (stderr) und — wenn gui und eine App läuft — als
    nicht-tödlichen Dialog zeigen. Niemals aus dem Fehlerpfad heraus werfen."""
    tb = _format(exc)
    try:
        where = f" in {context}" if context else ""
        sys.stderr.write(f"[SecSuite] Unerwarteter Fehler{where}:\n{tb}")
        sys.stderr.flush()
    except Exception:  # noqa: BLE001
        pass
    if not gui:
        return
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox
        if QApplication.instance() is None:
            return
        box = QMessageBox()
        box.setIcon(QMessageBox.Critical)
        box.setWindowTitle("SecSuite — Fehler")
        box.setText("Ein unerwarteter Fehler ist aufgetreten.\n"
                    "Die Aktion wurde abgebrochen, die Anwendung läuft weiter.")
        box.setInformativeText(f"{type(exc).__name__}: {exc}"[:500])
        box.setDetailedText(tb)
        box.exec()
    except Exception:  # noqa: BLE001 — im Fehlerpfad nie erneut werfen
        pass


def guard(fn):
    """Dekorator für Slots: fängt Ausnahmen ab, zeigt sie und hält die App am Leben.

    Rückgabe im Fehlerfall ist ``None`` — Slots werten ihren Rückgabewert nicht aus.
    Auf Datenmethoden (die einen Wert liefern, der weiterverwendet wird) NICHT
    anwenden; nur auf Aktions-Handler.

    Aritäts-bewusst: Der Wrapper ist nach außen variadisch, deshalb übergibt PySide
    ALLE Signal-Argumente (z. B. das ``bool`` von ``clicked``). Nähme der eigentliche
    Slot weniger Argumente, gäbe das ein ``TypeError``. Darum werden überzählige
    POSITIONS-Argumente abgeschnitten — genau das Verhalten, das Qt bei einem
    normalen Slot mit fester Stelligkeit ohnehin zeigt.
    """
    try:
        params = list(inspect.signature(fn).parameters.values())
        var_pos = any(p.kind == p.VAR_POSITIONAL for p in params)
        max_pos = sum(1 for p in params
                      if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD))
    except (TypeError, ValueError):  # pragma: no cover
        var_pos, max_pos = True, None

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        a = args if (var_pos or max_pos is None) else args[:max_pos]
        try:
            return fn(*a, **kwargs)
        except Exception as exc:  # noqa: BLE001
            _report(exc, getattr(fn, "__name__", "Aktion"))
            return None
    return wrapper


def install_excepthook() -> None:
    """``sys.excepthook`` und ``threading.excepthook`` auf den Reporter umbiegen.

    Backstop für alles, was ``guard`` nicht umschließt (z. B. kleine Signal-Lambdas).
    Thread-Ausnahmen werden nur protokolliert (kein GUI-Zugriff aus Fremd-Threads)."""
    def _hook(exc_type, exc, tb):
        if issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
            sys.__excepthook__(exc_type, exc, tb)
            return
        if exc is not None:
            exc.__traceback__ = tb
            _report(exc, "Haupt-Thread")
    sys.excepthook = _hook

    if hasattr(threading, "excepthook"):
        def _thook(args):
            if args.exc_type is None or issubclass(
                    args.exc_type, (KeyboardInterrupt, SystemExit)):
                return
            exc = args.exc_value or args.exc_type()
            exc.__traceback__ = args.exc_traceback
            _report(exc, f"Thread {getattr(args.thread, 'name', '?')}", gui=False)
        threading.excepthook = _thook
