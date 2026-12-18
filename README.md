# SecSuite

Grafischer **Leitstand** für **autorisierte** Sicherheitsprüfungen. Unter einer
PySide6-Oberfläche bündelt SecSuite drei Aufgabentypen (lokales Netz, Webseite,
Firmware), eine Docker-Pentest-Toolbox, zwei Sidecar-Images (OWASP ZAP, EMBA) und
eine lokale KI-Auswertung über ein OpenAI-kompatibles Endpoint. Optional lässt sich
**ARTEX** (LLM-gesteuerte Pentest-Agenten) als Bridge starten.

> ⚠️ **Nur für autorisierte Nutzung.** Dieses Werkzeug führt aktive
> Sicherheitsprüfungen durch. Prüfe ausschließlich Systeme, für die du eine
> **ausdrückliche, schriftliche Erlaubnis** hast. Vor jedem Lauf steht ein
> Autorisierungs-Dialog; intrusive Werkzeuge (Brute-Force/Exploitation) sind
> standardmäßig aus. Die Verantwortung für den rechtmäßigen Einsatz liegt bei dir.

Dieses Repo enthält die **Quellen und den Aufbauweg**, nicht das fertig gebaute
System. Nach dem Klonen baust du mit einem Skript einen lauffähigen Stand
(siehe [Schnellstart](#schnellstart)).

---

## Was es kann

| Reiter | Eingabe | Beispiele aus dem Katalog |
|---|---|---|
| **Lokales Netz** | Interface-Mehrfachauswahl (inkl. USB `enx…`, live) + Zieladressen | nmap (Discovery/Ports/Dienste/Vuln), arp-scan, masscan, enum4linux-ng, snmp, ike-scan, testssl |
| **Webseite** | URL(s) | nuclei, nikto, ZAP-Baseline, whatweb, httpx, gobuster/ffuf/feroxbuster, wpscan, testssl/sslyze, dalfox, (sqlmap\*) |
| **Firmware** | Datei | binwalk (+Extraktion/Entropie), unblob, checksec, cve-bin-tool, trufflehog, strings, Dateisystem-Audit, **EMBA** (eigenes Image) |

`*` intrusive Werkzeuge sind **standardmäßig aus** und erfordern eine ausdrückliche
Bestätigung im Autorisierungs-Dialog.

## Architektur

```
 PySide6-GUI (secsuite/ui)
   ├─ ModelBar     → ki_backend (LLM-Endpoint, optional Router)  +  artex_backend (Profil/Start/Stop)
   ├─ ScanPanel ×3 → tool_registry (deklarativer Katalog)
   │                   └─ runner (QThread)  → docker_backend → Toolbox-Container
   └─ Ergebnis/Log → ai_analysis → OpenAI-kompatibles Endpoint (lokal)
```

- **Alles bleibt lokal.** Die KI-Auswertung geht an das in der Config eingetragene
  Endpoint (Referenz: ein lokaler Server auf `127.0.0.1`).
- **Netz-Scans** laufen im Toolbox-Container mit `--network host` und
  `NET_RAW/NET_ADMIN`, damit die echten Interfaces (auch USB-Adapter) sichtbar sind.
- **Web/Firmware** laufen im Standard-Bridge-Netz (Internet für Templates/CVE-DB).

## Voraussetzungen

- **Docker** (für Toolbox und Sidecar-Images),
- **Python 3.11+** (die Config nutzt `tomllib`),
- **git**,
- ein **OpenAI-kompatibles LLM-Endpoint** für die KI-Auswertung — siehe
  [MODELS.md](MODELS.md). Ohne Endpoint laufen alle Scans; nur „Mit KI auswerten"
  bleibt dann leer.

## Schnellstart

```sh
git clone <dieses-repo> SecSuite && cd SecSuite
./bootstrap.sh                 # Python-venv, Config, EMBA (gepinnt), Toolbox-Image, Sidecars
# Danach config.toml anpassen (LLM-Endpoint, Pfade, Branding), dann:
./run.sh                       # oder: .venv/bin/python -m secsuite
```

`bootstrap.sh` kennt Flags für einen gestuften Aufbau:

```sh
./bootstrap.sh --with-feeds    # zusätzlich EMBAs CVE-/EPSS-Feeds (mehrere GB)
./bootstrap.sh --no-toolbox    # Toolbox-Image NICHT bauen (spart Zeit/Platz)
./bootstrap.sh --no-sidecars   # ZAP/EMBA-Images NICHT ziehen
./bootstrap.sh --no-emba       # EMBA auslassen
```

## Konfiguration

Alle maschinen- und personenspezifischen Angaben stehen in **`config.toml`** (lokal,
nicht eingecheckt). Vorlage und Doku: [`config.example.toml`](config.example.toml).
`bootstrap.sh` legt beim ersten Lauf eine `config.toml` aus der Vorlage an.

```toml
[branding]
app_name = "SecSuite"      # Fenstertitel / Anzeigename
org      = "SecSuite"
logo     = ""              # optionaler Pfad zu einem Logo (z. B. branding/logo.png)

[paths]
ki_dir    = ""             # optional: Verzeichnis mit einem Router-Skript "ki"
artex_dir = ""             # optional: ARTEX-Projektverzeichnis

[llm]
host = "127.0.0.1"
port = 8090
# ... Modelle: siehe config.example.toml und MODELS.md

[network]
protected_interfaces = []  # z. B. ["eno1"] — werden nie zum Scannen umkonfiguriert
```

### Branding

Das öffentliche Repo ist neutral („SecSuite"). Für eine eigene Version trägst du in
`[branding]` deinen Namen, deine Organisation und optional ein **Logo** ein; die GUI
zeigt den Titel und (falls vorhanden) das Logo. `config.toml` und der Ordner
`branding/` sind gitignored — dein Branding bleibt lokal.

### Modelle

Welches KI-Modell SecSuite nutzt, legst du in `[llm]` fest. Die Suite spricht jedes
OpenAI-kompatible Endpoint an (llama.cpp, Ollama, vLLM, LM Studio, …). Empfehlungen,
Referenz-Hardware und Download-Links der getesteten Modelle: **[MODELS.md](MODELS.md)**.

## Toolbox & Sidecars

Die **Kali-Toolbox** wird aus [`toolbox/Dockerfile`](toolbox/Dockerfile) gebaut
(`toolbox/build.sh`, von `bootstrap.sh` aufgerufen). Jeder Lauf baut unter einem
**datierten Tag**; `:latest` wird erst nach bestandenem Smoke-Test umgehängt — der
Rückschritt ist ein `docker tag`. Dasselbe geht in der GUI unter **„Toolbox …"**
(Status, Tools prüfen, Bauen/Update/Refresh, auf einen früheren Stand zurücksetzen).

Zwei Werkzeuge laufen bewusst in **eigenen Images**:

- **OWASP ZAP** (`ghcr.io/zaproxy/zaproxy:stable`) — Web-DAST (Spider + Passiv-Regeln),
  Bericht als JSON+HTML.
- **EMBA** (`embeddedanalyzer/emba`) — Firmware-Gesamtanalyse. Das Image trägt nur die
  Toolchain; der EMBA-Code kommt aus einem **geklonten Repo** (`toolbox/emba-src`),
  an einem **festen Commit** und mit SecSuite-Overlay versehen (siehe unten).

### EMBA-Overlay (wichtig)

EMBA wird am gepinnten Commit geklont und bekommt ein kleines Overlay aus dem Repo:

- zwei Scan-Profile (`secsuite-static.emba`, `secsuite-static-crack.emba`) — statische
  Analyse **ohne** die hänganfällige Usermode-Emulation;
- ein Patch für das John-the-Ripper-Modul (S109), der dessen Laufzeit per
  `JTR_TIMEOUT` begrenzbar macht (GUI-Option „John-Zeitbudget").

Diese liegen unter [`toolbox/emba-overlay/`](toolbox/emba-overlay/) und werden von
`setup/emba.sh` nach dem Klonen angewendet (der Klon selbst ist gitignored).

```sh
setup/emba.sh                 # klonen + pinnen + Overlay + Patch
setup/emba.sh --with-feeds    # zusätzlich CVE-/EPSS-Feeds (NVD + EPSS, mehrere GB)
```

Fehlen die Feeds, läuft die statische Analyse vollständig, nur ohne CVE-Abgleich.
Logs eines **abgebrochenen** EMBA-Laufs sind kurz root-owned; die Suite gibt die
Rechte nach jedem Lauf automatisch zurück (`emba_backend.restore_ownership`).

## ARTEX (optional)

[ARTEX](https://github.com/BaaRai/ARTEX) ist ein eigenständiges Projekt für
LLM-gesteuerte Pentest-Agenten (AGPL-3.0). SecSuite kann es als Bridge starten/stoppen
und das aktive LLM-Profil umschalten — braucht es aber nicht. Bereitstellen:

```sh
setup/artex.sh [ZIELVERZEICHNIS]   # klont ARTEX, nennt die nötigen config.toml-Einträge
```

Danach `paths.artex_dir` in der Config setzen. Ohne ARTEX bleiben nur die
ARTEX-Knöpfe inaktiv.

## Bedienung

1. **Modell** oben wählen. „mit unzensiert wiederholen" schaltet schnell auf das
   Fallback-Modell, falls das Regelmodell eine Aufgabe verweigert (ein automatischer
   Fallback bei Verweigerung ist technisch nicht möglich).
2. **ARTEX** bei Bedarf starten/öffnen.
3. Reiter wählen, Ziele/Interfaces/Datei angeben, Prüfungen anhaken („Empfohlene"
   setzt einen sinnvollen Standard), **Starten**.
4. Autorisierung bestätigen → Live-Log im Reiter **Ergebnisse/Log** →
   **Mit KI auswerten** fasst die Ausgabe strukturiert zusammen.

Ergebnisse landen unter `~/SecSuite-Ergebnisse/<Zeitstempel>-<typ>/`.

## Sicherheit & gute Praxis

- **Geschützte Interfaces** (`[network].protected_interfaces`) werden nur gelesen und
  nie zum Scannen umkonfiguriert; sie sind in der Liste als *geschützt* markiert.
- **Autorisierungs-Gate** vor jedem Lauf; intrusive Tools aus, bis bewusst gewählt.
- Nur eigene oder schriftlich freigegebene Ziele prüfen.
- Beachte Rate-Limits/Sperren der Zielseite und deines Providers (passive Läufe,
  Request-Budgets).

## Projektstruktur

```
secsuite/
  __main__.py  config.py  deps.py  settings.py  theme.py  i18n.py  models.py  tool_registry.py
  backend/  net_interfaces.py  docker_backend.py  ki_backend.py  artex_backend.py
            authz.py  ai_analysis.py  cmdbuild.py  runner.py  parsers.py  emba_backend.py
  ui/       model_bar.py  scan_panel.py  toolbox_dialog.py  main_window.py
scripts/    artex_ctl.sh  nginx-ki-proxy.conf
setup/      emba.sh  pull-sidecars.sh  artex.sh
toolbox/    Dockerfile  build.sh  emba-overlay/ (Profile + Patch)  emba-src/ (Klon, nicht eingecheckt)
bootstrap.sh  run.sh  config.example.toml  requirements.txt  MODELS.md  LICENSE
```

## Lizenz

MIT — siehe [LICENSE](LICENSE). EMBA, ARTEX und die Docker-Images stehen unter ihren
eigenen Lizenzen (EMBA: GPLv3, ARTEX: AGPL-3.0); sie werden hier nur eingebunden bzw.
zur Laufzeit geklont/gezogen, nicht mitgeliefert.
