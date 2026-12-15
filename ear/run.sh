#!/bin/sh
# Start Winky's ear. Extra flags pass through, e.g. ./run.sh --no-mic  or  ./run.sh --device 2
cd "$(dirname "$0")" && exec .venv/bin/python ear.py "$@"
