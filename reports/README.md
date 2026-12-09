# Single-L40S evaluation reports

The [three-page assignment report](report.pdf) covers the selected Qwen2.5-1.5B deployment and the supplied chat and agent workloads. For the larger-model experiments, start with the [approach comparison](pdf/l40s-approach-comparison.pdf) or open the [complete PDF with all 44 approach reports](pdf/l40s-all-approach-reports.pdf).

## What the capacity figures mean

| Workload | Result in the 9 December 2026 snapshot |
| --- | --- |
| Supplied assignment replay | Qwen2.5-1.5B BF16 with prefix caching served 20 agents at 1.50 s p95 time to first output and 36.4 output tokens/s for the slowest user. All 20 sessions recalled the requested value. |
| Independent Czech histories and six-step jobs | At 20 agents, both Qwen3.6-35B cache configurations passed the timing targets at 1,536 starting tokens per agent for cold starts and 16,000 for follow-ups. With BF16 cache, 47/60 whole jobs were correct at 1,536 tokens and 50/60 at 16,000. During official quality scoring the traffic generator used 597-token openings. Quality at the two longer tiers awaits matched reruns. |
| Qwen4 comparison | Reasoning off scored 94.43% with 20 agents opening at 498 tokens. Its four independently verified timing tiers all missed the combined targets. Low reasoning has three verified repeats at 1,536, 2,048 and 4,096 tokens. Three cold streams timed out in its first 16,000-token burst. Tier-matched quality remains open. |
| Dense model finalists | Three of four finalists have completed the matched tests. Qwen2.5-14B AWQ scored 93.50% under 20-agent load, including 47/50 Czech and 47/50 tool calls. Across three 20-agent bursts its worst p95 was 82.06 s, its slowest user received 2.38 tokens/s and 0/60 six-step jobs passed. The 3B BF16 finalist is running. |

## Reports by question

| Question | Report |
| --- | --- |
| How does the delivery meet the assignment? | [Assignment report](report.pdf) · [HTML version](report.html) · [Requirement validation](assignment-validation.md) · [Five-minute review notes](review.md) |
| How do context, concurrency and KV cache change what users experience? What do the tests measure? | [Static visual guide](pdf/l40s-serving-and-tests.pdf) · [Serving diagrams in HTML](visuals/l40s-serving.html) · [Test diagrams in HTML](visuals/serving-tests.html) |
| How do the smaller Qwen baseline and 14B checkpoint compare? | [Checkpoint comparison](model-comparison.md) |
| Which models write usable Czech client replies? | [Five-model comparison](czech-comparison/comparison.md) · [Method](czech-comparison/method.md) · [Blind review](czech-comparison/blind-review.md) · [Replies with reviewer notes](czech-comparison/reviewed-replies.md) |
| How do serving settings and precision affect latency and quality? | [Inference tuning](inference-tuning.md) · [Quantization comparison](precision-followup.md) · [NVIDIA AWQ experiments](nvidia-awq.md) |
| How much context can each user actually use? | [Per-user capacity](context-capacity.md) · [Common context tiers](common-context.md) · [Long single-request probes](long-context.md) |
| What happens when 20 agents arrive with independent histories? | [35B hybrid cache comparison](hybrid/comparison.md) · [Dense deployment experiments](frontier/frontier-report.md) |
| Does Qwen4 reasoning help whole jobs finish correctly? | [Qwen follow-up with timings and scores](qwen-followup.md) · [Reasoning off](pdf/approach-reports/qwen4-off.pdf) · [Low reasoning](pdf/approach-reports/qwen4-low.pdf) |

The [individual PDF directory](pdf/approach-reports/) contains 44 approach reports and nine review sections. The [downloadable ZIP](pdf/l40s-individual-approach-reports.zip) bundles the individual approach reports, comparison and offline replay register. Machine-readable result summaries accompany the detailed Markdown reports.
