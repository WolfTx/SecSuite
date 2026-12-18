"""Autorisierungs-Gate — die menschliche Freigabe vor jedem Scan.

Angelehnt an ARTEX' Target-Gate: Die Suite prüft nicht die Rechtslage, sie erzwingt
eine bewusste Bestätigung und warnt deutlich, wenn intrusive Prüfungen (Brute-Force,
Exploitation) dabei sind. Verantwortung bleibt beim Bediener.
"""
from __future__ import annotations

from ..models import INTENSITY_ORDER, Intensity, ScanItem


def max_intensity(items: list[ScanItem]) -> Intensity:
    hi = Intensity.PASSIVE
    for it in items:
        if INTENSITY_ORDER.index(it.tool.intensity) > INTENSITY_ORDER.index(hi):
            hi = it.tool.intensity
    return hi


def has_intrusive(items: list[ScanItem]) -> bool:
    return any(it.tool.intensity == Intensity.INTRUSIVE for it in items)


def all_targets(items: list[ScanItem]) -> list[str]:
    seen: list[str] = []
    for it in items:
        for t in it.targets:
            if t not in seen:
                seen.append(t)
    return seen
