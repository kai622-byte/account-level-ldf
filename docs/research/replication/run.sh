#!/usr/bin/env bash
# Run from the project root. For a clean rerun copy the source files to a new directory.
set -euo pipefail
study="$(cd "$(dirname "$0")" && pwd)"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
workers="${WORKERS:-8}"
mkdir -p "$study/build"
cc -O3 -fPIC -shared "$study/annual.c" -o "$study/build/annual.so"
uv run --locked python "$study/tails.py" --workers "${CALIBRATION_WORKERS:-3}"
uv run --locked python "$study/tune.py" --workers "$workers"
uv run --locked python "$study/score.py" --workers "$workers" --decide
uv run --locked python "$study/decisions.py"
uv run --locked python "$study/summarize.py"
uv run --locked python "$study/switches.py"
uv run --locked python "$study/audit.py" --raw
uv run --locked python "$study/chart.py"
