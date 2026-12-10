#!/usr/bin/env bash
# Enter through the existing exclusive GPU supervisor, after assignment backfill.
set -eu
umask 077
: "${EVAL_PORT:?Run under frontier_service.sh}"
root=${EVAL_ROOT:-"$HOME/llm-eval"}
work="$root/reasoning-comparison"
export PYTHONPATH="$work/scripts:$root/assignment-backfill/scripts:$root/hybrid/scripts:$root/frontier/scripts"
export EVAL_RECORD_LAUNCH=1 EVAL_STREAM_GAPS=1
cd "$work"
exec 6>"$work/queue.lock"
flock -n 6 || exit 1
failed=0
for arm in 35b-awq-thinking 27b-awq-low 27b-fp8-low 30b-awq-thinking qwen4-matched; do
  if python3 -Bu scripts/qwen_reasoning_comparison.py "$arm" >>"$work/$arm.log" 2>&1; then
    echo "$(date -u +%FT%TZ) complete $arm" >>ledger.log
  else
    echo "$(date -u +%FT%TZ) failed $arm" >>ledger.log
    failed=1
  fi
done
exit "$failed"
