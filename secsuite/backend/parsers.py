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


# ------------------------------------------------------- EMBA-Report-Digest ----
# EMBA schreibt pro Modul eine .txt (ANSI-gefärbt). Der Konsolen-Mitschnitt ist
# riesig (~1 MB) und großteils Fortschritt — als KI-Eingabe untauglich. Dieser
# Digest liest nur die sicherheitsrelevanten Module, zieht die Fundzeilen heraus,
# maskiert Hashes und deckelt die Größe.
_EMBA_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_EMBA_CRYPT = re.compile(r"\$(1|2[abxy]?|5|6|y)\$[^\s:*'\"]+")
# Platzhalter/Falschtreffer, die EMBA als „Hash" meldet (OpenSSH-Binary etc.).
_EMBA_FP = ("xxxxxxxx", "jdjh")


_EMBA_PATHS = [
    (re.compile(r"\S*rootfs\.sqsh_extract"), "[rootfs]"),
    (re.compile(r"\S*_portable_ascii_extract"), "[initrd]"),
    (re.compile(r"\S*_unblob_extracted\S*?\.tar_extract"), "[img]"),
]


def _emba_mask(line: str) -> str:
    """Crypt-Hashes auf ihren Typ-Marker kürzen ($5$…) — Geheimnis bleibt am Fundort."""
    return _EMBA_CRYPT.sub(lambda m: f"${m.group(1)}$…", line)


def _emba_short(line: str) -> str:
    """Lange unblob-Extraktionspfade auf den aussagekräftigen Rest kürzen."""
    for rx, rep in _EMBA_PATHS:
        line = rx.sub(rep, line)
    return line


def _emba_txt(emba_dir: str, name: str) -> str:
    return _EMBA_ANSI.sub("", _read(os.path.join(emba_dir, name)))


def _emba_hits(text: str, limit: int, want=None, mask: bool = False) -> list[str]:
    """`[+]`-Fundzeilen (ohne Marker), dedupliziert, optional gefiltert/maskiert."""
    out: list[str] = []
    seen: set[str] = set()
    for raw in text.splitlines():
        s = raw.strip()
        if not s.startswith("[+]"):
            continue
        s = s[3:].strip()
        if not s or (want and not any(w in s.lower() for w in want)):
            continue
        if any(fp in s.lower() for fp in _EMBA_FP):
            continue
        if mask:
            s = _emba_mask(s)
        s = _emba_short(s)
        if s in seen:
            continue
        seen.add(s)
        out.append(s)
        if len(out) >= limit:
            break
    return out


def emba_digest(emba_dir: str, max_chars: int = 16_000) -> str:
    """Kompakte, strukturierte Befund-Übersicht aus den EMBA-Modulberichten.

    Als KI-Eingabe gedacht: gebündelt, gedeckelt, Hashes maskiert. Fehlt ein
    Modul, wird es übersprungen. Nie eine Exception nach außen.
    """
    sec: list[str] = []
    try:
        # 1) Software-Inventar (Kernel/Distro/Bootloader) + CVE/Exploit-Überblick
        agg = _emba_txt(emba_dir, "f50_base_aggregator.txt")
        if agg:
            base, comps = [], []
            for ln in agg.splitlines():
                m = re.search(r"Component details:\s*(\S+)\s*:\s*(\S+)\s*:\s*CVEs:\s*(\d+)", ln)
                if not m:
                    continue
                name, ver, cves = m.group(1), m.group(2), int(m.group(3))
                ex = re.search(r"Exploits:\s*(\d+)", ln)
                exn = int(ex.group(1)) if ex else 0
                if name in ("linux_kernel", "buildroot", "u-boot") and name not in " ".join(base):
                    base.append(f"{name} {ver}")
                if cves or exn:
                    comps.append(f"{name} {ver}: {cves} CVE"
                                 + (f", {exn} Exploit(s)" if exn else ""))
            if base:
                sec.append("### System\n" + "\n".join("  - " + b for b in base[:6]))
            if comps:
                sec.append("### Komponenten mit CVEs/Exploits\n"
                           + "\n".join("  - " + c for c in comps[:25]))
            sev = [re.sub(r"^\[\+\]\s*", "", l.strip())
                   for l in agg.splitlines()
                   if re.search(r"Identified \d+ (Critical|High|Medium|Low)"
                                r"|possible exploits available|Remote exploits:", l)]
            if sev:
                sec.append("### CVE-Schweregrade / Exploits (EMBA-Zählung)\n"
                           + "\n".join("  - " + s for s in sev)
                           + "\n  - Achtung: cve_bin_tool zählt Kernel-CVEs stark über "
                             "(reines Versions-Matching) — die Gesamtzahl kritisch einordnen.")

        # 2) Zugangsdaten / Hashes (maskiert) — s108 bringt u. a. den passwortlosen
        #    initrd-root (root::::::::), den s50/s107 NICHT zeigen.
        cred: list[str] = []
        for mod, want in (("s50_authentication_check.txt",
                           ("possible hash", "uid zero", "root account")),
                          ("s107_deep_password_search.txt", ("hash:",)),
                          ("s108_stacs_password_search.txt", ("hash:",))):
            cred += _emba_hits(_emba_txt(emba_dir, mod), 8, want=want, mask=True)
        cred = list(dict.fromkeys(cred))          # über Module hinweg deduplizieren
        if cred:
            sec.append("### Zugangsdaten / Passwort-Hashes (Werte maskiert)\n"
                       + "\n".join("  - " + c for c in cred[:14]))

        # 3) Passwort-Dateien, schwache Rechte, SSH (ebenfalls maskiert)
        misc: list[str] = []
        misc += _emba_hits(_emba_txt(emba_dir, "s45_pass_file_check.txt"), 4,
                           want=("password related", "root account"), mask=True)
        misc += _emba_hits(_emba_txt(emba_dir, "s40_weak_perm_check.txt"), 6,
                           want=("setuid", "setgid", "world", "weak shadow"), mask=True)
        misc += _emba_hits(_emba_txt(emba_dir, "s85_ssh_check.txt"), 4,
                           want=("ssh configuration", "backdoor", "root login"), mask=True)
        if misc:
            sec.append("### Rechte / Dateien / SSH\n"
                       + "\n".join("  - " + m for m in misc[:12]))

        # 4) Interessante / Post-Exploitation-Binärdateien (nur Basenames)
        s95 = _emba_txt(emba_dir, "s95_interesting_files_check.txt")
        bins: list[str] = []
        seen_b: set[str] = set()
        for raw in s95.splitlines():
            s = raw.strip()
            if not (s.startswith("./") or s.startswith("/")) or " " not in s:
                continue
            b = os.path.basename(s.split(" ")[0])
            if b and b not in seen_b and not re.search(r"\.(so|py)(\.|$)|-gdb", b):
                seen_b.add(b)
                bins.append(b)
        if bins:
            sec.append("### Interessante/Post-Exploit-Binärdateien\n  - "
                       + ", ".join(sorted(bins)[:25]))

        # 5) Binär-Härtung: wie viele ohne Stack-Canary / ohne RELRO
        s12 = _emba_txt(emba_dir, "s12_binary_protection.txt")
        total = sum(1 for l in s12.splitlines() if "Canary found" in l)
        no_can = sum(1 for l in s12.splitlines() if "No Canary found" in l)
        no_relro = sum(1 for l in s12.splitlines() if l.lstrip().startswith("No RELRO"))
        if total:
            sec.append(f"### Binär-Härtung\n  - {no_can} von {total} Binärdateien ohne "
                       f"Stack-Canary, {no_relro} ohne RELRO (inkl. Kernel-Module).")

        # 6) Kernel: benannte CVEs/LPE (s25 nennt konkrete CVE-IDs, anders als die
        #    reinen f50-Zählwerte).
        kern = _emba_hits(_emba_txt(emba_dir, "s25_kernel_check.txt"), 10, want=("cve-",))
        if kern:
            sec.append("### Kernel — benannte CVEs/LPE\n"
                       + "\n".join("  - " + k for k in kern))
    except Exception:  # noqa: BLE001 — der Digest darf nie werfen (Worker/summarize_run)
        pass

    digest = "\n\n".join(sec).strip()
    if len(digest) > max_chars:
        digest = digest[:max_chars].rsplit("\n", 1)[0] + "\n  …[gekürzt]…"
    return digest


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

    # 3) EMBA: strukturierter Digest aus den Modulberichten (nicht der Rohlog)
    emba_dir = os.path.join(outdir, "emba")
    if os.path.isdir(emba_dir):
        dig = emba_digest(emba_dir)
        if dig:
            sections.append(dig + f"\n\n  - Vollständiger Report: {emba_dir}/html-report/index.html")
        else:
            sections.append(f"### EMBA\n  - Report-Baum unter {emba_dir}")

    if not sections:
        return "Keine auffälligen Befunde automatisch erkannt (Details im Log)."
    return "\n\n".join(sections)
