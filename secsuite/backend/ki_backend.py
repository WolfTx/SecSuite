"""Optionale Steuerung eines lokalen LLM-Routers (start/stop/preload/list).

SecSuite spricht die KI über einen OpenAI-kompatiblen Endpoint an (Host/Port aus
`[llm]` der Config). Zusätzlich kann die Suite einen lokalen Router-Skript-Prozess
steuern, sofern `paths.ki_dir` gesetzt ist und dort ein ausführbares `ki` liegt:
ein Router, der „nur ein großes Modell gleichzeitig" erzwingt und auf Anfrage das
Modell lädt, dessen Profilname im `model`-Feld steht. Bei einem Modellwechsel
genügt dann der Profilname; der Router entlädt das andere selbst.

Ist kein Router konfiguriert, startest du den Endpoint selbst; die Steuer-Buttons
degradieren mit Hinweis (siehe `ki_controllable()`).

Welche Modelle es gibt und auf welche Profilnamen die Auswahl-Schlüssel zeigen,
kommt vollständig aus `[llm].models` der Config. Konkrete Modellempfehlungen samt
Referenz-Hardware stehen in MODELS.md.
"""
from __future__ import annotations

import socket
import subprocess

from ..config import llm as _llm
from ..config import paths as _paths

_CFG = _llm()
KI_DIR = _paths().get("ki_dir", "")
KI_SCRIPT = f"{KI_DIR}/ki" if KI_DIR else ""
KI_HOST = str(_CFG.get("host", "127.0.0.1"))
KI_PORT = int(_CFG.get("port", 8090))
KI_ENDPOINT = f"http://{KI_HOST}:{KI_PORT}/v1"

# Modelle aus der Config: key -> profile / label (für Dropdown und Router-Profilwechsel).
_MODELS = _CFG.get("models", []) or [{"key": "local", "label": "Lokales Modell", "profile": "default"}]
MODEL_PROFILES = {m["key"]: m.get("profile", m["key"]) for m in _MODELS}
MODEL_LABELS = {m["key"]: m.get("label", m["key"]) for m in _MODELS}
DEFAULT_MODEL = str(_CFG.get("default_model") or _MODELS[0]["key"])


def profile_for(model_key: str) -> str:
    return MODEL_PROFILES.get(model_key, MODEL_PROFILES[DEFAULT_MODEL])


def _port_open(host: str, port: int, timeout: float = 0.4) -> bool:
    try:
        with socket.create_connection((host, port), timeout):
            return True
    except OSError:
        return False


def ki_running() -> bool:
    return _port_open(KI_HOST, KI_PORT)


def ki_controllable() -> bool:
    """Lässt sich der Router starten/stoppen? Nur, wenn ein Router-Verzeichnis
    konfiguriert ist (paths.ki_dir) und das Startskript existiert."""
    import os
    return bool(KI_SCRIPT) and os.path.isfile(KI_SCRIPT)


_NO_ROUTER = ("Kein LLM-Router konfiguriert (paths.ki_dir in config.toml). "
              "Starte deinen OpenAI-kompatiblen Endpoint selbst oder trage ihn ein.")


def _ki(*args: str, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run([KI_SCRIPT, *args], cwd=KI_DIR, text=True,
                          capture_output=True, timeout=timeout)


def start() -> tuple[bool, str]:
    if ki_running():
        return True, "Endpoint erreichbar"
    if not ki_controllable():
        return ki_running(), _NO_ROUTER
    r = _ki("start")
    return ki_running(), (r.stdout + r.stderr).strip()


def stop() -> tuple[bool, str]:
    if not ki_controllable():
        return (not ki_running()), _NO_ROUTER
    r = _ki("stop")
    return (not ki_running()), (r.stdout + r.stderr).strip()


def list_profiles() -> list[str]:
    try:
        r = _ki("profile", timeout=15)
    except Exception:  # noqa: BLE001
        return []
    names = []
    for line in (r.stdout + r.stderr).splitlines():
        tok = line.strip().split()
        if tok:
            names.append(tok[0])
    return names


def model_available(model_key: str) -> bool:
    return profile_for(model_key) in set(list_profiles())


def preload(model_key: str) -> tuple[bool, str]:
    """Modell vorab laden (optional — sonst lädt der Router beim ersten Request)."""
    if not ki_controllable():
        return False, _NO_ROUTER
    prof = profile_for(model_key)
    try:
        r = _ki("laden", prof, timeout=600)
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)
