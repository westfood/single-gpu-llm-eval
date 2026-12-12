#!/usr/bin/env bash
set -euo pipefail
umask 077
case "$1" in
  prepare)
    export EVAL_PREPARE_35B=1
    exec bash scripts/setup.sh ;;
  run)
    export CUDA_HOME="${CUDA_HOME:-/usr/local/cuda}"
    export PATH="$CUDA_HOME/bin:$PATH"
    export EVAL_PORT=8142
    exec python3 -Bu scripts/assignment_35b.py "$EVAL_RUN/measurements" ;;
  report)
    exec python3 -B scripts/finalist_delivery.py "$EVAL_RUN/measurements" "$EVAL_RUN/report" ;;
  *) exit 2 ;;
esac
