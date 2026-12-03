#!/usr/bin/env bash
# LibroLab local API for macOS and Linux. Mirrors run-backend.ps1.
set -euo pipefail

cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "Python 3 was not found. Install it or set PYTHON=/path/to/python3." >&2
  exit 1
fi

HOST="127.0.0.1"
if [[ "${1:-}" == "--lan" || "${1:-}" == "-lan" || "${1:-}" == "-LAN" ]]; then
  HOST="0.0.0.0"
  echo "LibroLab API will listen on all interfaces (LAN mode)."
  if command -v ip >/dev/null 2>&1; then
    ip -4 -o addr show scope global 2>/dev/null | awk '{print $4}' | cut -d/ -f1 | while read -r addr; do
      echo "For a phone on this private Wi-Fi: http://$addr:8765/api"
    done
  elif command -v ifconfig >/dev/null 2>&1; then
    ifconfig 2>/dev/null | awk '/inet / && $2 != "127.0.0.1" {print "For a phone on this private Wi-Fi: http://" $2 ":8765/api"}'
  fi
  echo "LAN mode uses unencrypted HTTP. Use only on a trusted private network." >&2
else
  echo "LibroLab API will listen on loopback only."
  echo "On this computer: http://127.0.0.1:8765/api"
  echo "Start with --lan to expose it on the local network."
fi

echo "Keep this terminal open. Stop the server with Ctrl+C."
exec "$PYTHON" server.py --host "$HOST" --port 8765
