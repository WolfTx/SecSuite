"""Docker-Toolbox: ein reproduzierbares Pentest-Image, in dem die Tools laufen.

Jeder Tool-Lauf ist ephemer (`docker run --rm`) — kein liegenbleibender Container
(Regel „wer startet, stoppt auch"). Netz-Scans laufen mit `--network host` und
`NET_RAW/NET_ADMIN`, damit die Tools die echten Interfaces des Rechners sehen
(auch USB-Adapter) und Rohpakete senden dürfen.

Platzhalter im Tool-`command` werden vom Runner ersetzt; hier wird nur das
`docker run …`-Argv drumherum gebaut. Konventionen:
    /out   -> Ausgabeordner dieses Laufs (Host: outdir)
    /fw    -> Ordner der Firmware-Datei (nur lesbar), Datei als /fw/<basename>
"""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

# Timeouts, damit ein langsamer/wedged Docker-Daemon keine Aufrufe (und keinen
# UI-Thread) einfrieren kann (S1). META = reine Metadaten (images/ps),
# RUN = ein Container-Start (bash-Prüfung) braucht mehr Luft (Kaltstart).
DOCKER_T_META = 15
DOCKER_T_RUN = 60

IMAGE = "secsuite-toolbox:latest"
IMAGE_REPO = "secsuite-toolbox"
TOOLBOX_DIR = Path(__file__).resolve().parents[2] / "toolbox"
BUILD_SCRIPT = TOOLBOX_DIR / "build.sh"

# Sidecar-Images: eigenständige Images neben der Toolbox, von Upstream bezogen (docker pull).
# ZAP bringt die Scan-Skripte mit (im apt-Paket fehlen sie); EMBA ist ein eigener
# Firmware-Analyzer, der privilegiert und self-contained läuft (kein Docker-Socket).
ZAP_IMAGE = "ghcr.io/zaproxy/zaproxy:stable"
EMBA_IMAGE = "embeddedanalyzer/emba:latest"
# EMBA ist ein compose-Deployment: das Image trägt nur die Toolchain (/external),
# der eigentliche EMBA-Code wird als geklontes Repo nach /emba eingehängt.
EMBA_REPO = str(TOOLBOX_DIR / "emba-src")

# Xalgorix (xalgord/xalgorix): KI-Web-Pentest-Agent, eigenes privilegiertes Image, das
# self-contained läuft (Agent + alle Werkzeuge stecken im Image). GEPINNT — der Tag wird
# täglich neu vergeben, und das Selbst-Update wird im Lauf hart abgeschaltet (siehe
# xalgorix_backend). Für einen Versionssprung diesen Tag bewusst anheben; Digest im
# Protokoll (xalgorix-…-2026-12-26). Stand 26.12.2026: 4.6.253.
XALGORIX_IMAGE = "xalgord/xalgorix:4.6.253"

SIDECARS = [
    {"key": "zap", "image": ZAP_IMAGE, "label": "OWASP ZAP (Web-DAST)",
     "verify": ["zap-baseline.py", "-h"]},
    {"key": "emba", "image": EMBA_IMAGE, "label": "EMBA (Firmware-Gesamtanalyse)",
     "verify": ["emba", "-h"]},
    {"key": "xalgorix", "image": XALGORIX_IMAGE, "label": "Xalgorix (KI-Web-Pentest)",
     "verify": ["--version"]},
]


def docker_available() -> bool:
    return shutil.which("docker") is not None


def image_exists(image: str = IMAGE) -> bool:
    try:
        out = subprocess.check_output(["docker", "images", "-q", image], text=True,
                                      timeout=DOCKER_T_META)
        return bool(out.strip())
    except Exception:  # noqa: BLE001
        return False


def build_argv(context_dir: str, image: str = IMAGE) -> list[str]:
    return ["docker", "build", "-t", image, context_dir]


def run_argv(
    inner_cmd: list[str],
    outdir: str,
    *,
    firmware: str | None = None,
    net_host: bool = False,
    privileged: bool = False,
    image: str = IMAGE,
    extra_opts: list[str] | None = None,
) -> list[str]:
    """Vollständiges `docker run …`-Argv für einen Tool-Lauf.

    extra_opts: zusätzliche Flags direkt hinter `docker run` (z. B. `--privileged`
    für EMBA). Für Sidecar-Images wird zudem ein anderes `image` übergeben.
    """
    argv = ["docker", "run", "--rm", "-i"]
    if extra_opts:
        argv += list(extra_opts)
    if net_host:
        argv += ["--network", "host"]
    if privileged:
        argv += ["--cap-add", "NET_RAW", "--cap-add", "NET_ADMIN"]
    os.makedirs(outdir, exist_ok=True)
    argv += ["-v", f"{outdir}:/out"]
    # ZAP schreibt Berichte nur, wenn /zap/wrk gemountet ist: zap-baseline.py prüft das
    # hart, sobald -J/-r/-w/-x gesetzt sind, und bricht sonst ab, bevor es überhaupt
    # scannt („… /zap/wrk is not mounted"). Denselben Ausgabeordner zusätzlich dort
    # einhängen; die -J/-r-Pfade zeigen weiter auf /out (gleicher Host-Ordner), die
    # Vorbedingung ist damit erfüllt und der Bericht landet im Ausgabeordner.
    if image == ZAP_IMAGE:
        argv += ["-v", f"{outdir}:/zap/wrk"]
    if firmware:
        fdir = os.path.dirname(os.path.abspath(firmware))
        argv += ["-v", f"{fdir}:/fw:ro"]
    argv += [image]
    argv += inner_cmd
    return argv


def which_in_image(binary: str, image: str = IMAGE) -> bool:
    """Prüft, ob ein Binary in der Toolbox vorhanden ist."""
    if not image_exists(image):
        return False
    try:
        subprocess.check_output(
            ["docker", "run", "--rm", image, "bash", "-lc", f"command -v {binary}"],
            text=True, stderr=subprocess.DEVNULL, timeout=DOCKER_T_RUN,
        )
        return True
    except Exception:  # noqa: BLE001
        return False


def image_tags(repo: str = IMAGE_REPO) -> list[dict]:
    """Alle Stände des Images: [{'tag','size','created','id'}, …] (neueste zuerst)."""
    try:
        out = subprocess.check_output(
            ["docker", "images", repo, "--format", "{{.Tag}}\t{{.Size}}\t{{.CreatedSince}}\t{{.ID}}"],
            text=True, timeout=DOCKER_T_META)
    except Exception:  # noqa: BLE001
        return []
    rows = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) == 4:
            rows.append({"tag": parts[0], "size": parts[1], "created": parts[2], "id": parts[3]})
    return rows


def check_tools(binaries: list[str], image: str = IMAGE) -> tuple[list[str], list[str]]:
    """Ein Container-Lauf prüft alle Binaries. -> (vorhanden, fehlt)."""
    if not image_exists(image):
        return [], list(binaries)
    quoted = " ".join(shlex.quote(b) for b in binaries)
    script = (f'for t in {quoted}; do command -v "$t" >/dev/null 2>&1 '
              f'&& echo "OK $t" || echo "MISS $t"; done')
    try:
        out = subprocess.check_output(["docker", "run", "--rm", image, "bash", "-lc", script],
                                      text=True, timeout=DOCKER_T_RUN)
    except Exception:  # noqa: BLE001
        return [], list(binaries)
    present, missing = [], []
    for line in out.splitlines():
        if line.startswith("OK "):
            present.append(line[3:])
        elif line.startswith("MISS "):
            missing.append(line[5:])
    return present, missing


def build_script_argv(mode: str = "build") -> list[str]:
    """Argv für toolbox/build.sh im gewünschten Modus (build|update|refresh)."""
    return ["bash", str(BUILD_SCRIPT), mode]


# ---------------------------------------------------------------- Sidecars ----
def pull_argv(image: str) -> list[str]:
    """Argv zum Beziehen eines Sidecar-Images von Upstream."""
    return ["docker", "pull", image]


def sidecar_status() -> list[dict]:
    """Status aller Sidecar-Images: [{key,image,label,verify,present,size}, …]."""
    rows = []
    for sc in SIDECARS:
        present = image_exists(sc["image"])
        size = ""
        if present:
            try:
                size = subprocess.check_output(
                    ["docker", "images", sc["image"], "--format", "{{.Size}}"],
                    text=True, timeout=DOCKER_T_META).strip().splitlines()[0]
            except Exception:  # noqa: BLE001
                size = ""
        rows.append({**sc, "present": present, "size": size})
    return rows


def verify_sidecar(key: str) -> tuple[bool, str]:
    """Ruft im Sidecar-Image das verify-Kommando auf (z. B. `-h`). -> (ok, ausgabe)."""
    sc = next((s for s in SIDECARS if s["key"] == key), None)
    if sc is None:
        return False, f"unbekannter Sidecar: {key}"
    if not image_exists(sc["image"]):
        return False, f"Image fehlt: {sc['image']}"
    if key == "emba":
        # EMBA-Code kommt aus dem Repo-Mount; Hilfe über den entrypoint prüfen.
        if not os.path.isfile(os.path.join(EMBA_REPO, "emba")):
            return False, f"EMBA-Repo fehlt: {EMBA_REPO}"
        argv = ["docker", "run", "--rm", "-v", f"{EMBA_REPO}:/emba:ro",
                "--entrypoint", "/emba/emba", sc["image"], "-h"]
    elif key == "xalgorix":
        # Selbst-Update beim Verify unterbinden (sonst zöge das Binary ggf. eine neue
        # Version). Der Entrypoint reicht --version an das Binary durch.
        argv = ["docker", "run", "--rm", "-e", "XALGORIX_NO_AUTO_UPDATE=1",
                sc["image"], *sc["verify"]]
    else:
        argv = ["docker", "run", "--rm", sc["image"], *sc["verify"]]
    try:
        out = subprocess.run(argv, capture_output=True, text=True, timeout=120)
        ok = out.returncode == 0
        txt = (out.stdout or out.stderr or "").strip().splitlines()
        if key == "xalgorix":
            # Der Entrypoint druckt vor der Version einen Hinweisblock (einmalige
            # Dashboard-Zugangsdaten + Rahmenzeilen „===="). Die eigentliche Versionszeile
            # robust herausziehen: erste Zeile mit einer Versionsnummer (z. B. „v4.6.253"),
            # Rahmen-/Leerzeilen übersprungen — sonst zeigte der Verify-Knopf die „===="-Zeile.
            ver = next((ln.strip() for ln in txt
                        if re.search(r"\d+\.\d+", ln) and set(ln.strip()) - set("= ")), "")
            if ver:
                return ok, ver
        return ok, (txt[0] if txt else f"rc={out.returncode}")
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)
