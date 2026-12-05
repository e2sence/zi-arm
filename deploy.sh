#!/bin/sh
# Copy this folder to the Pi and restart the control process there.
#   ./deploy.sh pi@raspberrypi.local        (or set ZI_PI once)
# The Pi keeps its own arm.json, programs.json and inspect.json: they are never overwritten from here.
set -e
PI="${1:-$ZI_PI}"
[ -n "$PI" ] || { echo "usage: ./deploy.sh user@pi-host   (or export ZI_PI=user@pi-host)"; exit 2; }
cd "$(dirname "$0")"
rsync -az --delete --exclude arm.json --exclude programs.json --exclude inspect.json --exclude __pycache__ --exclude .venv --exclude .git ./ "$PI:zi_arm/"
ssh "$PI" 'sudo systemctl restart zi_arm 2>/dev/null && echo "restarted" || echo "copied. No zi_arm service on the Pi yet: start by hand with  cd ~/zi_arm && sudo ./run.sh"'
