#!/bin/sh
# Run every test. Nothing to install. Extra arguments go to unittest, e.g. ./test.sh -k envelope
#   sudo ZI_HARDWARE=1 ./test.sh -k MoteusBus   on the Pi, with the arm free to move: the bus contract
#       on real controllers. The variable goes after sudo (sudo drops what is written before it), and
#       the run uses the Python of .venv, where run.sh and the installer put the vendor driver.
#   ZI_DRY=1 only prints which Python would run (the tests use this).
set -e
cd "$(dirname "$0")"
PY=python3
if [ "$ZI_HARDWARE" = "1" ]; then PY=.venv/bin/python; fi
if [ -n "$ZI_DRY" ]; then echo "would run: $PY"; exit 0; fi
exec "$PY" -W error::ResourceWarning -m unittest discover -s tests -t . "$@"
