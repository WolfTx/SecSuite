#!/usr/bin/env bash
# SecSuite — Sidecar-Images ziehen.
#
# Zwei Dienste laufen nicht in der Toolbox, sondern als eigene Images:
#   * OWASP ZAP (Web-DAST) — bringt die Scan-Skripte mit, die im apt-Paket fehlen.
#   * EMBA (Firmware)       — das Image trägt nur die Toolchain; der EMBA-Code kommt
#                             aus dem geklonten Repo (siehe setup/emba.sh).
#
# Die Image-Namen müssen zu secsuite/backend/docker_backend.py passen
# (ZAP_IMAGE / EMBA_IMAGE). Bei Änderung dort hier mitziehen.
set -euo pipefail

ZAP_IMAGE="ghcr.io/zaproxy/zaproxy:stable"
EMBA_IMAGE="embeddedanalyzer/emba:latest"

if ! command -v docker >/dev/null 2>&1; then
  echo "[sidecars] docker fehlt — bitte Docker installieren." >&2
  exit 1
fi

for img in "$ZAP_IMAGE" "$EMBA_IMAGE"; do
  echo "[sidecars] docker pull $img …"
  docker pull "$img"
done

echo "[sidecars] fertig:"
docker images "ghcr.io/zaproxy/zaproxy" "embeddedanalyzer/emba" \
  --format '    {{.Repository}}:{{.Tag}}  ({{.Size}})' 2>/dev/null || true
