#!/bin/sh
# Run every test. Nothing to install. Extra arguments go to unittest, e.g. ./test.sh -k envelope
#   ZI_HARDWARE=1 ./test.sh -k MoteusBus     on the Pi, with the arm free to move: the bus contract on real controllers
set -e
cd "$(dirname "$0")"
exec python3 -W error::ResourceWarning -m unittest discover -s tests -t . "$@"
