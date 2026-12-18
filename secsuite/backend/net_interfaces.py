"""Live-Erkennung der Netzwerk-Interfaces.

Robust gegen Umbenennungen: USB-Adapter werden über den sysfs-Gerätepfad erkannt
(`/sys/class/net/<if>` zeigt auf …/usb…), nicht nur am Namen `enx…`. So wird ein
frisch eingestecktes USB-Interface ohne Neustart gefunden — einfach "Aktualisieren".

Geschützte Interfaces (z. B. ein Heimnetz-Kabel) werden als `protected` markiert:
Die Suite konfiguriert Interfaces NIE um; die Markierung ist nur ein Warnhinweis.
Welche Namen geschützt sind, kommt aus der Konfiguration ([network]).
"""
from __future__ import annotations

import json
import os
import subprocess

from ..config import network as _network
from ..models import Interface

PROTECTED_NAMES = set(_network().get("protected_interfaces", []))


def _sys_path(ifname: str) -> str:
    try:
        return os.path.realpath(f"/sys/class/net/{ifname}")
    except OSError:
        return ""


def _is_usb(ifname: str) -> bool:
    return "/usb" in _sys_path(ifname)


def _is_wireless(ifname: str) -> bool:
    return os.path.isdir(f"/sys/class/net/{ifname}/wireless") or ifname.startswith(("wl", "wlan", "wlp"))


def classify(ifname: str) -> str:
    if ifname == "lo":
        return "loopback"
    if ifname.startswith(("br-", "docker", "virbr")):
        return "bridge"
    if ifname.startswith(("veth", "tun", "tap", "wg", "tailscale", "dummy", "bond")):
        return "virtual"
    if _is_wireless(ifname):
        return "wifi"
    if _is_usb(ifname) or ifname.startswith("enx"):
        return "usb"
    if ifname.startswith(("en", "eth")):
        return "ethernet"
    return "other"


def _mac(ifname: str) -> str:
    try:
        with open(f"/sys/class/net/{ifname}/address", encoding="ascii") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def _from_ip_json() -> list[Interface]:
    out = subprocess.check_output(["ip", "-j", "addr"], text=True)
    data = json.loads(out)
    result: list[Interface] = []
    for entry in data:
        name = entry.get("ifname", "")
        if not name:
            continue
        addrs = [
            f"{a['local']}/{a['prefixlen']}"
            for a in entry.get("addr_info", [])
            if a.get("local")
        ]
        kind = classify(name)
        iface = Interface(
            name=name,
            kind=kind,
            state=entry.get("operstate", "UNKNOWN"),
            addrs=addrs,
            mac=entry.get("address", "") or _mac(name),
            protected=name in PROTECTED_NAMES,
        )
        if iface.protected:
            iface.note_de = "Heimnetz (geschützt — wird nie umkonfiguriert)"
            iface.note_en = "Home network (protected — never reconfigured)"
        elif kind == "usb":
            iface.note_de = "USB-Adapter (ideal für Testgeräte)"
            iface.note_en = "USB adapter (ideal for test devices)"
        result.append(iface)
    return result


def _from_sysfs() -> list[Interface]:
    """Rückfall, falls `ip` nicht verfügbar ist."""
    result = []
    for name in sorted(os.listdir("/sys/class/net")):
        result.append(Interface(name=name, kind=classify(name), mac=_mac(name),
                                protected=name in PROTECTED_NAMES))
    return result


def enumerate_interfaces(show_all: bool = False) -> list[Interface]:
    """Aktuelle Interfaces. Ohne `show_all` werden loopback/bridge/virtual ausgeblendet."""
    try:
        ifaces = _from_ip_json()
    except Exception:  # noqa: BLE001
        ifaces = _from_sysfs()

    if not show_all:
        ifaces = [i for i in ifaces if i.kind not in ("loopback", "bridge", "virtual")]

    # Reihenfolge: physisch zuerst (usb, ethernet, wifi), dann Rest; je UP vor DOWN.
    order = {"usb": 0, "ethernet": 1, "wifi": 2, "other": 3, "bridge": 4, "virtual": 5, "loopback": 6}
    ifaces.sort(key=lambda i: (order.get(i.kind, 9), not i.is_up, i.name))
    return ifaces


if __name__ == "__main__":  # Schnelltest: python -m secsuite.backend.net_interfaces
    for i in enumerate_interfaces(show_all=True):
        flag = " [geschützt]" if i.protected else ""
        print(f"{i.name:16} {i.kind:9} {i.state:8} {','.join(i.addrs) or '-'}{flag}")
