#!/usr/bin/env bash
# SecSuite — Erstaufbau nach dem Klonen.
#
# Baut aus dem Repo einen lauffähigen Stand: Python-Umgebung, lokale Config, EMBA
# am festen Commit (+ Overlay/Patch), Toolbox-Image und die Sidecar-Images. Danach
# startest du die GUI mit:   .venv/bin/python -m secsuite
#
# Aufruf:
#   ./bootstrap.sh                 kompletter Aufbau (ohne große CVE-Feeds, ohne ARTEX)
#   ./bootstrap.sh --with-feeds    zusätzlich EMBAs CVE-/EPSS-Feeds (mehrere GB)
#   ./bootstrap.sh --no-toolbox    Toolbox-Image NICHT bauen (dauert sonst, mehrere GB)
#   ./bootstrap.sh --no-sidecars   ZAP/EMBA-Images NICHT ziehen
#   ./bootstrap.sh --no-emba       EMBA nicht bereitstellen
#   (Flags kombinierbar.)
#
# ARTEX (LLM-Agenten) ist optional und NICHT Teil des Standardaufbaus:
#   setup/artex.sh [ZIEL]
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

DO_EMBA=1; DO_TOOLBOX=1; DO_SIDECARS=1; FEEDS=""
for arg in "$@"; do
  case "$arg" in
    --with-feeds) FEEDS="--with-feeds";;
    --no-emba)     DO_EMBA=0;;
    --no-toolbox)  DO_TOOLBOX=0;;
    --no-sidecars) DO_SIDECARS=0;;
    -h|--help) sed -n '2,20p' "$0"; exit 0;;
    *) echo "Unbekanntes Argument: $arg" >&2; exit 2;;
  esac
done

step() { echo; echo "==== $* ===="; }

# --- 0) Vorbedingungen ----------------------------------------------------------
step "0/5  Vorbedingungen prüfen"
need() { command -v "$1" >/dev/null 2>&1 || { echo "FEHLT: $1 ($2)" >&2; MISSING=1; }; }
MISSING=0
need python3 "Python 3.11+ für die GUI und tomllib"
need git     "zum Klonen von EMBA"
if [ "$DO_TOOLBOX" -eq 1 ] || [ "$DO_SIDECARS" -eq 1 ]; then
  need docker "zum Bauen der Toolbox und für die Sidecar-Images"
fi
[ "$MISSING" -eq 1 ] && { echo "Bitte fehlende Programme installieren." >&2; exit 1; }
py_ok="$(python3 - <<'PY'
import sys
print("ok" if sys.version_info >= (3, 11) else "old")
PY
)"
[ "$py_ok" = "old" ] && { echo "Python 3.11+ nötig (tomllib)." >&2; exit 1; }
echo "ok."

# --- 1) Python-Umgebung ---------------------------------------------------------
step "1/5  Python-Umgebung (.venv)"
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
./.venv/bin/python -m pip install --upgrade pip >/dev/null
./.venv/bin/python -m pip install -r requirements.txt
echo "ok — Start später mit:  .venv/bin/python -m secsuite"

# --- 2) Lokale Config -----------------------------------------------------------
step "2/5  Lokale Konfiguration (config.toml)"
if [ -f config.toml ]; then
  echo "config.toml existiert bereits — unverändert gelassen."
else
  cp config.example.toml config.toml
  echo "config.toml aus config.example.toml angelegt."
  echo "-> Pfade (paths.ki_dir / paths.artex_dir), Modelle und Branding dort anpassen."
fi

# --- 3) EMBA --------------------------------------------------------------------
if [ "$DO_EMBA" -eq 1 ]; then
  step "3/5  EMBA bereitstellen (Klon + Overlay + Patch)"
  bash setup/emba.sh $FEEDS
else
  step "3/5  EMBA übersprungen (--no-emba)"
fi

# --- 4) Toolbox-Image -----------------------------------------------------------
if [ "$DO_TOOLBOX" -eq 1 ]; then
  step "4/5  Toolbox-Image bauen (secsuite-toolbox:latest)"
  bash toolbox/build.sh build
else
  step "4/5  Toolbox-Image übersprungen (--no-toolbox)"
fi

# --- 5) Sidecar-Images ----------------------------------------------------------
if [ "$DO_SIDECARS" -eq 1 ]; then
  step "5/5  Sidecar-Images ziehen (ZAP, EMBA)"
  bash setup/pull-sidecars.sh
else
  step "5/5  Sidecar-Images übersprungen (--no-sidecars)"
fi

cat <<'EOF'

==== fertig ====
Nächste Schritte:
  1) config.toml prüfen/anpassen (LLM-Endpoint, Pfade, Branding).
  2) Einen OpenAI-kompatiblen LLM-Endpoint bereitstellen — siehe MODELS.md.
  3) GUI starten:   .venv/bin/python -m secsuite

Optional: ARTEX (LLM-Agenten) über  setup/artex.sh  bereitstellen.
EOF
