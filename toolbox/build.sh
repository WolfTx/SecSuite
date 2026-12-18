#!/usr/bin/env bash
# Baut/aktualisiert das Toolbox-Image mit Rückweg.
#
#   build.sh build     normaler Bau (Cache nutzen)
#   build.sh update    --pull --no-cache  (Kali-Basis + ALLE Tools frisch; dauert, mehrere GB)
#   build.sh refresh   nur die dynamischen Tools neu (nuclei/httpx/katana/subfinder/dnsx/
#                      dalfox/trufflehog/enum4linux-ng + nuclei-Templates), Rest aus Cache
#
# Ablauf: Image wird unter einem DATIERTEN Tag gebaut (secsuite-toolbox:JJJJ-MM-TT).
# Erst wenn der Smoke-Test besteht, wird :latest auf diesen Stand umgehängt — sonst
# bleibt :latest unverändert (Rückweg). Alte datierte Tags bleiben als Rücksprungpunkte.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IMAGE="secsuite-toolbox"
MODE="${1:-build}"
TAG="$(date +%Y-%m-%d)"

declare -a ARGS=()
case "$MODE" in
  build)   echo "[build] Modus: build (Cache nutzen)";;
  update)  echo "[build] Modus: update (--pull --no-cache: Basis + alle Tools frisch)"
           ARGS=(--pull --no-cache);;
  refresh) echo "[build] Modus: refresh (nur dynamische Tools + Templates)"
           ARGS=(--build-arg "REFRESH=$(date +%s)");;
  *) echo "Aufruf: $0 build|update|refresh"; exit 2;;
esac

echo "[build] baue ${IMAGE}:${TAG} …"
if ! docker build "${ARGS[@]}" -t "${IMAGE}:${TAG}" "$HERE"; then
  echo "[build] BUILD FEHLGESCHLAGEN — ${IMAGE}:latest bleibt unverändert."
  exit 1
fi

echo "[build] Smoke-Test …"
if docker run --rm "${IMAGE}:${TAG}" bash -lc \
     'for t in nmap nuclei nikto binwalk enum4linux-ng testssl httpx; do command -v "$t" >/dev/null || { echo "FEHLT: $t"; exit 1; }; done'; then
  docker tag "${IMAGE}:${TAG}" "${IMAGE}:latest"
  echo "[build] OK — ${IMAGE}:latest zeigt jetzt auf ${TAG}."
else
  echo "[build] SMOKE FEHLGESCHLAGEN — ${IMAGE}:latest bleibt auf dem alten Stand."
  echo "[build] Rückweg vorhandener Stände:"
  docker images "${IMAGE}" --format '    {{.Tag}}  ({{.CreatedSince}}, {{.Size}})'
  exit 1
fi

echo "[build] vorhandene Stände (Rückweg: docker tag ${IMAGE}:<tag> ${IMAGE}:latest):"
docker images "${IMAGE}" --format '    {{.Tag}}  ({{.CreatedSince}}, {{.Size}})'
