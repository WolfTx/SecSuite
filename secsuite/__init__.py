"""SecSuite — grafischer Leitstand für autorisierte lokale Pentests.

Bündelt eine ARTEX-Integration, einen OpenAI-kompatiblen LLM-Endpoint und eine
Docker-Pentest-Toolbox unter einer PySide6-GUI. Der Anzeigename (und optional ein
Logo) kommt aus der Konfiguration (siehe config.py / config.example.toml), damit
eigene Versionen gebrandet werden können. Siehe README.md.
"""
from __future__ import annotations

from .config import branding as _branding

__version__ = "0.2.0"
__app_name__ = _branding()["app_name"]
