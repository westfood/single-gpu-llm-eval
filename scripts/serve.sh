#!/usr/bin/env bash
set -euo pipefail
root=${EVAL_ROOT:-"$HOME/llm-eval"}
profile=${1:-baseline}
extra=(--no-enable-prefix-caching)
sequences=32
prefill=8192
case "$profile" in
  baseline) ;;
  prefix) extra=(--enable-prefix-caching) ;;
  slots8) sequences=8 ;;
  prefill2k) prefill=2048 ;;
  *) echo "Unknown serving profile: $profile" >&2; exit 2 ;;
esac
if [[ -n ${EVAL_QUANTIZATION:-} ]]; then
  extra+=(--quantization "$EVAL_QUANTIZATION")
fi
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VLLM_NO_USAGE_STATS=1
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=2
exec "$root/runtime/serving/bin/vllm" serve "${EVAL_WEIGHTS:-$root/runtime/weights}" \
  --served-model-name local-model --host 127.0.0.1 --port "${EVAL_PORT:-8141}" \
  --dtype bfloat16 --max-model-len 32768 --gpu-memory-utilization 0.88 \
  --max-num-seqs "$sequences" --max-num-batched-tokens "$prefill" \
  --enable-chunked-prefill "${extra[@]}" --enable-auto-tool-choice --tool-call-parser hermes \
  --generation-config vllm --disable-log-requests
