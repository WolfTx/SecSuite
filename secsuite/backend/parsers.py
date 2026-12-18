"""Ergebnis-Parser: verdichten die Roh-Ausgaben eines Laufs zu einer kurzen
Befund-Übersicht — für die Anzeige und als fokussierten Kontext für die KI.

Qt-frei und ohne Netz. Robust: fehlt eine Datei oder passt ein Muster nicht,
wird der Block übersprungen, nie eine Exception nach außen gereicht. Die
Erkennung ist datengetrieben (KNOWN + EXTRACTORS) — ein neues Tool = ein
neuer Extractor, keine neue Logik.

Quelle ist in erster Linie das Master-Log `secsuite.log`, das der Runner je
Lauf schreibt; strukturierte Dateien (z. B. ZAP-JSON) werden zusätzlich gelesen.
"""
from __future__ import annotations

import glob
import json
import os
import re

MASTER = "secsuite.log"

# Reihenfolge = Priorität: der erste im Kommando-Header gefundene Schlüssel gewinnt.
KNOWN: list[tuple[str, str]] = [
    ("zap-baseline.py", "OWASP ZAP"),
    ("enum4linux-ng", "enum4linux-ng"),
    ("testssl", "testssl (TLS)"),
    ("nuclei", "nuclei"),
    ("feroxbuster", "feroxbuster"),
    ("gobuster", "gobuster"),
    ("ffuf", "ffuf"),
    ("dirb", "dirb"),
    ("wpscan", "WPScan"),
    ("whatweb", "WhatWeb"),
    ("nikto", "Nikto"),
    ("httpx", "httpx"),
    ("katana", "katana"),
    ("sqlmap", "sqlmap"),
    ("wafw00f", "wafw00f"),
    ("dalfox", "dalfox"),
    ("nmap", "nmap"),
    ("masscan", "masscan"),
    ("arp-scan", "arp-scan"),
    ("netdiscover", "netdiscover"),
    ("fping", "fping"),
    ("snmpwalk", "snmpwalk"),
    ("onesixtyone", "onesixtyone"),
    ("nbtscan", "nbtscan"),
    ("smbmap", "smbmap"),
    ("trufflehog", "trufflehog"),
    ("binwalk", "binwalk"),
    ("unblob", "unblob"),
    ("cve-bin-tool", "cve-bin-tool"),
    ("checksec", "checksec"),
    ("emba", "EMBA"),
]


def _read(path: str, limit: int = 4_000_000) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read(limit)
    except OSError:
        return ""


def _tool_of(header: str) -> str:
    for key, label in KNOWN:
        if key in header:
            return label
    return "Tool"


def _split_blocks(text: str) -> list[tuple[str, str]]:
    """Master-Log in (Kommando-Header, Ausgabe)-Blöcke zerlegen.

    Der Runner schreibt vor jedem Kommando eine Zeile, die mit '$ ' beginnt.
    """
    blocks: list[tuple[str, str]] = []
    header = ""
    body: list[str] = []
    started = False
    for line in text.splitlines():
        if line.startswith("$ "):
            if started:
                blocks.append((header, "\n".join(body)))
            header, body, started = line, [], True
        elif started:
            body.append(line)
    if started:
        blocks.append((header, "\n".join(body)))
    return blocks


# ------------------------------------------------------------- Extractors ----
# Jede Funktion bekommt den Ausgabetext und liefert eine Liste kurzer Befunde.
def _ex_nmap(body: str) -> list[str]:
    out = []
    for m in re.finditer(r"^(\d+/\w+)\s+open\s+(\S+)\s*(.*)$", body, re.M):
        out.append(f"Port {m.group(1)} offen — {m.group(2)} {m.group(3)}".strip())
    for m in re.finditer(r"^\|.*(VULNERABLE|CVE-\d{4}-\d+).*$", body, re.M):
        out.append(m.group(0).lstrip("| ").strip())
    hosts = re.findall(r"Nmap scan report for (\S+)", body)
    if hosts and not out:
        out.append(f"{len(hosts)} Host(s) erreichbar: {', '.join(hosts[:10])}")
    return out


def _ex_nuclei(body: str) -> list[str]:
    out = []
    for m in re.finditer(r"\[(critical|high|medium|low|info)\]", body):
        # ganze Zeile mitnehmen (Template + Ziel)
        start = body.rfind("\n", 0, m.start()) + 1
        end = body.find("\n", m.end())
        if end == -1:
            end = len(body)
        line = body[start:end].strip()
        if line:
            out.append(line)
    # Duplikate zusammenfassen, kritische zuerst
    uniq = list(dict.fromkeys(out))
    order = {"[critical]": 0, "[high]": 1, "[medium]": 2, "[low]": 3, "[info]": 4}
    uniq.sort(key=lambda s: next((v for k, v in order.items() if k in s), 9))
    return uniq


def _ex_nikto(body: str) -> list[str]:
    return [m.group(0)[2:].strip() for m in re.finditer(r"^\+ .+$", body, re.M)
            if "Target" not in m.group(0) and "Start Time" not in m.group(0)]


def _ex_testssl(body: str) -> list[str]:
    out = []
    for line in body.splitlines():
        low = line.lower()
        if "vulnerable" in low or "not ok" in low or re.search(r"\bNOT ok\b", line):
            out.append(line.strip())
    return out


def _ex_httpx(body: str) -> list[str]:
    return [ln.strip() for ln in body.splitlines()
            if re.search(r"https?://\S+\s*\[\d{3}\]", ln) or ln.strip().startswith("http")][:40]


def _ex_dirscan(body: str) -> list[str]:
    out = []
    for ln in body.splitlines():
        if re.search(r"\b(200|201|204|301|302|307|401|403)\b", ln) and ("/" in ln or "http" in ln):
            out.append(ln.strip())
    return out[:60]


def _ex_wpscan(body: str) -> list[str]:
    return [ln.strip() for ln in body.splitlines() if ln.strip().startswith("[!]")]


def _ex_trufflehog(body: str) -> list[str]:
    out = []
    for ln in body.splitlines():
        if re.search(r"(Found|Detector|verified|Secret|credential)", ln, re.I):
            out.append(ln.strip())
    return out[:40]


def _ex_sqlmap(body: str) -> list[str]:
    return [ln.strip() for ln in body.splitlines()
            if "is vulnerable" in ln.lower() or "parameter" in ln.lower() and "injectable" in ln.lower()]


def _ex_wafw00f(body: str) -> list[str]:
    return [ln.strip() for ln in body.splitlines() if "is behind" in ln.lower() or "No WAF" in ln]


def _ex_generic(body: str) -> list[str]:
    pat = re.compile(r"(VULNERABLE|CVE-\d{4}-\d+|\bopen\b|password|credential|"
                     r"\bFAIL\b|\bWARN\b|secret|private key|misconfig)", re.I)
    out = [ln.strip() for ln in body.splitlines() if pat.search(ln)]
    return list(dict.fromkeys(out))[:30]


EXTRACTORS = {
    "nmap": _ex_nmap,
    "masscan": _ex_nmap,
    "nuclei": _ex_nuclei,
    "Nikto": _ex_nikto,
    "testssl (TLS)": _ex_testssl,
    "httpx": _ex_httpx,
    "gobuster": _ex_dirscan,
    "feroxbuster": _ex_dirscan,
    "ffuf": _ex_dirscan,
    "dirb": _ex_dirscan,
    "WPScan": _ex_wpscan,
    "trufflehog": _ex_trufflehog,
    "sqlmap": _ex_sqlmap,
    "wafw00f": _ex_wafw00f,
}


def _ex_zap_json(path: str) -> list[str]:
    try:
        data = json.loads(_read(path))
    except Exception:  # noqa: BLE001
        return []
    out = []
    for site in data.get("site", []):
        for al in site.get("alerts", []):
            risk = al.get("riskdesc", "").split(" ")[0]
            name = al.get("name", "?")
            n = al.get("count", len(al.get("instances", [])) or "")
            out.append(f"[{risk}] {name}" + (f" ({n}×)" if n else ""))
    order = {"High": 0, "Medium": 1, "Low": 2, "Informational": 3}
    out.sort(key=lambda s: next((v for k, v in order.items() if f"[{k}]" in s), 9))
    return out


def summarize_run(outdir: str) -> str:
    """Kurze Befund-Übersicht über alle Tool-Ausgaben eines Laufs."""
    sections: list[str] = []

    # 1) Master-Log blockweise
    text = _read(os.path.join(outdir, MASTER))
    for header, body in _split_blocks(text):
        tool = _tool_of(header)
        extractor = EXTRACTORS.get(tool, _ex_generic)
        try:
            findings = extractor(body)
        except Exception:  # noqa: BLE001
            findings = []
        if not findings:
            findings = _ex_generic(body) if extractor is not _ex_generic else []
        if findings:
            sections.append(f"### {tool}\n" + "\n".join(f"  - {f}" for f in findings[:40]))

    # 2) ZAP-JSON (strukturiert, falls vorhanden)
    for jf in sorted(glob.glob(os.path.join(outdir, "*zap*_*.json"))):
        z = _ex_zap_json(jf)
        if z:
            sections.append("### OWASP ZAP (Report)\n" + "\n".join(f"  - {f}" for f in z[:60]))

    # 3) EMBA-Hinweis (eigener Report-Baum)
    emba_dir = os.path.join(outdir, "emba")
    if os.path.isdir(emba_dir):
        f_html = glob.glob(os.path.join(emba_dir, "**", "*.html"), recursive=True)
        sections.append(f"### EMBA\n  - Report-Baum unter {emba_dir} "
                        f"({len(f_html)} HTML-Seiten).")

    if not sections:
        return "Keine auffälligen Befunde automatisch erkannt (Details im Log)."
    return "\n\n".join(sections)
