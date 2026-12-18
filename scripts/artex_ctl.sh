#!/usr/bin/env bash
# ARTEX-Bridge hoch-/runterfahren. Kapselt die Verdrahtung zwischen SecSuite und
# dem ARTEX-Stack; socat und Proxy laufen als verwaltete Container (stoppbar per
# docker rm -f).
#
# Reihenfolge up:  ki start -> socat-Container -> ki-proxy-Container -> ufw-Regel -> compose up
# down:            compose down -> Proxy/socat entfernen -> ufw-Regel zurücknehmen  (ki bleibt an)
#
# ufw braucht root; hier via `sudo -n` (passwortlos). Klappt das nicht, wird eine
# klare Zeile ausgegeben und der Rest läuft weiter.
set -u
ACTION="${1:-}"
# Externe Pfade kommen aus der Umgebung (SecSuite reicht sie aus config.toml durch);
# für den Standalone-Aufruf hier selbst setzbar: SECSUITE_ARTEX_DIR=… SECSUITE_KI_DIR=…
ARTEX_DIR="${SECSUITE_ARTEX_DIR:-}"
KI_DIR="${SECSUITE_KI_DIR:-}"
if [ -z "$ARTEX_DIR" ]; then
  echo "[artex] FEHLER: SECSUITE_ARTEX_DIR nicht gesetzt (paths.artex_dir in config.toml)." >&2
  exit 3
fi
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NGINX_CONF="$HERE/nginx-ki-proxy.conf"
# Compose-Variante (18.12.2026): local = aus dem main-Checkout gebaute Images
# (artex:local …), ghcr = die gepinnten Release-Images (ARTEX_IMAGE_TAG, Default 0.7.1).
# Standard ist jetzt local (aktueller Stand). Rückweg auf das Release:
#   ARTEX_COMPOSE_MODE=ghcr ./artex_ctl.sh up
if [ "${ARTEX_COMPOSE_MODE:-local}" = "ghcr" ]; then
  COMPOSE=(-f docker-compose.ghcr.yml -f compose.local-llm.yml)
else
  COMPOSE=(-f docker-compose.yml -f compose.local-llm.yml)
fi
UFW_RULE=(from 172.16.0.0/12 to 172.17.0.1 port 8092 proto tcp)

up() {
  if [ -n "$KI_DIR" ] && [ -x "$KI_DIR/ki" ]; then
    echo "[artex] ki sicherstellen …"; (cd "$KI_DIR" && ./ki start) || true
  else
    echo "[artex] HINWEIS: kein LLM-Router konfiguriert (SECSUITE_KI_DIR) — Endpoint bitte selbst bereitstellen."
  fi

  echo "[artex] socat-Container (172.17.0.1:8090 -> 127.0.0.1:8090) …"
  docker rm -f artex-ki-socat >/dev/null 2>&1 || true
  docker run -d --restart unless-stopped --name artex-ki-socat --network host \
    alpine/socat TCP-LISTEN:8090,bind=172.17.0.1,fork,reuseaddr TCP:127.0.0.1:8090 \
    || echo "[artex] WARN: socat-Container nicht gestartet"

  echo "[artex] ki-proxy (nginx, 172.17.0.1:8092) …"
  docker rm -f artex-ki-proxy >/dev/null 2>&1 || true
  docker run -d --restart unless-stopped --name artex-ki-proxy \
    -p 172.17.0.1:8092:8092 \
    -v "$NGINX_CONF":/etc/nginx/conf.d/default.conf:ro \
    nginx:alpine || echo "[artex] WARN: ki-proxy nicht gestartet"

  echo "[artex] ufw-Regel (8092) …"
  sudo -n ufw allow "${UFW_RULE[@]}" 2>/dev/null \
    || echo "[artex] HINWEIS: ufw-Regel nicht gesetzt (sudo -n). Einmalig von Hand: sudo ufw allow ${UFW_RULE[*]}"

  echo "[artex] compose up …"
  (cd "$ARTEX_DIR" && docker compose "${COMPOSE[@]}" up -d)
  echo "[artex] fertig. Panel: http://127.0.0.1:8787"
}

down() {
  echo "[artex] compose down …"
  (cd "$ARTEX_DIR" && docker compose "${COMPOSE[@]}" down) || true
  echo "[artex] verwaiste Per-Task-Container + Bridge entfernen …"
  docker ps -a --format '{{.Names}}' | grep -E '^artex-(worker|egress)' | xargs -r docker rm -f || true
  docker rm -f artex-ki-proxy artex-ki-socat >/dev/null 2>&1 || true
  echo "[artex] ufw-Regel zurücknehmen …"
  sudo -n ufw delete allow "${UFW_RULE[@]}" 2>/dev/null \
    || echo "[artex] HINWEIS: ufw-Regel nicht entfernt (sudo -n). Von Hand: sudo ufw delete allow ${UFW_RULE[*]}"
  echo "[artex] fertig (ki läuft weiter; separat mit ./ki stop beenden)."
}

case "$ACTION" in
  up) up ;;
  down) down ;;
  *) echo "Aufruf: $0 up|down"; exit 2 ;;
esac
