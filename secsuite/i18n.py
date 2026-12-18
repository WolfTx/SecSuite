"""Winzige DE/EN-Übersetzung. `tr(key)` liefert den Text in der aktuellen Sprache;
fehlt ein Schlüssel, wird er selbst zurückgegeben (fällt im UI auf)."""
from __future__ import annotations

from .config import branding as _branding

_LANG = "de"

_APP = _branding()["app_name"]

_STRINGS: dict[str, tuple[str, str]] = {
    # (de, en)
    "app.title": (_APP, _APP),
    "bar.model": ("KI-Modell:", "AI model:"),
    "bar.model.reload": ("mit unzensiert wiederholen", "retry with uncensored"),
    "bar.artex.start": ("ARTEX starten", "Start ARTEX"),
    "bar.artex.stop": ("ARTEX stoppen", "Stop ARTEX"),
    "bar.artex.open": ("ARTEX öffnen", "Open ARTEX"),
    "bar.theme": ("Hell/Dunkel", "Light/Dark"),
    "bar.lang": ("DE/EN", "DE/EN"),
    "tab.net": ("Lokales Netz", "Local network"),
    "tab.web": ("Webseite", "Website"),
    "tab.fw": ("Firmware", "Firmware"),
    "tab.results": ("Ergebnisse / Log", "Results / Log"),
    "net.iface": ("Interfaces (Mehrfachauswahl):", "Interfaces (multi-select):"),
    "net.iface.refresh": ("Aktualisieren", "Refresh"),
    "net.iface.showall": ("Alle anzeigen (auch virtuelle)", "Show all (incl. virtual)"),
    "net.targets": ("Zieladressen (eine pro Zeile, CIDR erlaubt):", "Targets (one per line, CIDR allowed):"),
    "web.target": ("Webadresse(n) (eine pro Zeile):", "Web address(es) (one per line):"),
    "fw.file": ("Firmware-Datei:", "Firmware file:"),
    "fw.file.pick": ("Datei wählen …", "Choose file …"),
    "scan.select": ("Prüfungen auswählen:", "Select checks:"),
    "scan.selectall": ("Alles auswählen", "Select all"),
    "scan.selectnone": ("Nichts", "None"),
    "scan.recommended": ("Empfohlene", "Recommended"),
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
    "log.copy": ("Log kopieren", "Copy log"),
    "log.save": ("Log speichern", "Save log"),
    "summary.header": ("Befund-Übersicht (automatisch)", "Findings overview (automatic)"),
    "summary.running": ("Verdichte Befunde …", "Summarizing findings …"),
    "web.artex": ("ARTEX-Lauf (LLM-Agenten)", "ARTEX run (LLM agents)"),
    "web.artex.tip": (
        "Die eingegebene URL als ARTEX-Pentest-Task übergeben (LLM-gesteuerte Agenten "
        "statt Einzel-Tools). Öffnet das ARTEX-Panel; Freigabe/Scope und Start dort.",
        "Hand the entered URL to ARTEX as an LLM-agent pentest task. Opens the ARTEX panel."),
    "web.artex.notarget": ("Bitte oben mindestens eine Ziel-URL eingeben.",
                           "Please enter at least one target URL above."),
    "web.artex.notrunning": (
        "ARTEX läuft nicht — bitte oben mit „ARTEX starten“ hochfahren und erneut klicken.",
        "ARTEX is not running — start it with “Start ARTEX” above and click again."),
    "web.artex.title": ("ARTEX-Web-Lauf", "ARTEX web run"),
    "web.artex.done": (
        "ARTEX-Panel geöffnet und der Auftrag in die Zwischenablage gelegt.\n\n"
        "Im Panel: „New task“ → Ziel/Goal einfügen (Strg+V) → Scope freigeben → starten.\n\n"
        "Auftrag:\n",
        "ARTEX panel opened and the task text copied to the clipboard.\n\n"
        "In the panel: “New task” → paste the goal → approve scope → start.\n\n"
        "Task:\n"),
    "model.unavailable": ("(nicht verfügbar — muss reaktiviert werden)", "(unavailable — needs reactivation)"),
    "need.target": ("Bitte mindestens ein Ziel angeben.", "Please enter at least one target."),
    "need.iface": ("Bitte mindestens ein Interface wählen.", "Please select at least one interface."),
    "need.firmware": ("Bitte eine Firmware-Datei wählen.", "Please choose a firmware file."),
    "need.selection": ("Bitte mindestens eine Prüfung auswählen.", "Please select at least one check."),
    "iface.protected": ("Heimnetz (geschützt — wird nie umkonfiguriert)", "Home network (protected — never reconfigured)"),
    # Toolbox-Verwaltung
    "bar.toolbox": ("Toolbox …", "Toolbox …"),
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
