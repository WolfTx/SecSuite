#!/usr/bin/env bash
# SecSuite — Frameworks prüfen und aktualisieren / neu bauen.
#
# Dasselbe, was der GUI-Dialog „Updates" macht, auch auf der Kommandozeile. Prüfen
# ist jederzeit möglich; das ANWENDEN eines Updates ist immer ein bewusster Schritt.
#
#   setup/update.sh                 Menü (prüfen + gezielt anwenden)
#   setup/update.sh check           Status aller Komponenten (mit Netzabfrage)
#   setup/update.sh check --local   Status nur lokal (keine Netzabfrage)
#   setup/update.sh apply <key>     Eine Komponente aktualisieren/neu bauen
#       keys: secsuite emba toolbox zap emba-image xalgorix pydeps artex
#       (ki/gufo/strix werden in local-AI verwaltet — hier bewusst NICHT.)
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
cd "$ROOT"

LANGSEL="de"; case "${LANG:-}${LC_ALL:-}" in en*|C|POSIX) LANGSEL="en";; esac
m(){ if [ "$LANGSEL" = en ]; then printf '%s' "$2"; else printf '%s' "$1"; fi; }
have(){ command -v "$1" >/dev/null 2>&1; }

# Muss zu secsuite/backend/docker_backend.py passen.
ZAP_IMAGE="ghcr.io/zaproxy/zaproxy:stable"
EMBA_IMAGE="embeddedanalyzer/emba:latest"
XALGORIX_IMAGE="xalgord/xalgorix:4.6.253"   # gepinnt — muss zu docker_backend.py passen

# Python für die (strukturierte) Prüfung: bevorzugt die venv des Projekts.
PY=""
if [ -x "$ROOT/.venv/bin/python" ]; then PY="$ROOT/.venv/bin/python"
else for c in python3 python3.13 python3.12 python3.11; do have "$c" && { PY="$c"; break; }; done; fi

cfg(){ # einen config-Pfad lesen (z. B. artex_dir); leer, wenn nicht ermittelbar
  [ -n "$PY" ] || return 0
  "$PY" - "$1" <<'PYEOF' 2>/dev/null
import sys
from secsuite import config
print(config.paths().get(sys.argv[1], "") or "")
PYEOF
}

do_check(){
  local net="True"; [ "${1:-}" = "--local" ] && net="False"
  if [ -z "$PY" ]; then echo "$(m 'Kein Python gefunden.' 'No Python found.')" >&2; return 1; fi
  "$PY" -c "from secsuite.backend import updates; updates.print_check(net=$net)"
}

apply_one(){
  local key="$1" d
  case "$key" in
    secsuite)
      echo "== git pull (SecSuite) =="
      git -C "$ROOT" pull --ff-only ;;
    emba)
      echo "== setup/emba.sh (Klon prüfen + Overlay + Patch) =="
      echo "$(m 'Hinweis: bleibt am gepinnten Commit. Für einen Versionssprung EMBA_PIN in setup/emba.sh anheben und erneut laufen.' 'Note: stays at the pinned commit. To jump versions, raise EMBA_PIN in setup/emba.sh and re-run.')"
      bash setup/emba.sh ;;
    toolbox)
      echo "== toolbox/build.sh update (Basis + alle Tools frisch; :latest erst nach Smoke-Test) =="
      bash toolbox/build.sh update ;;
    zap)
      echo "== docker pull $ZAP_IMAGE =="
      have docker || { echo "docker?"; return 1; }
      docker pull "$ZAP_IMAGE" ;;
    emba-image)
      echo "== docker pull $EMBA_IMAGE =="
      have docker || { echo "docker?"; return 1; }
      docker pull "$EMBA_IMAGE" ;;
    xalgorix)
      echo "== docker pull $XALGORIX_IMAGE (gepinnt) =="
      echo "$(m 'Hinweis: bleibt am gepinnten Tag. Für einen Versionssprung XALGORIX_IMAGE in docker_backend.py (und hier) anheben.' 'Note: stays at the pinned tag. To jump versions, raise XALGORIX_IMAGE in docker_backend.py (and here).')"
      have docker || { echo "docker?"; return 1; }
      docker pull "$XALGORIX_IMAGE" ;;
    pydeps)
      [ -x "$ROOT/.venv/bin/python" ] || { echo "$(m '.venv fehlt — erst den Installer laufen.' '.venv missing — run the installer first.')"; return 1; }
      echo "== pip install -U -r requirements.txt =="
      "$ROOT/.venv/bin/python" -m pip install -U -r requirements.txt ;;
    artex)
      d="$(cfg artex_dir)"
      [ -n "$d" ] && [ -d "$d/.git" ] || { echo "$(m 'ARTEX nicht konfiguriert (paths.artex_dir) oder kein git-Repo.' 'ARTEX not configured (paths.artex_dir) or not a git repo.')"; return 1; }
      echo "== git pull (ARTEX: $d) =="
      git -C "$d" pull --ff-only
      echo "$(m 'Danach ggf. die ARTEX-Images neu bauen (nächstes compose up).' 'Afterwards rebuild the ARTEX images if needed (next compose up).')" ;;
    ki|gufo|strix)
      echo "$(m 'Diese Komponente wird in local-AI verwaltet — hier bewusst kein Update.' 'This component is managed in local-AI — intentionally not updated here.')"
      return 2 ;;
    *)
      echo "$(m 'Unbekannter Schlüssel' 'Unknown key'): $key" >&2; return 2 ;;
  esac
}

menu(){
  while true; do
    echo
    do_check "${1:-}"
    echo
    echo "$(m 'Anwenden: Schlüssel eingeben (secsuite emba toolbox zap emba-image xalgorix pydeps artex),' 'Apply: enter a key (secsuite emba toolbox zap emba-image xalgorix pydeps artex),')"
    echo "$(m 'r = erneut prüfen, q = Ende' 'r = re-check, q = quit')"
    local c; read -r -p "> " c || true
    case "$c" in
      q|Q|"") break;;
      r|R) continue;;
      *) if [ "$LANGSEL" = en ]; then read -r -p "Apply '$c'? [y/N]: " ok || true; else read -r -p "'$c' anwenden? [j/N]: " ok || true; fi
         case "${ok:-}" in j|J|y|Y) apply_one "$c" || echo "$(m 'Fehlgeschlagen/abgelehnt.' 'Failed/declined.')";; esac;;
    esac
  done
}

case "${1:-menu}" in
  check) shift; do_check "${1:-}";;
  apply) shift; [ -n "${1:-}" ] || { echo "apply <key>"; exit 2; }; apply_one "$1";;
  menu)  menu;;
  -h|--help) sed -n '2,16p' "$0";;
  *) echo "$(m 'Aufruf' 'Usage'): $0 [check [--local] | apply <key> | menu]"; exit 2;;
esac
