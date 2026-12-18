# SecSuite — Pentest-Toolbox
#
# Kali-basiert, explizite Paketlisten (nachvollziehbar, kleiner als die
# kali-tools-*-Metapakete). Aufbau in zwei Zonen:
#   1. STATISCH  — Basis + alle apt-Pakete (ändern sich selten; bleiben im Cache).
#   2. DYNAMISCH — ab `ARG REFRESH`: Tools mit @latest / git HEAD + nuclei-Templates.
#
# Bauen/Aktualisieren über toolbox/build.sh:
#   build    normaler Bau (Cache nutzen)
#   update   --pull --no-cache  (Kali-Basis + ALLES frisch)
#   refresh  --build-arg REFRESH=<zeit>  (nur die DYNAMISCHE Zone neu)
FROM kalilinux/kali-rolling

ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-c"]

# ============================= STATISCHE ZONE ================================
# --- Basis -------------------------------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl wget git jq unzip gnupg bash coreutils procps \
      python3 python3-pip pipx golang-go \
    && rm -rf /var/lib/apt/lists/*

# --- Netz: Discovery / Ports / Dienste --------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
      nmap arp-scan netdiscover fping masscan \
      smbmap nbtscan onesixtyone snmp snmp-mibs-downloader nfs-common ike-scan \
      sslscan dnsutils iproute2 \
      smbclient samba-common-bin \
    && rm -rf /var/lib/apt/lists/*

# --- Web ---------------------------------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
      nikto whatweb wafw00f gobuster ffuf feroxbuster sqlmap wpscan \
    && rm -rf /var/lib/apt/lists/*

# --- Passwörter / Brute (geschützt) + Wortlisten -----------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
      hydra seclists wordlists dirb \
    && rm -rf /var/lib/apt/lists/* \
    && ( [ -f /usr/share/wordlists/rockyou.txt.gz ] && gunzip -f /usr/share/wordlists/rockyou.txt.gz || true )

# --- Firmware ----------------------------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
      binwalk checksec yara foremost sleuthkit \
    && rm -rf /var/lib/apt/lists/*

# --- testssl (Binary heißt 'testssl') ---------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends testssl.sh \
    && rm -rf /var/lib/apt/lists/*

# --- OWASP ZAP (optional, schwer) -------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends zaproxy \
    && rm -rf /var/lib/apt/lists/* || true

# --- Python-Tools (pipx) -----------------------------------------------------
ENV PIPX_HOME=/opt/pipx PIPX_BIN_DIR=/usr/local/bin PATH="/usr/local/bin:${PATH}"
RUN pipx install sslyze       || true \
 && pipx install cve-bin-tool || true \
 && pipx install droopescan   || true \
 && pipx install unblob       || true

# ============================= DYNAMISCHE ZONE ==============================
# Ab hier bricht `refresh` (ARG REFRESH ändert sich) den Cache auf: alles unten
# wird neu gebaut, die statische Zone darüber bleibt im Cache.
ARG REFRESH=0

# --- ProjectDiscovery + weitere Go-Tools (@latest) --------------------------
ENV GOBIN=/usr/local/bin GOPATH=/root/go
RUN echo "REFRESH=${REFRESH}" \
 && go install github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest       || true \
 && go install github.com/projectdiscovery/httpx/cmd/httpx@latest            || true \
 && go install github.com/projectdiscovery/katana/cmd/katana@latest          || true \
 && go install github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest || true \
 && go install github.com/projectdiscovery/dnsx/cmd/dnsx@latest              || true \
 && go install github.com/hahwul/dalfox/v2@latest                            || true
RUN nuclei -update-templates -silent || true

# --- trufflehog (neueste Release) -------------------------------------------
RUN curl -sSfL https://raw.githubusercontent.com/trufflesecurity/trufflehog/main/scripts/install.sh \
      | sh -s -- -b /usr/local/bin || true

# --- enum4linux-ng (nur auf GitHub, git HEAD) -------------------------------
RUN rm -rf /opt/enum4linux-ng \
 && git clone --depth 1 https://github.com/cddmp/enum4linux-ng /opt/enum4linux-ng \
 && pip install --break-system-packages -r /opt/enum4linux-ng/requirements.txt \
 && chmod +x /opt/enum4linux-ng/enum4linux-ng.py \
 && ln -sf /opt/enum4linux-ng/enum4linux-ng.py /usr/local/bin/enum4linux-ng
# firmwalker: Original-Repo (craigz28) ist offline -> ersetzt durch das
# eingebaute "Dateisystem-Audit" im Katalog (tool_registry: fw-fsaudit).

WORKDIR /out
CMD ["bash"]
