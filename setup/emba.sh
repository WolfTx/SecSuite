#!/usr/bin/env bash
# SecSuite — EMBA bereitstellen (klonen, pinnen, Overlay + Patch anwenden).
#
# EMBA (github.com/e-m-b-a/emba, GPLv3) ist NICHT im Repo eingecheckt, sondern wird
# hier an einem festen Commit geklont. Danach werden die SecSuite-Scan-Profile und
# der S109-Patch aus toolbox/emba-overlay/ angewendet (die liegen im Repo, weil der
# Klon selbst gitignored ist).
#
#   setup/emba.sh              Klonen/pinnen + Overlay + Patch
#   setup/emba.sh --with-feeds zusätzlich CVE-/EPSS-Feeds klonen (mehrere GB, optional)
#
# Idempotent: ein zweiter Aufruf erkennt vorhandenen Klon, prüft den Pin und wendet
# das Overlay erneut an (Patch nur, falls noch nicht drin).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"

EMBA_REPO_URL="https://github.com/e-m-b-a/emba.git"
# Fester Commit — die SecSuite-Profile und der S109-Patch sind gegen genau diesen
# Stand geprüft. Bewusst nicht "main": EMBA ändert Module/Profile häufig.
EMBA_PIN="00638498ff6ccbde4f4ce32ac54a45f9da669211"

SRC="$ROOT/toolbox/emba-src"
OVERLAY="$ROOT/toolbox/emba-overlay"

WITH_FEEDS=0
[ "${1:-}" = "--with-feeds" ] && WITH_FEEDS=1

echo "[emba] Ziel: $SRC"
echo "[emba] Pin:  $EMBA_PIN"

# --- 1) Klonen oder vorhandenen Klon prüfen -------------------------------------
if [ ! -d "$SRC/.git" ]; then
  echo "[emba] klone EMBA …"
  git clone "$EMBA_REPO_URL" "$SRC"
else
  echo "[emba] Klon vorhanden."
  cur_url="$(git -C "$SRC" remote get-url origin 2>/dev/null || true)"
  if [ "$cur_url" != "$EMBA_REPO_URL" ]; then
    echo "[emba] WARNUNG: origin ist '$cur_url', erwartet '$EMBA_REPO_URL'."
  fi
fi

# --- 2) Auf den festen Commit setzen --------------------------------------------
if ! git -C "$SRC" cat-file -e "${EMBA_PIN}^{commit}" 2>/dev/null; then
  echo "[emba] hole Pin-Commit …"
  git -C "$SRC" fetch --depth 1 origin "$EMBA_PIN" || git -C "$SRC" fetch origin
fi
git -C "$SRC" checkout -q "$EMBA_PIN"
echo "[emba] HEAD = $(git -C "$SRC" rev-parse HEAD)"

# --- 3) Scan-Profile aus dem Overlay kopieren -----------------------------------
echo "[emba] kopiere SecSuite-Scan-Profile …"
cp -v "$OVERLAY"/scan-profiles/*.emba "$SRC/scan-profiles/"

# --- 4) S109-Patch (John-the-Ripper-Zeitbudget) anwenden, falls noch nicht drin --
S109="$SRC/modules/S109_jtr_local_pw_cracking.sh"
if grep -q 'JTR_TIMEOUT:-3600' "$S109" 2>/dev/null; then
  echo "[emba] S109-Patch bereits angewendet."
else
  echo "[emba] wende S109-Patch an …"
  if git -C "$SRC" apply --whitespace=nowarn "$OVERLAY/patches/S109_jtr_timeout_env.patch"; then
    echo "[emba] S109-Patch OK."
  else
    echo "[emba] FEHLER: S109-Patch ließ sich nicht anwenden (Pin verschoben?)." >&2
    exit 1
  fi
fi

# --- 5) Optional: CVE-/EPSS-Feeds (groß) ----------------------------------------
if [ "$WITH_FEEDS" -eq 1 ]; then
  mkdir -p "$SRC/external"
  clone_feed() {
    local name="$1" url="$2" dst="$SRC/external/$1"
    if [ -d "$dst/.git" ]; then
      echo "[emba] Feed '$name' vorhanden — aktualisiere (git pull) …"
      git -C "$dst" pull --ff-only || true
    else
      echo "[emba] klone Feed '$name' (groß) …"
      git clone --depth 1 "$url" "$dst"
    fi
  }
  clone_feed "nvd-json-data-feeds" "https://github.com/EMBA-support-repos/nvd-json-data-feeds.git"
  clone_feed "EPSS-data"           "https://github.com/EMBA-support-repos/EPSS-data.git"
else
  echo "[emba] Feeds übersprungen (--with-feeds zum Nachholen). EMBA läuft dann"
  echo "[emba] ohne CVE-/EPSS-Abgleich, aber vollständig statisch."
fi

echo "[emba] fertig."
