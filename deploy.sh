#!/bin/sh
# Copy this folder to the station and (re)start its service.
#   ./deploy.sh pi@raspberrypi.local        (or set ZI_PI once)
# The station keeps its own arm.json, programs.json and inspect.json: they are never overwritten
# from here, and reports left there by the vendor's tool (*.log) are not deleted; a maintainer's private notes (CLAUDE.local.md) stay on the development machine.
# Needs ssh access to the Pi and sudo there.
set -e
PI="${1:-$ZI_PI}"
[ -n "$PI" ] || { echo "usage: ./deploy.sh user@pi-host   (or export ZI_PI=user@pi-host)"; exit 2; }
cd "$(dirname "$0")"
./test.sh > /dev/null 2>&1 || { echo "tests fail here: nothing was copied. Run ./test.sh"; exit 1; }
rsync -az --delete --exclude arm.json --exclude programs.json --exclude inspect.json --exclude journal \
  --exclude __pycache__ --exclude .venv --exclude .git --exclude CLAUDE.local.md --exclude '*.log' ./ "$PI:zi_arm/"
ssh -t "$PI" 'sudo zi_arm/station/install.sh'
