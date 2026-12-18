"""Einstiegspunkt:  python -m secsuite

Stellt zuerst die Abhängigkeiten sicher (PySide6 …), startet dann die GUI.
"""
from __future__ import annotations

import sys


def main() -> int:
    from .deps import ensure_dependencies
    if not ensure_dependencies():
        return 2

    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication
    from . import config
    from .settings import Settings
    from .theme import apply_theme
    from .i18n import set_language
    from .ui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("SecSuite")
    app.setOrganizationName(config.branding()["org"])
    logo = config.logo_path()
    if logo:
        app.setWindowIcon(QIcon(logo))

    settings = Settings()
    set_language(settings.language())
    apply_theme(app, settings.dark())

    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
