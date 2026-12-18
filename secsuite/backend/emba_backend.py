"""EMBA (Firmware-Gesamtanalyse) — eigener Ausführungspfad, nicht der Standard-Runner.

EMBA ist ein compose-Deployment und passt nicht in `docker_backend.run_argv`:

  * Das Image (`embeddedanalyzer/emba`) trägt nur die Toolchain unter /external
    (ghidra, binwalk, cve-bin-tool, …). Der EMBA-Code selbst kommt aus dem
    geklonten Repo (`toolbox/emba-src`), eingehängt nach /emba:ro.
  * EMBA braucht --privileged, SYS_ADMIN, /dev/fuse und /dev (Pre-Checker mounten
    Dateisysteme) sowie das interne Flag `-i` (setzt IN_DOCKER=1 → EMBA läuft direkt
    statt sich selbst per docker-compose erneut zu starten).
  * Firmware -> /firmware:ro, Log -> /logs. EMBA stellt am Ende via
    restore_permissions die Rechte auf $USER zurück (kein root-Müll im Ausgabeordner).

CVE-Abgleich (Module F17/F20) braucht den NVD-Feed unter
`toolbox/emba-src/external/nvd-json-data-feeds`; der ist im Image NICHT enthalten
und wird erst im echten Firmware-Testlauf (Phase 3) befüllt. Ohne ihn läuft die
statische Analyse vollständig, nur der CVE-Abgleich bleibt leer.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import time

from .docker_backend import EMBA_IMAGE as IMAGE
from .docker_backend import EMBA_REPO as REPO

# Statisches Profil ist der Standard: vollständige statische Analyse + HTML-Report +
# Abschluss-Aggregator, OHNE Usermode-Emulation (S115) und OHNE Cracking (S109) —
# die beiden Deadlock-Quellen. Läuft in ~25 min durch (real erprobt 18.12.2026).
STATIC_PROFILE = "./scan-profiles/secsuite-static.emba"
CRACK_PROFILE = "./scan-profiles/secsuite-static-crack.emba"  # wie STATIC, aber S109 an
DEFAULT_PROFILE = STATIC_PROFILE

# Wall-Clock-Obergrenze für EINEN EMBA-Lauf (Minuten). EMBA kann in der Usermode-
# Emulation (S115) oder beim Passwort-Cracking (S109) hängen bleiben und dann ohne
# Fortschritt endlos weiterlaufen (real erlebt 18.12.2026). Nach diesem Limit stoppt
# der Runner den Container hart, gibt die Log-Rechte zurück und meldet „abgebrochen".
# Die statische Analyse ist da längst fertig. 0 = kein Limit.
DEFAULT_TIMEOUT_MIN = 75

# Auswahl in der GUI (Reihenfolge = Reihenfolge im Dropdown). Statisch zuerst/Default.
# Hinweis: default-scan bringt QEMULATION (S115) UND Cracking (S109) mit und kann
# darum lange hängen — nur bewusst wählen.
PROFILES = [
    (STATIC_PROFILE, "Statisch (schnell, vollständig)"),
    (CRACK_PROFILE, "Statisch + Passwort-Cracking (John)"),
    ("./scan-profiles/quick-sbom.emba", "Schnell (SBOM)"),
    ("./scan-profiles/default-scan.emba", "Standard (mit Emulation + Cracking, langsam)"),
    ("./scan-profiles/default-scan-long.emba", "Gründlich (sehr langsam)"),
]

# Containername: EINDEUTIG je Lauf (Prefix + Zeitstempel). So blockiert ein
# hängengebliebener alter Container NIE den nächsten Start (S5, real erlebt
# 18.12.2026: ein wedged Container unter festem Namen erzwang einen Daemon-Neustart).
CONTAINER_PREFIX = "secsuite-emba"
CONTAINER_NAME = CONTAINER_PREFIX   # Rückwärtskompatibilität für Default-Argumente


def unique_container_name() -> str:
    """Eindeutiger Containername für genau einen EMBA-Lauf."""
    return f"{CONTAINER_PREFIX}-{int(time.time())}"

# CVE-/EPSS-Feeds im Repo (per EMBA-Installer-Logik geklont). Werden — wie in der
# docker-compose — in das /external des Images gemountet, ohne die Toolchain zu
# verdecken (Unterpfad-Mount). Fehlt ein Feed, läuft EMBA ohne diesen Abgleich.
_FEEDS = ["nvd-json-data-feeds", "EPSS-data"]


def feed_status() -> list[dict]:
    rows = []
    for name in _FEEDS:
        path = os.path.join(REPO, "external", name)
        rows.append({"name": name, "path": path, "present": os.path.isdir(path)})
    return rows


def available() -> tuple[bool, str]:
    if shutil.which("docker") is None:
        return False, "docker fehlt"
    try:
        has_img = bool(subprocess.check_output(
            ["docker", "images", "-q", IMAGE], text=True, timeout=15).strip())
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)
    if not has_img:
        return False, f"Image fehlt: {IMAGE}"
    if not os.path.isfile(os.path.join(REPO, "emba")):
        return False, f"EMBA-Repo fehlt: {REPO}"
    return True, "bereit"


def run_argv(firmware: str, outdir: str, profile: str = DEFAULT_PROFILE,
             name: str | None = None, jtr_timeout_s: int | None = None) -> list[str]:
    """Vollständiges `docker run …`-Argv für einen EMBA-Lauf (compose-äquivalent).

    jtr_timeout_s: Zeitbudget für das John-the-Ripper-Modul (S109) in Sekunden.
    Wird als `JTR_TIMEOUT` in den Container gereicht (das S109-Modul ist dafür
    gepatcht). Nur bei einem Cracking-Profil wirksam; None/<=0 lässt EMBAs Default.
    """
    fw = os.path.abspath(firmware)
    fwdir = os.path.dirname(fw)
    logs = os.path.join(outdir, "emba")
    os.makedirs(logs, exist_ok=True)
    argv = ["docker", "run", "--rm", "-i"]
    if name:
        argv += ["--name", name]
    argv += [
        "--privileged",
        "--cap-add", "SYS_ADMIN",
        "--device", "/dev/fuse:/dev/fuse:rwm",
        "-v", "/dev:/dev",
        "-v", f"{REPO}:/emba:ro",
        "-v", f"{fwdir}:/firmware:ro",
        "-v", f"{logs}:/logs",
        "-v", "/etc/localtime:/etc/localtime:ro",
    ]
    # CVE-/EPSS-Feeds einhängen, falls vorhanden (sonst läuft EMBA ohne CVE-Abgleich).
    for feed in feed_status():
        if feed["present"]:
            argv += ["-v", f"{feed['path']}:/external/{feed['name']}:ro"]
    argv += [
        "-e", f"USER={os.environ.get('USER', 'root')}",
        "-e", "CONTAINER_NUMBER=1",
    ]
    if jtr_timeout_s and jtr_timeout_s > 0:
        argv += ["-e", f"JTR_TIMEOUT={int(jtr_timeout_s)}"]
    argv += [
        "--workdir", "/emba",
        "--entrypoint", "/emba/emba",
        IMAGE,
        "-i",                       # intern: IN_DOCKER=1
        "-F",                       # FORCE (nicht-interaktiv, Vorprüfungen erzwingen)
        "-f", f"/firmware/{os.path.basename(fw)}",
        "-l", "/logs",
        "-p", profile,
    ]
    return argv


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
    """Reste entfernen: gezielt ``name`` oder ALLE mit dem Prefix.

    Best effort mit Timeout — ein wedged Daemon darf den Start nicht blockieren (S5).
    """
    for n in ([name] if name else _prefixed_containers()):
        try:
            subprocess.run(["docker", "rm", "-f", n],
                           capture_output=True, text=True, timeout=20)
        except Exception:  # noqa: BLE001
            pass


def stop(name: str = CONTAINER_NAME) -> None:
    """Laufenden EMBA-Container stoppen (Abbruch), mit Timeout + kill-Fallback.

    ``docker stop`` kann bei privilegierten Containern lange hängen; der Timeout
    verhindert, dass der Aufrufer blockiert (S1/S5).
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
    """Logs nach dem Lauf dem Host-Benutzer zurückgeben.

    EMBA läuft als root im Container und stellt die Rechte nur bei NORMALEM Ende
    selbst zurück (restore_permissions). Nach einem Abbruch bleiben sie root-owned —
    darum hier immer ein chown über einen Root-Container (kein Host-sudo nötig).
    """
    logs = os.path.join(outdir, "emba")
    if not os.path.isdir(logs):
        return True, "kein emba-Log"
    uid, gid = os.getuid(), os.getgid()
    try:
        r = subprocess.run(
            ["docker", "run", "--rm", "-v", f"{outdir}:/out", "--entrypoint", "chown",
             IMAGE, "-R", f"{uid}:{gid}", "/out/emba"],
            capture_output=True, text=True, timeout=180)
        return r.returncode == 0, (r.stderr.strip() or "Rechte zurückgegeben")
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def verify() -> tuple[bool, str]:
    """EMBA-Hilfe über den Repo-Mount aufrufen — prüft Image + Repo + entrypoint."""
    ok, msg = available()
    if not ok:
        return False, msg
    argv = ["docker", "run", "--rm", "-v", f"{REPO}:/emba:ro",
            "--entrypoint", "/emba/emba", IMAGE, "-h"]
    try:
        out = subprocess.run(argv, capture_output=True, text=True, timeout=120)
        txt = (out.stdout or out.stderr or "").strip().splitlines()
        head = next((ln for ln in txt if ln.strip()), f"rc={out.returncode}")
        return out.returncode == 0, head
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)
