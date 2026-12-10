# LiteLLM gateway latency on the L40S

Measured on 10 December 2026 with one active user. The proxy, PostgreSQL and authenticated vLLM backend ran on loopback on the same host. Both routes used the same Qwen3.6-35B-A3B four-bit AWQ checkpoint (`f1e8415c4f29508fe281da4e256df26573213bfd`), BF16 KV cache, prefix caching and reasoning off. This is the previously measured prefix configuration. The scheduled assignment profile selection was cancelled.

| Workload | Prompt pairs | Direct median | Gateway median | Paired median added | Paired p95 added | Identical reply hashes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Czech client replies, up to 400 tokens | 20 | 1,023.1 ms | 1,075.2 ms | +13.9 ms | +523.3 ms | 1/20 |
| One-token control, three repetitions | 60 | 71.8 ms | 99.2 ms | +26.6 ms | +34.5 ms | 57/60 |

Each run warmed both routes, then alternated which route received each Czech prompt first. The control used the same 20 prompts three times with a one-token ceiling. Every control response used exactly one completion token. Both routes rejected unauthenticated probes with HTTP 401. The protected route buffers the response, so all timings end when the complete answer arrives.

The paired columns subtract the direct time from the gateway time for each case before taking the median or nearest-rank p95. The control holds generated length constant. In the full replies, the direct route generated 2,631 tokens and the gateway route generated 2,787. Only two pairs had equal output length. The full-reply p95 includes this generation variability. Its estimate uses 20 pairs. Streaming and concurrent-user latency were outside this measurement.

[Full-reply timings and hashes](overhead.json) · [One-token control timings and hashes](one-token.json)

## LiteLLM screenshots

These captures show LiteLLM 1.113.1 on a local CPU fixture. The two HTTP responses are from the same contention test in the gateway’s built-in API client. The L40S latency measurements above came from a separate run.

Per-key configuration. The virtual key allows two concurrent requests and 90 requests per minute.

![Per-key configuration. The virtual key allows two concurrent requests and 90 requests per minute.](screenshots/01-key-limits.png)

User A already held both slots. LiteLLM returned HTTP 429 on a third call and identified the parallel-request limit.

![User A already held both slots. LiteLLM returned HTTP 429 on a third call and identified the parallel-request limit.](screenshots/04-user-a-limited.png)

While A held those slots, the same prompt using key B received HTTP 200 and the test backend’s reply.

![While A held those slots, the same prompt using key B received HTTP 200 and the test backend’s reply.](screenshots/05-user-b-admitted.png)

The Guardrail Testing Playground masked a planted marker in Czech input. The original fixture value is hidden in the screenshot.

![The Guardrail Testing Playground masked a planted marker in Czech input. The original fixture value is hidden in the screenshot.](screenshots/03-content-test.png)
