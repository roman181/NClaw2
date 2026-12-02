#!/data/data/com.termux/files/usr/bin/bash
set -e
pkg update -y
pkg install python git -y
cd "$(dirname "$0")"
mkdir -p workspace knowledge uploads
chmod +x start_termux.sh
echo "NEXUS AI setup complete."
echo "Start with: ./start_termux.sh"
