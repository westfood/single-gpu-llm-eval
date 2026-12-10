# Does a larger token budget help Qwen3.6-35B?

**Use direct answers for this interactive Czech service.** Allowing more output fixed the empty-response problem from the 400-token run. With 1,024 thinking tokens, the single-user review found one more send-ready reply than with thinking off. At five users the ordering reversed. Direct answers passed every agent job and were fastest at both loads.

| Active users | Thinking limit | Send-ready Czech replies | First visible reply p95 | Full reply p95 | Correct six-step jobs | Whole job p95 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Off | 7/20 | 0.08 s | 2.29 s | 5/5 | 5.84 s |
| 1 | 256 | 2/20 | 2.22 s | 7.97 s | 0/5 | 47.02 s |
| 1 | 1,024 | 8/20 | 8.64 s | 9.45 s | 3/5 | 57.48 s |
| 5 | Off | 7/20 | 0.13 s | 3.12 s | 5/5 | 12.06 s |
| 5 | 256 | 5/20 | 3.76 s | 14.13 s | 0/5 | 70.43 s |
| 5 | 1,024 | 5/20 | 13.23 s | 14.24 s | 2/5 | 76.04 s |

All six settings returned visible text for all 20 customer cases. At one user, one customer reply reached the total cap under the 256-token limit. Across all six settings, just three of 360 agent requests reached the cap, all under the 256-token thinking limit. Capping explains little of the remaining end-to-end failures. In the single-user 256-token run, all 30 tool calls passed, but only 14/25 intermediate summaries met the brevity rule and 3/5 final replies passed the JSON check. Some customer-facing answers also contained English drafting notes after the forced reasoning boundary. Latency to the first visible text includes such text even when the response needs editing.

## What the token limits actually did

On one L40S, vLLM 0.19.1 served the pinned Qwen3.6-35B-A3B AWQ checkpoint with BF16 KV and a configured end-of-thinking marker. Two calibration requests emitted the marker after exactly 16 and 64 generated tokens respectively. Both produced visible output. The 64-token probe reached its total 512-token limit, demonstrating that ending the reasoning block does not guarantee a short finished answer. We counted token IDs up to the boundary and reconciled stream counts with reported usage.

All three practical settings used 2,048 total tokens per request. At one user, the median generated reasoning-token counts were 0, 256 and 664.5 for the three limits. Previously the same model with thinking enabled, a shared 400-token total and no explicit thinking limit returned visible text to just 4/20 customers. [Prior 400-token experiment](../35b-awq-thinking/)

In the separate one-user **8,192-total-token probe** without a thinking cap, all four predetermined customer cases finished naturally. They used 378–654 reasoning tokens and 434–735 total tokens. Three of the four replies were judged send-ready, first visible reply p95 was 5.55 s, and the one six-step job passed in 36.42 s. These four cases cover incident communication, a maintenance notice, a revised estimate and unit conversion. They are a diagnostic sample for these workflows.

## Method and replay

The same 20 customer prompts and five agent seeds were used across all practical settings. The five seeded histories were run sequentially at one user and together at five. Each agent job has six tool calls and six replies. The shared opening histories come from the earlier 1,536-token trial. The native thinking and direct-answer templates can change formatted lengths. The model, weights, cache precision, seed 42 and temperature zero were held fixed. One-user settings ran in off/256/1,024 order; five-user settings ran in reverse order. Each setting received fresh cache salts. Customer and agent workloads were measured separately. The official scorer and its suite-specific limits were unchanged.

One AI reviewer scored distinct replies from case-keyed packets with the setting labels omitted, in batches as results arrived. The reviewer knew which experiments were running. Full marks on facts, requested action and format, and Czech wording were required for a send-ready result. Those counts are judgments on 20 prompts. The five jobs per setting were checked automatically. At these sample sizes p95 is sensitive to individual requests, and agent-job p95 is the slowest of the five. No twenty-user conclusion follows from this experiment.

[Summary data](summary.json) · [Per-reply grades](grades.json) · [Measurement archive](measurements.tar.gz) · [Launch and reproduction instructions](../../../../openspec/changes/evaluate-hybrid-moe-on-l40s/runbook.md#supplemental-reasoning-budget-test)

From the repository root, recompute the published summary as follows.

```sh
src=eval-outputs/published/czech-agents/35b-reasoning-budget
out=$(mktemp -d)
tar -xzf "$src/measurements.tar.gz" -C "$out"
python3 scripts/reasoning_budget_report.py "$out" --grades "$src/grades.json" > "$out/summary.json"
diff "$src/summary.json" "$out/summary.json"
```
