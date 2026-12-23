#!/usr/bin/env bash
# SecSuite — geführter Installer (Menü) / guided installer (menu).
#
# Führt nach dem Klonen durch die Installation: prüft die Voraussetzungen, fragt die
# nötigen Angaben ab und SCHREIBT daraus die config.toml, legt die Python-Umgebung
# an und baut die Frameworks (EMBA, Toolbox, Sidecars; ARTEX optional). Alles ist
# wiederholbar — ein zweiter Lauf erkennt Vorhandenes.
#
# Guides you through the install after cloning: checks prerequisites, asks for the
# required data and WRITES config.toml from it, creates the Python environment and
# builds the frameworks (EMBA, toolbox, sidecars; ARTEX optional). Re-runnable.
#
#   ./install.sh            # Menü / menu  (Sprache automatisch, --de/--en erzwingt)
#   ./install.sh --all      # geführte Komplettinstallation ohne Menü / full guided run
#   ./install.sh --help
#
# Nicht-interaktiv (CI, Skripte): bootstrap.sh nutzt feste Vorgaben ohne Fragen.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

# ---------------------------------------------------------------- Sprache / language
LANGSEL="de"; case "${LANG:-}${LC_ALL:-}" in en*|C|POSIX) LANGSEL="en";; esac
RUN_ALL=0
for a in "$@"; do
  case "$a" in
    --en) LANGSEL="en";; --de) LANGSEL="de";;
    --all) RUN_ALL=1;;
    -h|--help) sed -n '2,20p' "$0"; exit 0;;
    *) echo "Unbekanntes Argument / unknown argument: $a" >&2; exit 2;;
  esac
done
# m "deutsch" "english"  -> gibt den Text in der gewählten Sprache
m(){ if [ "$LANGSEL" = en ]; then printf '%s' "$2"; else printf '%s' "$1"; fi; }

# ------------------------------------------------------------------------- Helfer
C_B=$'\033[1m'; C_D=$'\033[2m'; C_G=$'\033[32m'; C_Y=$'\033[33m'; C_R=$'\033[31m'; C_0=$'\033[0m'
if [ ! -t 1 ]; then C_B=""; C_D=""; C_G=""; C_Y=""; C_R=""; C_0=""; fi
hr(){ printf '\n%s== %s ==%s\n' "$C_B" "$*" "$C_0"; }
ok(){ printf '%s✓%s %s\n' "$C_G" "$C_0" "$*"; }
warn(){ printf '%s!%s %s\n' "$C_Y" "$C_0" "$*"; }
err(){ printf '%s✗%s %s\n' "$C_R" "$C_0" "$*" >&2; }
have(){ command -v "$1" >/dev/null 2>&1; }

ask(){ # ask VAR "prompt" "default"
  local __var="$1" __prompt="$2" __def="${3:-}" __in
  if [ -n "$__def" ]; then
    read -r -p "$__prompt [$__def]: " __in || true
  else
    read -r -p "$__prompt: " __in || true
  fi
  printf -v "$__var" '%s' "${__in:-$__def}"
}
yesno(){ # yesno "prompt" default(y|n) -> 0 = ja/yes
  local p="$1" d="${2:-n}" in hint
  hint=$([ "$d" = y ] && echo "$(m 'J/n' 'Y/n')" || echo "$(m 'j/N' 'y/N')")
  read -r -p "$p [$hint]: " in || true
  in="${in:-$d}"
  case "$in" in j|J|y|Y|ja|yes|Yes|JA|YES) return 0;; *) return 1;; esac
}
esc(){ printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'; }   # für TOML-Strings
PY=""   # gewähltes python3 (>=3.11)

# ------------------------------------------------------- 0) Voraussetzungen prüfen
check_prereqs(){
  hr "$(m 'Voraussetzungen' 'Prerequisites')"
  local miss=0 cand v
  # python >= 3.11 (für tomllib) — bevorzugt eine passende Version finden
  PY=""
  for cand in python3 python3.13 python3.12 python3.11; do
    have "$cand" || continue
    if "$cand" - <<'PYEOF' 2>/dev/null
import sys; sys.exit(0 if sys.version_info[:2] >= (3, 11) else 1)
PYEOF
    then PY="$cand"; break; fi
  done
  if [ -n "$PY" ]; then
    v="$("$PY" -c 'import sys;print(".".join(map(str,sys.version_info[:3])))' 2>/dev/null)"
    ok "$(m 'Python' 'Python') $v  ($PY)"
  else
    err "$(m 'Python 3.11+ fehlt (für tomllib und PySide6 nötig).' 'Python 3.11+ missing (needed for tomllib and PySide6).')"
    miss=1
  fi
  if have git; then ok "git $(git --version 2>/dev/null | awk '{print $3}')"
  else err "$(m 'git fehlt (zum Klonen von EMBA/ARTEX).' 'git missing (to clone EMBA/ARTEX).')"; miss=1; fi
  if have docker; then
    if docker info >/dev/null 2>&1; then ok "docker ($(m 'Daemon läuft' 'daemon running'))"
    else warn "$(m 'docker vorhanden, aber der Daemon antwortet nicht (Rechte? gestartet?).' 'docker present but the daemon does not answer (permissions? started?).')"; fi
  else
    warn "$(m 'docker fehlt — ohne Docker laufen Toolbox, Sidecars und EMBA nicht.' 'docker missing — without Docker the toolbox, sidecars and EMBA will not run.')"
  fi
  [ "$miss" -eq 0 ]
}

# --------------------------------------------------------- 1) Konfigurations-Assistent
config_wizard(){
  hr "$(m 'Konfiguration (config.toml)' 'Configuration (config.toml)')"
  if [ -f config.toml ]; then
    warn "$(m 'config.toml existiert bereits.' 'config.toml already exists.')"
    yesno "$(m 'Neu schreiben? (eine Sicherung config.toml.bak wird angelegt)' 'Rewrite it? (a backup config.toml.bak will be kept)')" n || { ok "$(m 'config.toml unverändert gelassen.' 'left config.toml unchanged.')"; return 0; }
    cp -f config.toml config.toml.bak && ok "$(m 'Sicherung: config.toml.bak' 'backup: config.toml.bak')"
  fi
  echo "$(m 'Leere Eingabe übernimmt den Vorschlag in [Klammern].' 'An empty answer accepts the suggestion in [brackets].')"

  echo; echo "$(m '— Branding (Anzeige) —' '— Branding (display) —')"
  ask BRAND_NAME "$(m 'Anzeigename / Fenstertitel' 'Display name / window title')" "SecSuite"
  ask BRAND_ORG  "$(m 'Organisation' 'Organization')" "SecSuite"
  ask BRAND_LOGO "$(m 'Logo-Pfad (optional, z. B. branding/logo.png)' 'Logo path (optional, e.g. branding/logo.png)')" ""

  echo; echo "$(m '— LLM-Endpoint (lokal, OpenAI-kompatibel) —' '— LLM endpoint (local, OpenAI-compatible) —')"
  ask LLM_HOST  "$(m 'Host' 'Host')" "127.0.0.1"
  ask LLM_PORT  "$(m 'Port (ki-Router Standard 8090)' 'Port (ki router default 8090)')" "8090"
  ask LLM_KEY   "$(m 'Modell-Schlüssel (intern)' 'Model key (internal)')" "local"
  ask LLM_LABEL "$(m 'Modell-Anzeigename' 'Model display name')" "$(m 'Lokales Modell' 'Local model')"
  ask LLM_PROF  "$(m 'Profil-/Modellname beim Endpoint' 'Profile/model name at the endpoint')" "default"

  GUFO_BLOCK=""
  if yesno "$(m 'Zweite Engine „gufo" (ROCm-Container) einrichten?' 'Set up a second engine “gufo” (ROCm container)?')" n; then
    ask GUFO_PORT  "$(m 'gufo-Port' 'gufo port')" "8091"
    ask GUFO_KEY   "$(m 'gufo-Modell-Schlüssel' 'gufo model key')" "gufo-modell"
    ask GUFO_LABEL "$(m 'gufo-Modell-Anzeigename' 'gufo model display name')" "gufo"
    ask GUFO_MODEL "$(m 'Modellname, den der gufo-Starter erwartet' 'model name the gufo starter expects')" "$GUFO_KEY"
    GUFO_BLOCK="$(printf 'gufo_port          = %s\ngufo_default_model = "%s"\n[[llm.gufo_models]]\nkey   = "%s"\nlabel = "%s"\nmodel = "%s"\n' \
      "${GUFO_PORT:-8091}" "$(esc "$GUFO_KEY")" "$(esc "$GUFO_KEY")" "$(esc "$GUFO_LABEL")" "$(esc "$GUFO_MODEL")")"
  fi

  echo; echo "$(m '— Pfade zu externen Diensten (leer = aus) —' '— Paths to external services (empty = off) —')"
  ask PATH_KI    "$(m 'ki-Router-Verzeichnis (Start/Stop-Skript „ki")' 'ki router directory (start/stop script “ki”)')" ""
  ask PATH_GUFO  "$(m 'gufo-Starter-Verzeichnis' 'gufo starter directory')" ""
  ask PATH_STRIX "$(m 'strix-Verzeichnis (usestrix/strix mit Wrapper strix-ki)' 'strix directory (usestrix/strix with wrapper strix-ki)')" ""
  ask PATH_ARTEX "$(m 'ARTEX-Verzeichnis (optional)' 'ARTEX directory (optional)')" ""

  echo; echo "$(m '— Netz —' '— Network —')"
  ask PROT_IF "$(m 'Geschützte Interfaces, nie umkonfiguriert (z. B. eno1, mit Komma/Leerzeichen)' 'Protected interfaces, never reconfigured (e.g. eno1, comma/space separated)')" ""
  local prot_arr="" iface
  for iface in $(printf '%s' "$PROT_IF" | tr ',' ' '); do
    [ -n "$iface" ] && prot_arr="$prot_arr\"$(esc "$iface")\", "
  done
  prot_arr="${prot_arr%, }"

  echo; echo "$(m '— Oberfläche —' '— Interface —')"
  ask UI_SCALE "$(m 'Skalierung (0 = wie im System, sonst Faktor z. B. 1.5)' 'Scale (0 = system default, else factor e.g. 1.5)')" "0"

  # ---- config.toml schreiben ----
  {
    echo "# SecSuite — von install.sh erzeugt / generated by install.sh"
    echo "# $(date '+%Y-%m-%d %H:%M')"
    echo
    echo "[branding]"
    echo "app_name = \"$(esc "$BRAND_NAME")\""
    echo "org      = \"$(esc "$BRAND_ORG")\""
    echo "logo     = \"$(esc "$BRAND_LOGO")\""
    echo
    echo "[paths]"
    echo "artex_dir = \"$(esc "$PATH_ARTEX")\""
    echo "ki_dir    = \"$(esc "$PATH_KI")\""
    echo "gufo_dir  = \"$(esc "$PATH_GUFO")\""
    echo "strix_dir = \"$(esc "$PATH_STRIX")\""
    echo
    echo "[ui]"
    echo "scale = ${UI_SCALE:-0}"
    echo
    echo "[llm]"
    echo "host          = \"$(esc "$LLM_HOST")\""
    echo "port          = ${LLM_PORT:-8090}"
    echo "default_model = \"$(esc "$LLM_KEY")\""
    [ -n "$GUFO_BLOCK" ] && printf '%s\n' "$GUFO_BLOCK"
    echo
    echo "[[llm.models]]"
    echo "key     = \"$(esc "$LLM_KEY")\""
    echo "label   = \"$(esc "$LLM_LABEL")\""
    echo "profile = \"$(esc "$LLM_PROF")\""
    echo
    echo "[network]"
    echo "protected_interfaces = [${prot_arr}]"
  } > config.toml
  ok "$(m 'config.toml geschrieben.' 'config.toml written.')"
  # Sofort gegenprüfen, dass die Datei gültiges TOML ist.
  if [ -n "$PY" ] && "$PY" - <<'PYEOF' 2>/dev/null
import tomllib
tomllib.load(open("config.toml","rb"))
PYEOF
  then ok "$(m 'config.toml ist gültiges TOML.' 'config.toml is valid TOML.')"
  else warn "$(m 'Konnte config.toml nicht als TOML prüfen (Python?).' 'Could not validate config.toml as TOML (Python?).')"; fi
}

# ------------------------------------------------------------- 2) Python-Umgebung
step_venv(){
  hr "$(m 'Python-Umgebung (.venv)' 'Python environment (.venv)')"
  [ -n "$PY" ] || { err "$(m 'Kein passendes Python gefunden.' 'No suitable Python found.')"; return 1; }
  if [ ! -d .venv ]; then "$PY" -m venv .venv || { err "venv?"; return 1; }; fi
  ./.venv/bin/python -m pip install --upgrade pip >/dev/null 2>&1 || true
  if ./.venv/bin/python -m pip install -r requirements.txt; then
    ok "$(m 'Abhängigkeiten installiert. Start:  ./run.sh' 'Dependencies installed. Start:  ./run.sh')"
  else
    err "$(m 'pip-Installation fehlgeschlagen (PySide6-Wheel für diese Python-Version?).' 'pip install failed (PySide6 wheel for this Python version?).')"; return 1
  fi
}

step_emba(){ hr "EMBA"; have git || { err "git?"; return 1; }
  bash setup/emba.sh && ok "EMBA $(m 'bereit' 'ready')"; }
step_emba_feeds(){ hr "EMBA + CVE/EPSS Feeds"; bash setup/emba.sh --with-feeds && ok "EMBA+Feeds $(m 'bereit' 'ready')"; }
step_toolbox(){ hr "$(m 'Toolbox-Image' 'Toolbox image')"; have docker || { err "docker?"; return 1; }
  bash toolbox/build.sh build && ok "$(m 'Toolbox gebaut' 'toolbox built')"; }
step_sidecars(){ hr "$(m 'Sidecar-Images (ZAP, EMBA)' 'Sidecar images (ZAP, EMBA)')"; have docker || { err "docker?"; return 1; }
  bash setup/pull-sidecars.sh && ok "$(m 'Sidecars geholt' 'sidecars pulled')"; }
step_artex(){ hr "ARTEX"; local d; ask d "$(m 'ARTEX-Zielverzeichnis' 'ARTEX target directory')" "$HOME/ARTEX"
  bash setup/artex.sh "$d" && warn "$(m 'Nun paths.artex_dir in config.toml setzen (oder den Assistenten erneut).' 'Now set paths.artex_dir in config.toml (or re-run the wizard).')"; }

# ----------------------------------------------------------------- Status anzeigen
show_status(){
  hr "$(m 'Status' 'Status')"
  [ -f config.toml ] && ok "config.toml" || warn "$(m 'config.toml fehlt' 'config.toml missing')"
  [ -x .venv/bin/python ] && ok ".venv" || warn "$(m '.venv fehlt' '.venv missing')"
  [ -d toolbox/emba-src/.git ] && ok "EMBA ($(git -C toolbox/emba-src rev-parse --short HEAD 2>/dev/null))" || warn "EMBA $(m 'nicht geklont' 'not cloned')"
  if have docker; then
    docker image inspect secsuite-toolbox:latest >/dev/null 2>&1 && ok "secsuite-toolbox:latest" || warn "$(m 'Toolbox-Image fehlt' 'toolbox image missing')"
    docker image inspect ghcr.io/zaproxy/zaproxy:stable >/dev/null 2>&1 && ok "ZAP" || warn "ZAP $(m 'fehlt' 'missing')"
    docker image inspect embeddedanalyzer/emba:latest >/dev/null 2>&1 && ok "EMBA-Image" || warn "EMBA-Image $(m 'fehlt' 'missing')"
  fi
}

guided_all(){
  check_prereqs || { yesno "$(m 'Trotz fehlender Voraussetzungen fortfahren?' 'Continue despite missing prerequisites?')" n || return 1; }
  config_wizard
  step_venv || true
  if have docker; then
    yesno "$(m 'EMBA bereitstellen (Klon + Overlay)?' 'Provision EMBA (clone + overlay)?')" y && step_emba || true
    yesno "$(m 'Toolbox-Image bauen (mehrere GB)?' 'Build toolbox image (several GB)?')" y && step_toolbox || true
    yesno "$(m 'Sidecar-Images holen (ZAP, EMBA)?' 'Pull sidecar images (ZAP, EMBA)?')" y && step_sidecars || true
  fi
  hr "$(m 'Fertig' 'Done')"
  echo "$(m 'Starten mit:' 'Start with:')  ./run.sh"
  echo "$(m 'Ein LLM-Endpoint (z. B. ki-Router) muss laufen — siehe MODELS.md.' 'An LLM endpoint (e.g. the ki router) must be running — see MODELS.md.')"
}

menu(){
  while true; do
    hr "SecSuite — $(m 'Installer' 'installer') ($(m 'Sprache' 'language'): $LANGSEL)"
    echo "  1) $(m 'Komplettinstallation (geführt)' 'Full guided install')"
    echo "  2) $(m 'Nur Konfiguration (config.toml)' 'Configuration only (config.toml)')"
    echo "  3) $(m 'Python-Umgebung (.venv)' 'Python environment (.venv)')"
    echo "  4) EMBA"
    echo "  5) EMBA + CVE/EPSS Feeds"
    echo "  6) $(m 'Toolbox-Image' 'Toolbox image')"
    echo "  7) $(m 'Sidecar-Images (ZAP, EMBA)' 'Sidecar images (ZAP, EMBA)')"
    echo "  8) ARTEX ($(m 'optional' 'optional'))"
    echo "  9) $(m 'Status anzeigen' 'Show status')"
    echo "  0) $(m 'Beenden' 'Quit')"
    local c; read -r -p "> " c || true
    case "$c" in
      1) guided_all;; 2) config_wizard;; 3) check_prereqs; step_venv;;
      4) step_emba;; 5) step_emba_feeds;; 6) step_toolbox;; 7) step_sidecars;;
      8) step_artex;; 9) show_status;; 0|q|Q) break;;
      *) warn "$(m 'Bitte eine Zahl 0–9.' 'Please enter a number 0–9.')";;
    esac
  done
}

# -------------------------------------------------------------------------- Start
echo "$C_B""SecSuite""$C_0 — $(m 'geführte Installation' 'guided installation')"
if [ "$RUN_ALL" -eq 1 ]; then guided_all; else menu; fi
