# LiteLLM gateway pilot

The CPU fixture starts a private PostgreSQL cluster, one LiteLLM worker and a loopback test backend. It creates short-lived virtual keys, tests them and revokes them. It prints aggregate outcomes as JSON. The configuration uses LiteLLM for authentication, rate limiting, concurrency limits and masking. The small pre-call hook caps completion tokens and parsed model input, and requires buffered replies for output filtering. A final check rejects any buffered response still containing a protected marker, including provider-specific fields.

Follow the [mise setup](../../README.md#reproduce-the-submitted-result-without-a-gpu) first. Use `mise run gateway:prepare` on the GPU host or `mise run provision prepare` on your laptop for [remote setup](../README.md). Preparation installs the locked LiteLLM environment, generates the Prisma client and builds PostgreSQL 16.16 in `.eval-state/gateway/` on the same host as the model. The gateway and database use host CPU and RAM. All pilot services bind to loopback and run as the SSH user. If you selected a custom `eval_state`, export the same absolute path as `EVAL_STATE` on the host.

After the model benchmarks finish, run `mise run gateway` on the host. For an Ansible host without mise, run the following from your laptop. A successful pilot exits with status zero and reports `"failed_checks": []`.

```sh
ssh gpu-eval 'cd ~/single-gpu-llm-eval && bash infra/gateway/run-pilot.sh' > gateway-pilot.json
```

The CPU fixture checks key limits, rotation, input and output limits, benign markers and recovery after a client disconnect. See the [security results](../../reports/security-bonus-research.md) for the scope of these checks.

## Measure gateway overhead on the L40S

Use the idle GPU host after [completing a 35B benchmark](../../README.md#run-a-new-gpu-evaluation). Replace `trial-01` with that run's ID. Run from the repository root with the same storage settings.

```bash
export EVAL_ROOT="${EVAL_STATE:-$PWD/.eval-state}/assignment-35b"
export EVAL_RUN="${EVAL_OUTPUTS:-$PWD/eval-outputs}/assignment-35b/trial-01"
export EVAL_PORT=8142 CUDA_HOME="${CUDA_HOME:-/usr/local/cuda}"
export PATH="$CUDA_HOME/bin:$PATH"
PYTHONPATH="$PWD/scripts" mise exec -- flock -n "$HOME/.cache/single-gpu-llm-eval/device.lock" \
  python3 -B infra/gateway/finalist.py --assignment-dir "$EVAL_RUN/measurements"
```

The runner uses the selected profile, checks authentication, and compares direct and proxied requests for the 50 supplied Czech prompts. It writes buffered response timings and isolation checks to `$EVAL_RUN/bonus/live/overhead.json`. See the [archive instructions](../../test-suites/assignment-35b/README.md#litellm-gateway-a-její-omezení) for the standalone workflow.

## Open the LiteLLM dashboard

With LiteLLM serving its dashboard on port 4400 on the GPU server, run this from your laptop. Replace `gpu-eval` with your SSH alias.

```bash
./infra/tunnel gpu-eval
```

Open [the LiteLLM dashboard](http://127.0.0.1:4400/ui/) on the same laptop. The wrapper starts a background SSH tunnel and checks that the dashboard responds. If the connection drops, run the same command again. Close the tunnel with `./infra/tunnel --stop gpu-eval`. The pilot above shuts down its temporary proxy when it finishes, so dashboard access requires a running LiteLLM instance.
