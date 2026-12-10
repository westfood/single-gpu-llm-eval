# LiteLLM gateway pilot

The CPU fixture starts a private PostgreSQL cluster, one LiteLLM worker and a loopback test backend. It creates short-lived virtual keys, tests them and revokes them. It prints aggregate outcomes as JSON. The configuration uses LiteLLM for authentication, rate limiting, concurrency limits and masking. The small pre-call hook caps completion tokens and parsed model input, and requires buffered replies for output filtering. A final check rejects any buffered response still containing a protected marker, including provider-specific fields.

Run `./infra/provision prepare` on your laptop. Ansible installs the locked LiteLLM environment, generates the Prisma client and builds PostgreSQL 16.16 in `.eval-state/gateway/` on the same host as the model. The gateway and database use host CPU and RAM. All pilot services bind to loopback and run as the SSH user. If you selected a custom `eval_state`, export the same absolute path as `EVAL_STATE` on the host.

After the model benchmarks finish, run the security checks from your laptop:

```sh
ssh gpu-eval 'cd ~/single-gpu-llm-eval && bash infra/gateway/run-pilot.sh'
```

The check exercises two keys with a limit of two parallel requests each, one RPM boundary, key rotation, the 400-token completion limit, a one-MiB serialized chat-input cap and benign input/output markers. A failed expectation produces a nonzero exit code. The byte limit applies to model input after the HTTP body has been parsed. Treat the fixture backend’s latency as a test of admission and isolation. Measure the gateway’s inference overhead with the selected model under the exclusive L40S lease. Use a separate authenticated backend and loopback addresses for that measurement. Official fixture results and the remaining privacy checks are tracked in [the bonus report](../../reports/security-bonus-research.md).

For the live measurement, run one model server on the L40S and point LiteLLM at its loopback endpoint. The harness sends each prompt directly to that model and through the gateway to the same model. Run `python3 infra/gateway/overhead.py scenarios/czech-client.jsonl` in the selected model’s exclusive test slot. Set `EVAL_BACKEND_URL` to its authenticated loopback OpenAI base including `/v1`, `EVAL_GATEWAY_URL` to the loopback proxy origin, and supply `EVAL_BACKEND_KEY` and an evaluation-only `EVAL_USER_KEY` privately. It alternates route order by case and reports paired buffered-completion latency, output usage and reply hashes.
