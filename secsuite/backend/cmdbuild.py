"""Template-Expansion eines ScanItem zu konkreten Kommandos — Qt-frei und testbar.

Siehe models.py (Modulkopf) für die Platzhalter-Konventionen.
"""
from __future__ import annotations

import os
import re
import shlex
from urllib.parse import urlparse

from ..models import ScanItem

# Saubere Hostnamen (und optional :Port) — alles andere wird verworfen, damit nichts
# Unerwartetes in einen Befehl gerät (auch nicht in ein `bash -lc`).
_HOST_RE = re.compile(r"^[A-Za-z0-9.\-]+$")
_HOSTPORT_RE = re.compile(r"^[A-Za-z0-9.\-]+(:\d+)?$")


def _host_parts(target: str) -> tuple[str, str]:
    """Aus einem Ziel (URL oder blanker Host) ableiten: (Host[:Port], Host ohne Port).
    Manche Tools (sslyze, subfinder, dnsx) wollen keinen vollen URL, sondern den Host
    bzw. die Domain. Unsaubere Werte -> leer."""
    t = (target or "").strip()
    if not t:
        return "", ""
    parsed = urlparse(t if "://" in t else "//" + t)
    netloc = parsed.netloc or t
    host = parsed.hostname or netloc.split(":")[0]
    netloc = netloc if _HOSTPORT_RE.match(netloc) else ""
    host = host if _HOST_RE.match(host) else ""
    return netloc, host


def render_options(item: ScanItem) -> list[str]:
    tokens: list[str] = []
    for opt in item.tool.options:
        val = item.option_values.get(opt.key, opt.default)
        if opt.kind == "flag":
            if val:
                tokens += shlex.split(opt.arg)
        else:  # text | int | choice
            if val not in (None, "", False):
                tokens += shlex.split(opt.arg.replace("{v}", str(val)))
    return tokens


def _sub(token: str, *, iface: str, target: str, target_host: str,
         target_hostport: str, firmware: str, outfile: str) -> str:
    # längere Platzhalter zuerst (defensiv), dann {target}
    return (token
            .replace("{iface}", iface or "")
            .replace("{target_hostport}", target_hostport or "")
            .replace("{target_host}", target_host or "")
            .replace("{target}", target or "")
            .replace("{firmware}", firmware or "")
            .replace("{outdir}", "/out")
            .replace("{outfile}", outfile))


def expand(item: ScanItem, firmware_path: str | None) -> list[list[str]]:
    """Konkrete innere Kommandos (ohne docker-Hülle) für ein ScanItem."""
    tmpl = item.tool.command
    want_iface = any("{iface}" in t for t in tmpl)
    want_many = any("{targets}" in t for t in tmpl)
    # Einzelziel auch, wenn nur die abgeleiteten Host-Platzhalter vorkommen (sslyze,
    # subfinder, dnsx) — {target} ist KEIN Teilstring von {target_host}/{target_hostport}.
    want_one = any(ph in t for t in tmpl
                   for ph in ("{target}", "{target_host}", "{target_hostport}"))

    ifaces = item.ifaces if (want_iface and item.ifaces) else [""]
    if want_many:
        target_sets = [item.targets]
    elif want_one:
        target_sets = [[t] for t in item.targets]
    else:
        target_sets = [[]]

    fw_in = f"/fw/{os.path.basename(firmware_path)}" if firmware_path else ""
    opts = render_options(item)

    cmds: list[list[str]] = []
    idx = 0
    for iface in ifaces:
        for tset in target_sets:
            idx += 1
            one = tset[0] if tset else ""
            host_port, host_only = _host_parts(one)
            outfile = f"/out/{item.tool.id}_{idx}"
            out: list[str] = []
            for tok in tmpl:
                if tok == "{options}":
                    out += opts
                elif tok == "{targets}":
                    out += list(tset)
                else:
                    out.append(_sub(tok, iface=iface, target=one,
                                    target_host=host_only, target_hostport=host_port,
                                    firmware=fw_in, outfile=outfile))
            cmds.append(out)
    return cmds
