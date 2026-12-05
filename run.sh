#!/bin/sh
# Start the control process.
#   ./run.sh --sim          simulated arm: needs only Python 3.8+, nothing to install
#   sudo ./run.sh           the arm on the pi3hat (Pi): the first run makes a private Python
#                           environment in .venv and installs the vendor driver there
set -e
cd "$(dirname "$0")"
case " $* " in
  *" --sim "*) exec python3 -m zi_arm "$@" ;;
esac
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/python -m pip install -q --upgrade pip
fi
.venv/bin/python -c "import moteus, moteus_pi3hat" 2>/dev/null || .venv/bin/python -m pip install -q moteus moteus-pi3hat
exec .venv/bin/python -m zi_arm "$@"
