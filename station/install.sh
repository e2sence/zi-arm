#!/bin/sh
# Install or update the service on the station. Run on the Pi, in the project folder:
#     sudo station/install.sh
# deploy.sh runs it after every copy. Safe to repeat. With ZI_DRY=1 it only prints what it would
# do and changes nothing (the tests use this).
set -e
DIR="$(cd "$(dirname "$0")/.." && pwd)"
UNIT=/etc/systemd/system/zi_arm.service
run() { if [ -n "$ZI_DRY" ]; then echo "would run: $*"; else "$@"; fi; }

[ -f "$DIR/arm.json" ] || echo "note: $DIR/arm.json is missing; copy arm.example.json to arm.json and set it up, or the service will not start"

# the vendor driver, in a private environment (the same check run.sh makes)
if [ ! -x "$DIR/.venv/bin/python" ]; then
  run python3 -m venv "$DIR/.venv"
  run "$DIR/.venv/bin/python" -m pip install -q --upgrade pip
fi
if [ -n "$ZI_DRY" ] || ! "$DIR/.venv/bin/python" -c "import moteus, moteus_pi3hat" 2>/dev/null; then
  run "$DIR/.venv/bin/python" -m pip install -q moteus moteus-pi3hat
fi

RENDERED="$(sed "s|@DIR@|$DIR|g" "$DIR/station/zi_arm.service")"
if [ -n "$ZI_DRY" ]; then
  echo "would write $UNIT:"
  echo "$RENDERED"
else
  echo "$RENDERED" > "$UNIT"
fi
run systemctl daemon-reload
run systemctl enable zi_arm.service
run systemctl restart zi_arm.service
echo "zi_arm service installed from $DIR. Log: journalctl -u zi_arm -f"
