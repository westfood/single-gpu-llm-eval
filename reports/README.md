# Single-L40S evaluation reports

**Current submission** · [35B report](../submission/report.pdf) · [Defense notes](../submission/review.md) · [Reproduce the measurements](../README.md#reproduce-the-submitted-result-without-a-gpu)

## Historical evaluations

**Assignment 1 (Úloha 1 · Provoz modelu)** is on page 1. It covers the API check, reproducible launch, model and precision choice, and calculated versus measured VRAM. Up to 20 agents is the memory-sizing target. **Assignment 2** measures one chat user and 1, 5, 10 and 20 agent sessions on pages 2–3. [Read the assignment report](report.pdf) · [Launch parameters](../scripts/serve.sh)

**For the planned Czech service, prefer answer quality at one and five active sessions and measure 20 as a peak.** Qwen3.6-35B-A3B with four-bit expert weights and a BF16 KV cache is the preferred agent candidate. At five agents with independent 16,000-token histories it completed 15/15 jobs. Cold p95 was 4.82 s and follow-up p95 was 0.38 s. The shuffled review of historical Czech customer replies found 7/20 ready to send for Qwen3.6 thinking off and 5/20 each for Qwen4 off and low. [One- and five-agent evidence](../eval-outputs/published/czech-agents/comparison.md) · [Unloaded quality](qwen-followup.md)

The [December 7 hand-in](https://github.com/westfood/single-gpu-llm-eval/blob/5a7d89d385577448b136eed714cde2e3f94cdfb3/reports/report.pdf) documents Qwen2.5-1.5B on the supplied workloads. The [35B measurements](hybrid/comparison.md) cover independent Czech histories and tool use. The [approach comparison](pdf/l40s-approach-comparison.pdf) and [all 44 approach reports](pdf/l40s-all-approach-reports.pdf) cover the wider evaluation.

The [matched deployment decision and Czech reply grades](../eval-outputs/published/czech-agents/matched-selection.md), [35B suite breakdown and Czech review](qwen-35b-test-suite.md), [per-context decisions](../eval-outputs/published/czech-agents/comparison.md#decision-by-starting-context), and [gateway pilot](security-bonus-research.md#measured-cpu-pilot) contain the latest replayed and measured evidence. The [runbook](../openspec/changes/evaluate-hybrid-moe-on-l40s/runbook.md) gives the commands for the scheduled comparison.

[Assignment trade-offs, evidence and open comparisons](assignment-tradeoffs.md)

## What the capacity figures mean

| Workload | Result in the 9 December 2026 snapshot |
| --- | --- |
| Supplied assignment replay | Qwen2.5-1.5B BF16 with prefix caching served 20 agents at 1.50 s p95 time to first output and 36.4 output tokens/s for the slowest user. All 20 sessions recalled the requested value. |
| Independent Czech histories and six-step jobs | At 20 agents, both Qwen3.6-35B cache configurations passed the timing targets at 1,536 starting tokens per agent for cold starts and 16,000 for follow-ups. With BF16 cache, 47/60 whole jobs were correct at 1,536 tokens and 50/60 at 16,000. With 20 agents opening at exactly 1,536 tokens each, BF16 scored 96.13% across the five suites, including 48/50 Czech and 48/50 tools. At 16,000 tokens BF16 scored 95.19%, with 48/50 Czech and 47/50 tools. For 20 agents alone, warm p95 was 0.83 s and cold p95 was 19.46 s. During concurrent scoring, warm p95 rose to 3.61 s and the slowest warm user received 9.88 tokens/s. The later replay of collected evidence shows FP8 five-suite means of 95.33% at 1,536 tokens and 96.41% at 16,000. [Recomputed comparison](../eval-outputs/published/czech-agents/comparison.md) |
| Qwen4 comparison | Reasoning off scored 94.43% with 20 agents opening at 498 tokens. Its four independently verified timing tiers all missed the combined targets. Low reasoning has three verified repeats at 1,536, 2,048 and 4,096 tokens. Three cold streams timed out in its first 16,000-token burst. Tier-matched quality remains open. |
| Dense model finalists | All four completed the same 20-agent tests. Only 1.5B BF16 met both timing targets (1.91 s worst-burst p95, 30.95 tokens/s slowest user). 14B AWQ had the highest loaded quality at 93.50%. 3B BF16 met the timing targets through 10 agents. Each configuration completed 0/60 whole six-step jobs at 20 agents. |

## Reports by question

| Question | Report |
| --- | --- |
| What did the earlier delivery cover? | [Assignment report](report.pdf) · [HTML version](report.html) · [Requirement validation](assignment-validation.md) · [Five-minute review notes](review.md) |
| How much VRAM do the two 35B deployments need for one user or twenty? | [Weight, cache, overhead and reserve calculations](qwen-35b-vram.md) |
| How do context, concurrency and KV cache change what users experience? What do the tests measure? | [Static visual guide](pdf/l40s-serving-and-tests.pdf) · [Serving diagrams in HTML](visuals/l40s-serving.html) · [Test diagrams in HTML](visuals/serving-tests.html) |
| How did the 14B FP8 reference handle chat and 10 or 20 agents? | [Timing and loaded quality report](pdf/qwen-14b-fp8-reference.pdf) · [Raw measurements and reproduction](../eval-outputs/published/assignment/qwen-14b-fp8-reference/) |
| How do the smaller Qwen baseline and 14B checkpoint compare? | [Checkpoint comparison](model-comparison.md) |
| Which models write usable Czech client replies? | [Five-model comparison](czech-comparison/comparison.md) · [Method](czech-comparison/method.md) · [Blind review](czech-comparison/blind-review.md) · [Replies with reviewer notes](czech-comparison/reviewed-replies.md) |
| Does giving Qwen3.6 more reasoning tokens improve Czech replies or agent jobs? | [Measured reasoning budgets at one and five users](../eval-outputs/published/czech-agents/35b-reasoning-budget/) |
| How do serving settings and precision affect latency and quality? | [Inference tuning](inference-tuning.md) · [Quantization comparison](precision-followup.md) · [NVIDIA AWQ experiments](nvidia-awq.md) |
| How much context can each user actually use? | [Per-user capacity](context-capacity.md) · [Common context tiers](common-context.md) · [Long single-request probes](long-context.md) |
| What happens when 20 agents arrive with independent histories? | [35B hybrid cache comparison](hybrid/comparison.md) · [Dense deployment experiments](frontier/frontier-report.md) |
| Does Qwen4 reasoning help whole jobs finish correctly? | [Qwen follow-up with timings and scores](qwen-followup.md) · [Reasoning off](pdf/approach-reports/qwen4-off.pdf) · [Low reasoning](pdf/approach-reports/qwen4-low.pdf) |

The [individual PDF directory](pdf/approach-reports/) contains 44 approach reports and nine review sections. The [downloadable ZIP](pdf/l40s-individual-approach-reports.zip) bundles the individual approach reports, comparison and offline replay register. Machine-readable result summaries accompany the detailed Markdown reports.
