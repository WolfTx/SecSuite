"""Optionale zweite LLM-Engine „gufo" (ROCm-Container) auf eigenem Port.

Analog zu `ki_backend`, aber für einen Start-/Stopp-Helfer namens `gufo`, der im
`paths.gufo_dir` liegt (im Referenz-Setup neben dem `ki`-Skript). gufo bedient
denselben OpenAI-kompatiblen Endpoint, nur auf einem anderen Port
(`llm.gufo_port`, Standard 8091). Welche Modelle gufo kennt, kommt aus
`llm.gufo_models` der Config (jeder Eintrag: key/label/model); ist die Liste leer,
gibt es keine gufo-Engine in der GUI.

Hinweis: gufo ist unabhängig von `ki` und von ARTEX (ARTEX ist an den `ki`-Router
und dessen DB-Profile gebunden). Es gilt weiter „nur ein großes Modell zugleich":
die GUI stoppt die jeweils andere Engine vor dem Start.

Parameter werden über Umgebungsvariablen an den gufo-Starter gereicht (GUFO_*),
genau wie beim schlanken local-AI-Leitstand.
"""
from __future__ import annotations

import os
import socket
import subprocess

from ..config import llm as _llm
from ..config import paths as _paths

_CFG = _llm()
GUFO_DIR = _paths().get("gufo_dir", "")
GUFO_SCRIPT = f"{GUFO_DIR}/gufo" if GUFO_DIR else ""
GUFO_HOST = str(_CFG.get("host", "127.0.0.1"))
GUFO_PORT = int(_CFG.get("gufo_port", 8091))
GUFO_ENDPOINT = f"http://{GUFO_HOST}:{GUFO_PORT}/v1"

_GUFO_MODELS = _CFG.get("gufo_models", []) or []
MODEL_NAMES = {m["key"]: m.get("model", m["key"]) for m in _GUFO_MODELS}
MODEL_LABELS = {m["key"]: m.get("label", m["key"]) for m in _GUFO_MODELS}
MODEL_ORDER = [m["key"] for m in _GUFO_MODELS]
DEFAULT_MODEL = str(_CFG.get("gufo_default_model") or (MODEL_ORDER[0] if MODEL_ORDER else ""))

# Parameter-Dict-Schlüssel -> GUFO_*-Umgebungsvariable.
_GUFO_ENV_KEYS: dict[str, str] = {
    "ctx": "GUFO_CTX",
    "think": "GUFO_THINK",       # on | off | auto
    "reasoning": "GUFO_EFFORT",  # nur wenn think != off
    "temp": "GUFO_TEMP",
    "top_p": "GUFO_TOPP",
    "top_k": "GUFO_TOPK",
    "max_tok": "GUFO_MAXTOK",
    "seed": "GUFO_SEED",
    "spec": "GUFO_SPEC",         # mtp | off
}


def model_name(model_key: str) -> str:
    return MODEL_NAMES.get(model_key, model_key)


def available() -> bool:
    """gufo in der GUI anbieten? Nur wenn ein Starter konfiguriert ist UND Modelle
    hinterlegt sind."""
    return bool(GUFO_SCRIPT) and os.path.isfile(GUFO_SCRIPT) and bool(MODEL_ORDER)


def _port_open(timeout: float = 0.4) -> bool:
    try:
        with socket.create_connection((GUFO_HOST, GUFO_PORT), timeout):
            return True
    except OSError:
        return False


def gufo_running() -> bool:
    return _port_open()


def _env(params: dict | None) -> dict:
    env = dict(os.environ)
    p = params or {}
    think = str(p.get("think", "")).strip().lower()
    for key, var in _GUFO_ENV_KEYS.items():
        val = str(p.get(key, "")).strip()
        if not val:
            continue
        # Denktiefe (reasoning-effort) darf laut gufo nicht gesetzt sein, wenn
        # --think off ist — sonst stirbt der Container.
        if key == "reasoning" and think == "off":
            continue
        env[var] = val
    return env


def start(model_key: str, params: dict | None = None,
          *, timeout: int = 600) -> tuple[bool, str]:
    if not available():
        return gufo_running(), "gufo nicht konfiguriert (paths.gufo_dir + llm.gufo_models)."
    name = model_name(model_key)
    try:
        r = subprocess.run([GUFO_SCRIPT, "start", name], cwd=GUFO_DIR, text=True,
                           capture_output=True, timeout=timeout, env=_env(params))
        return gufo_running(), (r.stdout + r.stderr).strip()
    except Exception as exc:  # noqa: BLE001
        return gufo_running(), str(exc)


def stop(*, timeout: int = 120) -> tuple[bool, str]:
    if not (GUFO_SCRIPT and os.path.isfile(GUFO_SCRIPT)):
        return (not gufo_running()), "gufo-Starter nicht gefunden."
    try:
        r = subprocess.run([GUFO_SCRIPT, "stop"], cwd=GUFO_DIR, text=True,
                           capture_output=True, timeout=timeout)
        return (not gufo_running()), (r.stdout + r.stderr).strip()
    except Exception as exc:  # noqa: BLE001
        return gufo_running(), str(exc)
