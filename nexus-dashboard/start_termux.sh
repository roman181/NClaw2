#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$(dirname "$0")"
echo "NEXUS AI dashboard: http://127.0.0.1:8080"
python -m http.server 8080 --bind 127.0.0.1
