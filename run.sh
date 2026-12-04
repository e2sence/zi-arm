#!/bin/sh
# Start the control process. The first run makes a private Python environment in .venv
# and installs what is needed there, so the system Python is left alone.
#   ./run.sh --sim          simulated arm (Mac)
#   sudo ./run.sh           the arm on the pi3hat (Pi)
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/python -m pip install -q --upgrade pip
  .venv/bin/python -m pip install -q aiohttp
fi
case " $* " in
  *" --sim "*) ;;
  *) .venv/bin/python -c "import moteus, moteus_pi3hat" 2>/dev/null || .venv/bin/python -m pip install -q moteus moteus-pi3hat ;;
esac
exec .venv/bin/python -m zi_arm "$@"
