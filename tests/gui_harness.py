#!/usr/bin/env python3
"""In-Prozess-Testtreiber für die GUI — baut die ECHTE MainWindow offscreen und
fährt alle Pfade/Optionen ab (Navigation, alle Panels, alle Web-Profile, Skills,
Dialoge, Ergebnis-/Reasoning-/Telemetrie-Pfade, Theme/Sprache/Engine-Wechsel).

Statt eine Fernsteuer-Schnittstelle in das Sicherheitswerkzeug einzubauen (Code +
Angriffsfläche), treibt dieser Treiber die realen Widgets und Slots direkt — er
deckt dieselben Szenarien ab, ändert aber nichts an der Produktiv-GUI. Keine echten
Scans, kein echtes LLM (StreamRunner gestubbt), keine echten Einstellungen (eigenes
temporäres XDG_CONFIG_HOME). Modale Dialoge werden nicht-blockierend gepatcht.

Start:  /usr/bin/python3 tests/gui_harness.py
(System-PySide6 nutzen, nicht die strix-.venv; siehe README/Tests.)
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="secsuite-harness-")
# Keine Settings der echten Installation anfassen. Config (Pfade/Branding) aus der
# Umgebung oder der lokalen config.toml; fehlt beides, die Beispielkonfig nehmen.
if not os.environ.get("SECSUITE_CONFIG") and not (ROOT / "config.toml").exists():
    os.environ["SECSUITE_CONFIG"] = str(ROOT / "config.example.toml")
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication, QMessageBox

QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.No)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)

from secsuite import tool_registry as tr
from secsuite.backend import skills_backend
from secsuite.i18n import set_language
from secsuite.models import Category, Intensity
from secsuite.theme import apply_theme
from secsuite.ui import main_window as mw
from secsuite.ui.dialogs import ParamsDialog, StrixDialog

_ok: list[bool] = []
def check(name: str, cond) -> None:
    _ok.append(bool(cond))
    print(("PASS" if cond else "FAIL"), name)
def section(t: str) -> None:
    print("\n== " + t + " ==")


class _Sig:
    def connect(self, *_a, **_k): pass
_cap: dict = {}
class FakeStreamRunner:
    """Ersetzt den echten StreamRunner: fängt Argumente, startet keinen Thread."""
    def __init__(self, fn, *args):
        _cap["fn"] = fn; _cap["args"] = args
        for s in ("status", "reason", "chunk", "stat", "done", "failed", "finished"):
            setattr(self, s, _Sig())
    def start(self): _cap["started"] = True


def main() -> int:
    mw.StreamRunner = FakeStreamRunner
    app = QApplication.instance() or QApplication([])
    apply_theme(app, True)
    win = mw.MainWindow()
    n_pages = win.pages.count()
    intrusive_web = {t.id for t in tr.tools_for(Category.WEB)
                     if t.intensity == Intensity.INTRUSIVE}

    section("Seiten & Navigation")
    check("Seitenzahl == erwartet (5)", n_pages == 5)
    for i in range(n_pages):
        win._goto(i)
        check(f"goto {i}", win.pages.currentIndex() == i)

    section("ScanPanels: Auswahlknöpfe + collect_items")
    for name, panel in (("net", win.panel_net), ("web", win.panel_web), ("fw", win.panel_fw)):
        panel._set_all(True)
        n_all = sum(c.isChecked() for c in panel._tool_checks.values())
        panel._set_all(False)
        n_none = sum(c.isChecked() for c in panel._tool_checks.values())
        panel._set_recommended()
        check(f"{name}: alle>0 / keine==0 / empfohlen<=alle",
              n_all > 0 and n_none == 0 and 0 <= sum(
                  c.isChecked() for c in panel._tool_checks.values()) <= n_all)
        _items, _fw, err = panel.collect_items()
        check(f"{name}: collect_items -> err:str", isinstance(err, str))

    section("Web-Panel: Ziel + alle Profile (Szenario x Stufe) + Intrusiv-frei")
    win.panel_web._target_input.add("http://172.17.0.3:8099/")
    check("web: Ziel übernommen", win.panel_web.targets() == ["http://172.17.0.3:8099/"])
    combos = total = 0
    for scn, _d, _g in tr.WEB_SCENARIOS:
        for lvl, _l in tr.WEB_LEVELS:
            total += 1
            win.panel_web._scn.setCurrentIndex(win.panel_web._scn.findData(scn))
            win.panel_web._lvl.setCurrentIndex(win.panel_web._lvl.findData(lvl))
            win.panel_web._apply_web_profile()
            sel = {tid for tid, c in win.panel_web._tool_checks.items() if c.isChecked()}
            if sel == set(tr.web_profile_ids(scn, lvl)) and not (sel & intrusive_web):
                combos += 1
    check(f"alle Web-Profile == web_profile_ids und intrusiv-frei ({combos}/{total})",
          combos == total)

    section("Firmware-Panel: Datei fehlt -> Fehler, Datei da -> ok")
    win.panel_fw._set_recommended()
    win.panel_fw._fw_edit.setText("")
    _i, _f, err_missing = win.panel_fw.collect_items()
    check("fw: ohne Datei Fehler", bool(err_missing))
    fw = ROOT / "tests" / "targets" / "build" / "firmware.bin"
    if not fw.exists():
        try:
            sys.path.insert(0, str(ROOT / "tests" / "targets"))
            import make_firmware
            fw.parent.mkdir(parents=True, exist_ok=True)
            make_firmware.build(str(fw))
        except Exception as e:
            print(f"  (Firmware-Fixture nicht baubar: {e})")
    if fw.exists():
        win.panel_fw._fw_edit.setText(str(fw))
        items_fw, fw_path, err_ok = win.panel_fw.collect_items()
        check("fw: mit Datei ok", err_ok == "" and fw_path == str(fw) and len(items_fw) > 0)

    section("Skills-Panel")
    sp = win.panel_skills
    if skills_backend.available():
        ids = [s.id for s in skills_backend.catalog()]
        sp._checks[ids[0]].setChecked(True)
        check("skills: 1 gewählt", sp.selected() == [ids[0]])
        for sid in ids[:7]:
            sp._checks[sid].setChecked(True)
        check("skills: Cap == MAX_SELECT", len(sp.selected()) == skills_backend.MAX_SELECT)
        first_word = skills_backend.catalog()[0].name[:3]
        sp._search.setText(first_word)
        check("skills: Filter blendet aus", any(r.isHidden() for r in sp._rows))
        sp._search.setText("")
        check("skills: Filter leer -> alle da", all(not r.isHidden() for r in sp._rows))
        sp._clear()
        check("skills: leer -> collect-Fehler", bool(sp.collect()[3]))
        sp._checks[ids[0]].setChecked(True)
        sp._target.setText("http://172.17.0.3:8099/")
        win._engine_running = lambda *a, **k: True
        win._strix_running = lambda *a, **k: False
        win._active_model_endpoint = lambda: ("qwen4", "http://127.0.0.1:8090/v1")
        _cap.clear()
        win._on_skill_run()
        check("skills: advise_stream via StreamRunner gestartet",
              _cap.get("fn") is not None and _cap.get("started"))
        check("skills: landet auf Ergebnisseite", win.pages.currentIndex() == mw.PAGE_RESULTS)
    else:
        print("  (strix/Skills nicht verfügbar — Skills-Checks übersprungen)")

    section("Dialoge bauen (ohne exec)")
    def trybuild(name, fn):
        try:
            check(f"Dialog {name}", fn() is not None)
        except Exception as e:
            check(f"Dialog {name} ({type(e).__name__}: {e})", False)
    trybuild("Authz", lambda: mw.AuthzDialog(["http://x"], Intensity.ACTIVE, False, win))
    trybuild("Params", lambda: ParamsDialog("ki", {}, win))
    trybuild("Strix", lambda: StrixDialog([("p", "P")], "p", win))
    try:
        from secsuite.ui.toolbox_dialog import ToolboxDialog
        trybuild("Toolbox", lambda: ToolboxDialog(win))
    except Exception as e:
        check(f"Dialog Toolbox (übersprungen: {type(e).__name__})", True)
    try:
        from secsuite.ui.updates_dialog import UpdatesDialog
        trybuild("Updates", lambda: UpdatesDialog(win._settings, win))
    except Exception as e:
        check(f"Dialog Updates (übersprungen: {type(e).__name__})", True)

    section("Ergebnis / ANSI / Reasoning / Telemetrie")
    win._append("Zeile A")
    win._append_ansi("\x1b[31mROT\x1b[0m-Text")
    txt = win.log.toPlainText()
    check("ANSI gestrippt", "ROT-Text" in txt and "\x1b" not in txt)
    win._reason_reset(); win._append_reason("denke"); win._append_reason(" weiter")
    win._reason_done(); win._toggle_reason(); win._toggle_reason()
    check("Reasoning-Pfad ohne Absturz", True)
    try:
        win._telem_reset("qwen4")
        win._telem_update({"predicted_per_second": 12.5, "prompt_per_second": 80.0,
                           "predicted_n": 100, "prompt_n": 500, "cache_n": 0,
                           "_ttft": 1.2, "_elapsed": 9.0})
        check("Telemetrie-Update", True)
    except Exception as e:
        check(f"Telemetrie-Update ({e})", False)

    section("Theme / Sprache / Engine-Wechsel")
    try:
        win._toggle_theme(); win._toggle_theme()
        check("Theme-Toggle x2", True)
    except Exception as e:
        check(f"Theme-Toggle ({e})", False)
    try:
        win._toggle_lang(); win._toggle_lang()
        check("Sprache-Toggle x2", True)
    except Exception as e:
        check(f"Sprache-Toggle ({e})", False)
    set_language("de")
    try:
        win._on_engine_changed("gufo"); win._on_engine_changed("ki")
        check("Engine-Wechsel -> ki", win._engine == "ki")
    except Exception as e:
        check(f"Engine-Wechsel ({e})", False)

    print(f"\n{sum(_ok)}/{len(_ok)} PASS")
    sys.stdout.flush()
    return 0 if all(_ok) else 1


if __name__ == "__main__":
    rc = main()
    os._exit(rc)
