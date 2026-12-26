#!/bin/bash
# Run a script of this folder inside WSL with the patched wheel: wsl.sh script.py args...
R="$(cd "$(dirname "$0")/../.." && pwd)"
. ~/periodic/venv/bin/activate
export FINALS_SPYRROW_DIR=~/periodic/patched OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
s="$1"; shift
exec python "$R/experiments/periodic_finals/$s" "$@"
