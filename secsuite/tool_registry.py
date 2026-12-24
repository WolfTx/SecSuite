"""Breiter, datengetriebener Pentest-Katalog ("maximale Abdeckung", Stand Phase 1).

Jedes Tool ist deklarativ (siehe models.py). Neue Tools = neue Einträge hier, keine
neue Logik. Alle Kommandos sind für die Docker-Toolbox (Kali-basiert, toolbox/Dockerfile)
gedacht. Ziel-Platzhalter: {target}/{targets} (Host/IP/URL), {iface}, {firmware},
{outdir}=/out, {outfile}, {options}.

Intensität steuert Warnhinweise und das Autorisierungs-Gate; INTRUSIVE (Brute-Force,
Exploitation) ist überall standardmäßig AUS.
"""
from __future__ import annotations

from .backend.docker_backend import EMBA_IMAGE, ZAP_IMAGE
from .models import (
    NEED_FIRMWARE, NEED_HOST, NEED_IFACE, NEED_INTERNET, NEED_PRIVILEGED, NEED_URL,
    Category, Intensity, Tool, ToolOption,
)


def O(key, de, en, kind="flag", arg="", default=False, choices=None, help_de="", help_en=""):
    return ToolOption(key=key, label_de=de, label_en=en, kind=kind, arg=arg,
                      default=default, choices=choices or [], help_de=help_de, help_en=help_en)


def T(id, name, cat, group, binary, intensity, needs, command,
      de="", en="", options=None, default_enabled=False, doc_url="",
      image="", docker_opts=None, engine="docker", help_de="", help_en=""):
    return Tool(id=id, name=name, category=cat, group=group, binary=binary,
                intensity=intensity, needs=needs, command=command, desc_de=de, desc_en=en,
                help_de=help_de, help_en=help_en,
                options=options or [], default_enabled=default_enabled, doc_url=doc_url,
                image=image, docker_opts=docker_opts or [], engine=engine)


# ---------------------------------------------------------------- Lokales Netz ----
NET: list[Tool] = [
    T("net-nmap-ping", "nmap Host-Discovery", Category.NET, "Discovery", "nmap",
      Intensity.SAFE, [NEED_HOST, NEED_PRIVILEGED],
      ["nmap", "-sn", "-oN", "{outfile}.nmap", "{targets}"],
      de="Welche Hosts leben? Ping-/ARP-Sweep über die Ziele.",
      en="Which hosts are alive? Ping/ARP sweep.", default_enabled=True),
    T("net-arpscan", "arp-scan (lokales Segment)", Category.NET, "Discovery", "arp-scan",
      Intensity.SAFE, [NEED_IFACE, NEED_PRIVILEGED],
      ["arp-scan", "--interface={iface}", "--localnet"],
      de="Layer-2-Scan des lokalen Segments je gewähltem Interface — findet auch stille Geräte.",
      en="Layer-2 scan of the local segment per interface.", default_enabled=True),
    T("net-netdiscover", "netdiscover (passiv/aktiv)", Category.NET, "Discovery", "netdiscover",
      Intensity.SAFE, [NEED_IFACE, NEED_HOST, NEED_PRIVILEGED],
      ["netdiscover", "-P", "-i", "{iface}", "-r", "{target}"],
      de="ARP-basierte Host-Erkennung in einem Bereich.",
      en="ARP-based host discovery in a range."),
    T("net-fping", "fping Sweep", Category.NET, "Discovery", "fping",
      Intensity.SAFE, [NEED_HOST],
      ["fping", "-a", "-q", "-g", "{target}"],
      de="Schneller ICMP-Sweep über einen CIDR-Bereich.",
      en="Fast ICMP sweep across a CIDR range."),

    T("net-nmap-top", "nmap Top-1000 Ports", Category.NET, "Ports", "nmap",
      Intensity.ACTIVE, [NEED_HOST, NEED_PRIVILEGED],
      ["nmap", "-sS", "{options}", "-oN", "{outfile}.nmap", "{targets}"],
      de="SYN-Scan der 1000 häufigsten TCP-Ports.",
      en="SYN scan of the top 1000 TCP ports.", default_enabled=True,
      options=[
          O("topports", "Top-N Ports", "Top-N ports", "int", "--top-ports {v}", 1000,
            help_de="Wie viele der häufigsten TCP-Ports gescannt werden (nach Häufigkeit sortiert). Mehr Ports = gründlicher, aber langsamer.",
            help_en="How many of the most common TCP ports to scan (ordered by frequency). More ports = more thorough but slower."),
          O("timing", "Timing", "Timing", "choice", "-{v}", "T4",
            choices=[("T2", "T2 höflich"), ("T3", "T3 normal"), ("T4", "T4 schnell"), ("T5", "T5 aggressiv")],
            help_de="Tempo des Scans: T2 höflich (leise), T3 normal, T4 schnell (Standard), T5 aggressiv (sehr laut, verliert evtl. Pakete).",
            help_en="Scan speed: T2 polite (quiet), T3 normal, T4 fast (default), T5 aggressive (very loud, may drop packets)."),
      ]),
    T("net-nmap-allports", "nmap alle 65535 Ports", Category.NET, "Ports", "nmap",
      Intensity.AGGRESSIVE, [NEED_HOST, NEED_PRIVILEGED],
      ["nmap", "-sS", "-p-", "-T4", "-oN", "{outfile}.nmap", "{targets}"],
      de="Vollständiger TCP-Portscan (laut, langsam, gründlich).",
      en="Full TCP port scan (loud, slow, thorough)."),
    T("net-nmap-udp", "nmap UDP Top-100", Category.NET, "Ports", "nmap",
      Intensity.AGGRESSIVE, [NEED_HOST, NEED_PRIVILEGED],
      ["nmap", "-sU", "--top-ports", "100", "-T4", "-oN", "{outfile}.nmap", "{targets}"],
      de="UDP-Scan der 100 häufigsten Ports (DNS, SNMP, NTP …).",
      en="UDP scan of the top 100 ports."),
    T("net-masscan", "masscan (sehr schnell)", Category.NET, "Ports", "masscan",
      Intensity.AGGRESSIVE, [NEED_HOST, NEED_IFACE, NEED_PRIVILEGED],
      ["masscan", "{target}", "-e", "{iface}", "{options}", "-oL", "{outfile}.masscan"],
      de="Massenport-Scan mit einstellbarer Rate.",
      en="Mass port scan with adjustable rate.",
      options=[
          O("ports", "Ports", "Ports", "text", "-p{v}", "1-65535",
            help_de="Portbereich, z. B. 1-65535 oder 80,443. Masscan ist für sehr viele Ports in kurzer Zeit gedacht.",
            help_en="Port range, e.g. 1-65535 or 80,443. Masscan is built for very many ports in a short time."),
          O("rate", "Pakete/s", "Packets/s", "int", "--rate {v}", 1000,
            help_de="Pakete pro Sekunde. Hoch = schnell, belastet aber Netz und Ziel stark und fällt auf. Im Zweifel niedrig halten.",
            help_en="Packets per second. High = fast, but heavily loads the network and target and is noisy. When unsure keep it low."),
      ]),

    T("net-nmap-service", "nmap Dienste + OS + Default-Skripte", Category.NET, "Dienste", "nmap",
      Intensity.ACTIVE, [NEED_HOST, NEED_PRIVILEGED],
      ["nmap", "-sV", "-sC", "-O", "{options}", "-oN", "{outfile}.nmap", "{targets}"],
      de="Versions-, OS-Erkennung und Standard-NSE-Skripte auf offenen Ports.",
      en="Version/OS detection and default NSE scripts.", default_enabled=True,
      options=[O("aggressive", "Aggressiv (-A)", "Aggressive (-A)", "flag", "-A",
                help_de="nmaps -A in einem: OS-Erkennung, Versionsabfrage, Standard-Skripte und Traceroute. Gründlicher, aber lauter und langsamer.",
                help_en="nmap -A in one: OS detection, version probing, default scripts and traceroute. More thorough but louder and slower.")]),
    T("net-nmap-vuln", "nmap Schwachstellen-Skripte", Category.NET, "Vuln", "nmap",
      Intensity.AGGRESSIVE, [NEED_HOST, NEED_PRIVILEGED],
      ["nmap", "-sV", "--script", "vuln", "-oN", "{outfile}.nmap", "{targets}"],
      de="NSE-Kategorie 'vuln' — bekannte Schwachstellen je Dienst.",
      en="NSE 'vuln' category — known issues per service."),
    T("net-nuclei", "nuclei (Netzwerk-Templates)", Category.NET, "Vuln", "nuclei",
      Intensity.ACTIVE, [NEED_HOST, NEED_INTERNET],
      ["nuclei", "-target", "{target}", "-tags", "network", "-silent", "-o", "{outfile}.txt"],
      de="Template-basierte Prüfungen für Netzwerkdienste.",
      en="Template-based checks for network services."),

    T("net-enum4linux", "enum4linux-ng (SMB/Windows)", Category.NET, "SMB", "enum4linux-ng",
      Intensity.ACTIVE, [NEED_HOST],
      ["enum4linux-ng", "-A", "{target}"],
      de="Umfassende SMB/NetBIOS-Enumeration (Shares, Nutzer, Richtlinien).",
      en="Comprehensive SMB/NetBIOS enumeration."),
    T("net-smbmap", "smbmap (Share-Rechte)", Category.NET, "SMB", "smbmap",
      Intensity.ACTIVE, [NEED_HOST],
      ["smbmap", "-H", "{target}"],
      de="Listet SMB-Shares und Zugriffsrechte.",
      en="Lists SMB shares and access rights."),
    T("net-nbtscan", "nbtscan (NetBIOS)", Category.NET, "SMB", "nbtscan",
      Intensity.SAFE, [NEED_HOST],
      ["nbtscan", "{target}"],
      de="NetBIOS-Namen im Bereich.", en="NetBIOS names in range."),

    T("net-onesixtyone", "onesixtyone (SNMP-Community)", Category.NET, "SNMP", "onesixtyone",
      Intensity.SAFE, [NEED_HOST],
      ["onesixtyone", "{target}", "public"],
      de="Prüft schnell die SNMP-Community 'public'.",
      en="Quickly checks the SNMP 'public' community."),
    T("net-snmpwalk", "snmpwalk (SNMP v2c)", Category.NET, "SNMP", "snmpwalk",
      Intensity.ACTIVE, [NEED_HOST],
      ["snmpwalk", "-v2c", "-c", "public", "{target}"],
      de="Läuft den SNMP-Baum ab (Community 'public').",
      en="Walks the SNMP tree (community 'public')."),

    T("net-showmount", "showmount (NFS-Exporte)", Category.NET, "Dienste", "showmount",
      Intensity.SAFE, [NEED_HOST],
      ["showmount", "-e", "{target}"],
      de="Zeigt exportierte NFS-Freigaben.", en="Shows exported NFS shares."),
    T("net-ike-scan", "ike-scan (VPN/IPsec)", Category.NET, "VPN", "ike-scan",
      Intensity.ACTIVE, [NEED_HOST, NEED_PRIVILEGED],
      ["ike-scan", "{target}"],
      de="Erkennt IPsec-VPN-Gateways und deren Handshake.",
      en="Detects IPsec VPN gateways."),
    T("net-testssl", "testssl (TLS je Host)", Category.NET, "SSL/TLS", "testssl",
      Intensity.SAFE, [NEED_HOST],
      ["testssl", "--quiet", "--color", "0", "{target}"],
      de="Gründliche TLS-/Zertifikatsprüfung eines Dienstes (host:port).",
      en="Thorough TLS/certificate check of a service."),

    T("net-hydra", "hydra (Login-Brute-Force)", Category.NET, "Brute (geschützt)", "hydra",
      Intensity.INTRUSIVE, [NEED_HOST],
      ["hydra", "-t", "4", "{options}", "{target}"],
      de="Brute-Force gegen Login-Dienste. NUR mit ausdrücklicher Freigabe.",
      en="Login brute force. ONLY with explicit permission.",
      options=[
          O("service", "Dienst", "Service", "choice", "{v}", "ssh",
            choices=[("ssh", "SSH"), ("ftp", "FTP"), ("rdp", "RDP"), ("smb", "SMB"), ("http-get", "HTTP")],
            help_de="Welcher Login-Dienst angegriffen wird (SSH, FTP, RDP, SMB oder HTTP-Basic-Auth).",
            help_en="Which login service to attack (SSH, FTP, RDP, SMB or HTTP basic auth)."),
          O("userlist", "Userliste (Pfad im Container)", "User list", "text", "-L {v}", "/usr/share/wordlists/metasploit/unix_users.txt",
            help_de="Datei mit Benutzernamen — Pfad IM Container (z. B. unter /usr/share/wordlists).",
            help_en="File with usernames — path INSIDE the container (e.g. under /usr/share/wordlists)."),
          O("passlist", "Passliste (Pfad im Container)", "Password list", "text", "-P {v}", "/usr/share/wordlists/rockyou.txt",
            help_de="Datei mit Passwörtern — Pfad im Container. rockyou ist eine große Standardliste.",
            help_en="File with passwords — path in the container. rockyou is a large default list."),
      ]),
]

# ------------------------------------------------------------------- Webseite ----
WEB: list[Tool] = [
    T("web-whatweb", "whatweb (Fingerprint)", Category.WEB, "Recon", "whatweb",
      Intensity.SAFE, [NEED_URL],
      ["whatweb", "-a", "3", "{target}"],
      de="Erkennt Technologien, CMS, Server, Frameworks.",
      en="Detects technologies, CMS, server, frameworks.", default_enabled=True),
    T("web-httpx", "httpx (HTTP-Probe)", Category.WEB, "Recon", "httpx",
      Intensity.SAFE, [NEED_URL],
      ["httpx", "-u", "{target}", "-title", "-tech-detect", "-status-code", "-server", "-silent"],
      de="Titel, Technologie, Statuscode, Server-Header.",
      en="Title, tech, status code, server header.", default_enabled=True),
    T("web-wafw00f", "wafw00f (WAF-Erkennung)", Category.WEB, "Recon", "wafw00f",
      Intensity.SAFE, [NEED_URL],
      ["wafw00f", "{target}"],
      de="Erkennt eine vorgeschaltete Web Application Firewall.",
      en="Detects a Web Application Firewall."),

    T("web-nuclei", "nuclei (Web-Templates)", Category.WEB, "Vuln", "nuclei",
      Intensity.ACTIVE, [NEED_URL, NEED_INTERNET],
      ["nuclei", "-u", "{target}", "{options}", "-silent", "-o", "{outfile}.txt"],
      de="Große Template-Sammlung: CVEs, Fehlkonfigurationen, Exposures.",
      en="Large template set: CVEs, misconfig, exposures.", default_enabled=True,
      options=[
          O("severity", "Schweregrad", "Severity", "text", "-severity {v}", "low,medium,high,critical",
            help_de="Welche Schweregrade geprüft werden, kommagetrennt: info, low, medium, high, critical. Weniger = schneller und leiser.",
            help_en="Which severities to check, comma-separated: info, low, medium, high, critical. Fewer = faster and quieter."),
          O("rate", "Anfragen/s (Rate-Limit)", "Requests/s", "int", "-rate-limit {v}", 15,
            help_de="Höchstzahl der Anfragen pro Sekunde — schont Ziel und Provider. Bei empfindlichen Seiten niedriger.",
            help_en="Maximum requests per second — spares the target and provider. Lower for sensitive sites."),
      ]),
    T("web-nikto", "nikto (Webserver-Scanner)", Category.WEB, "Vuln", "nikto",
      Intensity.ACTIVE, [NEED_URL],
      ["nikto", "-h", "{target}", "-o", "{outfile}.txt", "-Format", "txt", "{options}"],
      de="Klassischer Webserver-Scanner: bekannte Pfade, Header, veraltete Software.",
      en="Classic web server scanner.", default_enabled=True,
      options=[
          O("maxtime", "Zeitlimit (z. B. 20m)", "Time limit", "text", "-maxtime {v}", "",
            help_de="Harte Obergrenze der Laufzeit, z. B. 20m oder 3600s. Leer = kein Limit.",
            help_en="Hard cap on runtime, e.g. 20m or 3600s. Empty = no limit."),
          O("pause", "Pause zwischen Tests (s)", "Pause between tests (s)", "text", "-Pause {v}", "",
            help_de="Wartezeit zwischen den Tests in Sekunden — macht den Lauf leiser. Leer = keine Pause.",
            help_en="Wait time between tests in seconds — makes the run quieter. Empty = no pause."),
      ]),
    T("web-zap-baseline", "OWASP ZAP Baseline", Category.WEB, "Vuln", "zap-baseline.py",
      Intensity.ACTIVE, [NEED_URL, NEED_INTERNET],
      ["zap-baseline.py", "-t", "{target}", "{options}",
       "-J", "{outfile}.json", "-r", "{outfile}.html", "-I"],
      de="Passiver DAST-Durchlauf mit OWASP ZAP (Baseline): spidert das Ziel und wendet "
         "die komplette Passiv-Regelbasis an. Läuft im eigenen ZAP-Image; Bericht als "
         "JSON+HTML im Ausgabeordner. -I = Durchlauf bricht bei Warnungen nicht ab.",
      en="Passive DAST run with OWASP ZAP (baseline), in its own ZAP image.",
      image=ZAP_IMAGE,
      options=[
          O("ajax", "AJAX-Spider (JS-lastige Seiten)", "AJAX spider", "flag", "-j",
            help_de="Zusätzlich der AJAX-Spider für JavaScript-lastige Seiten (Single-Page-Apps). Findet mehr, dauert länger.",
            help_en="Additionally the AJAX spider for JavaScript-heavy sites (single-page apps). Finds more, takes longer."),
          O("mins", "Spider-Minuten max.", "Max spider minutes", "int", "-m {v}", 1,
            help_de="Wie viele Minuten der Spider die Seite höchstens durchläuft.",
            help_en="How many minutes the spider crawls the site at most."),
      ]),

    T("web-testssl", "testssl (TLS)", Category.WEB, "SSL/TLS", "testssl",
      Intensity.SAFE, [NEED_URL],
      ["testssl", "--quiet", "--color", "0", "{target}"],
      de="TLS-/Zertifikats-/Cipher-Prüfung der Seite.",
      en="TLS/cert/cipher check of the site.", default_enabled=True),
    T("web-sslyze", "sslyze (TLS-Analyse)", Category.WEB, "SSL/TLS", "sslyze",
      Intensity.SAFE, [NEED_URL],
      ["sslyze", "{target_hostport}"],
      de="Schnelle, detaillierte TLS-Konfigurationsanalyse.",
      en="Fast, detailed TLS configuration analysis."),

    T("web-gobuster", "gobuster (Verzeichnisse)", Category.WEB, "Content", "gobuster",
      Intensity.ACTIVE, [NEED_URL],
      ["gobuster", "dir", "-u", "{target}", "{options}", "-q", "-o", "{outfile}.txt"],
      de="Bruteforce von Verzeichnissen/Dateien.",
      en="Directory/file brute forcing.",
      options=[
          O("wordlist", "Wortliste", "Wordlist", "text", "-w {v}", "/usr/share/wordlists/dirb/common.txt",
            help_de="Wortliste für die Verzeichnis-/Dateisuche (Pfad im Container). common.txt ist klein und schnell; größere Listen finden mehr.",
            help_en="Word list for directory/file discovery (path in the container). common.txt is small and fast; larger lists find more."),
          O("delay", "Pause je Anfrage (z. B. 50ms)", "Delay per request", "text", "--delay {v}", "",
            help_de="Pause zwischen den Anfragen, z. B. 50ms — leiser und schonender. Leer = keine Pause.",
            help_en="Delay between requests, e.g. 50ms — quieter and gentler. Empty = no delay."),
      ]),
    T("web-ffuf", "ffuf (Fuzzing)", Category.WEB, "Content", "ffuf",
      Intensity.ACTIVE, [NEED_URL],
      ["ffuf", "-u", "{target}/FUZZ", "-w", "/usr/share/wordlists/dirb/common.txt", "-s", "{options}"],
      de="Schnelles Web-Fuzzing (Pfade/Parameter).",
      en="Fast web fuzzing (paths/params).",
      options=[O("rate", "Anfragen/s", "Requests/s", "int", "-rate {v}", 10,
                help_de="Höchstzahl der Anfragen pro Sekunde beim Fuzzing. Niedriger schont Ziel und Rate-Limits.",
                help_en="Maximum requests per second while fuzzing. Lower spares the target and rate limits.")]),
    T("web-feroxbuster", "feroxbuster (rekursiv)", Category.WEB, "Content", "feroxbuster",
      Intensity.ACTIVE, [NEED_URL],
      ["feroxbuster", "-u", "{target}", "-q", "-o", "{outfile}.txt", "{options}"],
      de="Rekursive Inhaltsentdeckung.", en="Recursive content discovery.",
      options=[O("rate", "Anfragen/s", "Requests/s", "int", "--rate-limit {v}", 10,
                help_de="Höchstzahl der Anfragen pro Sekunde bei der rekursiven Suche. Niedriger schont Ziel und Rate-Limits.",
                help_en="Maximum requests per second during recursive discovery. Lower spares the target and rate limits.")]),
    T("web-katana", "katana (Crawler)", Category.WEB, "Content", "katana",
      Intensity.SAFE, [NEED_URL],
      ["katana", "-u", "{target}", "-silent"],
      de="Crawlt die Seite und sammelt Endpunkte/URLs.",
      en="Crawls the site and collects endpoints."),

    T("web-wpscan", "wpscan (WordPress)", Category.WEB, "CMS", "wpscan",
      Intensity.ACTIVE, [NEED_URL, NEED_INTERNET],
      ["wpscan", "--url", "{target}", "--no-banner", "--format", "cli-no-color"],
      de="WordPress-Enumeration: Plugins, Themes, Nutzer, bekannte Lücken.",
      en="WordPress enumeration."),
    # web-droopescan entfernt (24.12.): in der Toolbox tot — Python 3.14 entfernte das
    # Modul 'imp', das droopescans 'cement'-Abhaengigkeit importiert. Wieder aufnehmen,
    # sobald das Image ein lauffaehiges droopescan enthaelt.

    T("web-dalfox", "dalfox (XSS)", Category.WEB, "Injection", "dalfox",
      Intensity.ACTIVE, [NEED_URL],
      ["dalfox", "url", "{target}"],
      de="Automatisierte XSS-Erkennung.", en="Automated XSS detection."),
    T("web-sqlmap", "sqlmap (SQL-Injection)", Category.WEB, "Injection", "sqlmap",
      Intensity.INTRUSIVE, [NEED_URL],
      ["sqlmap", "-u", "{target}", "--batch", "{options}"],
      de="Automatisierte SQL-Injection. NUR mit ausdrücklicher Freigabe (verändert evtl. Daten).",
      en="Automated SQL injection. ONLY with explicit permission.",
      options=[
          O("level", "Level", "Level", "int", "--level={v}", 1,
            help_de="Wie gründlich getestet wird (1–5): höhere Level prüfen mehr Stellen (Header, Cookies), dauern aber deutlich länger.",
            help_en="How thoroughly to test (1–5): higher levels probe more places (headers, cookies) but take much longer."),
          O("risk", "Risk", "Risk", "int", "--risk={v}", 1,
            help_de="Wie riskant die Tests sein dürfen (1–3): höheres Risiko nutzt auch Tests, die Daten verändern können. Nur mit Freigabe erhöhen.",
            help_en="How risky the tests may be (1–3): higher risk also uses tests that can modify data. Raise only with permission."),
      ]),

    T("web-subfinder", "subfinder (Subdomains, passiv)", Category.WEB, "DNS/Recon", "subfinder",
      Intensity.PASSIVE, [NEED_URL, NEED_INTERNET],
      ["subfinder", "-d", "{target_host}", "-silent"],
      de="Passive Subdomain-Suche (OSINT-Quellen). Bekommt den Host aus der Ziel-URL.",
      en="Passive subdomain discovery. Takes the host from the target URL."),
    T("web-dnsx", "dnsx (DNS-Auflösung)", Category.WEB, "DNS/Recon", "dnsx",
      Intensity.PASSIVE, [NEED_URL, NEED_INTERNET],
      ["bash", "-lc", "echo {target_host} | dnsx -a -aaaa -cname -ns -mx -txt -resp -silent"],
      de="Löst die DNS-Records des Hosts auf (A, AAAA, CNAME, NS, MX, TXT).",
      en="Resolves the host's DNS records (A, AAAA, CNAME, NS, MX, TXT)."),
]

# ------------------------------------------------- Web-Profile (Szenario × Stufe) ----
# Zwei getrennte Achsen: das „Szenario" bestimmt, WELCHE Prüfgruppen infrage kommen,
# die „Stufe", WIE intensiv. Das angewandte Profil ist die Schnittmenge beider.
# Intrusive Prüfungen (z. B. sqlmap) werden NIE automatisch gewählt — das bleibt ein
# bewusster, über das Autorisierungs-Gate abgesicherter Einzelklick.
#
# Szenario: (key, (Label de, en), erlaubte Gruppen | None = alle)
WEB_SCENARIOS = [
    ("general", ("Allgemein", "General"), None),
    ("static",  ("Statische Seite", "Static site"),
     {"Recon", "SSL/TLS", "Vuln", "Content", "DNS/Recon"}),
    ("cms",     ("CMS / WordPress", "CMS / WordPress"),
     {"Recon", "SSL/TLS", "Vuln", "CMS", "Content", "Injection", "DNS/Recon"}),
    ("api",     ("API / Headless", "API / headless"),
     {"Recon", "SSL/TLS", "Vuln", "Content", "Injection", "DNS/Recon"}),
]
# Stufe: (key, (Label de, en))
WEB_LEVELS = [
    ("quick",    ("Schnell", "Quick")),
    ("standard", ("Standard", "Standard")),
    ("thorough", ("Gründlich", "Thorough")),
]


def _web_level_ok(tool: Tool, level_key: str) -> bool:
    """Gehört das Tool zu dieser Stufe? Intrusiv ist auf jeder Stufe ausgeschlossen."""
    if tool.intensity == Intensity.INTRUSIVE:
        return False
    soft = tool.intensity in (Intensity.PASSIVE, Intensity.SAFE)
    if level_key == "quick":
        return soft                                   # nur passiv/sanft
    if level_key == "standard":
        return soft or tool.default_enabled           # + empfohlene aktive
    return True                                       # „gründlich": alle nicht-intrusiven


def web_profile_ids(scenario_key: str, level_key: str) -> set[str]:
    """IDs der Web-Tools, die ein Profil (Szenario × Stufe) auswählt."""
    groups = next((g for k, _l, g in WEB_SCENARIOS if k == scenario_key), None)
    return {t.id for t in WEB
            if (groups is None or t.group in groups) and _web_level_ok(t, level_key)}


# ------------------------------------------------------------------- Firmware ----
FW: list[Tool] = [
    T("fw-file", "file (Dateityp)", Category.FIRMWARE, "Info", "file",
      Intensity.PASSIVE, [NEED_FIRMWARE],
      ["file", "{firmware}"],
      de="Grundlegende Typ-/Formaterkennung.", en="Basic type/format detection.",
      default_enabled=True),
    T("fw-binwalk", "binwalk (Signaturen)", Category.FIRMWARE, "Analyse", "binwalk",
      Intensity.SAFE, [NEED_FIRMWARE],
      ["binwalk", "{firmware}"],
      de="Erkennt eingebettete Dateisysteme, Kerne, Komprimierung, Offsets.",
      en="Detects embedded filesystems, kernels, compression.", default_enabled=True),
    T("fw-binwalk-entropy", "binwalk Entropie", Category.FIRMWARE, "Analyse", "binwalk",
      Intensity.SAFE, [NEED_FIRMWARE],
      ["binwalk", "-E", "{firmware}"],
      de="Entropiekurve — zeigt verschlüsselte/komprimierte Bereiche.",
      en="Entropy curve — shows encrypted/compressed regions."),
    T("fw-binwalk-extract", "binwalk Extraktion", Category.FIRMWARE, "Extraktion", "binwalk",
      Intensity.SAFE, [NEED_FIRMWARE],
      ["binwalk", "-e", "--run-as=root", "--directory", "/out", "{firmware}"],
      de="Extrahiert erkannte Bestandteile nach /out.",
      en="Extracts detected parts to /out.", default_enabled=True),
    T("fw-unblob", "unblob (Extraktion)", Category.FIRMWARE, "Extraktion", "unblob",
      Intensity.SAFE, [NEED_FIRMWARE],
      ["unblob", "--extract-dir", "/out", "{firmware}"],
      de="Moderner, rekursiver Extraktor (viele Formate).",
      en="Modern recursive extractor (many formats)."),
    T("fw-strings", "strings (lesbare Texte)", Category.FIRMWARE, "Analyse", "strings",
      Intensity.PASSIVE, [NEED_FIRMWARE],
      ["bash", "-lc", "strings -n 8 {firmware} | tee /out/strings.txt | tail -n 80"],
      de="Lesbare Zeichenketten (URLs, Pfade, evtl. Keys).",
      en="Readable strings (URLs, paths, maybe keys)."),
    T("fw-fsaudit", "Dateisystem-Audit (nach Extraktion)", Category.FIRMWARE, "Analyse", "bash",
      Intensity.SAFE, [NEED_FIRMWARE],
      ["bash", "-lc",
       "binwalk -e --run-as=root --directory /out {firmware} >/dev/null 2>&1; d=$(ls -d /out/_* 2>/dev/null | head -1); "
       "[ -z \"$d\" ] && { echo 'Keine Extraktion gefunden'; exit 0; }; "
       "echo '== Passwort-/Account-Dateien =='; find \"$d\" -type f \\( -name 'shadow*' -o -name 'passwd*' -o -name '*.htpasswd' \\) -exec ls -l {} \\; 2>/dev/null; "
       "echo '== Private Schluessel / Zertifikate =='; grep -rslE 'BEGIN ([A-Z ]+)?PRIVATE KEY|BEGIN CERTIFICATE' \"$d\" 2>/dev/null | head -50; "
       "echo '== Configs mit Geheimnissen =='; grep -rsliE 'password|passwd|secret|api[_-]?key|token' \"$d\" --include='*.conf' --include='*.cfg' --include='*.ini' --include='*.env' 2>/dev/null | head -50; "
       "echo '== Auffaellige Dienste =='; find \"$d\" -type f \\( -name 'telnetd' -o -name 'dropbear*' -o -name 'busybox' -o -name 'sshd' \\) 2>/dev/null"],
      de="Extrahiert und durchsucht das Dateisystem nach Passwörtern, Schlüsseln, Configs und auffälligen Diensten (eingebaut, ohne externes firmwalker).",
      en="Extracts and searches the filesystem for passwords, keys, configs and risky services (built-in)."),
    T("fw-checksec", "checksec (Binär-Härtung)", Category.FIRMWARE, "Binär", "checksec",
      Intensity.SAFE, [NEED_FIRMWARE],
      ["bash", "-lc",
       "binwalk -e --run-as=root --directory /out {firmware} >/dev/null 2>&1; "
       "find /out -type f 2>/dev/null | while read f; do file \"$f\" | grep -q ELF && checksec --file=\"$f\" 2>/dev/null; done | head -200 || echo 'keine ELF-Dateien'"],
      de="Prüft ELF-Schutzmechanismen (NX, PIE, RELRO, Canary) extrahierter Binaries.",
      en="Checks ELF hardening (NX, PIE, RELRO, canary)."),
    T("fw-cvebintool", "cve-bin-tool (bekannte CVEs)", Category.FIRMWARE, "CVE", "cve-bin-tool",
      Intensity.SAFE, [NEED_FIRMWARE, NEED_INTERNET],
      ["cve-bin-tool", "--quiet", "--offline", "{firmware}"],
      de="Sucht Komponenten mit bekannten CVEs (openssl, busybox, zlib …).",
      en="Finds components with known CVEs."),
    T("fw-trufflehog", "trufflehog (Secrets)", Category.FIRMWARE, "Secrets", "trufflehog",
      Intensity.SAFE, [NEED_FIRMWARE],
      ["bash", "-lc",
       "binwalk -e --run-as=root --directory /out {firmware} >/dev/null 2>&1; trufflehog filesystem /out --no-update 2>/dev/null | head -200 || echo 'nichts gefunden'"],
      de="Sucht Zugangsdaten/Keys im extrahierten Dateisystem.",
      en="Searches for credentials/keys in the extracted filesystem."),
    T("fw-emba", "EMBA (Gesamtanalyse)", Category.FIRMWARE, "Gesamtanalyse", "emba",
      Intensity.AGGRESSIVE, [NEED_FIRMWARE],
      # Aufruf baut emba_backend.run_argv (engine="emba"); command nur zur Doku.
      ["emba", "-i", "-F", "-f", "{firmware}", "-l", "/out/emba",
       "-p", "./scan-profiles/secsuite-static.emba"],
      de="Umfassender Firmware-Analyzer: Extraktion, Binär-Härtung, Konfig-/Credential-"
         "Checks und CVE-Abgleich. Läuft im eigenen EMBA-Image (privilegiert). Standard "
         "ist das statische Profil (ohne System-Emulation, ~25 min, vollständiger "
         "Abschlussbericht). Passwort-Cracking (John) ist ein eigenes Profil und wird "
         "über das John-Zeitbudget begrenzt. Bericht unter <Ausgabe>/emba.",
      en="Comprehensive firmware analyzer in its own privileged EMBA image. Default is "
         "the static profile (no system emulation, full final report). Password "
         "cracking (John) is a separate profile, bounded by the John budget. Report "
         "under <out>/emba.",
      image=EMBA_IMAGE, engine="emba",
      options=[
          O("profile", "Profil", "Profile", "choice", "{v}",
            default="./scan-profiles/secsuite-static.emba",
            choices=[("./scan-profiles/secsuite-static.emba", "Statisch (schnell, vollständig)"),
                     ("./scan-profiles/secsuite-static-crack.emba", "Statisch + Passwort-Cracking (John)"),
                     ("./scan-profiles/quick-sbom.emba", "Schnell (SBOM)"),
                     ("./scan-profiles/default-scan.emba", "Standard (mit Emulation + Cracking, langsam)"),
                     ("./scan-profiles/default-scan-long.emba", "Gründlich (sehr langsam)")],
            help_de="EMBA-Scan-Profil. Statisch (Standard) ist vollständig ohne System-Emulation und am robustesten; Cracking, SBOM, Emulation und Gründlich sind spezieller bzw. deutlich langsamer.",
            help_en="EMBA scan profile. Static (default) is complete without system emulation and most robust; cracking, SBOM, emulation and thorough are more specialized or much slower."),
          O("timeout_min", "Zeitlimit gesamt (Min., 0 = ohne)", "Overall limit (min, 0 = none)",
            "int", "{v}", 75,
            help_de="Wanduhr-Obergrenze für den gesamten EMBA-Lauf. Danach wird der Container hart gestoppt (die statische Analyse ist dann längst fertig). 0 = ohne Limit.",
            help_en="Wall-clock cap for the whole EMBA run. After that the container is stopped hard (static analysis is long done by then). 0 = no limit."),
          O("crack_min", "John-Zeitbudget (Min., 0 = EMBA-Standard)",
            "John budget (min, 0 = EMBA default)", "int", "{v}", 10,
            help_de="Zeitbudget für das Passwort-Cracking-Modul (John). Nur bei einem Cracking-Profil wirksam. 0 = EMBAs eigener Standard (1 h).",
            help_en="Time budget for the password-cracking module (John). Only effective with a cracking profile. 0 = EMBA default (1 h)."),
      ]),
]


def all_tools() -> list[Tool]:
    return NET + WEB + FW


def tools_for(category: Category) -> list[Tool]:
    return [t for t in all_tools() if t.category == category]


def groups_for(category: Category) -> list[str]:
    seen: list[str] = []
    for t in tools_for(category):
        if t.group not in seen:
            seen.append(t.group)
    return seen


if __name__ == "__main__":
    for cat in Category:
        ts = tools_for(cat)
        print(f"{cat.value}: {len(ts)} Tools, Gruppen: {groups_for(cat)}")
