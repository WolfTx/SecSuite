"""Datenmodelle — bewusst ohne Qt-Abhängigkeit, damit Katalog, Runner und Tests
auch ohne installiertes PySide6 laufen.

Ein Tool ist rein deklarativ: `command` ist eine Token-Liste mit Platzhaltern, die
der Runner (backend/runner.py) zur Laufzeit füllt. Platzhalter:

    {target}        ein einzelnes Ziel (Host/IP/URL)
    {targets}       mehrere Ziele, durch Leerzeichen getrennt (Runner expandiert)
    {iface}         ein ausgewähltes Netzwerk-Interface (z. B. enx..., eno1)
    {outdir}        Ausgabeordner für diesen Lauf (im Container gemountet)
    {outfile}       Vorschlag für eine einzelne Ausgabedatei in {outdir}
    {firmware}      Pfad der Firmware-Datei im Container
    {options}       expandierte, aktivierte Optionen (siehe ToolOption)

Eine Option, die `arg` gesetzt hat, trägt zu {options} bei:
    kind="flag"   -> wenn an: `arg` wörtlich (darf mehrere Tokens enthalten)
    kind="text"   -> wenn nicht leer: `arg` mit {v} ersetzt
    kind="int"    -> wie text
    kind="choice" -> `arg` mit {v}=gewähltem Wert
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Category(str, Enum):
    NET = "net"
    WEB = "web"
    FIRMWARE = "firmware"


class Intensity(str, Enum):
    """Von sanft nach hart. Steuert Warnhinweise und das Autorisierungs-Gate."""
    PASSIVE = "passive"        # nichts zum Ziel gesendet / nur lesen
    SAFE = "safe"              # leichte, nicht-intrusive Prüfungen
    ACTIVE = "active"          # normale Scans, sendet Proben
    AGGRESSIVE = "aggressive"  # laute/schwere Scans
    INTRUSIVE = "intrusive"    # Brute-Force / Exploitation — nur mit ausdrücklicher Freigabe


INTENSITY_ORDER = [
    Intensity.PASSIVE, Intensity.SAFE, Intensity.ACTIVE,
    Intensity.AGGRESSIVE, Intensity.INTRUSIVE,
]

INTENSITY_LABEL = {
    Intensity.PASSIVE: ("passiv", "passive"),
    Intensity.SAFE: ("sanft", "safe"),
    Intensity.ACTIVE: ("aktiv", "active"),
    Intensity.AGGRESSIVE: ("aggressiv", "aggressive"),
    Intensity.INTRUSIVE: ("intrusiv", "intrusive"),
}


# Fähigkeiten/Anforderungen, die ein Tool an den Kontext stellt.
NEED_IFACE = "iface"              # braucht ein gewähltes Interface
NEED_HOST = "target_host"         # braucht Host/IP-Ziel(e)
NEED_URL = "target_url"           # braucht URL-Ziel(e)
NEED_FIRMWARE = "firmware_file"   # braucht eine Firmware-Datei
NEED_PRIVILEGED = "privileged"    # braucht NET_RAW/NET_ADMIN bzw. privilegiert
NEED_INTERNET = "internet"        # lädt Templates/DB aus dem Netz


@dataclass
class ToolOption:
    key: str
    label_de: str
    label_en: str
    kind: str = "flag"            # flag | text | int | choice
    arg: str = ""                 # Beitrag zu {options}; {v} = Wert
    default: object = False
    choices: list = field(default_factory=list)   # [(wert, label), ...] für choice
    help_de: str = ""
    help_en: str = ""


@dataclass
class Tool:
    id: str
    name: str
    category: Category
    group: str                    # Untergruppe für die UI (z. B. "Discovery", "SSL/TLS")
    binary: str                   # das CLI-Binary in der Toolbox (für Verfügbarkeitsprüfung)
    intensity: Intensity
    needs: list                   # Liste der NEED_*-Konstanten
    command: list                 # Token-Template, siehe Modulkopf
    desc_de: str = ""
    desc_en: str = ""
    help_de: str = ""             # ausführlichere Hilfe (für das „?"-Popover); leer = desc
    help_en: str = ""
    options: list = field(default_factory=list)   # list[ToolOption]
    default_enabled: bool = False
    doc_url: str = ""
    image: str = ""               # eigenes Container-Image (Sidecar); leer = Standard-Toolbox
    docker_opts: list = field(default_factory=list)  # zusätzliche `docker run`-Flags (z. B. --privileged)
    engine: str = "docker"        # "docker" = Standard-Runner; "emba" = eigener EMBA-Pfad

    def needs_target(self) -> bool:
        return any(n in self.needs for n in (NEED_HOST, NEED_URL, NEED_FIRMWARE))

    @property
    def is_sidecar(self) -> bool:
        return bool(self.image)


@dataclass
class Interface:
    name: str
    kind: str = "other"           # ethernet | wifi | usb | bridge | virtual | loopback | other
    state: str = "UNKNOWN"
    addrs: list = field(default_factory=list)   # ["192.168.1.10/24", ...]
    mac: str = ""
    protected: bool = False       # True für eno1 (Heimnetz) — nie umkonfigurieren
    note_de: str = ""
    note_en: str = ""

    @property
    def is_up(self) -> bool:
        return self.state.upper() == "UP"


@dataclass
class ScanItem:
    """Ein konkret geplanter Lauf eines Tools mit den gewählten Optionswerten."""
    tool: Tool
    option_values: dict = field(default_factory=dict)   # option.key -> Wert
    targets: list = field(default_factory=list)
    ifaces: list = field(default_factory=list)
