"""Persistenz über QSettings. Wird nur von der GUI
benutzt; Qt wird daher erst hier importiert."""
from __future__ import annotations

from PySide6.QtCore import QSettings

from .config import branding as _branding

ORG = _branding()["org"]
APP = "SecSuite"


class Settings:
    def __init__(self) -> None:
        self._s = QSettings(ORG, APP)

    def sync(self) -> None:
        self._s.sync()

    # Allgemein
    def language(self) -> str:
        return str(self._s.value("language", "de"))

    def set_language(self, lang: str) -> None:
        self._s.setValue("language", lang)

    def dark(self) -> bool:
        return self._s.value("dark", True, type=bool)

    def set_dark(self, dark: bool) -> None:
        self._s.setValue("dark", bool(dark))

    def scale(self) -> float | None:
        """In der GUI gewählte Skalierung. None = nie gewählt (dann gilt die Config),
        0 = ausdrücklich „wie im System"."""
        v = self._s.value("ui_scale", None)
        try:
            return None if v is None else float(v)
        except (TypeError, ValueError):
            return None

    def set_scale(self, scale: float) -> None:
        self._s.setValue("ui_scale", float(scale))

    def model(self) -> str:
        return str(self._s.value("model", "bartowski"))

    def set_model(self, model: str) -> None:
        self._s.setValue("model", model)

    def output_dir(self) -> str:
        return str(self._s.value("output_dir", ""))

    def set_output_dir(self, path: str) -> None:
        self._s.setValue("output_dir", path)

    # Freitext-Felder je Reiter merken
    def text(self, key: str, default: str = "") -> str:
        return str(self._s.value(f"text/{key}", default))

    def set_text(self, key: str, value: str) -> None:
        self._s.setValue(f"text/{key}", value)

    # Fenstergeometrie
    def geometry(self):
        return self._s.value("geometry")

    def set_geometry(self, geo) -> None:
        self._s.setValue("geometry", geo)

    # Update-Prüfung (automatisch im Hintergrund — nur melden, nie anwenden)
    def auto_update_check(self) -> bool:
        return self._s.value("auto_update_check", False, type=bool)

    def set_auto_update_check(self, on: bool) -> None:
        self._s.setValue("auto_update_check", bool(on))

    def last_update_check(self) -> float:
        """Unix-Zeit der letzten Prüfung (0 = noch nie)."""
        try:
            return float(self._s.value("last_update_check", 0.0))
        except (TypeError, ValueError):
            return 0.0

    def set_last_update_check(self, ts: float) -> None:
        self._s.setValue("last_update_check", float(ts))
