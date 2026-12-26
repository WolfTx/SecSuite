# SecSuite — Handbuch

Dieses Handbuch erklärt die Optionen der Oberfläche ausführlicher als die kleinen
Hilfe-Sprechblasen. In der GUI öffnet das Fragezeichen im Kreis (ⓘ) neben einer
Option die kurze Erklärung; der Link **„mehr …“** darin springt hierher zum
passenden Abschnitt.

> ⚠️ **Nur für autorisierte Nutzung.** SecSuite führt aktive Sicherheitsprüfungen
> durch. Prüfe ausschließlich Systeme, für die du eine ausdrückliche, möglichst
> schriftliche Erlaubnis hast. Vor jedem Lauf steht eine Freigabe-Abfrage; stark
> eingreifende Werkzeuge sind im Auslieferungszustand aus.

---

## Autorisierung

Vor jedem Lauf bestätigst du in einem Dialog, dass du zur Prüfung der genannten
Ziele berechtigt bist — eigene Systeme oder eine schriftliche Freigabe des
Eigentümers. Der Dialog listet die erkannten Ziele und die höchste gewählte
Eingriffstiefe auf. Enthält die Auswahl stark eingreifende (brute-force-/
exploitation-artige) Prüfungen, warnt er zusätzlich. Erst mit deiner Bestätigung
startet der Lauf. Diese Abfrage ist bewusst nicht abschaltbar: Sie ist der
rechtliche und praktische Kern der Suite.

## Intensität

Jede Prüfung trägt eine Marke dafür, wie stark sie ins Ziel eingreift:

- **passiv** — liest nur, sendet nichts Aktives ans Ziel;
- **sanft** — sehr zurückhaltende, normale Anfragen;
- **aktiv** — sendet Proben/Requests (z. B. Verzeichnis-Brute-Force light, Scanner);
- **aggressiv** — laut und ressourcenhungrig, am Ziel deutlich spürbar;
- **intrusiv** — Brute-Force/Exploitation; im Auslieferungszustand **aus** und erst
  nach bewusster Auswahl und Bestätigung nutzbar.

Die Marke steuert die Warnungen und die Freigabe-Abfrage. Beginne niedrig und
steigere nur, wenn Ziel und Erlaubnis es tragen.

## Prüfungen auswählen

Jeder Bereich bietet einen Katalog einzelner Prüfungen, die du per Schalter an- und
abwählst. **Empfohlene Auswahl** setzt einen sinnvollen Standard: die wichtigsten,
nicht stark eingreifenden Prüfungen des Bereichs an, den Rest aus. Das ist ein guter
Startpunkt, den du danach anpasst. Für manche Prüfungen gibt es zusätzliche Optionen
(z. B. Wortlisten, Zeitbudgets); das Fragezeichen daneben erklärt sie.

## Interfaces

Für Netz-Prüfungen wählst du die Netzwerk-Schnittstellen aus (Mehrfachauswahl).
Angesteckte USB-Adapter (`enx…`) erscheinen **live** in der Liste — so prüfst du ein
Testgerät über einen eigenen Adapter, ohne das Heimnetz anzufassen. Schnittstellen,
die in der Konfiguration als **geschützt** markiert sind (z. B. dein
Heimnetz-Kabel `eno1`), werden nur gelesen und **nie** zum Prüfen umkonfiguriert; sie
sind in der Liste entsprechend gekennzeichnet.

## Lokales Netz

Prüfungen im lokalen Netz: Hosts und Dienste finden, Ports und Versionen erkennen,
bekannte Schwachstellen abklopfen. Eingabe sind die gewählten Schnittstellen und/oder
Zieladressen (einzelne IPs, Bereiche, CIDR). Typische Werkzeuge: nmap (Discovery,
Ports, Dienste, Vuln-Skripte), arp-scan, masscan, enum4linux-ng, SNMP-Abfragen,
ike-scan, testssl. Diese Läufe gehen durch den Kali-Container im Host-Netzmodus,
damit die echten Schnittstellen (auch USB-Adapter) sichtbar sind.

## Webseite

Prüfungen gegen eine oder mehrere **URLs**: Server und Technologien erkennen, bekannte
Lücken und Fehlkonfigurationen suchen, TLS prüfen. Zieladressen übernimmst du mit
Enter; mehrere lassen sich auf einmal einfügen. Typische Werkzeuge: nuclei, nikto,
OWASP-ZAP-Baseline, whatweb, httpx, Verzeichnissuche (gobuster/ffuf/feroxbuster),
wpscan, testssl/sslyze, dalfox; sqlmap ist stark eingreifend und bleibt bis zur
bewussten Auswahl aus. Läuft ARTEX, kann der Web-Bereich zusätzlich einen
agentischen Auftrag an ARTEX übergeben.

## Firmware

Analyse eines **Firmware-Abbilds** (Datei). Entpacken und Dateisystem sichten,
eingebettete Geheimnisse und verwundbare Komponenten suchen, bekannte CVEs abgleichen.
Typische Werkzeuge: binwalk (inkl. Extraktion/Entropie), unblob, checksec,
cve-bin-tool, trufflehog, strings, ein Dateisystem-Audit und **EMBA** als
Gesamtanalyse. EMBA läuft aus einem eigenen Image an einem festen Stand mit
SecSuite-Overlay; ohne die (großen) CVE-/EPSS-Feeds läuft die statische Analyse
vollständig, nur ohne CVE-Abgleich.

## Engine (ki / gufo)

Woher die KI ihr Sprachmodell für die Auswertung bezieht. **ki** ist der Router (Port 8090):
Er teilt ein großes Modell in mehrere Slots auf und ist die Voraussetzung für ARTEX
und für strix. **gufo** ist ein ROCm-Container (Port 8091): Er lädt ein Modell direkt,
oft schneller, bietet aber keine Router-Funktionen. Es läuft immer nur **eine** große
Engine zugleich (der Grafikspeicher trägt nicht mehr). Start, Stopp und der
Speicherstand stehen links unten in der Seitenleiste; der Start von gufo lädt das
Modell direkt und kann dauern, der Start von ki bringt zunächst nur den Router hoch.

## Modell & Fallback

Das **Modell/Profil**, mit dem die Ausgaben ausgewertet werden, wählst du oben in der
Kopfzeile. Die Auswahl und ihre Namen stammen aus deiner `config.toml`
(`[[llm.models]]` bzw. die gufo-Modelle). **Fallback** schaltet schnell auf das zweite
Modell der ki-Liste um — etwa ein unzensiertes —, falls das Regelmodell eine zulässige
Aufgabe verweigert. Einen automatischen Wechsel bei Verweigerung gibt es technisch
nicht, deshalb dieser Knopf.

## LLM-Parameter

Feineinstellung der Engine. Leere Felder bedeuten: Vorgabe des Profils/Modells. Die
Werte gelten ab dem **nächsten Start** der Engine.

- **Kontextgröße** — wie viele Token Eingabe + Ausgabe ins Fenster passen. Größer =
  mehr Log passt hinein, braucht aber mehr Speicher.
- **Denktiefe (reasoning effort)** — wie lange das Modell nachdenkt, bevor es
  antwortet. Höher = gründlicher, aber langsamer bis zum ersten Wort.
- **Temperatur** — Zufälligkeit der Antwort. Niedrig (z. B. 0,2) = nüchtern und
  reproduzierbar, hoch = kreativer. Für Auswertungen eher niedrig.
- **Seed** — fester Startwert des Zufalls; gleicher Seed + gleiche Eingabe ergibt eine
  reproduzierbare Antwort. Leer = jedes Mal zufällig.
- **Top-p / Top-k / Min-p** — beschränken die Wortwahl auf die wahrscheinlichsten
  Token (nach Summe p, nach Anzahl k bzw. nach einem Bruchteil der Spitze). Niedriger =
  fokussierter.
- **Max. Tokens** — Obergrenze der erzeugten Token je Antwort.
- **Denkmodus (gufo)** — schaltet das Nachdenken der gufo-Engine an, aus oder auf auto;
  steht es auf aus, ist die Denktiefe wirkungslos.
- **Spekulatives Dekodieren (MTP)** — ein kleines Hilfsmodell schlägt Token vor, das
  große bestätigt sie; oft schneller. Abschalten, wenn es Probleme macht.

## KI-Auswertung

**Mit KI auswerten** schickt die gesammelte Ausgabe an das gewählte Modell und fasst
die Befunde strukturiert zusammen. Bei Firmware geht nicht das riesige Rohlog, sondern
eine verdichtete Übersicht an das Modell (sonst sprengt es das Kontextfenster). Die
Antwort erscheint live im Log, der Denkfortschritt in der Statusleiste; unter den
Ergebnissen zeigt eine Telemetriezeile Tempo, Kontextfüllung und Dauer. Es muss eine
Engine laufen.

## strix (agentischer Pentest)

**strix** (usestrix/strix) ist ein LLM-Agent, der ein Ziel selbstständig erkundet und
aktiv angreift. Er nutzt den **ki**-Router als Sprachmodell und braucht Docker. Nur
gegen eigene oder ausdrücklich freigegebene Ziele — die GUI fragt vorher die Freigabe
ab. Die Optionen im Dialog:

- **Ziel** — eine URL, ein Code-Repository (Pfad oder URL) oder eine IP.
- **strix-Profil (ki)** — welches ki-Profil strix als Sprachmodell nutzt. strix lädt
  einen sehr großen System-Prompt und fährt den Router seriell; es braucht ein Profil
  mit großem **Einzel**-Kontext, nicht die auf viele Slots geteilten ARTEX-Profile.
- **Modus** — `quick` (ein einzelner Agent, schnell), `standard` (Wurzel-Agent plus
  Spezialisten für Recon, Exploitation, Bericht) oder `deep` (am gründlichsten, am
  langsamsten).
- **Turn-Grenze** — Höchstzahl der Agenten-Schritte. Beim ersten Lauf mit einem
  lokalen Modell niedrig halten (z. B. 40), damit er nicht ausufert. 0 = strix-Standard
  (500).

## Xalgorix (KI-Web-Pentest)

**Xalgorix** (xalgord/xalgorix) ist ein LLM-Agent, der eine Web-App oder API
selbstständig über eine 22-Phasen-Methodik prüft und aktiv angreift; ein **separater
Verifier** (Phase 20) belegt jeden Fund durch erneutes Ausnutzen, bevor er gemeldet wird
— der Bericht trägt also Belege. Er nutzt den **ki**-Router als Sprachmodell und läuft in
einem eigenen **privilegierten** Container mit Host-Netz, es startet also kein zweites
Modell-Runtime. Nur gegen eigene oder ausdrücklich freigegebene Ziele — die GUI fragt
vorher die Freigabe ab. Das Image ist groß und gepinnt; hole es unter **Toolbox** oder mit
`setup/update.sh apply xalgorix`, der Knopf in der Seitenleiste erscheint, sobald es da
ist. Die Optionen im Dialog:

- **Ziel** — eine Web-URL oder eine API.
- **Xalgorix-Profil (ki)** — welches ki-Profil Xalgorix als Sprachmodell nutzt. Wie strix
  braucht es ein Profil mit großem **Einzel**-Kontext, nicht die auf viele Slots geteilten
  ARTEX-Profile.
- **Lokale/private Ziele erlauben** — Xalgorix verweigert standardmäßig private und
  LAN-Adressen; für eigene Testcontainer einschalten und sie über ihre Container- oder
  LAN-IP ansprechen, nicht über `127.0.0.1`/`localhost` (das Xalgorix bei Host-Networking
  immer als eigene Maschine sperrt). Für Ziele im Internet aus lassen.
- **Blind-Vuln-Prüfung (OOB)** — Out-of-band-Verifizierung über den öffentlichen
  Interactsh-Server (deckt SSRF und blinde Injektion auf). Standardmäßig an; für sensible
  Ziele abschalten, dann gehen keine zielbezogenen Callbacks an einen Dritt-Server.

Ein vollständiger Scan fährt immer den Verifier (kein eigener Schalter). Die Ausgabe
landet unter `~/SecSuite-Ergebnisse/<Zeitstempel>-xalgorix/`.

## Toolbox

Verwaltet das Docker-Image mit den eigentlichen Werkzeugen (nmap, nuclei, …). Hier
prüfst du den Status, baust/aktualisierst/frischst das Image auf und setzt es bei
Bedarf auf einen früheren, **datierten** Stand zurück. Jeder Bau entsteht unter einem
datierten Tag; `:latest` wird erst nach einem bestandenen Smoke-Test umgehängt, der
Rückschritt ist ein `docker tag`. Auch die Sidecar-Images (OWASP ZAP, EMBA) werden
hier geholt.

## Updates

Vergleicht die eingebundenen Frameworks (SecSuite selbst, EMBA, ARTEX, die Toolbox,
die Sidecar-Images und die Python-Pakete) mit dem jeweils neuesten Stand und baut sie
auf Wunsch neu. **Prüfen** ist jederzeit möglich; das **Anwenden** eines Updates ist
immer ein bewusster Klick. Der Schalter **Automatisch prüfen** lässt SecSuite im
Hintergrund selten nach neuen Ständen sehen und nur **melden** — angewendet wird nie
von selbst. ki, gufo und strix erscheinen nur zur Anzeige: Sie werden außerhalb
(im Projekt local-AI) verwaltet und hier bewusst nicht aktualisiert. Dasselbe gibt es
auf der Kommandozeile: `setup/update.sh`.

## Ansicht

Drei Einstellungen zur Darstellung, unten in der Seitenleiste:

- **Größe der Oberfläche** — skaliert die ganze GUI. „Wie im System“ übernimmt die
  Desktop-Einstellung; ein Faktor (z. B. 150 %) hilft auf einem 4K-Monitor, den der
  Desktop nicht selbst skaliert. Wirkt nach einem Neustart.
- **Sprache** — schaltet zwischen Deutsch und Englisch. Kopfzeile und Seitenleiste
  folgen sofort, die Eingabeseiten nach einem Neustart.
- **Hell / Dunkel** — schaltet zwischen hellem und dunklem Farbsatz um.
