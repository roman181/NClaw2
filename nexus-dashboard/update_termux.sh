#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$(dirname "$0")"
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "This folder is not inside a Git working tree."
  exit 1
fi
if ! git diff --quiet || ! git diff --cached --quiet; then
  echo "Local changes detected. Commit or stash them before updating."
  exit 1
fi
git fetch origin
git pull --ff-only origin "$(git branch --show-current)"
echo "NEXUS update complete. Restart ./start_termux.sh"
