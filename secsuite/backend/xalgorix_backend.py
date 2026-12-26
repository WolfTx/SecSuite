"""Xalgorix (KI-Web-Pentest) als eigener Docker-Lauf — privilegiert wie EMBA, aber
agentisch wie strix: der Agent läuft IM Container und spricht den lokalen ki-Router an.

Xalgorix (xalgord/xalgorix, Apache-2.0) ist ein Go-Standalone, keine Bibliothek. Ein
LLM-Agent fährt eine 22-Phasen-Methodik gegen Web-Apps/APIs; ein **separater Verifier**
(Phase 20) belegt jeden Fund, bevor er gemeldet wird. Darum als gepinntes Image
angesteuert und zeilenweise über ProcRunner gestreamt. Nur gegen eigene oder ausdrücklich
freigegebene Ziele; die GUI setzt vorher das Autorisierungs-Gate (xalgorix greift real an).

Betrieb auf strix-halo (Entscheidungen, siehe Protokoll xalgorix-…-2026-12-26):

  * **LLM = lokaler ki-Router.** xalgorix liest `XALGORIX_API_BASE`; wir zeigen auf den
    OpenAI-kompatiblen ki-Router (`http://127.0.0.1:<port>/v1`) mit Dummy-Key. Kein zweites
    Modell-Runtime — die Ein-Modell-Regel bleibt gewahrt (wie strix). `XALGORIX_LLM` trägt
    das gewählte ki-Profil (`openai/<profil>`), das vorab geladen wird.
  * **`--network host`.** Der Agent läuft im Container und braucht den ki-Router des Hosts
    unter 127.0.0.1:<port>; mit Host-Netz ist er erreichbar, ohne die ki-Bindung in
    local-AI anzufassen (wie die NET-Scans der Toolbox). Lokale Ziele brauchen zusätzlich
    `allow_local` (xalgorix verweigert sonst private/Loopback-Ziele).
  * **Selbst-Update hart aus.** xalgorix aktualisiert und re-startet beim Start sein eigenes
    Binary (`autoUpdate`). `XALGORIX_NO_AUTO_UPDATE=1` schaltet das ab; Updates laufen nur
    über den gepinnten Image-Tag (Regel „Updates nur mit Freigabe und Rückweg").
  * **Volle Methodik inkl. Verifier.** `XALGORIX_CHECKLIST=full` (die 22 Phasen), keine
    Begrenzungs-Limits gesetzt. Blind-Vuln-Prüfung (Out-of-band) ist standardmäßig an
    (öffentlicher Interactsh — zielbezogene Callbacks gehen an einen Dritt-Server).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import time

from ..config import llm as _llm
from .docker_backend import XALGORIX_IMAGE as IMAGE

# Optionaler Entrypoint-Override. Leer = Image-Default (das Binary bekommt die Argumente
# direkt). Wird nur gesetzt, falls die Prüfung am echten Image zeigt, dass der Default-
# Entrypoint `--target`/`--version` NICHT durchreicht (dann z. B. "xalgorix").
ENTRYPOINT = ""

# ki-Profile für xalgorix (eigene Auswahl wie bei strix). Der Agent fährt den Router
# seriell mit viel Tool-Calling und großem Kontext — es braucht ein Profil mit großem
# Einzel-Kontext, nicht die auf viele Slots geteilten ARTEX-Profile. Config:
# llm.xalgorix_profiles = [{profile, label}]. Leer = im Dialog nur „(Standard)".
_PROFILES = [
    (str(p.get("profile", "")).strip(),
     str(p.get("label") or p.get("profile", "")).strip())
    for p in (_llm().get("xalgorix_profiles") or [])
    if str(p.get("profile", "")).strip()
]
XALGORIX_PROFILES: list[tuple[str, str]] = _PROFILES
XALGORIX_PROFILE_ORDER: list[str] = [p for p, _ in _PROFILES]
XALGORIX_PROFILE_LABELS: dict[str, str] = {p: lab for p, lab in _PROFILES}
XALGORIX_DEFAULT_PROFILE: str = XALGORIX_PROFILE_ORDER[0] if XALGORIX_PROFILE_ORDER else ""

# Containername: EINDEUTIG je Lauf (Prefix + Zeitstempel), damit ein hängengebliebener
# alter Container nie den nächsten Start blockiert (wie bei EMBA).
CONTAINER_PREFIX = "secsuite-xalgorix"


def _ki_port() -> int:
    """Port des lokalen ki-Routers aus der Config (Default 8090)."""
    try:
        return int(_llm().get("port", 8090) or 8090)
    except (TypeError, ValueError):
        return 8090


def unique_container_name() -> str:
    """Eindeutiger Containername für genau einen xalgorix-Lauf."""
    return f"{CONTAINER_PREFIX}-{int(time.time())}"


def available() -> tuple[bool, str]:
    """xalgorix in der GUI anbieten? Nur wenn docker da ist und das Image vorliegt."""
    if shutil.which("docker") is None:
        return False, "docker fehlt"
    try:
        has_img = bool(subprocess.check_output(
            ["docker", "images", "-q", IMAGE], text=True, timeout=15).strip())
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)
    if not has_img:
        return False, f"Image fehlt: {IMAGE}"
    return True, "bereit"


def run_argv(target: str, outdir: str, profile: str, *,
             name: str | None = None,
             oob: bool = True,
             interactsh_server: str = "",
             allow_local: bool = False,
             timeout_s: int = 600) -> list[str]:
    """Vollständiges ``docker run …``-Argv für EINEN vollständigen xalgorix-Scan.

    Der Scan fährt die volle 22-Phasen-Methodik inkl. des separaten Verifiers (Phase 20);
    es gibt dafür keinen eigenen Schalter. ``oob`` steuert die Blind-Vuln-Verifizierung
    (Out-of-band): True + leerer ``interactsh_server`` = öffentlicher Interactsh.
    ``allow_local`` erlaubt private/lokale Ziele (für Testcontainer); Standard aus.
    """
    data = os.path.join(outdir, "xalgorix")
    os.makedirs(data, exist_ok=True)
    port = _ki_port()
    prof = profile or "default"
    argv = ["docker", "run", "--rm", "-i"]
    if name:
        argv += ["--name", name]
    # Privilegiert (xalgorix startet echte Werkzeuge) + Host-Netz (ki-Router + Zielzugriff).
    argv += ["--privileged", "--network", "host"]
    argv += ["-v", f"{data}:/data"]
    argv += [
        # --- Selbst-Update hart aus (Regel: Updates nur mit Freigabe/Rückweg) ---
        "-e", "XALGORIX_NO_AUTO_UPDATE=1",
        # --- LLM auf den lokalen ki-Router (OpenAI-kompatibel) ---
        "-e", f"XALGORIX_LLM=openai/{prof}",
        "-e", f"XALGORIX_API_BASE=http://127.0.0.1:{port}/v1",
        "-e", "XALGORIX_API_KEY=local",        # Dummy: der lokale Router braucht keinen Key
        "-e", f"XALGORIX_LLM_TIMEOUT_SECONDS={max(600, int(timeout_s))}",
        # --- volle Methodik inkl. Verifier (Phase 20), Ausgabe nach /data ---
        "-e", "XALGORIX_CHECKLIST=full",
        "-e", "XALGORIX_DATA_DIR=/data",
    ]
    # Blind-Vuln-Verifizierung (Out-of-band)
    if not oob:
        argv += ["-e", "XALGORIX_OOB_DISABLE=1"]
    elif interactsh_server:
        argv += ["-e", f"XALGORIX_INTERACTSH_SERVER={interactsh_server}"]
    if allow_local:
        argv += ["-e", "XALGORIX_ALLOW_LOCAL_TARGETS=true"]
    if ENTRYPOINT:
        argv += ["--entrypoint", ENTRYPOINT]
    argv += [IMAGE, "--target", target]
    return argv


def authz_text(target: str, profile: str, oob: bool = True) -> str:
    oob_line = ("Blind-Vuln-Prüfung über den öffentlichen Interactsh ist an "
                "(zielbezogene Callbacks gehen an einen Dritt-Server)."
                if oob else
                "Blind-Vuln-Prüfung (OOB) ist aus — keine Callbacks an einen Dritt-Server.")
    return (
        "Xalgorix greift dieses Ziel aktiv an (echte Angriffe, 22-Phasen-Methodik "
        "inkl. Verifier):\n\n"
        f"    {target}\n\n"
        f"Modell (ki-Profil): {profile or '(Standard)'}\n"
        f"Container: privilegiert, Host-Netz. {oob_line}\n\n"
        "Nur fortfahren, wenn du dieses System besitzt oder ausdrücklich zum Test "
        "autorisiert bist."
    )


# ------------------------------------------------------------- Cleanup/Abbruch ----
def _prefixed_containers() -> list[str]:
    """Alle (auch gestoppten) Container mit unserem Prefix — best effort, mit Timeout."""
    try:
        r = subprocess.run(
            ["docker", "ps", "-a", "--filter", f"name={CONTAINER_PREFIX}",
             "--format", "{{.Names}}"],
            capture_output=True, text=True, timeout=15)
        return [n for n in r.stdout.split() if n.startswith(CONTAINER_PREFIX)]
    except Exception:  # noqa: BLE001
        return []


def remove_stale(name: str | None = None) -> None:
    """Reste entfernen: gezielt ``name`` oder ALLE mit dem Prefix. Best effort, mit Timeout."""
    for n in ([name] if name else _prefixed_containers()):
        try:
            subprocess.run(["docker", "rm", "-f", n],
                           capture_output=True, text=True, timeout=20)
        except Exception:  # noqa: BLE001
            pass


def stop(name: str) -> None:
    """Laufenden xalgorix-Container stoppen (Abbruch), mit Timeout + kill-Fallback.

    ``docker stop`` kann bei privilegierten Containern lange hängen; der Timeout
    verhindert, dass der Aufrufer blockiert.
    """
    try:
        subprocess.run(["docker", "stop", "-t", "8", name],
                       capture_output=True, text=True, timeout=30)
    except Exception:  # noqa: BLE001
        try:
            subprocess.run(["docker", "kill", name],
                           capture_output=True, text=True, timeout=15)
        except Exception:  # noqa: BLE001
            pass


def restore_ownership(outdir: str) -> tuple[bool, str]:
    """Ausgabe (/data) nach dem Lauf dem Host-Benutzer zurückgeben.

    xalgorix läuft als root im Container; nach einem Abbruch bleiben die Dateien
    root-owned. Darum ein chown über einen Root-Container (kein Host-sudo nötig).
    """
    data = os.path.join(outdir, "xalgorix")
    if not os.path.isdir(data):
        return True, "kein xalgorix-Ausgabeordner"
    uid, gid = os.getuid(), os.getgid()
    try:
        r = subprocess.run(
            ["docker", "run", "--rm", "-v", f"{outdir}:/out", "--entrypoint", "chown",
             IMAGE, "-R", f"{uid}:{gid}", "/out/xalgorix"],
            capture_output=True, text=True, timeout=180)
        return r.returncode == 0, (r.stderr.strip() or "Rechte zurückgegeben")
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)
