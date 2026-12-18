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
    },
    "llm": {
        "host": "127.0.0.1",
        "port": 8090,
        "default_model": "local",
        # Jeder Eintrag: key (intern), label (Anzeige), profile (Name beim Endpoint/Router)
        "models": [
            {"key": "local", "label": "Lokales Modell", "profile": "default"},
        ],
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
