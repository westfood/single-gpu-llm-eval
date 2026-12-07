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
sequences=${EVAL_MAX_NUM_SEQS:-$sequences}
prefill=${EVAL_MAX_BATCHED_TOKENS:-$prefill}
if [[ -n ${EVAL_KV_CACHE_DTYPE:-} ]]; then
  extra+=(--kv-cache-dtype "$EVAL_KV_CACHE_DTYPE")
fi
if [[ ${EVAL_CALCULATE_KV_SCALES:-0} == 1 ]]; then
  extra+=(--calculate-kv-scales)
fi
if [[ -n ${EVAL_QUANTIZATION:-} ]]; then
  extra+=(--quantization "$EVAL_QUANTIZATION")
fi
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VLLM_NO_USAGE_STATS=1
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=2
parser=hermes
case "${EVAL_FAMILY:-qwen}" in
  qwen) ;;
  llama)
    parser=llama3_json
    extra+=(--chat-template "${EVAL_LLAMA_TEMPLATE:?set the pinned Llama 3.1 JSON tool template}")
    ;;
  mistral)
    parser=mistral
    extra+=(--tokenizer-mode mistral --config-format mistral --load-format mistral --limit-mm-per-prompt '{"image":0}')
    ;;
  gemma)
    parser=gemma4
    extra+=(--reasoning-parser gemma4 --language-model-only)
    ;;
  *) echo "Unknown checkpoint family" >&2; exit 2 ;;
esac
logging=(--disable-log-requests)
if [[ -n ${EVAL_VLLM:-} ]]; then logging=(); fi
exec "${EVAL_VLLM:-$root/runtime/serving/bin/vllm}" serve "${EVAL_WEIGHTS:-$root/runtime/weights}" \
  --served-model-name local-model --host 127.0.0.1 --port "${EVAL_PORT:-8141}" \
  --dtype bfloat16 --max-model-len 32768 --gpu-memory-utilization 0.88 \
  --max-num-seqs "$sequences" --max-num-batched-tokens "$prefill" \
  --enable-chunked-prefill "${extra[@]}" --enable-auto-tool-choice --tool-call-parser "$parser" \
  --generation-config vllm "${logging[@]}"
