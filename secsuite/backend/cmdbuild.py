"""Template-Expansion eines ScanItem zu konkreten Kommandos — Qt-frei und testbar.

Siehe models.py (Modulkopf) für die Platzhalter-Konventionen.
"""
from __future__ import annotations

import os
import shlex

from ..models import ScanItem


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


def _sub(token: str, *, iface: str, target: str, firmware: str, outfile: str) -> str:
    return (token
            .replace("{iface}", iface or "")
            .replace("{target}", target or "")
            .replace("{firmware}", firmware or "")
            .replace("{outdir}", "/out")
            .replace("{outfile}", outfile))


def expand(item: ScanItem, firmware_path: str | None) -> list[list[str]]:
    """Konkrete innere Kommandos (ohne docker-Hülle) für ein ScanItem."""
    tmpl = item.tool.command
    want_iface = any("{iface}" in t for t in tmpl)
    want_many = any("{targets}" in t for t in tmpl)
    want_one = any("{target}" in t for t in tmpl)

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
            outfile = f"/out/{item.tool.id}_{idx}"
            out: list[str] = []
            for tok in tmpl:
                if tok == "{options}":
                    out += opts
                elif tok == "{targets}":
                    out += list(tset)
                else:
                    out.append(_sub(tok, iface=iface, target=one, firmware=fw_in, outfile=outfile))
            cmds.append(out)
    return cmds
