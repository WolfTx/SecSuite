# Tests

Zwei In-Prozess-Treiber statt einer Fernsteuer-Schnittstelle in der GUI — sie
treiben die echten Widgets/Slots direkt, ohne Produktivcode-Umbau und ohne neue
Angriffsfläche.

Auf `strix-halo` mit dem **System-Python** starten (die GUI braucht PySide6; die
strix-`.venv` hat es nicht):

```sh
/usr/bin/python3 tests/gui_harness.py   # GUI-Pfade offscreen, kein Docker/LLM nötig
/usr/bin/python3 tests/realscan.py      # echte Toolbox-Scans gegen die lokalen Ziele
```

## `gui_harness.py`
Baut die echte `MainWindow` offscreen und fährt alle Pfade ab: Navigation, alle
Panels (Auswahlknöpfe, `collect_items`), alle Web-Profile (Szenario × Stufe,
Intrusiv-frei), Skills-Seite (Auswahl/Cap/Filter/`collect`/Lauf), alle Dialoge,
Ergebnis-/ANSI-/Reasoning-/Telemetrie-Pfade, Theme/Sprache/Engine-Wechsel. Kein
echtes LLM (StreamRunner gestubbt), eigene temporäre Einstellungen, modale Dialoge
nicht-blockierend gepatcht. Skills-Checks laufen nur, wenn strix konfiguriert ist.

## `realscan.py`
Baut die Fixtures (`tests/targets/`), startet das Web-Ziel als Container auf der
Standard-Bridge, lässt repräsentative Werkzeuge (whatweb, httpx, sslyze, file,
binwalk) echt laufen und prüft die Funde — dann stoppt es das Ziel wieder. Braucht
Docker + `secsuite-toolbox`; fehlt beides, überspringt es sauber.

Die Testziele unter `tests/targets/` sind **absichtlich verwundbar** und nur für
den Selbsttest gedacht (siehe `tests/targets/README.md`). Laufzeit-Artefakte
(gebautes Image, Zertifikat) sind per `.gitignore` ausgenommen.
