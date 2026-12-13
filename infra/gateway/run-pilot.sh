#!/usr/bin/env bash
# Start one private proxy and PostgreSQL cluster for the CPU fixture or live paired measurement.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
gateway="${EVAL_STATE:-"$here/../../.eval-state"}/gateway"
if [[ -x $gateway/venv/bin/litellm ]]; then
  export VIRTUAL_ENV="$gateway/venv"
  export PATH="$VIRTUAL_ENV/bin:$gateway/postgres/bin:$PATH"
fi
if [[ $# -eq 0 ]]; then
  mode=fixture
elif [[ $# -eq 2 && ( $1 == --measure || $1 == --scenario ) && -f $2 ]]; then
  mode=${1#--}
  cases=$2
  : "${EVAL_BACKEND_KEY:?Supply the private backend credential}"
  : "${EVAL_BACKEND_URL:?Supply the authenticated loopback backend URL}"
  python -c 'import os, urllib.parse; u=urllib.parse.urlparse(os.environ["EVAL_BACKEND_URL"]); assert u.scheme == "http" and u.hostname == "127.0.0.1" and u.path.rstrip("/") == "/v1" and not u.username and not u.password'
else
  echo "Usage: $0 [--measure|--scenario CASES.jsonl]" >&2
  exit 2
fi
scratch=$(mktemp -d)
proxy_pid=
db_started=0
cleanup() {
  if [[ -n $proxy_pid ]]; then kill "$proxy_pid" 2>/dev/null || true; wait "$proxy_pid" 2>/dev/null || true; fi
  if [[ $db_started == 1 ]]; then pg_ctl -D "$scratch/db" -m fast stop >/dev/null; fi
  rm -rf "$scratch"
}
trap cleanup EXIT
for cmd in litellm prisma pg_ctl pg_dump initdb; do command -v "$cmd" >/dev/null; done
token() { python -c 'import secrets; print(secrets.token_hex(24))'; }
# Choose three distinct ports while all three sockets are reserved.
ports=$(python - <<'PY'
import socket
sockets = [socket.socket() for _ in range(3)]
for s in sockets: s.bind(("127.0.0.1", 0))
print(*(s.getsockname()[1] for s in sockets))
PY
)
read -r pgport backendport gatewayport <<< "$ports"
token >"$scratch/db-password"
initdb -D "$scratch/db" -U eval -A scram-sha-256 --pwfile "$scratch/db-password" >/dev/null
pg_ctl -D "$scratch/db" -l "$scratch/postgres.log" -o "-h 127.0.0.1 -p $pgport -k '$scratch'" start >/dev/null
db_started=1
export DATABASE_URL="postgresql://eval:$(cat "$scratch/db-password")@127.0.0.1:$pgport/postgres"
export LITELLM_MASTER_KEY="sk-$(token)"
if [[ $mode == fixture ]]; then
  export EVAL_BACKEND_KEY="sk-$(token)" EVAL_BACKEND_URL="http://127.0.0.1:$backendport/v1"
fi
if [[ $mode == scenario ]]; then
  [[ ${EVAL_TEST_MARKER:-} =~ ^demo-[0-9a-f]{16}$ ]] || exit 2
else
  export EVAL_TEST_MARKER="pilot-$(token)"
fi
export EVAL_FILTER_FILE="$scratch/words.yaml"
export EVAL_GATEWAY_URL="http://127.0.0.1:$gatewayport"
export LITELLM_LOCAL_MODEL_COST_MAP=True LITELLM_TELEMETRY=False
export EVAL_PILOT_DB_AUDIT=1 EVAL_PILOT_LOGS
EVAL_PILOT_LOGS=$(python -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "$scratch/proxy.log" "$scratch/postgres.log")
printf 'blocked_words:\n  - keyword: "%s"\n    action: MASK\n' "$EVAL_TEST_MARKER" >"$EVAL_FILTER_FILE"
litellm --config "$here/config.yaml" --host 127.0.0.1 --port "$gatewayport" --num_workers 1 >"$scratch/proxy.log" 2>&1 &
proxy_pid=$!
for ((i=0;i<180;i++)); do
  if curl -fsS "$EVAL_GATEWAY_URL/health/liveliness" >/dev/null 2>&1; then break; fi
  kill -0 "$proxy_pid" || { echo "LiteLLM failed during startup" >&2; exit 1; }
  sleep 1
done
if [[ $mode == fixture ]]; then
  python "$here/pilot.py"
elif [[ $mode == scenario ]]; then
  python "$here/scenario.py" "$cases"
else
  python "$here/overhead.py" --issue-key "$cases"
fi
