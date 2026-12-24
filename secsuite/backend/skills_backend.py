"""strix-Skills als eigenständige Methodik — ohne das strix-Framework.

strix (usestrix/strix) bringt zwei Arten „Skills" mit, beides Markdown-Wissen für
ein LLM, keine ausführbaren Programme:

* **Technik-Playbooks** unter ``<strix>/strix/skills/<kategorie>/<name>.md`` (z. B.
  ``vulnerabilities/xss.md``, ``tooling/sqlmap.md``). strix zieht sie intern über
  sein ``load_skill``-Tool als Referenz in den Agentenlauf.
* **Methodik-Pakete** unter ``<strix>/skills/<name>/SKILL.md`` (z. B.
  ``web-app-penetration-testing``).

Dieses Modul liest den Katalog ein und liefert je Skill den reinen Markdown-Text
(ohne Frontmatter). Angewendet wird er dann über die lokale Engine in
:mod:`ai_analysis` (``advise_stream``) — also dasselbe Muster wie bei der
Web-KI-Auswertung: SecSuites eigener KI-Pfad, nicht das strix-Framework.

Sicherheit: Es wird NUR gelesen. Pfade stammen ausschließlich aus dem eigenen
Verzeichnis-Walk; eine Skill-ID aus der GUI wird gegen den Katalog aufgelöst, nie
direkt als Dateipfad verwendet (kein Path-Traversal).
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from functools import lru_cache

from ..config import paths as _paths

STRIX_DIR = _paths().get("strix_dir", "")
# Technik-Playbooks (strix lädt sie intern via load_skill)
_TECH_ROOT = os.path.join(STRIX_DIR, "strix", "skills") if STRIX_DIR else ""
# Methodik-Pakete (Agent-Skills)
_PKG_ROOT = os.path.join(STRIX_DIR, "skills") if STRIX_DIR else ""

# Interne strix-Koordinationsskills: steuern strix-Agenten, keine eigenständige
# Methodik fürs Ziel — darum nicht anbieten.
_INTERNAL = {"scan_modes", "coordination", "analysis"}

# So viele Skills höchstens gleichzeitig anwenden (sonst sprengt der zusammen-
# gesetzte Text das Kontextfenster). Wie strix' load_skill.
MAX_SELECT = 5

_FM = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


@dataclass(frozen=True)
class Skill:
    id: str          # stabile ID: "tech:<kategorie>/<name>" | "pkg:<name>"
    name: str
    description: str
    category: str     # Anzeigegruppe (Technik-Kategorie oder "packages")
    kind: str         # "technique" | "package"
    path: str


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def _field(block: str, key: str) -> str:
    m = re.search(rf"^{key}:\s*(.+?)\s*$", block, re.MULTILINE)
    return m.group(1).strip().strip("\"'") if m else ""


def _frontmatter(text: str) -> tuple[str, str, str]:
    """(name, description, body) — body ist der Text ohne den Frontmatter-Kopf."""
    m = _FM.match(text)
    if not m:
        return "", "", text
    block = m.group(1)
    return _field(block, "name"), _field(block, "description"), text[m.end():]


@lru_cache(maxsize=1)
def catalog() -> tuple[Skill, ...]:
    """Alle anbietbaren Skills, Technik-Playbooks zuerst, dann Methodik-Pakete."""
    out: list[Skill] = []
    if _TECH_ROOT and os.path.isdir(_TECH_ROOT):
        for cat in sorted(os.listdir(_TECH_ROOT)):
            catdir = os.path.join(_TECH_ROOT, cat)
            if not os.path.isdir(catdir) or cat in _INTERNAL:
                continue
            for fn in sorted(os.listdir(catdir)):
                if not fn.endswith(".md"):
                    continue
                path = os.path.join(catdir, fn)
                name, desc, _body = _frontmatter(_read(path))
                out.append(Skill(f"tech:{cat}/{fn[:-3]}", name or fn[:-3],
                                 desc, cat, "technique", path))
    if _PKG_ROOT and os.path.isdir(_PKG_ROOT):
        for name in sorted(os.listdir(_PKG_ROOT)):
            sk = os.path.join(_PKG_ROOT, name, "SKILL.md")
            if not os.path.isfile(sk):
                continue
            nm, desc, _body = _frontmatter(_read(sk))
            out.append(Skill(f"pkg:{name}", nm or name, desc,
                             "packages", "package", sk))
    return tuple(out)


def find(skill_id: str) -> Skill | None:
    for s in catalog():
        if s.id == skill_id:
            return s
    return None


def load_body(skill_id: str) -> str:
    """Reiner Markdown-Text eines Skills (ohne Frontmatter). Nur Katalog-IDs lösen
    auf einen Pfad auf — keine von außen gereichten Pfade."""
    s = find(skill_id)
    if s is None:
        return ""
    _n, _d, body = _frontmatter(_read(s.path))
    return body.strip()


def by_category() -> list[tuple[str, list[Skill]]]:
    """Katalog nach Anzeigegruppe; Methodik-Pakete ganz unten, sonst alphabetisch."""
    groups: dict[str, list[Skill]] = {}
    for s in catalog():
        groups.setdefault(s.category, []).append(s)
    order = sorted(groups, key=lambda c: (c == "packages", c))
    return [(c, groups[c]) for c in order]


def available() -> bool:
    """Skills in der GUI anbieten? Nur wenn der Katalog nicht leer ist."""
    return bool(catalog())
