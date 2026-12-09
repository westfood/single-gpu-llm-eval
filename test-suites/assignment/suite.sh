#!/usr/bin/env bash
set -euo pipefail
case "$1" in
  prepare) exec bash scripts/setup.sh ;;
  run) exec python3 scripts/experiment.py --out "$EVAL_RUN/measurements" ;;
  report) exec python3 scripts/results.py "$EVAL_RUN/measurements" "$EVAL_RUN/report" ;;
  *) exit 2 ;;
esac
