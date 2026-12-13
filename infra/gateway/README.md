# LiteLLM gateway pilot

The CPU fixture starts a private PostgreSQL cluster, one LiteLLM worker and a loopback test backend. It creates short-lived virtual keys, tests them and revokes them. It prints aggregate outcomes as JSON. The configuration uses LiteLLM for authentication, rate limiting, concurrency limits and masking. The small pre-call hook caps completion tokens and parsed model input, and requires buffered replies for output filtering. A final check rejects any buffered response still containing a protected marker, including provider-specific fields.

Follow the [mise setup](../../README.md#reproduce-the-submitted-result-without-a-gpu) first. Use `mise run gateway:prepare` on the GPU host or `mise run provision prepare` on your laptop for remote setup. Ansible installs the locked LiteLLM environment, generates the Prisma client and builds PostgreSQL 16.16 in `.eval-state/gateway/` on the same host as the model. The gateway and database use host CPU and RAM. All pilot services bind to loopback and run as the SSH user. If you selected a custom `eval_state`, export the same absolute path as `EVAL_STATE` on the host.

After the model benchmarks finish, run the security checks from your laptop:

```sh
ssh gpu-eval 'cd ~/single-gpu-llm-eval && mise run gateway'
```

The check exercises two keys with a limit of two parallel requests each, one RPM boundary, key rotation, the 400-token completion limit, a one-MiB serialized chat-input cap and benign input/output markers. It also closes a client connection after backend admission and verifies that the key can use both slots once the synthetic backend handler finishes. A failed expectation produces a nonzero exit code. The byte limit applies to model input after the HTTP body has been parsed. Treat the fixture backend’s latency as a test of admission and isolation. Measure the gateway’s inference overhead with the selected model under the exclusive L40S lease. Use a separate authenticated backend and loopback addresses for that measurement. Official fixture results and the remaining privacy checks are tracked in [the bonus report](../../reports/security-bonus-research.md).

For the live measurement, run one model server on the L40S and point LiteLLM at its loopback endpoint. The harness sends each prompt directly to that model and through the gateway to the same model. Run `mise exec -- python3 infra/gateway/overhead.py scenarios/czech-client.jsonl` in the selected model’s exclusive test slot. Set `EVAL_BACKEND_URL` to its authenticated loopback OpenAI base including `/v1`, `EVAL_GATEWAY_URL` to the loopback proxy origin, and supply `EVAL_BACKEND_KEY` and an evaluation-only `EVAL_USER_KEY` privately. It alternates route order by case and reports paired buffered-completion latency, output usage and reply hashes.

To reproduce the colocated measurement with the selected assignment deployment, use the same host's private gateway environment and PostgreSQL executables on `PATH`. The command below assumes the gateway files are in `$HOME/llm-eval/gateway/infra` and the selected assignment scripts are on `PYTHONPATH`. Its readiness check uses the updated `experiment.py`. The selected assignment must have completed and written its profile to `selection.json`.

```bash
root="$HOME/llm-eval"
export PYTHONPATH="$root/reasoning-comparison/scripts:$root/assignment-backfill/scripts:$root/hybrid/scripts:$root/frontier/scripts"
bash "$root/frontier/scripts/frontier_service.sh" python3 "$root/gateway/infra/finalist.py" \
  "$root/czech-comparison/scenarios/czech-client.jsonl"
```

The runner issues an ephemeral backend credential and a short-lived gateway key. It checks both routes for HTTP 401 without credentials, warms each once, then alternates direct and buffered gateway calls for 20 paired cases. It revokes the key and closes the private proxy and database. The redacted `gateway/results/overhead.json` contains per-case timings, output hashes, usage and the median and p95 of the paired differences. These times measure a complete buffered response at one active user.
