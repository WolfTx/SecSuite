"""Belegter Grafikspeicher für die Anzeige in der Seitenleiste (Linux, amdgpu).

Bei gemeinsamem Speicher (APU) liegt das Modell im GTT, bei einer Grafikkarte im
VRAM. Gezeigt wird der jeweils größere Topf. Andere Systeme liefern None, dann
blendet die GUI die Anzeige aus.
"""
from __future__ import annotations

import glob


def _read(path: str) -> int:
    with open(path, encoding="ascii") as fh:
        return int(fh.read().strip())


def gpu_memory() -> tuple[int, int] | None:
    """(belegt, gesamt) in Byte oder None."""
    best: tuple[int, int] | None = None
    for total_path in glob.glob("/sys/class/drm/card*/device/mem_info_*_total"):
        if not total_path.endswith(("gtt_total", "vram_total")):
            continue
        try:
            total = _read(total_path)
            used = _read(total_path.replace("_total", "_used"))
        except (OSError, ValueError):
            continue
        if total > 0 and (best is None or total > best[1]):
            best = (used, total)
    return best
