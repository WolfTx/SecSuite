"""ARTEX-Stack steuern (ARTEX ist ein separates Projekt; Pfad aus `paths.artex_dir`).

Start/Stop laufen über ein Hilfsskript (scripts/artex_ctl.sh), das die Reihenfolge
kapselt: compose up, ki-proxy, Host-socat, ufw-Regel — und beim Stop den Rückweg.
So bleibt die GUI schlank und der Weg nachvollziehbar.

Modellwechsel für ARTEX: setzt das aktive LLM-Profil in der ARTEX-DB (is_default)
und startet den Panel-Container neu, damit ARTEX das Profil sauber übernimmt
(reapplyActiveProfile beim Boot). Welcher Auswahl-Schlüssel auf welchen ARTEX-
Profilnamen zeigt, kommt aus `[llm].models[*].artex_profile` der Config.
"""
from __future__ import annotations

import os
import subprocess
import webbrowser
from urllib.parse import urlparse

from ..config import paths as _paths

ARTEX_DIR = _paths().get("artex_dir", "")
PANEL_URL = "http://127.0.0.1:8787"
PANEL_TASKS_URL = PANEL_URL + "/function/tasks/"   # trailingSlash (statischer Export)
PANEL_CONTAINER = "artex-artex-1"
PG_CONTAINER = "artex-postgres-1"
_HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CTL = os.path.join(_HERE, "scripts", "artex_ctl.sh")

# Suite-Modellschlüssel -> Name des LLM-Profils in der ARTEX-DB. Kommt aus der Config:
# [[llm.models]] mit optionalem `artex_profile`. Fehlt es, bleibt das Modell hier leer
# (Modellwechsel in ARTEX dann nicht möglich, Rest funktioniert).
from ..config import llm as _llm  # noqa: E402
ARTEX_PROFILE_NAME = {
    m["key"]: m["artex_profile"]
    for m in _llm().get("models", []) if m.get("artex_profile")
}


def _ctl_env() -> dict:
    """Umgebung für artex_ctl.sh: externe Pfade (nicht im Repo) hineinreichen."""
    env = dict(os.environ)
    env["SECSUITE_ARTEX_DIR"] = ARTEX_DIR
    env["SECSUITE_KI_DIR"] = _paths().get("ki_dir", "")
    return env


def _container_running(name: str) -> bool:
    try:
        out = subprocess.check_output(
            ["docker", "ps", "--filter", f"name=^{name}$", "--format", "{{.Names}}"],
            text=True, timeout=10)
        return name in out.split()
    except Exception:  # noqa: BLE001
        return False


def artex_running() -> bool:
    return _container_running(PANEL_CONTAINER)


def start() -> tuple[bool, str]:
    try:
        r = subprocess.run(["bash", CTL, "up"], text=True, capture_output=True,
                            timeout=300, env=_ctl_env())
        return artex_running(), (r.stdout + r.stderr).strip()
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def stop() -> tuple[bool, str]:
    try:
        r = subprocess.run(["bash", CTL, "down"], text=True, capture_output=True,
                            timeout=180, env=_ctl_env())
        return (not artex_running()), (r.stdout + r.stderr).strip()
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def open_panel() -> None:
    webbrowser.open(PANEL_URL)


def open_tasks_page() -> None:
    """ARTEX-Task-Übersicht öffnen (dort 'New task' → Auftrag einfügen → Scope → Start)."""
    webbrowser.open(PANEL_TASKS_URL)


def _host(url: str) -> str:
    u = url if "://" in url else "https://" + url
    return urlparse(u).hostname or url


def web_task_goal(urls: list[str]) -> str:
    """Fertiger ARTEX-Auftragstext für einen autorisierten Web-Pentest der URL(s).

    ARTEX legt Tasks nur über die angemeldete Oberfläche an (JWT-Login); die Suite
    liefert daher den Auftragstext zum Einfügen, statt ihn per API zu erzeugen.
    """
    joined = "\n".join(f"  - {u}" for u in urls)
    hosts = ", ".join(sorted({_host(u) for u in urls}))
    return (
        "Autorisierter Web-Penetrationstest (Freigabe durch den Betreiber liegt vor).\n"
        f"Ziel(e):\n{joined}\n"
        f"Scope: ausschließlich {hosts} — keine weiteren Domains, keine Subdomains "
        "ohne ausdrückliche Freigabe.\n"
        "Auftrag: Anwendung erkunden und belegbare Schwachstellen nach OWASP finden "
        "(Injection, Auth-/Session-Fehler, kaputte Zugriffskontrolle, Fehlkonfiguration, "
        "sensible Daten, bekannte CVEs). KEINE destruktiven Tests, kein Denial-of-Service. "
        "Jeden Befund mit Nachweis (Request/Response) belegen."
    )


def _psql(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "exec", "-i", PG_CONTAINER,
                           "psql", "-U", "artex", "-d", "artex", *args],
                          text=True, capture_output=True, timeout=30)


def set_active_model(model_key: str) -> tuple[bool, str]:
    """Bestes Bemühen: aktives ARTEX-Profil umstellen und Panel neu starten."""
    name = ARTEX_PROFILE_NAME.get(model_key)
    if not name:
        return False, f"Für '{model_key}' ist kein ARTEX-Profil hinterlegt."
    if not _container_running(PG_CONTAINER):
        return False, "ARTEX-Postgres läuft nicht — ARTEX zuerst starten."
    try:
        # Profil muss existieren, sonst bliebe die DB ohne Default-Profil.
        chk = _psql("-tAc", f"SELECT count(*) FROM llm_profiles WHERE name = '{name}';")
        if chk.returncode != 0:
            return False, (chk.stdout + chk.stderr).strip()
        if chk.stdout.strip() != "1":
            return False, f"ARTEX-Profil '{name}' nicht in der DB."
        # Zwei Schritte: erst ALLE aus, dann das gewählte an. Ein einzelnes
        # UPDATE über beide Zeilen verletzt transient den Unique-Constraint
        # uq_llm_one_default (nur eine Zeile darf is_default=true sein).
        sql = ("UPDATE llm_profiles SET is_default = false WHERE is_default; "
               f"UPDATE llm_profiles SET is_default = true WHERE name = '{name}';")
        r = _psql("-c", sql)
        if r.returncode != 0:
            return False, (r.stdout + r.stderr).strip()
        if artex_running():
            subprocess.run(["docker", "restart", PANEL_CONTAINER],
                           text=True, capture_output=True, timeout=60)
        return True, f"ARTEX-Profil aktiv: {name}"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)
