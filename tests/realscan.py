#!/usr/bin/env python3
"""Integrations-Test: ECHTE Toolbox-Scans gegen die lokalen Ziele — originalgetreu
wie der ScanRunner (ScanItem -> cmdbuild.expand -> docker_backend.run_argv).

Belegt, dass die Pipeline echte Funde liefert, und validiert die Ziel-Platzhalter
({target_host}/{target_hostport}) an einem echten Ziel. Startet das Web-Ziel als
Container auf der Standard-Bridge (Web-Scans laufen ohne --network host; so
erreichen Scanner-Container das Ziel per Container-IP) und stoppt es wieder
(wer startet, stoppt auch). Braucht Docker + das Image secsuite-toolbox; fehlt es,
wird sauber übersprungen.

Start:  /usr/bin/python3 tests/realscan.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if not os.environ.get("SECSUITE_CONFIG") and not (ROOT / "config.toml").exists():
    os.environ["SECSUITE_CONFIG"] = str(ROOT / "config.example.toml")

from secsuite import tool_registry as tr
from secsuite.backend import docker_backend
from secsuite.backend.cmdbuild import expand
from secsuite.models import NEED_HOST, NEED_PRIVILEGED, NEED_URL, Category, ScanItem

TARGETS = ROOT / "tests" / "targets"
BUILD = TARGETS / "build"
CONTAINER = "secsuite-realscan-target"
ALL = {t.id: t for c in Category for t in tr.tools_for(c)}
_ok: list[bool] = []
def check(name, cond):
    _ok.append(bool(cond)); print(("PASS" if cond else "FAIL"), name)


def _sh(argv, timeout=180):
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        return (r.stdout or "") + (r.stderr or ""), r.returncode
    except subprocess.TimeoutExpired:
        return f"[TIMEOUT nach {timeout}s]", 124


def run_tool(tool_id, outdir, target=None, firmware=None, timeout=180):
    tool = ALL[tool_id]
    vals = {o.key: o.default for o in tool.options}
    needs_t = (NEED_HOST in tool.needs) or (NEED_URL in tool.needs)
    item = ScanItem(tool=tool, option_values=vals,
                    targets=[target] if (needs_t and target) else [], ifaces=[])
    net_host = tool.category == Category.NET
    priv = NEED_PRIVILEGED in tool.needs
    image = tool.image or docker_backend.IMAGE
    extra = list(tool.docker_opts) if tool.docker_opts else None
    out = []
    for inner in expand(item, firmware):
        argv = docker_backend.run_argv(inner, outdir, firmware=firmware,
                                       net_host=net_host, privileged=priv,
                                       image=image, extra_opts=extra)
        print(f"\n### {tool_id}: {' '.join(inner)}")
        text, rc = _sh(argv, timeout)
        print(text[:1200], f"\n[rc={rc}]")
        out.append(text)
    return "\n".join(out)


def main() -> int:
    if not docker_backend.docker_available():
        print("Docker nicht verfügbar — Integrations-Test übersprungen."); return 0
    if not docker_backend.image_exists():
        print(f"Image {docker_backend.IMAGE} fehlt — übersprungen."); return 0

    BUILD.mkdir(parents=True, exist_ok=True)
    # Firmware-Fixture bauen
    sys.path.insert(0, str(TARGETS))
    import make_firmware
    fw = BUILD / "firmware.bin"
    make_firmware.build(str(fw))
    # TLS-Zertifikat (selbstsigniert) für HTTPS/sslyze
    cert, key = BUILD / "cert.pem", BUILD / "key.pem"
    if not (cert.exists() and key.exists()):
        _sh(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-keyout", str(key),
             "-out", str(cert), "-days", "7", "-nodes", "-subj", "/CN=testziel.local"], 60)

    outdir = tempfile.mkdtemp(prefix="secsuite-realscan-")
    subprocess.run(["docker", "rm", "-f", CONTAINER], capture_output=True)
    started = False
    try:
        # Web-Ziel als Container auf der Standard-Bridge
        r = subprocess.run(
            ["docker", "run", "-d", "--rm", "--name", CONTAINER,
             "-v", f"{TARGETS}:/t:ro", docker_backend.IMAGE,
             "python3", "/t/webtarget.py", "--host", "0.0.0.0",
             "--http-port", "8099", "--https-port", "8443",
             "--cert", "/t/build/cert.pem", "--key", "/t/build/key.pem"],
            capture_output=True, text=True)
        started = r.returncode == 0
        if not started:
            print("Web-Ziel-Container-Start fehlgeschlagen:", r.stderr[:400]); return 1
        ipr = subprocess.run(
            ["docker", "inspect", "-f",
             "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", CONTAINER],
            capture_output=True, text=True)
        ip = ipr.stdout.strip()
        print(f"Web-Ziel-Container: {ip}")
        _sh(["sleep", "2"], 5)

        http = f"http://{ip}:8099/"
        https = f"https://{ip}:8443/"
        print("\n", "=" * 60, "\nWEB (http):", http, "\n", "=" * 60)
        w1 = run_tool("web-whatweb", outdir, http)
        w2 = run_tool("web-httpx", outdir, http)
        print("\n", "=" * 60, "\nWEB (https/sslyze, testet {target_hostport}):", https, "\n", "=" * 60)
        w3 = run_tool("web-sslyze", outdir, https, timeout=180)
        print("\n", "=" * 60, "\nFIRMWARE:", fw, "\n", "=" * 60)
        f1 = run_tool("fw-file", outdir, firmware=str(fw))
        f2 = run_tool("fw-binwalk", outdir, firmware=str(fw))
        f3 = run_tool("fw-binwalk-extract", outdir, firmware=str(fw))

        print("\n", "=" * 60, "\nBEFUND-CHECK\n", "=" * 60)
        check("whatweb: alter Apache-Banner (2.2.14)", "2.2.14" in w1 or "Apache" in w1)
        check("httpx: Server/Status erkannt", ip in w2 and ("200" in w2 or "Apache" in w2))
        check("sslyze: lief gegen host:port (kein 'Not a valid')",
              "Not a valid" not in w3 and (ip in w3 or "SCAN RESULTS" in w3.upper()))
        check("fw-file: Ausgabe", "firmware.bin" in f1 or "data" in f1)
        check("fw-binwalk: gzip erkannt", "gzip" in f2.lower())
        check("fw-binwalk: PEM-Key erkannt", "private key" in f2.lower() or "pem" in f2.lower())
        check("fw-binwalk-extract: laeuft (kein run-as/ModuleException)",
              "moduleexception" not in f3.lower() and "--run-as" not in f3.lower())
    finally:
        subprocess.run(["docker", "rm", "-f", CONTAINER], capture_output=True)
        # Gegenprobe: Container weg
        chk = subprocess.run(["docker", "ps", "--filter", f"name={CONTAINER}",
                              "--format", "{{.Names}}"], capture_output=True, text=True)
        print(f"\n[Aufräumen] Web-Ziel gestoppt: {'ja' if CONTAINER not in chk.stdout else 'NEIN!'}")

    print(f"\n{sum(_ok)}/{len(_ok)} Befund-Checks")
    sys.stdout.flush()
    return 0 if all(_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
