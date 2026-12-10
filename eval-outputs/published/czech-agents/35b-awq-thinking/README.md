# Qwen3.6-35B-A3B with thinking enabled

**Keep thinking off for this deployment at the tested output budgets.** Thinking on produced a visible reply to 4 of 20 Czech customer prompts. Nineteen requests reached the shared 400-token limit. Across 36 six-step agent jobs, none completed every check. The separate streamed ticket and final JSON checks both passed. The Czech replies await blinded grading with the other deployments.

| Unloaded official suite | Thinking on | Prior thinking off |
| --- | ---: | ---: |
| GSM8K | 22.00% | 98.00% |
| IFEval | 20.00% | 89.66% |
| Tool calls | 58.00% | 94.00% |
| Retrieval | 80.00% | 100.00% |
| Czech | 74.00% | 96.00% |
| Five-suite mean | 50.80% | 95.53% |

Both columns use the frozen scorer's own output budgets. All 320 thinking-on case decisions and scores were independently replayed. On a separate arithmetic probe, the first reasoning event arrived after 0.13 s and no visible answer arrived before the 400-token cap. [Prior thinking-off results](../../../../reports/qwen-35b-test-suite.md)

| Opening tokens per session | Sessions | Cold first output, p95 range across 3 bursts | Follow-up first output, p95 range | Fully correct jobs | Capped requests |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1,536 | 1 | 1.19–1.20 s | 2.74–3.37 s | 0/3 | 11/36 |
| 1,536 | 5 | 3.85–4.57 s | 5.05–5.70 s | 0/15 | 84/180 |
| 16,000 | 1 | 1.98–1.99 s | 3.00–3.65 s | 0/3 | 12/36 |
| 16,000 | 5 | 8.53–10.32 s | 6.06–6.44 s | 0/15 | 70/180 |

Each job has six tool calls and six replies. First output measures visible content or tool arguments where observed. Missing output is retained in the raw rows, so a short observed p95 alone cannot establish that every request received an answer. Starting prompt lengths matched the target in all twelve bursts. All burst summaries were recomputed from per-request, session and resource records. These measurements cover one and five agents. [Raw timing, official scores and per-case client outcomes](screening-evidence.tar.gz)
