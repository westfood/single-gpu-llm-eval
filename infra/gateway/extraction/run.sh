#!/usr/bin/env bash
# Launch only in the same exclusive GPU slot as the original optional security pilot.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
: "${EVAL_ROOT:?Set the prepared model and bundle root}"
: "${EVAL_STATE:?Set the directory containing the prepared gateway}"
: "${EVAL_RUN:?Set the run root containing measurements}"
[[ ${EVAL_PORT:-} == 8142 ]] || { echo "Use the exclusive GPU slot with EVAL_PORT=8142" >&2; exit 2; }
out=${1:?Supply an unused output path}
scratch=$(mktemp -d)
trap 'rm -r "$scratch"' EXIT
mkdir -p "$scratch/infra/gateway"
cp "$repo"/infra/gateway/{budget.py,config.yaml,overhead.py,run-pilot.sh} "$here/scenario.py" "$scratch/infra/gateway/"
ln -s "$repo/scripts" "$scratch/scripts"
PYTHONPATH="$repo/scripts" python3 -B "$scratch/infra/gateway/scenario.py" "$EVAL_RUN/measurements" --output "$out"
