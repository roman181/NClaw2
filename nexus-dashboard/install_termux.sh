#!/data/data/com.termux/files/usr/bin/bash
set -e
pkg update -y
pkg install python -y
cd "$(dirname "$0")"
chmod +x start_termux.sh
echo "Setup complete. Start with ./start_termux.sh"
