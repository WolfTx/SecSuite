<!-- Language / Sprache -->
[English](README.md) · **Deutsch**

# SecSuite

<p align="center">
  <a href="LICENSE"><img alt="Lizenz: MIT" src="https://img.shields.io/badge/License-MIT-3fb950"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white">
  <img alt="GUI: PySide6" src="https://img.shields.io/badge/GUI-PySide6-41CD52?logo=qt&logoColor=white">
  <img alt="Plattform: Linux" src="https://img.shields.io/badge/Platform-Linux-6E7681?logo=linux&logoColor=white">
  <img alt="Nutzung: nur autorisiert" src="https://img.shields.io/badge/Use-authorized%20only-d29922">
</p>

![SecSuite — der Bereich Website: Adresse eingeben, Prüfungen wählen, starten und die Ausgabe lokal per KI auswerten](docs/img/secsuite-web.png)

Grafischer **Leitstand** für **autorisierte** Sicherheitsprüfungen. Unter einer
PySide6-Oberfläche bündelt SecSuite drei Aufgabentypen (lokales Netz, Webseite,
Firmware), eine Docker-Pentest-Toolbox, zwei Sidecar-Images (OWASP ZAP, EMBA) und
eine lokale KI-Auswertung über ein OpenAI-kompatibles Endpoint. Optional lassen sich
**ARTEX** (LLM-gesteuerte Pentest-Agenten), **strix** (agentischer Pentest) und
**Xalgorix** (KI-gesteuerter Web-Pentest im eigenen Image, mit eingebautem Verifier)
als Bridge starten.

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

| Bereich | Eingabe | Beispiele aus dem Katalog |
|---|---|---|
| **Lokales Netz** | Interface-Mehrfachauswahl (inkl. USB `enx…`, live) + Zieladressen | nmap (Discovery/Ports/Dienste/Vuln), arp-scan, masscan, enum4linux-ng, snmp, ike-scan, testssl |
| **Webseite** | URL(s) | nuclei, nikto, ZAP-Baseline, whatweb, httpx, gobuster/ffuf/feroxbuster, wpscan, testssl/sslyze, dalfox, (sqlmap\*) |
| **Firmware** | Datei | binwalk (+Extraktion/Entropie), unblob, checksec, cve-bin-tool, trufflehog, strings, Dateisystem-Audit, **EMBA** (eigenes Image) |

`*` intrusive Werkzeuge sind **standardmäßig aus** und erfordern eine ausdrückliche
Bestätigung im Autorisierungs-Dialog.

## Architektur

```
 PySide6-GUI (secsuite/ui)
   ├─ Sidebar      → Bereiche, ARTEX/strix/Xalgorix/Toolbox/Updates, Engine-Karte (Start/Stop, Speicher)
   ├─ ModelBar     → Kopfzeile: KI-Modell, Fallback, LLM-Parameter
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
  [MODELS.de.md](MODELS.de.md). Ohne Endpoint laufen alle Scans; nur „Mit KI auswerten“
  bleibt dann leer.

## Schnellstart

```sh
git clone <dieses-repo> SecSuite && cd SecSuite
./install.sh                   # geführter Installer mit Menü (fragt alles Nötige ab)
./run.sh                       # oder: .venv/bin/python -m secsuite
```

`install.sh` ist der empfohlene Weg für einen Menschen: Es prüft die Voraussetzungen,
fragt die nötigen Angaben ab, **schreibt** daraus die `config.toml`, legt die
Python-Umgebung an und baut die Frameworks. Es ist wiederholbar — ein zweiter Lauf
erkennt Vorhandenes. Für eine unbeaufsichtigte Installation (CI, Skripte) gibt es
stattdessen `bootstrap.sh` (siehe unten), das mit festen Vorgaben arbeitet und nichts
fragt.

## Geführter Installer (`install.sh`)

Ohne Argumente erscheint das Menü; die Sprache folgt deiner Locale und lässt sich
erzwingen:

```sh
./install.sh            # Menü (Sprache automatisch; --de / --en erzwingt)
./install.sh --all      # geführte Komplettinstallation ohne Menü
./install.sh --help
```

Das Menü bietet jeden Schritt einzeln an, sodass sich ein Teil wiederholen oder
reparieren lässt:

1. **Komplettinstallation (geführt)** — Voraussetzungen → Konfiguration → `.venv` → EMBA → Toolbox → Sidecars
2. **Nur Konfiguration** (`config.toml`)
3. **Python-Umgebung** (`.venv` + Abhängigkeiten)
4. **EMBA** (Klon am gepinnten Commit + Overlay)
5. **EMBA + CVE/EPSS Feeds** (mehrere GB)
6. **Toolbox-Image**
7. **Sidecar-Images** (ZAP, EMBA)
8. **ARTEX** (optional)
9. **Status anzeigen**

Der **Konfigurations-Assistent** fragt nach Branding (Name, Organisation, optional
Logo), dem LLM-Endpoint (Host, Port, Modell-Schlüssel/-Anzeigename und dem
Profil-/Modellnamen, den dein Endpoint erwartet), einer optionalen zweiten Engine
*gufo* (Port + Modell), den Pfaden zu externen Diensten (`ki_dir`, `gufo_dir`,
`strix_dir`, `artex_dir` — leer = aus), den geschützten Netzwerk-Interfaces und der
Skalierung. Er schreibt `config.toml`, sichert eine vorhandene nach `config.toml.bak`
und prüft, dass das Ergebnis gültiges TOML ist.

### Unbeaufsichtigte Installation (`bootstrap.sh`)

```sh
./bootstrap.sh                 # Python-venv, Config aus der Vorlage, EMBA (gepinnt), Toolbox-Image, Sidecars
./bootstrap.sh --with-feeds    # zusätzlich EMBAs CVE-/EPSS-Feeds (mehrere GB)
./bootstrap.sh --no-toolbox    # Toolbox-Image NICHT bauen
./bootstrap.sh --no-sidecars   # ZAP/EMBA-Images NICHT ziehen
./bootstrap.sh --no-emba       # EMBA auslassen
```

`bootstrap.sh` legt beim ersten Lauf eine `config.toml` aus
[`config.example.toml`](config.example.toml) an; danach anpassen.

## Konfiguration

Alle maschinen- und personenspezifischen Angaben stehen in **`config.toml`** (lokal,
nicht eingecheckt). Vorlage und Doku: [`config.example.toml`](config.example.toml).

```toml
[branding]
app_name = "SecSuite"      # Fenstertitel / Anzeigename
org      = "SecSuite"
logo     = ""              # optionaler Pfad zu einem Logo (z. B. branding/logo.png)

[paths]
ki_dir    = ""             # optional: Verzeichnis mit einem Router-Skript "ki"
gufo_dir  = ""             # optional: Verzeichnis eines zweiten LLM-Starters "gufo"
strix_dir = ""             # optional: Clone von usestrix/strix (mit Wrapper strix-ki)
artex_dir = ""             # optional: ARTEX-Projektverzeichnis

[llm]
host = "127.0.0.1"
port = 8090
# ... Modelle: siehe config.example.toml und MODELS.de.md

[network]
protected_interfaces = []  # z. B. ["eno1"] — werden nie zum Scannen umkonfiguriert
```

### Größe der Oberfläche

`[ui] scale` skaliert die ganze GUI, z. B. `1.5` auf einem 4K-Monitor, den der Desktop
nicht selbst skaliert. `0` übernimmt die Einstellung des Systems. In der GUI lässt sich
die Größe unten in der Seitenleiste umschalten; diese Wahl geht der Config vor.

### Branding

Das öffentliche Repo ist neutral („SecSuite“). Für eine eigene Version trägst du in
`[branding]` deinen Namen, deine Organisation und optional ein **Logo** ein; die GUI
zeigt den Titel und (falls vorhanden) das Logo. `config.toml` und der Ordner
`branding/` sind gitignored — dein Branding bleibt lokal.

### Modelle

Welches KI-Modell SecSuite nutzt, legst du in `[llm]` fest. Die Suite spricht jedes
OpenAI-kompatible Endpoint an (llama.cpp, Ollama, vLLM, LM Studio, …). Empfehlungen,
Referenz-Hardware und Download-Links der getesteten Modelle: **[MODELS.de.md](MODELS.de.md)**.

## Toolbox & Sidecars

Die **Kali-Toolbox** wird aus [`toolbox/Dockerfile`](toolbox/Dockerfile) gebaut
(`toolbox/build.sh`, vom Installer aufgerufen). Jeder Lauf baut unter einem
**datierten Tag**; `:latest` wird erst nach bestandenem Smoke-Test umgehängt — der
Rückschritt ist ein `docker tag`. Dasselbe geht in der GUI unter **„Toolbox“**
(Status, Tools prüfen, Bauen/Update/Refresh, auf einen früheren Stand zurücksetzen).

Zwei Werkzeuge laufen bewusst in **eigenen Images**:

- **OWASP ZAP** (`ghcr.io/zaproxy/zaproxy:stable`) — Web-DAST (Spider + Passiv-Regeln),
  Bericht als JSON+HTML.
- **EMBA** (`embeddedanalyzer/emba`) — Firmware-Gesamtanalyse. Das Image trägt nur die
  Toolchain; der EMBA-Code kommt aus einem **geklonten Repo** (`toolbox/emba-src`),
  an einem **festen Commit** und mit SecSuite-Overlay versehen (siehe unten).

Ein drittes eigenes Image, **Xalgorix** (KI-gesteuerter Web-Pentest), ist **optional**
und groß und wird deshalb **nicht** vom Standard-Sidecar-Schritt gezogen. Hole es bei
Bedarf unter **„Toolbox“** oder mit `setup/update.sh apply xalgorix`; Einzelheiten unter
[Xalgorix](#xalgorix-optional) weiter unten.

### EMBA-Overlay (wichtig)

EMBA wird am gepinnten Commit geklont und bekommt ein kleines Overlay aus dem Repo:

- zwei Scan-Profile (`secsuite-static.emba`, `secsuite-static-crack.emba`) — statische
  Analyse **ohne** die hänganfällige Usermode-Emulation;
- ein Patch für das John-the-Ripper-Modul (S109), der dessen Laufzeit per
  `JTR_TIMEOUT` begrenzbar macht (GUI-Option „John-Zeitbudget“).

Diese liegen unter [`toolbox/emba-overlay/`](toolbox/emba-overlay/) und werden von
`setup/emba.sh` nach dem Klonen angewendet (der Klon selbst ist gitignored).

```sh
setup/emba.sh                 # klonen + pinnen + Overlay + Patch
setup/emba.sh --with-feeds    # zusätzlich CVE-/EPSS-Feeds (NVD + EPSS, mehrere GB)
```

Fehlen die Feeds, läuft die statische Analyse vollständig, nur ohne CVE-Abgleich.
Logs eines **abgebrochenen** EMBA-Laufs sind kurz root-owned; die Suite gibt die
Rechte nach jedem Lauf automatisch zurück (`emba_backend.restore_ownership`).

## Updates & Frameworks aktuell halten

SecSuite kann jedes eingebundene Framework gegen den neuesten Stand prüfen und auf
Wunsch neu bauen — aus der GUI oder auf der Kommandozeile. **Prüfen** ist jederzeit
möglich; das **Anwenden** eines Updates ist immer ein bewusster Klick.

In der GUI öffnet **„Updates“** in der Seitenleiste einen Dialog, der jede Komponente
mit installierter und verfügbarer Version und einem Zustand zeigt (aktuell / veraltet /
unbekannt / fehlt), je einen **Anwenden**-Knopf und einen Schalter **Automatisch
prüfen**. Die automatische Prüfung **meldet nur**: Sie sieht im Hintergrund selten nach
neuen Ständen und zeigt eine Zahl an — angewendet wird nie von selbst.

Auf der Kommandozeile:

```sh
setup/update.sh                 # Menü (prüfen + gezielt anwenden)
setup/update.sh check           # Status aller Komponenten (mit Netzabfrage)
setup/update.sh check --local   # Status nur lokal (keine Netzabfrage)
setup/update.sh apply <key>     # eine Komponente aktualisieren/neu bauen
#   keys: secsuite emba toolbox zap emba-image xalgorix pydeps artex
```

`ki`, `gufo` und `strix` werden nur zur Anzeige geführt: Sie werden außerhalb, im
Projekt local-AI, verwaltet und hier bewusst **nicht** aktualisiert.

## Hilfe in der Anwendung

Neben jeder nicht selbsterklärenden Option steht ein kleines **Fragezeichen im Kreis
(ⓘ)**. Ein Klick öffnet eine kurze Erklärung in der eingestellten Sprache; der Link
**„mehr …“** darin öffnet das vollständige Handbuch und springt zum passenden
Abschnitt. Das Handbuch liegt unter [`docs/HELP.de.md`](docs/HELP.de.md) und
[`docs/HELP.en.md`](docs/HELP.en.md) und wird in der App gerendert, folgt also dem
Sprachumschalter.

## Xalgorix (optional)

[Xalgorix](https://github.com/xalgorix/xalgorix) ist ein eigenständiger, KI-gesteuerter
Web-Pentest (Go, Apache-2.0). Ein LLM-Agent fährt eine 22-Phasen-Methodik gegen Web-App
oder API; ein **separater Verifier** (Phase 20) belegt jeden Fund durch erneutes
Ausnutzen, bevor er gemeldet wird — der Bericht trägt also Belege statt Vermutungen. Es
kommt als eigenes, gepinntes Docker-Image (`xalgord/xalgorix`) und wird wie strix über
die **Seitenleiste** gesteuert.

- **LLM bleibt lokal.** Xalgorix liest `XALGORIX_API_BASE`; SecSuite zeigt auf das lokale
  OpenAI-kompatible Endpoint (den `ki`-Router), es startet also kein zweites
  Modell-Runtime. Das gewählte Profil aus `[llm].xalgorix_profiles` wird vorab geladen;
  ohne Eintrag bietet der Dialog nur „(Standard)“.
- **Eigenes Image, auf Abruf.** Das Image ist groß und wird deshalb **nicht** vom
  Standard-Sidecar-Schritt gezogen. Hole es unter **„Toolbox“** oder mit
  `setup/update.sh apply xalgorix`. Der Tag ist **gepinnt** — ein Versionssprung ist ein
  bewusster Eingriff (siehe Abschnitt Updates). Sobald das Image da ist, erscheint der
  **Xalgorix**-Knopf in der Seitenleiste.
- **Wie es läuft.** Ephemer (`docker run --rm`), `--privileged` und `--network host` (um
  den `ki`-Router des Hosts zu erreichen und echten Verkehr zu senden), Selbst-Update
  hart aus. Ein vollständiger Scan enthält immer den Verifier; einen eigenen Schalter
  gibt es nicht. Die Ausgabe landet unter `~/SecSuite-Ergebnisse/<Zeitstempel>-xalgorix/`.
- **Ziele & OOB.** Zuerst kommt das Autorisierungs-Gate — Xalgorix greift real an. Lokale
  oder private Ziele brauchen das Häkchen **„lokale Ziele erlauben“**. Die
  Blind-Vuln-Prüfung (Out-of-band) ist **standardmäßig an** über den öffentlichen
  Interactsh-Server, zielbezogene Callbacks gehen also an einen Dritt-Server; ein Häkchen
  im Dialog schaltet sie für sensible Ziele ab.

> ⚠️ Nur gegen Systeme, die du besitzt oder zu deren Test du **ausdrücklich autorisiert**
> bist.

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

1. **Engine** links unten starten und **Modell** oben wählen. „Fallback“ schaltet
   schnell auf das Fallback-Modell, falls das Regelmodell eine Aufgabe verweigert (ein
   automatischer Fallback bei Verweigerung ist technisch nicht möglich).
2. **ARTEX**, **strix** oder **Xalgorix** bei Bedarf über die Seitenleiste starten/öffnen.
3. Bereich wählen, Ziele/Interfaces/Datei angeben, Prüfungen einschalten („Empfohlene“
   setzt einen sinnvollen Standard), **Ausgewählte starten**. Zieladressen mit Enter
   übernehmen; mehrere lassen sich auf einmal einfügen.
4. Autorisierung bestätigen → Live-Log unter **Ergebnisse** →
   **Mit KI auswerten** fasst die Ausgabe strukturiert zusammen.

Ergebnisse landen unter `~/SecSuite-Ergebnisse/<Zeitstempel>-<typ>/`.

![Die Ergebnis-Ansicht: die Scan-Ausgabe mit der strukturierten KI-Zusammenfassung, Live-Telemetrie (Tokenrate) und dem Denkprozess des Modells (Beispiel)](docs/img/secsuite-ai.png)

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
  __main__.py  __init__.py  config.py  deps.py  settings.py  theme.py  i18n.py
  models.py  tool_registry.py
  backend/  net_interfaces.py  docker_backend.py  ki_backend.py  gufo_backend.py
            artex_backend.py  strix_backend.py  xalgorix_backend.py  system_info.py  authz.py
            ai_analysis.py  cmdbuild.py  runner.py  parsers.py  emba_backend.py  updates.py
  ui/       main_window.py  sidebar.py  model_bar.py  scan_panel.py  dialogs.py
            toolbox_dialog.py  updates_dialog.py  help_view.py  widgets.py  safety.py
scripts/    artex_ctl.sh  nginx-ki-proxy.conf
setup/      emba.sh  pull-sidecars.sh  artex.sh  update.sh
toolbox/    Dockerfile  build.sh  emba-overlay/ (Profile + Patch)  emba-src/ (Klon, nicht eingecheckt)
docs/       HELP.en.md  HELP.de.md   (Handbuch in der App)
install.sh  bootstrap.sh  run.sh  config.example.toml  requirements.txt  MODELS.md  MODELS.de.md  LICENSE
```

## Lizenz

MIT — siehe [LICENSE](LICENSE). EMBA, ARTEX, Xalgorix und die Docker-Images stehen unter
ihren eigenen Lizenzen (EMBA: GPLv3, ARTEX: AGPL-3.0, Xalgorix: Apache-2.0); sie werden
hier nur eingebunden bzw. zur Laufzeit geklont/gezogen, nicht mitgeliefert.
