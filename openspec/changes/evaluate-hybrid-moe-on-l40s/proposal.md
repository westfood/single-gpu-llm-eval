# Choose one Qwen deployment for Czech clients on one L40S

Choose the model that gives the best usable Czech answers at one and five active sessions. Measure 20 as peak demand. Report the quality and context users give up, or the extra wait they accept, at each load.

[Trade-offs named in the assignment and additional Czech-service decisions](../../../reports/assignment-tradeoffs.md)

## Scheduled comparisons

| Order | Deployment | Decision |
| --- | --- | --- |
| 1 | Qwen2.5-14B FP8 | Finish the existing reference run. |
| 2 | Qwen3.6-35B-A3B AWQ, thinking on | Test the leading hybrid mixture-of-experts model against its measured thinking-off results. |
| 3–4 | Qwen3.8-27B, low reasoning, first AWQ INT4 then FP8 | On the same dense hybrid model and BF16 KV cache, measure what higher weight precision buys. |
| 5 | Qwen3-30B-A3B-Thinking, AWQ | Measure the short-session benefit and long-history cost of sparse experts with full attention. |
| 6 | Qwen4-35B-A3B UD-Q4_K_XL, reasoning off and low | Repeat the one- and five-session comparison with its pinned llama.cpp deployment. |

**Qwen4-35B-A3B is a measured alternative in the final selection.** With reasoning off it passed 50/50 official Czech checks, and one unblinded reviewer judged 6/20 customer replies ready to send. Include the off and low results, regrade the saved replies blind alongside the new candidates, and verify the matched timing at both context tiers. [Qwen4 results](../../../reports/qwen-followup.md)

Run one model at a time. For each scheduled challenger, use the same five official suites, 20 blinded Czech customer replies and six-step agent workload. Repeat one and five sessions three times at 1,536 and 16,000 input tokens, allowing 400 output tokens per agent turn. Report time to the first visible answer for fresh prompts and follow-ups, slowest-user speed and correct completed jobs. Take the strongest smaller configuration to 10 and 20 sessions. Also validate the best 27B format there if it remains competitive at five. Retest a cache-limited point with FP8 KV on fixed weights.

## What decides the winner

Publish one row per deployment, context and load. Show the highest-quality deployment meeting both speed targets at 20, the fastest by correct tasks per minute within the quality limits, and the highest concurrency where every repeated six-step task finishes correctly and uncapped. Show cold and warm results separately. For the Czech service, explain what one or five users gain in usable replies by accepting a lower peak capacity. [Decision checklist](tasks.md#selection-and-hand-in)

Carry forward the 35B BF16/FP8 cache comparison at 8,192, 16,000 and 26,000 input tokens, including the first failed tier and lower loads. Explain each model’s memory budget and distinguish weight precision from cache precision. [Context and cache measurements](../../../eval-outputs/published/czech-agents/comparison.md) · [35B VRAM budgets](../../../reports/qwen-35b-vram.md)

## Assignment acceptance and evidence

**Task 1 — Operate one model.** Reproduce the launch, verify chat and the two-turn ticket tool, and reconcile measured VRAM with weights, cache, runtime and reserve. Name a measured alternative and explain why its quality, speed or memory cost led us to reject it.

**Task 2 — Establish capacity.** On the selected deployment, run single-user Czech chat and 1/5/10/20 growing agent sessions to at least 16K with exact recall. Compare prefix caching, active sequence limit and prefill budget against one baseline. Score the baseline three times, each change once, and the final setup under 20 offered sessions. Report the largest load meeting p95 ≤2 s and ≥15 output tokens/s for every user within the quality limits. Reject a tuning change if the five-suite mean drops by more than 4 percentage points or any suite by more than 10. Show the separate fresh-prompt <5 s service verdict, the bottleneck, the path to 20 and a design for 100.

**Task 3 — Test the gateway.** Configure LiteLLM Proxy. Measure key isolation and rotation, fairness, output and log privacy, and gateway overhead. Run synthetic checks while the supplied security fixtures are unavailable. Identify which results use official fixtures. [Security test plan](../../../reports/security-bonus-research.md)

Deliver the report (at most three pages), reproducible evidence archive, requirement-to-artifact mapping and five-minute defense. [Execution checklist](tasks.md) · [Assignment requirements and quality limits](../../specs/inference-evaluation/spec.md) · [Runbook](runbook.md) · [Assignment evidence index](../../specs/inference-evaluation/deliverables.md)
