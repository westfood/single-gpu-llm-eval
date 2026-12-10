#!/usr/bin/env bash
set -euo pipefail
case "$1" in
  prepare)
    export EVAL_PREPARE_35B=1
    exec bash scripts/setup.sh ;;
  run)
    if [[ -d ${CUDA_HOME:-/usr/local/cuda}/bin ]]; then
      export CUDA_HOME="${CUDA_HOME:-/usr/local/cuda}"
      export PATH="$CUDA_HOME/bin:$PATH"
    fi
    export EVAL_HYBRID_WORK="$EVAL_RUN/measurements" EVAL_REFERENCE_DIR="$EVAL_RUN/references"
    export EVAL_WEIGHTS="$EVAL_ROOT/runtime/qwen35-moe" EVAL_VLLM="$EVAL_ROOT/runtime/serving/bin/vllm"
    for arm in 35b-bf16kv 35b-fp8; do
      python3 scripts/hybrid_compare.py "$arm" all
    done ;;
  report)
    exec python3 scripts/hybrid_report.py "$EVAL_RUN/measurements" "$EVAL_RUN/report" "$EVAL_RUN/references" ;;
  *) exit 2 ;;
esac
