#!/usr/bin/env bash
# Collect experiment evidence only. Recompute all completed latency rows from the streams.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p runs/hybrid delivery/hybrid
rsync -a -e "ssh -o BatchMode=yes -o ConnectTimeout=15 -p ${2:-22}" \
  --include '/runs/***' --include '/stage.log' --include '/slot.log' \
  --include '/*.exit' --include '/followup.log' --include '/verification.log' --exclude '*' \
  "${1:?supply evaluation SSH host}:llm-eval/hybrid/" runs/hybrid/
python3 scripts/hybrid_report.py runs/hybrid delivery/hybrid runs/evaluation/quality
if [[ -f runs/hybrid/finish.exit && $(cat runs/hybrid/finish.exit) != 0 ]]; then
  echo "The GPU supervisor reported a failed arm; inspect the retained launch and run logs." >&2
  exit 1
fi
if [[ -f runs/hybrid/finish.exit && -s runs/hybrid/verification.log ]]; then
  evidence=delivery/hybrid/evidence.tar.gz
  tar czf "$evidence.partial" runs/hybrid runs/evaluation/quality/baseline-{1,2,3}.json \
    delivery/hybrid/comparison.{md,json} openspec/changes/evaluate-hybrid-moe-on-l40s \
    scripts/{hybrid*,frontier*.py,frontier_service.sh,quality.py,experiment.py,load.py,replay.py,serve.sh,comparison_weights.py,profile_a.py}
  tar tzf "$evidence.partial" >/dev/null
  mv "$evidence.partial" "$evidence"
fi
