#!/usr/bin/env bash
# Startet die GUI. Bevorzugt die vom bootstrap.sh angelegte venv (.venv im Repo),
# dann eine venv unter ~/.venvs/secsuite, sonst System-Python. Eine venv wird
# empfohlen, falls das System-Python für PySide6 noch kein passendes Wheel hat.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"
if [ -x "$HERE/.venv/bin/python" ]; then
  exec "$HERE/.venv/bin/python" -m secsuite
fi
if [ -x "$HOME/.venvs/secsuite/bin/python" ]; then
  exec "$HOME/.venvs/secsuite/bin/python" -m secsuite
fi
exec python3 -m secsuite
