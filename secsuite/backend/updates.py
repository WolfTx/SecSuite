"""Update-Prüfung der eingebauten Frameworks — ohne Qt, best effort, mit Timeouts.

Vergleicht den installierten Stand mit dem jeweils neuesten:

  * SecSuite selbst      — git (dieses Repo): HEAD vs. Upstream-Branch
  * EMBA                 — gepinnter Klon (toolbox/emba-src): HEAD vs. Upstream-HEAD
  * Toolbox-Image        — lokaler Bau (datierte Tags): Alter des :latest
  * Sidecars (ZAP, EMBA) — Docker-Image: lokaler Digest vs. Registry-Digest
  * Python-Pakete        — pip list --outdated (nur unsere Pakete)
  * ARTEX                — git (optional, falls paths.artex_dir gesetzt)
  * ki / gufo / strix    — nur Anzeige: in local-AI verwaltet (kein Update von hier)

`check_all()` liefert strukturierte Status-Zeilen (für GUI und CLI). Das ANWENDEN
eines Updates macht `setup/update.sh apply <key>` (gestreamt) — nie automatisch.
Jede Prüfung ist gekapselt und wirft nie; Netz-/Docker-Aufrufe haben ein Zeitlimit.
"""
from __future__ import annotations

import json
import os
import subprocess

from .. import config
from .docker_backend import EMBA_IMAGE, EMBA_REPO, IMAGE_REPO, XALGORIX_IMAGE, ZAP_IMAGE

ROOT = str(config.ROOT)
UPDATE_SCRIPT = os.path.join(ROOT, "setup", "update.sh")

# Status-Werte (für das i18n-Mapping in der GUI): current | behind | unknown | missing
CURRENT, BEHIND, UNKNOWN, MISSING = "current", "behind", "unknown", "missing"

_NET_T = 60          # git fetch / ls-remote
_DOCKER_T = 40       # docker manifest/imagetools
_META_T = 15         # schnelle lokale Abfragen


def _run(argv, timeout, cwd=None):
    """(rc, stdout, stderr) — wirft nie; rc=-1 bei Timeout/Fehler."""
    try:
        r = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or ""), (r.stderr or "")
    except Exception as exc:  # noqa: BLE001
        return -1, "", str(exc)


def _venv_python() -> str:
    p = os.path.join(ROOT, ".venv", "bin", "python")
    return p if os.path.isfile(p) else ""


# ------------------------------------------------------------------ git-Helfer ----
def _is_git(d: str) -> bool:
    return bool(d) and os.path.isdir(os.path.join(d, ".git"))


def _short(d: str, ref: str = "HEAD") -> str:
    rc, out, _ = _run(["git", "-C", d, "rev-parse", "--short", ref], _META_T)
    return out.strip() if rc == 0 else ""


def _git_behind(d: str, fetch: bool) -> dict:
    """Installiert vs. Tracking-/Upstream-Branch. fetch=True holt vorher (Netz)."""
    installed = _short(d)
    if fetch:
        _run(["git", "-C", d, "fetch", "--quiet", "--all"], _NET_T)
    # Upstream bestimmen: Tracking-Branch, sonst origin/HEAD, sonst origin/main.
    up = ""
    for cand in ("@{u}", "origin/HEAD", "origin/main", "origin/master"):
        rc, out, _ = _run(["git", "-C", d, "rev-parse", "--short", cand], _META_T)
        if rc == 0 and out.strip():
            up = cand
            break
    if not up:
        return {"installed": installed, "available": "", "state": UNKNOWN}
    avail = _short(d, up)
    rc, out, _ = _run(["git", "-C", d, "rev-list", "--count", f"HEAD..{up}"], _META_T)
    behind = int(out.strip()) if (rc == 0 and out.strip().isdigit()) else None
    if behind is None:
        state = CURRENT if installed and installed == avail else UNKNOWN
    else:
        state = BEHIND if behind > 0 else CURRENT
    return {"installed": installed, "available": avail, "state": state,
            "behind": behind}


# --------------------------------------------------------------- docker-Helfer ----
def _local_digest(ref: str) -> str:
    rc, out, _ = _run(["docker", "image", "inspect", "--format",
                       "{{index .RepoDigests 0}}", ref], _META_T)
    s = out.strip()
    return s.split("@", 1)[1] if (rc == 0 and "@" in s) else ""


def _remote_digest(ref: str) -> str:
    """Registry-Digest des Tags über buildx imagetools (Netz). "" wenn nicht ermittelbar."""
    rc, out, _ = _run(["docker", "buildx", "imagetools", "inspect", ref], _DOCKER_T)
    if rc != 0:
        return ""
    for line in out.splitlines():
        s = line.strip()
        if s.lower().startswith("digest:"):
            return s.split(":", 1)[1].strip()
    return ""


def _image_present(ref: str) -> bool:
    rc, _o, _e = _run(["docker", "image", "inspect", ref], _META_T)
    return rc == 0


def _docker_available() -> bool:
    rc, _o, _e = _run(["docker", "version", "--format", "{{.Server.Version}}"], _META_T)
    return rc == 0


# ------------------------------------------------------------------- Prüfungen ----
def _check_git_self(net: bool) -> dict:
    d = ROOT
    base = {"key": "secsuite", "label": "SecSuite", "external": False,
            "action": "git", "note": ""}
    if not _is_git(d):
        return {**base, "installed": config.__dict__.get("", ""), "available": "",
                "state": UNKNOWN, "note": "kein git-Repo"}
    return {**base, **_git_behind(d, net)}


def _check_emba(net: bool) -> dict:
    d = EMBA_REPO
    base = {"key": "emba", "label": "EMBA (Klon, gepinnt)", "external": False,
            "action": "emba",
            "note": "gepinnt — ein Versionssprung ist bewusst: EMBA_PIN in setup/emba.sh anheben."}
    if not _is_git(d):
        return {**base, "installed": "", "available": "", "state": MISSING,
                "note": "nicht geklont — über den Installer bereitstellen."}
    installed = _short(d)
    avail = ""
    if net:
        rc, out, _ = _run(["git", "-C", d, "ls-remote", "origin", "HEAD"], _NET_T)
        if rc == 0 and out.strip():
            avail = out.split()[0][:len(installed) or 7]
    if not avail:
        return {**base, "installed": installed, "available": "", "state": UNKNOWN}
    state = CURRENT if installed and installed == avail else BEHIND
    return {**base, "installed": installed, "available": avail, "state": state}


def _check_toolbox() -> dict:
    base = {"key": "toolbox", "label": "Toolbox-Image", "external": False,
            "action": "toolbox", "note": "lokal gebaut — Alter prüfen, bei Bedarf neu bauen."}
    if not _docker_available():
        return {**base, "installed": "", "available": "", "state": UNKNOWN,
                "note": "docker nicht erreichbar"}
    if not _image_present(f"{IMAGE_REPO}:latest"):
        return {**base, "installed": "", "available": "", "state": MISSING,
                "note": "kein Toolbox-Image — über den Installer bauen."}
    rc, out, _ = _run(["docker", "image", "inspect", "--format",
                       "{{.Created}}", f"{IMAGE_REPO}:latest"], _META_T)
    created = out.strip()[:10] if rc == 0 else ""
    # Kein echter Upstream (lokaler Bau): Stand = Baudatum, Zustand = unbekannt
    # (Refresh/Update entscheidet der Mensch). "behind" nur, wenn älter als 30 Tage.
    state = UNKNOWN
    note = base["note"]
    try:
        from datetime import datetime, timezone
        c = out.strip().split(".")[0].replace("Z", "")
        dt = datetime.fromisoformat(c)
        age = (datetime.now(timezone.utc).replace(tzinfo=None) - dt.replace(tzinfo=None)).days
        if age >= 30:
            state = BEHIND
            note = f"{age} Tage alt — ein Refresh/Update wird empfohlen."
        else:
            state = CURRENT
            note = f"{age} Tage alt."
    except Exception:  # noqa: BLE001
        pass
    return {**base, "installed": created, "available": "", "state": state, "note": note}


def _check_image(key: str, label: str, ref: str, net: bool) -> dict:
    base = {"key": key, "label": label, "external": False, "action": key, "note": ""}
    if not _docker_available():
        return {**base, "installed": "", "available": "", "state": UNKNOWN,
                "note": "docker nicht erreichbar"}
    if not _image_present(ref):
        return {**base, "installed": "", "available": "", "state": MISSING,
                "note": "Image fehlt — über den Installer ziehen."}
    local = _local_digest(ref)
    if not net:
        return {**base, "installed": local[:19], "available": "", "state": UNKNOWN}
    remote = _remote_digest(ref)
    if not local or not remote:
        return {**base, "installed": local[:19], "available": remote[:19],
                "state": UNKNOWN, "note": "Digest nicht vergleichbar (buildx nötig)."}
    state = CURRENT if local == remote else BEHIND
    return {**base, "installed": local[:19], "available": remote[:19], "state": state}


_PY_PKGS = ("PySide6", "requests", "PyYAML")


def _check_pydeps(net: bool) -> dict:
    base = {"key": "pydeps", "label": "Python-Pakete (.venv)", "external": False,
            "action": "pydeps", "note": ""}
    py = _venv_python()
    if not py:
        return {**base, "installed": "", "available": "", "state": MISSING,
                "note": ".venv fehlt — über den Installer anlegen."}
    if not net:
        return {**base, "installed": "ok", "available": "", "state": UNKNOWN}
    rc, out, _ = _run([py, "-m", "pip", "list", "--outdated", "--format", "json"], _NET_T)
    if rc != 0:
        return {**base, "installed": "ok", "available": "", "state": UNKNOWN}
    try:
        outdated = {p["name"].lower(): p for p in json.loads(out or "[]")}
    except Exception:  # noqa: BLE001
        return {**base, "installed": "ok", "available": "", "state": UNKNOWN}
    ours = [p for p in _PY_PKGS if p.lower() in outdated]
    if not ours:
        return {**base, "installed": "ok", "available": "", "state": CURRENT}
    names = ", ".join(f"{p}→{outdated[p.lower()]['latest_version']}" for p in ours)
    return {**base, "installed": "veraltet", "available": names, "state": BEHIND,
            "note": names}


def _check_external_git(key: str, label: str, d: str) -> dict | None:
    """ki/gufo/strix: nur Anzeige (in local-AI verwaltet). None = nicht konfiguriert."""
    if not d:
        return None
    base = {"key": key, "label": label, "external": True, "action": "", "state": UNKNOWN,
            "note": "in local-AI verwaltet — hier kein Update."}
    # Best effort ein lokaler HEAD (ohne Netz), falls es ein git-Repo ist.
    inst = _short(d) if _is_git(d) else ""
    return {**base, "installed": inst, "available": ""}


def check_all(net: bool = True) -> list[dict]:
    """Alle Komponenten prüfen. net=False lässt Netz-Abfragen aus (nur lokal)."""
    rows: list[dict] = []
    rows.append(_check_git_self(net))
    rows.append(_check_emba(net))
    rows.append(_check_toolbox())
    rows.append(_check_image("zap", "OWASP ZAP (Sidecar)", ZAP_IMAGE, net))
    rows.append(_check_image("emba-image", "EMBA-Image (Sidecar)", EMBA_IMAGE, net))
    rows.append(_check_image("xalgorix", "Xalgorix (Sidecar, gepinnt)", XALGORIX_IMAGE, net))
    rows.append(_check_pydeps(net))
    p = config.paths()
    artex = p.get("artex_dir", "")
    if artex and _is_git(artex):
        rows.append({"key": "artex", "label": "ARTEX", "external": False, "action": "artex",
                     "note": "", **_git_behind(artex, net)})
    for key, label, d in (("ki", "ki / llama.cpp (Router)", p.get("ki_dir", "")),
                          ("gufo", "gufo (ROCm)", p.get("gufo_dir", "")),
                          ("strix", "strix (usestrix/strix)", p.get("strix_dir", ""))):
        row = _check_external_git(key, label, d)
        if row:
            rows.append(row)
    return rows


def count_behind(rows: list[dict]) -> int:
    """Wie viele nicht-externe Komponenten ein Update anbieten."""
    return sum(1 for r in rows if not r.get("external") and r.get("state") == BEHIND)


def apply_argv(key: str) -> list[str]:
    """Kommando, das ein Update anwendet/neu baut (gestreamt über ProcRunner)."""
    return ["bash", UPDATE_SCRIPT, "apply", key]


def print_check(net: bool = True) -> None:
    """CLI-Ausgabe (von setup/update.sh check genutzt)."""
    rows = check_all(net=net)
    w = max((len(r["label"]) for r in rows), default=10)
    for r in rows:
        mark = {CURRENT: "·", BEHIND: "↑", MISSING: "×", UNKNOWN: "?"}.get(r["state"], "?")
        tag = "  [extern]" if r.get("external") else ""
        inst = r.get("installed", "") or "—"
        avail = r.get("available", "")
        extra = f"  → {avail}" if avail else ""
        note = f"   {r['note']}" if r.get("note") else ""
        print(f" {mark} {r['label']:<{w}}  {inst}{extra}{tag}{note}")
    n = count_behind(rows)
    print(f"\n{n} " + ("Update(s) verfügbar." if n else "— alles aktuell (soweit prüfbar)."))


if __name__ == "__main__":
    print_check()
