#!/usr/bin/env bash
# Run a command with exclusive access to the user's evaluation GPU, then restore the review endpoint.
set -euo pipefail
umask 077
cd "${EVAL_ROOT:-$HOME/llm-eval}/frontier"
exec 9>../czech-comparison/.supervisor.lock
flock -n 9
runtime=$(realpath ../runtime)
pid=$(cat "$runtime/demo.pid")
test "$(stat -c %u /proc/"$pid")" = "$(id -u)"
mapfile -d '' -t launch < /proc/"$pid"/cmdline
[[ " ${launch[*]} " == *" serve $runtime/weights "* && " ${launch[*]} " == *" --port 8141 "* ]]
curl -fsS localhost:8141/metrics | awk '/^vllm:num_requests_(running|waiting)\{/ && $2 != 0 {busy=1} END{exit busy}'
restore() {
  result=$?
  trap - EXIT
  nohup setsid "${launch[@]}" 8>&- 9>&- > "$runtime/demo.log" 2>&1 < /dev/null &
  restored=$!
  echo "$restored" > "$runtime/demo.pid"
  for ((i=0;i<180;i++)); do
    if curl -fsS localhost:8141/v1/models > /dev/null 2>&1; then echo "Restored review endpoint"; exit "$result"; fi
    kill -0 "$restored" || break
    sleep 2
  done
  echo "Review endpoint did not restart" >&2
  exit 1
}
trap restore EXIT
kill -TERM "$pid"
for ((i=0;i<90;i++)); do
  [[ -z "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)" ]] && break
  sleep 2
done
[[ -z "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)" ]]
export EVAL_PORT=8142
"$@"
