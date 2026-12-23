"""Einstiegspunkt:  python -m secsuite

Stellt zuerst die Abhängigkeiten sicher (PySide6 …), startet dann die GUI.
"""
from __future__ import annotations

import os
import sys


def _apply_scale(scale: float) -> bool:
    """Skalierung setzen, bevor Qt startet. Eine von außen gesetzte
    QT_SCALE_FACTOR hat Vorrang. True = wir haben sie selbst gesetzt."""
    if scale <= 0 or os.environ.get("QT_SCALE_FACTOR"):
        return False
    os.environ["QT_SCALE_FACTOR"] = str(scale)
    return True


def main() -> int:
    from .deps import ensure_dependencies
    if not ensure_dependencies():
        return 2

    from PySide6.QtCore import QLibraryInfo, QTranslator
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication
    from . import config
    from .settings import Settings
    from .theme import apply_theme
    from .i18n import set_language
    from .ui.main_window import MainWindow
    from .ui.safety import install_excepthook

    settings = Settings()
    chosen = settings.scale()
    own_scale = _apply_scale(config.ui_scale() if chosen is None else chosen)
    app = QApplication(sys.argv)
    if own_scale:
        # Qt hat den Wert gelesen. Gestartete Programme sollen ihn nicht erben.
        os.environ.pop("QT_SCALE_FACTOR", None)
    # Letzte Auffanglinie: unbehandelte Ausnahmen zeigen statt still abstürzen.
    install_excepthook()
    app.setApplicationName("SecSuite")
    app.setOrganizationName(config.branding()["org"])
    logo = config.logo_path()
    if logo:
        app.setWindowIcon(QIcon(logo))

    set_language(settings.language())
    if settings.language() == "de":
        # Standardknöpfe (OK, Abbrechen, Ja, Nein) auf Deutsch, sofern Qt sie mitbringt.
        qt_de = QTranslator(app)
        if qt_de.load("qtbase_de", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
            app.installTranslator(qt_de)
    apply_theme(app, settings.dark())

    win = MainWindow()
    win.show()
    rc = app.exec()
    if win.restart_requested():
        os.chdir(config.ROOT)
        os.execv(sys.executable, [sys.executable, "-m", "secsuite"])
    if win.threads_running():
        # Ein langer Aufruf (Modell laden, Container starten) lässt sich nicht
        # unterbrechen. Ohne Qt-Aufräumen beenden, sonst bricht Qt mit „QThread:
        # Destroyed while thread is still running" ab.
        settings.sync()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(rc)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
