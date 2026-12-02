@echo off
setlocal
cd /d "%~dp0"
start "" http://127.0.0.1:8080
start "NEXUS Local Bridge" /B python server.py
python -m http.server 8080 --bind 127.0.0.1
