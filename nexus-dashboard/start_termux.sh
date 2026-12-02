#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$(dirname "$0")"
mkdir -p workspace knowledge uploads
python server.py &
BRIDGE_PID=$!
cleanup(){ kill "$BRIDGE_PID" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
echo "NEXUS Dashboard: http://127.0.0.1:8080"
echo "NEXUS Local Bridge: http://127.0.0.1:8765/api/health"
python -m http.server 8080 --bind 127.0.0.1
