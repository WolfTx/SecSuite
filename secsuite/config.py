"""Projektkonfiguration: trennt maschinen-/personenspezifische Angaben vom Code.

Alles, was früher fest im Code stand (Pfade zu externen Diensten, LLM-Endpoint und
Modellprofile, Branding, geschützte Interfaces), kommt jetzt aus einer TOML-Datei.
So bleibt das öffentliche Repo neutral; die eigene Einrichtung liegt in einer
lokalen, nicht eingecheckten ``config.toml`` (+ optionalem ``branding/``-Ordner).

Suchreihenfolge der Config:
    1. Pfad aus der Umgebungsvariable ``SECSUITE_CONFIG``
    2. ``<projektwurzel>/config.toml``
    3. eingebaute neutrale Defaults (``config.example.toml`` spiegelt diese wider)

Nur Standardbibliothek (``tomllib`` ab Python 3.11); fehlt es, greifen die Defaults.
"""
from __future__ import annotations

import os
from pathlib import Path

try:
    import tomllib  # Python ≥ 3.11
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parents[1]

# Neutrale Defaults = Auslieferungszustand des öffentlichen Repos.
_DEFAULTS: dict = {
    "branding": {
        "app_name": "SecSuite",
        "org": "SecSuite",
        "logo": "",                      # Pfad (relativ zur Projektwurzel) oder leer
    },
    "paths": {
        "artex_dir": "",                 # Clone von e-m-b-a/… ARTEX; leer = ARTEX-Funktionen aus
        "ki_dir": "",                    # Verzeichnis des LLM-Routers (z. B. llama.cpp); leer = kein Router-Steuern
        "gufo_dir": "",                  # Verzeichnis des gufo-Starters (gufo-Skript); leer = keine gufo-Engine
        "strix_dir": "",                 # Clone von usestrix/strix (mit Wrapper strix-ki); leer = kein strix
    },
    "llm": {
        "host": "127.0.0.1",
        "port": 8090,
        "default_model": "local",
        # Jeder Eintrag: key (intern), label (Anzeige), profile (Name beim Endpoint/Router)
        "models": [
            {"key": "local", "label": "Lokales Modell", "profile": "default"},
        ],
        # Optionale zweite Engine „gufo" (ROCm-Container) auf eigenem Port. Leere
        # gufo_models = keine gufo-Engine in der GUI. Jeder Eintrag: key/label/model.
        "gufo_port": 8091,
        "gufo_default_model": "",
        "gufo_models": [],
        # strix-Profile: eigene Auswahl für den agentischen Pentest (usestrix/strix).
        # strix lädt einen sehr großen System-Prompt (~69k Tokens) und fährt den
        # ki-Router seriell — es braucht ein Profil mit großem Einzel-Kontext
        # (parallel 1/2, hohe ctx-size), NICHT die ARTEX-Profile (parallel 5, der
        # Kontext wird auf die Slots geteilt). Leer = Wrapper-Standard (STRIX_KI_PROFIL).
        # Jeder Eintrag: profile (Name beim ki-Router), label (Anzeige).
        "strix_profiles": [],
        # xalgorix-Profile: eigene Auswahl für den KI-Web-Pentest (xalgord/xalgorix).
        # Wie strix braucht xalgorix ein Profil mit großem Einzel-Kontext. Leer = im
        # Dialog nur „(Standard)". Jeder Eintrag: profile (Name beim ki-Router), label.
        "xalgorix_profiles": [],
    },
    "ui": {
        # Skalierung der Oberfläche: 0 = wie im System, sonst Faktor (z. B. 1.5 auf
        # einem 4K-Monitor, den der Desktop nicht selbst skaliert).
        "scale": 0,
    },
    "network": {
        "protected_interfaces": [],      # z. B. ["eno1"] — werden NIE umkonfiguriert, nur gewarnt
    },
}


def _deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _config_path() -> str:
    return os.environ.get("SECSUITE_CONFIG") or str(ROOT / "config.toml")


def _load() -> dict:
    path = _config_path()
    data: dict = {}
    if tomllib is not None and os.path.isfile(path):
        try:
            with open(path, "rb") as fh:
                data = tomllib.load(fh)
        except Exception:  # noqa: BLE001  — defekte Config darf den Start nicht verhindern
            data = {}
    return _deep_merge(_DEFAULTS, data)


_CFG = _load()


def branding() -> dict:
    return _CFG["branding"]


def paths() -> dict:
    return _CFG["paths"]


def llm() -> dict:
    return _CFG["llm"]


def ui_scale() -> float:
    """Skalierung aus der Config; 0 = wie im System. Unsinnige Werte zählen als 0."""
    try:
        v = float(_CFG["ui"].get("scale", 0) or 0)
    except (TypeError, ValueError, AttributeError):
        return 0.0
    return v if 0.5 <= v <= 4 else 0.0


def network() -> dict:
    return _CFG["network"]


def logo_path() -> str:
    """Absoluter Pfad zum Logo, falls konfiguriert UND vorhanden — sonst ""."""
    p = (branding().get("logo") or "").strip()
    if not p:
        return ""
    if not os.path.isabs(p):
        p = str(ROOT / p)
    return p if os.path.isfile(p) else ""
