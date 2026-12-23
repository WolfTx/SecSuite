"""strix (agentischer Pentest) als optionale Engine ansteuern.

strix (usestrix/strix) ist ein separates Projekt; sein Clone-Pfad steht in
`paths.strix_dir`. Dort liegt ein Wrapper `strix-ki`, der strix über LiteLLM auf
den lokalen `ki`-Router statt auf ein Cloud-LLM leitet (das Modell = ki-Profil
über die Umgebungsvariable STRIX_KI_PROFIL). SecSuite ruft den Wrapper headless
auf und streamt die Ausgabe in den Log.

strix greift Ziele **aktiv** an und braucht Docker (Sandbox-Image) sowie einen
laufenden `ki` mit dem gewählten Profil. Nur gegen eigene oder ausdrücklich
freigegebene Ziele einsetzen; die GUI setzt vorher das Autorisierungs-Gate.
"""
from __future__ import annotations

import os

from ..config import llm as _llm, paths as _paths

STRIX_DIR = _paths().get("strix_dir", "")
WRAPPER = f"{STRIX_DIR}/strix-ki" if STRIX_DIR else ""

MODES = ["quick", "standard", "deep"]

# Eigene Profilauswahl für strix (siehe config.py: llm.strix_profiles). strix
# braucht ein Profil mit großem Einzel-Kontext, nicht die ARTEX-Profile der
# Kopfleiste. Jeder Config-Eintrag: profile (Router-Name), label (Anzeige).
_PROFILES = [
    (str(p.get("profile", "")).strip(),
     str(p.get("label") or p.get("profile", "")).strip())
    for p in (_llm().get("strix_profiles") or [])
    if str(p.get("profile", "")).strip()
]
STRIX_PROFILES: list[tuple[str, str]] = _PROFILES
STRIX_PROFILE_ORDER: list[str] = [p for p, _ in _PROFILES]
STRIX_PROFILE_LABELS: dict[str, str] = {p: lab for p, lab in _PROFILES}
# Erstes Profil ist der Standard; leer = Wrapper entscheidet (STRIX_KI_PROFIL).
STRIX_DEFAULT_PROFILE: str = STRIX_PROFILE_ORDER[0] if STRIX_PROFILE_ORDER else ""


def available() -> bool:
    """strix in der GUI anbieten? Nur wenn der Wrapper existiert und ausführbar ist."""
    return bool(WRAPPER) and os.path.isfile(WRAPPER) and os.access(WRAPPER, os.X_OK)


def run_argv(target: str, mode: str, profile: str,
             max_turns: int = 0, non_interactive: bool = True) -> list[str]:
    """Baut den headless strix-Aufruf. Profil wird über `env` gesetzt, damit kein
    eigener Prozess-Environment-Durchgriff nötig ist (streamt über ProcRunner).
    Leeres Profil = STRIX_KI_PROFIL nicht setzen, der Wrapper nimmt seinen Default."""
    argv = ["env"]
    if profile:
        argv.append(f"STRIX_KI_PROFIL={profile}")
    argv += [WRAPPER, "-t", target, "-m", mode]
    if non_interactive:
        argv.append("-n")
    if max_turns and max_turns > 0:
        argv += ["--max-turns", str(int(max_turns))]
    return argv


def authz_text(target: str, profile: str, mode: str) -> str:
    return (
        "strix greift dieses Ziel aktiv an:\n\n"
        f"    {target}\n\n"
        f"Modell (ki-Profil): {profile or '(Wrapper-Standard)'}\nModus: {mode}\n\n"
        "Nur fortfahren, wenn du dieses System besitzt oder ausdrücklich zum Test "
        "autorisiert bist. Beim ersten Lauf lädt Docker das Sandbox-Image."
    )
