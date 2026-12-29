"""Winzige DE/EN-Übersetzung. `tr(key)` liefert den Text in der aktuellen Sprache;
fehlt ein Schlüssel, wird er selbst zurückgegeben (fällt im UI auf)."""
from __future__ import annotations

from .config import branding as _branding

_LANG = "de"

_APP = _branding()["app_name"]

_STRINGS: dict[str, tuple[str, str]] = {
    # (de, en)
    "app.title": (_APP, _APP),
    "bar.engine.ki": ("ki (Router)", "ki (router)"),
    "bar.engine.gufo": ("gufo (ROCm)", "gufo (ROCm)"),
    "bar.engine.start": ("Starten", "Start"),
    "bar.engine.stop": ("Stoppen", "Stop"),
    "bar.params": ("Parameter", "Parameters"),
    "bar.strix": ("strix", "strix"),
    "bar.xalgorix": ("Xalgorix", "Xalgorix"),
    "bar.xalgorix.tip": ("Xalgorix: KI-Web-Pentest (eigenes privilegiertes Image, nutzt ki)",
                         "Xalgorix: AI web pentest (own privileged image, uses ki)"),
    "bar.strix.tip": (
        "Agentischer Pentest (strix) gegen ein Ziel — nutzt ki als LLM. "
        "Lädt bei Bedarf ki mit dem gewählten Profil. Nur eigene/freigegebene Ziele.",
        "Agentic pentest (strix) against a target — uses ki as the LLM. "
        "Loads ki with the chosen profile if needed. Authorized targets only."),
    "bar.model": ("KI-Modell", "AI model"),
    "bar.model.reload": ("Fallback", "Fallback"),
    "bar.model.reload.tip": (
        "Stellt auf das Fallback-Modell um, falls das Regelmodell eine Aufgabe verweigert.",
        "Switches to the fallback model in case the main model refuses a task."),
    "bar.artex.start": ("ARTEX starten", "Start ARTEX"),
    "bar.artex.stop": ("ARTEX stoppen", "Stop ARTEX"),
    "bar.artex.open": ("ARTEX öffnen", "Open ARTEX"),
    "tab.net": ("Lokales Netz", "Local network"),
    "tab.web": ("Webseite", "Website"),
    "tab.fw": ("Firmware", "Firmware"),
    "tab.skills": ("Skills", "Skills"),
    "tab.results": ("Ergebnisse", "Results"),
    "page.net": ("Ziele wählen, Prüfungen auswählen, starten", "Pick targets, select checks, run"),
    "page.web": ("Adresse eingeben, Prüfungen auswählen, starten", "Enter an address, select checks, run"),
    "page.fw": ("Datei wählen, Prüfungen auswählen, starten", "Choose a file, select checks, run"),
    "page.skills": ("strix-Skill wählen, Ziel angeben, KI anwenden", "Pick a strix skill, set a target, apply AI"),
    "page.results": ("Ausgabe der Läufe und KI-Auswertung", "Run output and AI analysis"),
    "nav.artex": ("ARTEX", "ARTEX"),
    # Engine-Karte und Ansicht (Seitenleiste)
    "eng.running": ("{e} läuft", "{e} is running"),
    "eng.stopped": ("{e} ist gestoppt", "{e} is stopped"),
    "eng.starting": ("{e} startet …", "{e} is starting …"),
    "eng.stopping": ("{e} stoppt …", "{e} is stopping …"),
    "eng.mem": ("Speicher {u} von {t} GB", "Memory {u} of {t} GB"),
    "eng.choose": ("LLM-Engine", "LLM engine"),
    "view.theme": ("Hell/Dunkel umschalten", "Toggle light/dark"),
    "view.lang": ("Sprache: Deutsch/Englisch", "Language: German/English"),
    "view.scale": ("Größe der Oberfläche", "Interface size"),
    "view.scale.system": ("Wie im System", "System default"),
    "view.scale.done": ("Die neue Größe gilt nach einem Neustart von SecSuite.",
                        "The new size takes effect after restarting SecSuite."),
    "view.lang.done": ("Die Sprache ist umgestellt. Die Eingabeseiten folgen nach einem "
                       "Neustart von SecSuite.",
                       "Language changed. The input pages follow after restarting SecSuite."),
    "view.restart.ask": ("Jetzt neu starten? Eingaben und Log gehen dabei verloren.",
                         "Restart now? Inputs and the log will be lost."),
    "view.restart.busy": ("Es läuft gerade etwas, deshalb jetzt kein Neustart.",
                          "Something is still running, so no restart now."),
    "busy.strix.analyze": (
        "strix läuft gerade. Eine KI-Auswertung könnte sein Modell aus dem Speicher "
        "verdrängen und den Lauf abbrechen. Bitte warten, bis strix fertig ist.",
        "strix is running. An AI analysis could evict its model from memory and break "
        "the run. Please wait until strix has finished."),
    "busy.strix.stop": (
        "strix läuft gerade und braucht den ki-Router. Trotzdem stoppen? "
        "Der strix-Lauf bricht dann ab.",
        "strix is running and needs the ki router. Stop anyway? The strix run will fail."),
    "busy.agent.analyze": (
        "Es läuft gerade ein Agentenlauf (strix/Xalgorix) und nutzt den ki-Router. Eine "
        "KI-Auswertung könnte sein Modell verdrängen und den Lauf abbrechen. Bitte warten.",
        "An agent run (strix/Xalgorix) is using the ki router. An AI analysis could evict "
        "its model and break the run. Please wait until it has finished."),
    "busy.agent.stop": (
        "Es läuft gerade ein Agentenlauf (strix/Xalgorix) und braucht den ki-Router. "
        "Trotzdem stoppen? Der Lauf bricht dann ab.",
        "An agent run (strix/Xalgorix) is using the ki router. Stop anyway? The run will fail."),
    "busy.agent.run": (
        "Es läuft bereits ein Agentenlauf (strix/Xalgorix) über den ki-Router. Bitte zuerst "
        "abwarten oder abbrechen — es kann nur ein Agent zugleich laufen.",
        "An agent run (strix/Xalgorix) is already using the ki router. Wait for it or cancel "
        "it first — only one agent can run at a time."),
    "net.iface.title": ("Interfaces", "Interfaces"),
    "net.targets.title": ("Zieladressen", "Targets"),
    "net.targets.add": ("Adresse oder CIDR hinzufügen", "Add address or CIDR"),
    "web.targets.title": ("Webadressen", "Web addresses"),
    "web.targets.add": ("https://example.com hinzufügen", "Add https://example.com"),
    "web.profile.title": ("Profil", "Profile"),
    "web.profile.scenario": ("Szenario", "Scenario"),
    "web.profile.level": ("Stufe", "Level"),
    "web.profile.apply": ("Profil anwenden", "Apply profile"),
    # Skills-Seite: strix-Skills ohne das strix-Framework über die lokale KI anwenden
    "skills.target.title": ("Ziel / Aufgabe", "Target / task"),
    "skills.target.hint": ("z. B. example.com, eine URL, eine Datei oder ein Repo",
                           "e.g. example.com, a URL, a file or a repo"),
    "skills.context.title": ("Kontext / Ausgaben (optional)", "Context / output (optional)"),
    "skills.context.hint": ("Vorhandene Scan-Ausgaben oder Notizen hier einfügen …",
                            "Paste existing scan output or notes here …"),
    "skills.search": ("Skills durchsuchen …", "Search skills …"),
    "skills.run": ("Skill anwenden (KI)", "Apply skill (AI)"),
    "skills.note": ("Wendet strix-Wissen über die lokale KI an — liefert Prüfplan und "
                    "Analyse, kein aktiver Angriff.",
                    "Applies strix knowledge via the local AI — produces a test plan and "
                    "analysis, not an active attack."),
    "skills.count": ("{n} Skills gewählt", "{n} skills selected"),
    "skills.count.one": ("1 Skill gewählt", "1 skill selected"),
    "skills.count.none": ("Kein Skill gewählt", "No skill selected"),
    "skills.reset": ("Auswahl leeren", "Clear selection"),
    "skills.cap": ("Höchstens {n} Skills gleichzeitig.", "At most {n} skills at once."),
    "skills.need.skill": ("Bitte mindestens einen Skill wählen.", "Please select at least one skill."),
    "skills.need.target": ("Bitte ein Ziel oder eine Aufgabe angeben.", "Please enter a target or task."),
    "skills.unavailable": ("strix nicht gefunden — keine Skills verfügbar "
                           "(paths.strix_dir in der Konfiguration).",
                           "strix not found — no skills available "
                           "(paths.strix_dir in the config)."),
    "skills.header.run": ("KI-Skill-Anwendung", "AI skill application"),
    "skillcat.vulnerabilities": ("Schwachstellen", "Vulnerabilities"),
    "skillcat.tooling": ("Werkzeuge", "Tooling"),
    "skillcat.reconnaissance": ("Aufklärung", "Reconnaissance"),
    "skillcat.protocols": ("Protokolle", "Protocols"),
    "skillcat.technologies": ("Technologien", "Technologies"),
    "skillcat.frameworks": ("Frameworks", "Frameworks"),
    "skillcat.cloud": ("Cloud", "Cloud"),
    "skillcat.custom": ("Spezial", "Custom"),
    "skillcat.packages": ("Methodik-Pakete", "Methodology packages"),
    "targets.hint": ("Mit Enter übernehmen. Mehrere auf einmal einfügen geht auch.",
                     "Press Enter to add. Pasting several at once works too."),
    "targets.edit": ("Klicken zum Bearbeiten", "Click to edit"),
    "targets.remove": ("Entfernen", "Remove"),
    "fw.title": ("Firmware-Datei", "Firmware file"),
    "fw.hint": ("Pfad zur Datei", "Path to the file"),
    "iface.kind.usb": ("USB-Adapter", "USB adapter"),
    "iface.kind.ethernet": ("Kabel", "Wired"),
    "iface.kind.wifi": ("WLAN", "Wi-Fi"),
    "iface.kind.bridge": ("Bridge", "Bridge"),
    "iface.kind.virtual": ("Virtuell", "Virtual"),
    "iface.kind.loopback": ("Loopback", "Loopback"),
    "iface.kind.other": ("Sonstiges", "Other"),
    "iface.home": ("Heimnetz, geschützt", "Home network, protected"),
    "iface.down": ("nicht verbunden", "not connected"),
    "iface.noaddr": ("keine Adresse", "no address"),
    "net.iface.refresh": ("Aktualisieren", "Refresh"),
    "net.iface.showall": ("Alle anzeigen (auch virtuelle)", "Show all (incl. virtual)"),
    "fw.file.pick": ("Datei wählen …", "Choose file …"),
    "scan.selectall": ("Alle", "All"),
    "scan.selectnone": ("Keine", "None"),
    "scan.recommended": ("Empfohlene", "Recommended"),
    "scan.count": ("{n} Prüfungen ausgewählt", "{n} checks selected"),
    "scan.count.one": ("1 Prüfung ausgewählt", "1 check selected"),
    "scan.run": ("Ausgewählte starten", "Run selected"),
    "scan.stop": ("Abbrechen", "Cancel"),
    "scan.analyze": ("Mit KI auswerten", "Analyze with AI"),
    "authz.title": ("Autorisierung bestätigen", "Confirm authorization"),
    "authz.body": (
        "Ich bestätige, dass ich zur Sicherheitsprüfung der unten genannten Ziele "
        "berechtigt bin (eigene Systeme oder schriftliche Freigabe des Eigentümers).",
        "I confirm that I am authorized to security-test the targets listed below "
        "(my own systems or written permission from the owner)."),
    "authz.intrusive": (
        "Diese Auswahl enthält intrusive Prüfungen (Brute-Force/Exploitation). "
        "Nur mit ausdrücklicher Freigabe fortfahren.",
        "This selection contains intrusive checks (brute force/exploitation). "
        "Proceed only with explicit permission."),
    "authz.ok": ("Verstanden, starten", "Understood, run"),
    "authz.cancel": ("Abbrechen", "Cancel"),
    "status.ready": ("Bereit", "Ready"),
    "status.running": ("Läuft …", "Running …"),
    "status.done": ("Fertig", "Done"),
    "log.empty": ("Noch keine Ausgabe. Starte eine Prüfung oder strix.",
                  "No output yet. Start a check or strix."),
    "log.copy": ("Log kopieren", "Copy log"),
    "log.save": ("Log speichern", "Save log"),
    "log.run": ("Lauf", "Run"),
    "telem.header": ("Messungen dieser Sitzung — Modelle vergleichen",
                     "Measurements this session — compare models"),
    "telem.measuring": ("▶  … misst …", "▶  … measuring …"),
    "telem.context": ("Kontext", "Context"),
    "telem.tokens": ("Tok", "tok"),
    "reason.header": ("Denkprozess (live)", "Reasoning (live)"),
    "summary.header": ("Befund-Übersicht (automatisch)", "Findings overview (automatic)"),
    "summary.running": ("Verdichte Befunde …", "Summarizing findings …"),
    "web.artex": ("ARTEX-Lauf (LLM-Agenten)", "ARTEX run (LLM agents)"),
    "web.artex.btn": ("An ARTEX übergeben", "Hand over to ARTEX"),
    "web.artex.tip": (
        "Die eingegebene URL als ARTEX-Pentest-Task übergeben (LLM-gesteuerte Agenten "
        "statt Einzel-Tools). Öffnet das ARTEX-Panel; Freigabe/Scope und Start dort.",
        "Hand the entered URL to ARTEX as an LLM-agent pentest task. Opens the ARTEX panel."),
    "web.artex.notarget": ("Bitte mindestens eine Ziel-URL eingeben.",
                           "Please enter at least one target URL."),
    "web.artex.notrunning": (
        "ARTEX läuft nicht — bitte links unter „ARTEX“ starten und erneut klicken.",
        "ARTEX is not running — start it from “ARTEX” in the sidebar and click again."),
    "web.artex.title": ("ARTEX-Web-Lauf", "ARTEX web run"),
    "web.artex.done": (
        "ARTEX-Panel geöffnet und der Auftrag in die Zwischenablage gelegt.\n\n"
        "Im Panel: „New task“ → Ziel/Goal einfügen (Strg+V) → Scope freigeben → starten.\n\n"
        "Auftrag:\n",
        "ARTEX panel opened and the task text copied to the clipboard.\n\n"
        "In the panel: “New task” → paste the goal → approve scope → start.\n\n"
        "Task:\n"),
    # Parameter-Dialog
    "params.title": ("LLM-Parameter", "LLM parameters"),
    "params.hint": (
        "Leere Felder = Vorgabe des Profils/Modells. Diese Werte gelten für den "
        "nächsten Start der Engine.",
        "Empty fields = profile/model default. These values apply to the next "
        "engine start."),
    "params.default": ("(Vorgabe)", "(default)"),
    # strix-Dialog
    "strix.title": ("strix-Lauf", "strix run"),
    "strix.hint": (
        "strix erkundet das Ziel agentisch und greift es aktiv an. Es nutzt den "
        "ki-Router als LLM (Profil unten) und braucht Docker. Nur eigene oder "
        "ausdrücklich freigegebene Ziele.",
        "strix explores the target agentically and attacks it actively. It uses the "
        "ki router as its LLM (profile below) and needs Docker. Authorized targets only."),
    "strix.target": ("Ziel (URL / Repo / Pfad / IP)", "Target (URL / repo / path / IP)"),
    "strix.model": ("strix-Profil (ki)", "strix profile (ki)"),
    "strix.profile.default": ("(Wrapper-Standard)", "(wrapper default)"),
    "strix.mode": ("Modus", "Mode"),
    "strix.turns": ("Turn-Grenze (0 = Standard)", "Turn limit (0 = default)"),
    "strix.turns.tip": (
        "Maximale Agenten-Turns. Für einen ersten Lauf mit lokalem Modell niedrig "
        "halten (z. B. 40). 0 = strix-Standard (500).",
        "Maximum agent turns. Keep low for a first local-model run (e.g. 40). "
        "0 = strix default (500)."),
    "strix.ok": ("Verstanden, starten", "Understood, run"),
    "strix.cancel": ("Abbrechen", "Cancel"),
    # Xalgorix-Dialog
    "xalgorix.title": ("Xalgorix-Lauf", "Xalgorix run"),
    "xalgorix.hint": (
        "Xalgorix erkundet das Ziel agentisch und greift es aktiv an (volle 22-Phasen-"
        "Methodik inkl. Verifier). Es läuft in einem eigenen privilegierten Container mit "
        "Host-Netz und nutzt den ki-Router als LLM (Profil unten). Nur eigene oder "
        "ausdrücklich freigegebene Ziele.",
        "Xalgorix explores the target agentically and attacks it actively (full 22-phase "
        "methodology incl. verifier). It runs in its own privileged container with host "
        "networking and uses the ki router as its LLM (profile below). Authorized targets only."),
    "xalgorix.target": ("Ziel (URL / API)", "Target (URL / API)"),
    "xalgorix.model": ("Xalgorix-Profil (ki)", "Xalgorix profile (ki)"),
    "xalgorix.profile.default": ("(Standard)", "(default)"),
    "xalgorix.local": ("Lokale/private Ziele erlauben", "Allow local/private targets"),
    "xalgorix.local.tip": (
        "Nötig für Testcontainer und private/LAN-Adressen, die Xalgorix sonst verweigert. "
        "Ein lokales Ziel über seine Container- oder LAN-IP ansprechen, nicht über "
        "127.0.0.1/localhost: die eigene Maschine sperrt Xalgorix auch mit dieser Option. "
        "Für Ziele im Internet aus lassen.",
        "Needed for test containers and private/LAN addresses, which Xalgorix otherwise "
        "refuses. Address a local target by its container or LAN IP, not 127.0.0.1/localhost: "
        "Xalgorix blocks its own machine even with this option on. Leave off for internet "
        "targets."),
    "xalgorix.oob": ("Blind-Vuln-Prüfung (OOB, öffentlicher Interactsh)",
                     "Blind-vuln check (OOB, public Interactsh)"),
    "xalgorix.oob.tip": (
        "Out-of-band-Callbacks (über den öffentlichen Interactsh-Server) decken blinde "
        "Lücken wie SSRF und blinde Injektion auf. Standardmäßig an. Für sensible Ziele "
        "ausschalten — dann gehen keine zielbezogenen Callbacks an einen Dritt-Server.",
        "Out-of-band callbacks (via the public Interactsh server) reveal blind flaws such "
        "as SSRF and blind injection. On by default. Turn off for sensitive targets — then "
        "no target-specific callbacks go to a third-party server."),
    "xalgorix.ok": ("Verstanden, starten", "Understood, run"),
    "xalgorix.cancel": ("Abbrechen", "Cancel"),
    "model.unavailable": ("(nicht verfügbar — muss reaktiviert werden)", "(unavailable — needs reactivation)"),
    "need.target": ("Bitte mindestens ein Ziel angeben.", "Please enter at least one target."),
    "need.iface": ("Bitte mindestens ein Interface wählen.", "Please select at least one interface."),
    "need.firmware": ("Bitte eine Firmware-Datei wählen.", "Please choose a firmware file."),
    "need.selection": ("Bitte mindestens eine Prüfung auswählen.", "Please select at least one check."),
    # Toolbox-Verwaltung
    "bar.toolbox": ("Toolbox", "Toolbox"),
    "tb.title": ("Pentest-Toolbox verwalten", "Manage pentest toolbox"),
    "tb.status.none": ("Kein Toolbox-Image vorhanden — bitte zuerst bauen.", "No toolbox image — build first."),
    "tb.status.refresh": ("Status aktualisieren", "Refresh status"),
    "tb.check": ("Tools prüfen", "Check tools"),
    "tb.build": ("Bauen", "Build"),
    "tb.update": ("Update (voll)", "Update (full)"),
    "tb.refresh": ("Refresh (dynamisch)", "Refresh (dynamic)"),
    "tb.rollback": ("Zurücksetzen auf …", "Roll back to …"),
    "tb.building": ("Build läuft — bitte warten …", "Build running — please wait …"),
    "tb.done": ("fertig", "done"),
    "tb.cancel": ("Abbrechen", "Cancel"),
    "tb.update.warn": (
        "Voll-Update lädt die Kali-Basis und alle Tools neu (mehrere GB, dauert). "
        ":latest wird erst nach bestandenem Smoke-Test umgehängt. Fortfahren?",
        "Full update re-downloads the Kali base and all tools (several GB, slow). "
        ":latest is only switched after the smoke test passes. Continue?"),
    "tb.checking": ("Prüfe Tools in der Toolbox …", "Checking tools in the toolbox …"),
    "tb.present": ("vorhanden", "present"),
    "tb.missing": ("fehlt", "missing"),
    "tb.sidecars": ("Zusatz-Images (Sidecars)", "Extra images (sidecars)"),
    "tb.sc.pull": ("Image holen/aktualisieren", "Pull/update image"),
    "tb.sc.verify": ("Prüfen", "Verify"),
    "tb.sc.present": ("vorhanden", "present"),
    "tb.sc.absent": ("fehlt", "absent"),
    "tb.sc.pulling": ("Hole Image …", "Pulling image …"),
    "tb.sc.pull.warn": (
        "Das Image wird von Upstream geladen (mehrere GB, dauert). Fortfahren?",
        "The image is pulled from upstream (several GB, slow). Continue?"),
    # Hilfe („?"-Knöpfe + Handbuch)
    "help.tip": ("Erklärung anzeigen", "Show explanation"),
    "help.more": ("mehr …", "more …"),
    "help.title": ("SecSuite — Hilfe", "SecSuite — Help"),
    "help.missing": ("Das Hilfe-Handbuch (docs/HELP.*.md) wurde nicht gefunden.",
                     "The help handbook (docs/HELP.*.md) was not found."),
    "nav.help": ("Hilfe", "Help"),
    "help.docs.tip": ("Ausführliche Hilfe zu allen Optionen öffnen",
                      "Open the detailed help on all options"),
    # Updates / Frameworks
    "bar.updates": ("Updates", "Updates"),
    "upd.title": ("Updates & Frameworks", "Updates & frameworks"),
    "upd.tip": ("Frameworks prüfen, aktualisieren und neu bauen",
                "Check, update and rebuild frameworks"),
    "upd.check": ("Jetzt prüfen", "Check now"),
    "upd.checking": ("Suche nach Updates …", "Checking for updates …"),
    "upd.col.comp": ("Komponente", "Component"),
    "upd.col.installed": ("Installiert", "Installed"),
    "upd.col.available": ("Verfügbar", "Available"),
    "upd.col.state": ("Stand", "State"),
    "upd.state.current": ("aktuell", "up to date"),
    "upd.state.behind": ("Update verfügbar", "update available"),
    "upd.state.unknown": ("unbekannt", "unknown"),
    "upd.state.missing": ("nicht installiert", "not installed"),
    "upd.apply": ("Aktualisieren / neu bauen", "Update / rebuild"),
    "upd.apply.warn": (
        "Das Aktualisieren lädt und baut unter Umständen mehrere GB neu und kann "
        "dauern. Der bisherige Stand bleibt als Rückweg erhalten. Fortfahren?",
        "Updating may download and rebuild several GB and can take a while. The "
        "current state is kept as a fallback. Continue?"),
    "upd.external": (
        "In local-AI verwaltet — hier nur Anzeige, kein Update aus SecSuite.",
        "Managed in local-AI — shown here only, not updated from SecSuite."),
    "upd.auto": ("Automatisch im Hintergrund prüfen (nur melden)",
                 "Check automatically in the background (notify only)"),
    "upd.auto.found": ("Updates verfügbar: {n} — im Reiter Updates ansehen.",
                       "Updates available: {n} — see the Updates tab."),
    "upd.last": ("Zuletzt geprüft: {when}", "Last checked: {when}"),
    "upd.never": ("noch nie", "never"),
}


def set_language(lang: str) -> None:
    global _LANG
    _LANG = "en" if str(lang).lower().startswith("en") else "de"


def get_language() -> str:
    return _LANG


def tr(key: str) -> str:
    pair = _STRINGS.get(key)
    if not pair:
        return key
    return pair[1] if _LANG == "en" else pair[0]


def pick(de: str, en: str) -> str:
    """Text aus einem DE/EN-Paar (z. B. aus dem Werkzeug-Katalog) wählen."""
    return (en or de) if _LANG == "en" else de


# Hilfe-Register für die Bausteine der Oberfläche (Engine, Modell, Dialoge …).
# Jeder Eintrag: ((Titel de/en), (Text de/en), (Handbuch-Abschnitt de/en)). Der
# Abschnitt ist die Überschrift in docs/HELP.<lang>.md, zu der der „mehr…“-Link
# springt. Werkzeuge/Optionen tragen ihre Hilfe dagegen direkt im Katalog
# (tool_registry: desc_de/en, help_de/en, doc_url).
_HELP: dict[str, tuple[tuple[str, str], tuple[str, str], tuple[str, str]]] = {
    "engine": (
        ("LLM-Engine (ki / gufo)", "LLM engine (ki / gufo)"),
        ("Woher die KI-Auswertung ihr Modell bezieht. „ki“ ist der Router (Port 8090): "
         "teilt ein großes Modell in Slots und ist für ARTEX und strix nötig. „gufo“ ist "
         "ein ROCm-Container (Port 8091): lädt ein Modell direkt, oft schneller, aber ohne "
         "Router-Funktionen. Es läuft immer nur eine große Engine zugleich.",
         "Where the AI analysis gets its model. “ki” is the router (port 8090): it splits "
         "one large model into slots and is required for ARTEX and strix. “gufo” is a ROCm "
         "container (port 8091): it loads a model directly, often faster, but without the "
         "router features. Only one large engine runs at a time."),
        ("Engine (ki / gufo)", "Engine (ki / gufo)")),
    "model": (
        ("KI-Modell", "AI model"),
        ("Das Modell/Profil, mit dem die Ausgaben ausgewertet werden. Die Auswahl und ihre "
         "Namen stammen aus deiner config.toml ([[llm.models]] bzw. die gufo-Modelle).",
         "The model/profile used to analyze the output. The choices and their names come "
         "from your config.toml ([[llm.models]] or the gufo models)."),
        ("Modell & Fallback", "Model & fallback")),
    "fallback": (
        ("Fallback-Modell", "Fallback model"),
        ("Schaltet auf das zweite Modell der ki-Liste um — z. B. ein unzensiertes —, falls "
         "das Regelmodell eine zulässige Aufgabe verweigert. Ein automatischer Wechsel bei "
         "Verweigerung ist technisch nicht möglich, deshalb dieser Knopf.",
         "Switches to the second model in the ki list — e.g. an uncensored one — in case the "
         "main model refuses a legitimate task. An automatic switch on refusal is not "
         "possible, hence this button."),
        ("Modell & Fallback", "Model & fallback")),
    "params": (
        ("LLM-Parameter", "LLM parameters"),
        ("Feineinstellung der Engine: Kontextgröße, Temperatur, Denktiefe u. a. Leere Felder "
         "= Vorgabe des Profils/Modells. Die Werte gelten ab dem nächsten Start der Engine.",
         "Fine-tuning the engine: context size, temperature, reasoning effort and more. "
         "Empty fields = profile/model default. Values apply from the next engine start."),
        ("LLM-Parameter", "LLM parameters")),
    "param.ctx": (
        ("Kontextgröße", "Context size"),
        ("Wie viele Token Eingabe + Ausgabe ins Fenster passen. Größer = mehr Log passt "
         "hinein, braucht aber mehr Speicher. Leer = Vorgabe des Profils.",
         "How many tokens of input + output fit in the window. Larger = more log fits, but "
         "uses more memory. Empty = profile default."),
        ("LLM-Parameter", "LLM parameters")),
    "param.reasoning": (
        ("Denktiefe (reasoning effort)", "Reasoning effort"),
        ("Wie lange das Modell „nachdenkt“, bevor es antwortet. Höher = gründlicher, aber "
         "langsamer (mehr Zeit bis zum ersten Wort). Leer = Vorgabe.",
         "How long the model “thinks” before answering. Higher = more thorough but slower "
         "(longer until the first word). Empty = default."),
        ("LLM-Parameter", "LLM parameters")),
    "param.temp": (
        ("Temperatur", "Temperature"),
        ("Zufälligkeit der Antwort. Niedrig (z. B. 0,2) = nüchtern/reproduzierbar, hoch = "
         "kreativer/sprunghafter. Für Auswertungen eher niedrig. Leer = Vorgabe.",
         "Randomness of the answer. Low (e.g. 0.2) = sober/reproducible, high = more "
         "creative/erratic. For analysis prefer low. Empty = default."),
        ("LLM-Parameter", "LLM parameters")),
    "param.seed": (
        ("Seed", "Seed"),
        ("Fester Startwert des Zufallsgenerators — gleicher Seed + gleiche Eingabe ergibt "
         "eine reproduzierbare Antwort. Leer = jedes Mal zufällig.",
         "Fixed seed for the random generator — same seed + same input gives a reproducible "
         "answer. Empty = random each time."),
        ("LLM-Parameter", "LLM parameters")),
    "strix": (
        ("strix — agentischer Pentest", "strix — agentic pentest"),
        ("Startet strix (usestrix/strix): ein LLM-Agent, der ein Ziel selbstständig erkundet "
         "und aktiv angreift. Nutzt den ki-Router als LLM und braucht Docker. Nur gegen "
         "eigene oder ausdrücklich freigegebene Ziele — die GUI fragt vorher die "
         "Autorisierung ab.",
         "Starts strix (usestrix/strix): an LLM agent that explores a target on its own and "
         "attacks it actively. Uses the ki router as its LLM and needs Docker. Authorized "
         "targets only — the GUI asks for authorization first."),
        ("strix (agentischer Pentest)", "strix (agentic pentest)")),
    "strix.mode": (
        ("Modus", "Mode"),
        ("quick = ein einzelner Agent, schnell. standard = Wurzel-Agent plus Spezialisten "
         "(Recon, Exploitation, Bericht). deep = am gründlichsten, am langsamsten.",
         "quick = a single agent, fast. standard = a root agent plus specialists (recon, "
         "exploitation, reporting). deep = most thorough, slowest."),
        ("strix (agentischer Pentest)", "strix (agentic pentest)")),
    "strix.turns": (
        ("Turn-Grenze", "Turn limit"),
        ("Höchstzahl der Agenten-Schritte. Beim ersten Lauf mit lokalem Modell niedrig halten "
         "(z. B. 40), damit er nicht ausufert. 0 = strix-Standard (500).",
         "Maximum number of agent steps. Keep it low for a first local-model run (e.g. 40) so "
         "it does not run away. 0 = strix default (500)."),
        ("strix (agentischer Pentest)", "strix (agentic pentest)")),
    "toolbox": (
        ("Pentest-Toolbox", "Pentest toolbox"),
        ("Verwaltet das Docker-Image mit den eigentlichen Werkzeugen (nmap, nuclei, …). "
         "Status prüfen, bauen/aktualisieren/auffrischen und auf einen früheren, datierten "
         "Stand zurücksetzen. Auch die Sidecar-Images (ZAP, EMBA) werden hier geholt.",
         "Manages the Docker image with the actual tools (nmap, nuclei, …). Check status, "
         "build/update/refresh and roll back to an earlier, dated state. The sidecar images "
         "(ZAP, EMBA) are pulled here too."),
        ("Toolbox", "Toolbox")),
    "updates": (
        ("Updates & Frameworks", "Updates & frameworks"),
        ("Vergleicht die eingebauten Frameworks (SecSuite, EMBA, ARTEX, Toolbox, Sidecars, "
         "Python-Pakete) mit dem jeweils neuesten Stand und baut sie auf Wunsch neu. "
         "Prüfen ist jederzeit möglich; das Anwenden ist immer ein bewusster Klick.",
         "Compares the built-in frameworks (SecSuite, EMBA, ARTEX, toolbox, sidecars, Python "
         "packages) with the latest state and rebuilds them on request. Checking is always "
         "available; applying is always a deliberate click."),
        ("Updates", "Updates")),
    "scale": (
        ("Größe der Oberfläche", "Interface size"),
        ("Skaliert die ganze GUI. „Wie im System“ übernimmt die Desktop-Einstellung; ein "
         "Faktor (z. B. 150 %) hilft auf einem 4K-Monitor, den der Desktop nicht selbst "
         "skaliert. Wirkt nach einem Neustart.",
         "Scales the whole GUI. “System default” uses the desktop setting; a factor (e.g. "
         "150 %) helps on a 4K monitor the desktop does not scale itself. Takes effect after "
         "a restart."),
        ("Ansicht", "View")),
    "lang": (
        ("Sprache", "Language"),
        ("Schaltet zwischen Deutsch und Englisch um. Kopfzeile und Seitenleiste folgen "
         "sofort; die Eingabeseiten nach einem Neustart.",
         "Switches between German and English. The header and sidebar follow immediately; the "
         "input pages after a restart."),
        ("Ansicht", "View")),
    "theme": (
        ("Hell / Dunkel", "Light / dark"),
        ("Schaltet zwischen hellem und dunklem Farbsatz um.",
         "Switches between the light and dark color scheme."),
        ("Ansicht", "View")),
    "iface": (
        ("Interfaces", "Interfaces"),
        ("Netzwerk-Schnittstellen für Netz-Scans (Mehrfachauswahl). USB-Adapter (enx…) "
         "erscheinen live. Als „geschützt“ markierte Interfaces (z. B. dein Heimnetz-Kabel) "
         "werden nur gelesen und nie zum Scannen umkonfiguriert.",
         "Network interfaces for network scans (multi-select). USB adapters (enx…) appear "
         "live. Interfaces marked “protected” (e.g. your home-network cable) are only read "
         "and never reconfigured for scanning."),
        ("Interfaces", "Interfaces")),
    "authz": (
        ("Autorisierung", "Authorization"),
        ("Vor jedem Lauf bestätigst du, dass du zur Prüfung der genannten Ziele berechtigt "
         "bist (eigene Systeme oder schriftliche Freigabe). Enthält die Auswahl intrusive "
         "Prüfungen, wird zusätzlich gewarnt.",
         "Before each run you confirm that you are authorized to test the listed targets "
         "(your own systems or written permission). If the selection contains intrusive "
         "checks, you are warned in addition."),
        ("Autorisierung", "Authorization")),
    "analyze": (
        ("Mit KI auswerten", "Analyze with AI"),
        ("Schickt die gesammelte Ausgabe (bei Firmware eine verdichtete Übersicht) an das "
         "gewählte Modell und fasst die Befunde strukturiert zusammen. Braucht eine laufende "
         "Engine.",
         "Sends the collected output (for firmware a condensed overview) to the chosen model "
         "and summarizes the findings in a structured way. Requires a running engine."),
        ("KI-Auswertung", "AI analysis")),
    "recommended": (
        ("Empfohlene Auswahl", "Recommended selection"),
        ("Setzt einen sinnvollen Standard: die wichtigsten, nicht-intrusiven Prüfungen des "
         "Bereichs an, den Rest aus. Ein guter Startpunkt, den du dann anpasst.",
         "Sets a sensible default: the most important, non-intrusive checks of the area on, "
         "the rest off. A good starting point you then adjust."),
        ("Prüfungen auswählen", "Selecting checks")),
    "intensity": (
        ("Intensität", "Intensity"),
        ("Wie stark eine Prüfung ins Ziel eingreift: passiv (nur lesen) · sanft · aktiv "
         "(sendet Proben) · aggressiv (laut/schwer) · intrusiv (Brute-Force/Exploitation, "
         "standardmäßig aus). Sie steuert die Warnungen und das Autorisierungs-Gate.",
         "How strongly a check interferes with the target: passive (read only) · safe · "
         "active (sends probes) · aggressive (loud/heavy) · intrusive (brute force/"
         "exploitation, off by default). It drives the warnings and the authorization gate."),
        ("Intensität", "Intensity")),
    "param.top_p": (
        ("Top-p (Nucleus)", "Top-p (nucleus)"),
        ("Beschränkt die Wortwahl auf die wahrscheinlichsten Token, deren Summe p ergibt "
         "(z. B. 0,9). Niedriger = fokussierter. Leer = Vorgabe.",
         "Limits the choice to the most likely tokens whose probabilities sum to p "
         "(e.g. 0.9). Lower = more focused. Empty = default."),
        ("LLM-Parameter", "LLM parameters")),
    "param.top_k": (
        ("Top-k", "Top-k"),
        ("Beschränkt die Wortwahl auf die k wahrscheinlichsten Token. Niedriger = "
         "fokussierter. Leer = Vorgabe.",
         "Limits the choice to the k most likely tokens. Lower = more focused. "
         "Empty = default."),
        ("LLM-Parameter", "LLM parameters")),
    "param.min_p": (
        ("Min-p", "Min-p"),
        ("Verwirft Token unterhalb eines Bruchteils der Spitzenwahrscheinlichkeit. "
         "Leer = Vorgabe.",
         "Drops tokens below a fraction of the top probability. Empty = default."),
        ("LLM-Parameter", "LLM parameters")),
    "param.max_tok": (
        ("Max. Tokens", "Max tokens"),
        ("Obergrenze der erzeugten Token je Antwort. Leer = Vorgabe.",
         "Upper limit of generated tokens per answer. Empty = default."),
        ("LLM-Parameter", "LLM parameters")),
    "param.think": (
        ("Denkmodus (gufo)", "Thinking mode (gufo)"),
        ("Schaltet das Nachdenken der gufo-Engine an, aus oder auf auto. Steht es auf aus, "
         "ist die Denktiefe wirkungslos.",
         "Turns the gufo engine's thinking on, off or auto. When off, the reasoning effort "
         "has no effect."),
        ("LLM-Parameter", "LLM parameters")),
    "param.spec": (
        ("Spekulatives Dekodieren (MTP)", "Speculative decoding (MTP)"),
        ("Ein kleines Hilfsmodell schlägt Token vor, das große bestätigt sie — oft "
         "schneller. Abschalten, wenn es Probleme macht.",
         "A small helper model proposes tokens that the large one confirms — often faster. "
         "Turn it off if it causes trouble."),
        ("LLM-Parameter", "LLM parameters")),
    "strix.target": (
        ("Ziel", "Target"),
        ("Was strix prüft: eine URL, ein Code-Repository (Pfad oder URL) oder eine IP. Nur "
         "eigene oder ausdrücklich freigegebene Ziele.",
         "What strix tests: a URL, a code repository (path or URL) or an IP. Your own or "
         "explicitly authorized targets only."),
        ("strix (agentischer Pentest)", "strix (agentic pentest)")),
    "strix.profile": (
        ("strix-Profil (ki)", "strix profile (ki)"),
        ("Welches ki-Profil strix als LLM nutzt. strix braucht ein Profil mit großem "
         "Einzel-Kontext — nicht die auf viele Slots geteilten ARTEX-Profile.",
         "Which ki profile strix uses as its LLM. strix needs a profile with a large single "
         "context — not the ARTEX profiles that are split across many slots."),
        ("strix (agentischer Pentest)", "strix (agentic pentest)")),
    "xalgorix": (
        ("Xalgorix: KI-Web-Pentest", "Xalgorix: AI web pentest"),
        ("Startet Xalgorix (xalgord/xalgorix): ein LLM-Agent, der eine Web-App/API über 22 "
         "Phasen selbstständig prüft und aktiv angreift; ein separater Verifier belegt jeden "
         "Fund. Läuft in einem eigenen privilegierten Container (Host-Netz) und nutzt den "
         "ki-Router als LLM. Nur gegen eigene oder freigegebene Ziele; die GUI fragt vorher "
         "die Autorisierung ab.",
         "Starts Xalgorix (xalgord/xalgorix): an LLM agent that tests a web app/API across 22 "
         "phases and attacks it actively; a separate verifier proves each finding. Runs in its "
         "own privileged container (host networking) and uses the ki router as its LLM. "
         "Authorized targets only; the GUI asks for authorization first."),
        ("Xalgorix (KI-Web-Pentest)", "Xalgorix (AI web pentest)")),
    "xalgorix.target": (
        ("Ziel", "Target"),
        ("Was Xalgorix prüft: eine Web-URL oder eine API. Nur eigene oder ausdrücklich "
         "freigegebene Ziele.",
         "What Xalgorix tests: a web URL or an API. Your own or explicitly authorized "
         "targets only."),
        ("Xalgorix (KI-Web-Pentest)", "Xalgorix (AI web pentest)")),
    "xalgorix.profile": (
        ("Xalgorix-Profil (ki)", "Xalgorix profile (ki)"),
        ("Welches ki-Profil Xalgorix als LLM nutzt. Wie strix braucht es ein Profil mit "
         "großem Einzel-Kontext, nicht die auf viele Slots geteilten ARTEX-Profile.",
         "Which ki profile Xalgorix uses as its LLM. Like strix it needs a profile with a "
         "large single context, not the ARTEX profiles split across many slots."),
        ("Xalgorix (KI-Web-Pentest)", "Xalgorix (AI web pentest)")),
    "xalgorix.local": (
        ("Lokale/private Ziele erlauben", "Allow local/private targets"),
        ("Xalgorix verweigert standardmäßig private und LAN-Adressen. Diese Option erlaubt "
         "sie, nötig für eigene Testcontainer; diese über ihre Container- oder LAN-IP "
         "ansprechen, nicht über 127.0.0.1 (die eigene Maschine sperrt Xalgorix immer). "
         "Für Ziele im Internet aus lassen.",
         "Xalgorix refuses private and LAN addresses by default. This option allows them, "
         "needed for your own test containers; reach them by their container or LAN IP, not "
         "127.0.0.1 (Xalgorix always blocks its own machine). Leave off for internet targets."),
        ("Xalgorix (KI-Web-Pentest)", "Xalgorix (AI web pentest)")),
    "xalgorix.oob": (
        ("Blind-Vuln-Prüfung (OOB)", "Blind-vuln check (OOB)"),
        ("Out-of-band-Verifizierung über den öffentlichen Interactsh-Server deckt blinde "
         "Lücken (SSRF, blinde Injektion) auf. Standardmäßig an. Abschalten, wenn keine "
         "zielbezogenen Callbacks an einen Dritt-Server gehen dürfen.",
         "Out-of-band verification via the public Interactsh server reveals blind flaws "
         "(SSRF, blind injection). On by default. Turn it off when no target-specific "
         "callbacks may reach a third-party server."),
        ("Xalgorix (KI-Web-Pentest)", "Xalgorix (AI web pentest)")),
}


def help_text(key: str):
    """(Titel, Text, Handbuch-Abschnitt) in der aktuellen Sprache — oder None."""
    entry = _HELP.get(key)
    if not entry:
        return None
    (td, te), (bd, be), (dd, den) = entry
    if _LANG == "en":
        return te, be, den
    return td, bd, dd
