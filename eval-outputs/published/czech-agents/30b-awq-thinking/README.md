# Qwen3-30B-A3B Thinking · four-bit AWQ

With a shared 400-token output budget, only **1/20 Czech customer requests produced visible text** and 19 reached the cap. Across all **36 six-step jobs**, none passed every check. This rules out this particular thinking deployment for the proposed Czech service under the tested budget.

| Unloaded official suite | Score |
| --- | ---: |
| GSM8K | 74.00% |
| IFEval | 70.34% |
| Tool calls | 80.00% |
| Retrieval | 90.00% |
| Czech | 74.00% |
| Equal-weight mean | 77.67% |

| Opening tokens | Agents | Cold p95 range | Follow-up p95 range | Capped requests |
| ---: | ---: | ---: | ---: | ---: |
| 1,536 | 1 | 1.49–2.14 s (2/3 bursts) | 2.25 s (1/3 bursts) | 31/36 |
| 1,536 | 5 | 3.92–4.60 s | 4.95–5.50 s | 134/180 |
| 16,000 | 1 | 3.10–3.75 s | 2.46–2.96 s (2/3 bursts) | 31/36 |
| 16,000 | 5 | 13.67–14.25 s | 7.33–9.25 s | 151/180 |

Cold latency measures time to first visible content or tool arguments. A repeat with no first output has no measurable p95. The listed ranges use the available observations. Every burst had the requested opening length, and no transport errors occurred. The engine reported 16.94 GiB for weights and 21.35 GiB for KV. At five agents and 16K, sampled cache occupancy peaked at 39.3%, with zero engine preemptions over three bursts.

All 320 official decisions and all 12 burst summaries were replayed. [Raw measurements](screening-evidence.tar.gz) · [27B precision comparison](../27b-weight-precision.md) · [35B thinking-on measurements](../35b-awq-thinking/)
