#!/usr/bin/env bash
# SecSuite — ARTEX bereitstellen (optional).
#
# ARTEX (github.com/BaaRai/ARTEX, AGPL-3.0) ist ein EIGENSTÄNDIGES Projekt für
# LLM-gesteuerte Pentest-Agenten. SecSuite kann es als Bridge starten/stoppen und
# das aktive LLM-Profil umschalten — braucht es aber nicht: ohne ARTEX bleiben nur
# die ARTEX-Knöpfe inaktiv, der Rest der Suite läuft normal.
#
# Dieser Helfer klont ARTEX nur und sagt dir, was in die config.toml gehört. Der
# eigentliche Start läuft später über scripts/artex_ctl.sh (von der GUI aufgerufen),
# das dort ein `docker compose` erwartet.
#
#   setup/artex.sh [ZIELVERZEICHNIS]     (Default: ~/ARTEX)
set -euo pipefail

ARTEX_REPO_URL="https://github.com/BaaRai/ARTEX.git"
DEST="${1:-$HOME/ARTEX}"

if ! command -v git >/dev/null 2>&1; then
  echo "[artex] git fehlt." >&2; exit 1
fi

if [ -d "$DEST/.git" ]; then
  echo "[artex] ARTEX liegt bereits in $DEST."
else
  echo "[artex] klone ARTEX nach $DEST …"
  git clone "$ARTEX_REPO_URL" "$DEST"
fi

cat <<EOF

[artex] fertig. Noch einzutragen in deiner config.toml:

    [paths]
    artex_dir = "$DEST"

Danach bringt scripts/artex_ctl.sh (bzw. die ARTEX-Knöpfe in der GUI) den Stack
hoch. ARTEX selbst konfigurierst du nach dessen eigener README (DB, .env, Compose).
Ein nicht gesetztes artex_dir ist in Ordnung — dann sind die ARTEX-Knöpfe inaktiv.
EOF
