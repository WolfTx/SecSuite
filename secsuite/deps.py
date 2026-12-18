"""Abhängigkeiten beim ersten Start sicherstellen.

Reihenfolge: zuerst versuchen zu importieren, sonst per pip nachinstallieren.
Hinweis zu sehr neuen Python-Versionen: hat PySide6 dafür noch kein passendes
Wheel, scheitert der Import mit klarer Anleitung (venv mit einer etwas älteren
Python-Version, z. B. 3.12) statt kryptisch.
"""
from __future__ import annotations

import subprocess
import sys

REQUIRED = [
    ("PySide6", "PySide6>=6.6"),
    ("requests", "requests>=2.31"),
]
OPTIONAL = [
    ("yaml", "PyYAML>=6.0"),
]


def _have(mod: str) -> bool:
    try:
        __import__(mod)
        return True
    except Exception:
        return False


def _pip_install(spec: str) -> bool:
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--user", spec])
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[deps] Installation von {spec} fehlgeschlagen: {exc}", file=sys.stderr)
        return False


def ensure_dependencies() -> bool:
    ok = True
    for mod, spec in REQUIRED:
        if _have(mod):
            continue
        print(f"[deps] {mod} fehlt — installiere {spec} …")
        if not _pip_install(spec) or not _have(mod):
            ok = False
            if mod == "PySide6":
                print(
                    "\n[deps] PySide6 konnte nicht installiert/geladen werden.\n"
                    f"       Python hier ist {sys.version.split()[0]}. Gibt es dafür noch\n"
                    "       kein PySide6-Wheel, lege eine venv mit Python 3.12 an:\n\n"
                    "         python3.12 -m venv ~/.venvs/secsuite\n"
                    "         ~/.venvs/secsuite/bin/pip install -r requirements.txt\n"
                    "         ~/.venvs/secsuite/bin/python -m secsuite\n",
                    file=sys.stderr,
                )
    for mod, spec in OPTIONAL:
        if not _have(mod):
            _pip_install(spec)
    return ok
