#!/usr/bin/env bash
# Start after the previous supervisor has restored the review endpoint.
set -eu
umask 077
root=${EVAL_ROOT:-"$HOME/llm-eval"}
work="$root/reasoning-budget"
cd "$work"
exec 7>worker.lock
flock -n 7 || exit 1
export PYTHONPATH="$work/scripts:$root/reasoning-comparison/scripts:$root/assignment-backfill/scripts:$root/hybrid/scripts:$root/frontier/scripts"
export CUDA_HOME=/usr/local/cuda PATH="/usr/local/cuda/bin:$PATH"
bash "$root/frontier/scripts/frontier_service.sh" python3 -Bu "$work/scripts/reasoning_budget_service.py" 7>&-
