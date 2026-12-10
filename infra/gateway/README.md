# LiteLLM gateway pilot

The CPU fixture starts a private PostgreSQL cluster, one LiteLLM worker and a loopback test backend. It creates short-lived virtual keys, tests them and revokes them. It prints aggregate outcomes as JSON. The configuration uses LiteLLM for authentication, rate limiting, concurrency limits and masking. The small pre-call hook caps completion tokens and parsed model input, and requires buffered replies for output filtering. A final check rejects any buffered response still containing a protected marker, including provider-specific fields.

Use PostgreSQL server tools on PATH and Python 3.12. Install the pilot in an isolated environment from the repository root.

```sh
uv venv --python 3.12 private/gateway-venv
. private/gateway-venv/bin/activate
uv pip install 'litellm[proxy]==1.113.1' 'prisma==0.15.0'
schema=$(python -c 'import pathlib,litellm; print(pathlib.Path(litellm.__file__).parent / "proxy/schema.prisma")')
prisma generate --schema "$schema"
bash infra/gateway/run-pilot.sh
```

The check exercises two keys with a limit of two parallel requests each, one RPM boundary, key rotation, the 400-token completion limit, a one-MiB serialized chat-input cap and benign input/output markers. It also closes a client connection after backend admission and verifies that the key can use both slots once the synthetic backend handler finishes. A failed expectation produces a nonzero exit code. The byte limit applies to model input after the HTTP body has been parsed. Treat the fixture backend’s latency as a test of admission and isolation. Measure the gateway’s inference overhead with the selected model under the exclusive L40S lease. Use a separate authenticated backend and loopback addresses for that measurement. Official fixture results and the remaining privacy checks are tracked in [the bonus report](../../reports/security-bonus-research.md).

For the live measurement, run `python3 infra/gateway/overhead.py scenarios/czech-client.jsonl` in the selected model’s exclusive test slot. Set `EVAL_BACKEND_URL` to its authenticated loopback OpenAI base including `/v1`, `EVAL_GATEWAY_URL` to the loopback proxy origin, and supply `EVAL_BACKEND_KEY` and an evaluation-only `EVAL_USER_KEY` privately. The harness alternates route order by case and reports paired buffered-completion latency, output usage and reply hashes.
