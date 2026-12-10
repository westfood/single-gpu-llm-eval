#!/usr/bin/env bash
# Complete the matched dense and loaded quality runs after the dense finalist is selected.
set -euo pipefail
cd "${EVAL_ROOT:-$HOME/llm-eval}/hybrid"
front=../frontier
if [[ ${1:-} != --in-slot ]]; then
  while [[ ! -f $front/backend.exit || ! -f $front/matrix.exit ]]; do sleep 30; done
  test -s "$front/extended-config.json"
  exec "$front/scripts/frontier_service.sh" bash "$(pwd)/scripts/hybrid_finish.sh" --in-slot
fi
dense=$(python3 -c 'import json; print(json.load(open("../frontier/extended-config.json"))[0])')
if [[ ! -f weights/model-00001-of-00006.safetensors ]]; then
  # Restage inside the exclusive slot after the previous RAM-backed owner was released.
  python3 -u scripts/hybrid_weights.py weights >>stage.log 2>&1 &
  stage_pid=$!
  echo "$stage_pid" > stage.pid
  trap 'kill -TERM "$stage_pid" 2>/dev/null || true' EXIT
  until [[ -s weights/provenance.json && -f weights/model-00006-of-00006.safetensors ]] &&
        [[ $(readlink weights/model-00006-of-00006.safetensors) == "/proc/$stage_pid/fd/"* ]]; do
    kill -0 "$stage_pid" 2>/dev/null || { wait "$stage_pid"; exit 1; }
    sleep 3
  done
fi
failed=0
for arm in 35b-bf16kv 35b-fp8 "$dense"; do
  if [[ -f runs/$arm/quality.done && -f runs/$arm/capacity.done ]]; then continue; fi
  if python3 -u scripts/hybrid_compare.py "$arm" all; then
    echo 0 > "$arm.final.exit"
  else
    echo $? > "$arm.final.exit"
    failed=1
  fi
done
# Reuse the staged 35B tensors before their owner releases them. Follow-up
# outcomes have their own ledger and do not change the original campaign verdict.
followup=../qwen-followup/scripts/qwen_followup.sh
if [[ -f "$followup" ]]; then
  bash "$followup" batch > ../qwen-followup/batch.log 2>&1 || echo "See Qwen follow-up ledger"
fi
if [[ "$failed" == 0 ]]; then
  ../private/bundle/.venv/bin/python -B scripts/frontier_verify.py . ../private/bundle > verification.log
fi
if [[ "$failed" == 0 && -f stage.pid ]]; then
  stage_pid=$(cat stage.pid)
  if [[ -r /proc/$stage_pid/cmdline && "$(readlink weights/model-00001-of-00006.safetensors)" == "/proc/$stage_pid/fd/"* ]] && grep -q 'hybrid_weights.py' "/proc/$stage_pid/cmdline"; then
    kill -TERM "$stage_pid"
  fi
fi
exit "$failed"
