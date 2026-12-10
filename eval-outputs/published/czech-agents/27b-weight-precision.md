# Qwen3.8-27B weight precision on one L40S

Under the same vLLM settings, BF16 KV cache and low reasoning, FP8 weights raised the unloaded five-suite mean **1.37 percentage points** in this pair of runs. Both runs passed offline replay of all 320 case decisions. The score gain is smaller than the assignment’s four-point mean quality tolerance. One score per checkpoint does not establish a repeatable advantage.

| Unloaded official score | AWQ INT4 | FP8 |
| --- | ---: | ---: |
| GSM8K | 98.00% | 98.00% |
| IFEval (individual instructions) | 75.86% | 80.69% |
| Tool calls | 92.00% | 92.00% |
| Long-context retrieval | 100.00% | 100.00% |
| Czech | 49/50 | 50/50 |
| Equal-weight mean | 92.77% | 94.14% |

The first unloaded FP8 reference repeat scored **92.76%**, compared with **94.14%** on its original screen and **92.77%** on the INT4 screen. Only IFEval's suite score changed, from 80.69% to 73.79%. The scorer settings and input fingerprints matched, and offline replay verified the repeat. This 1.38-point within-FP8 swing is as large as the original difference between weight formats. The repeated Czech score was 50/50. Two more unloaded FP8 references and the loaded comparisons are pending. [First FP8 reference repeat](27b-fp8-low/reference-1.json.gz)

The two launches used different published weight formats. vLLM reported **18.23 GiB** for INT4 model loading and **27.64 GiB** for FP8. Available KV allocation fell from **18.08 to 8.75 GiB**, and the reported cache token capacity fell from 73,696 to 35,280. These are engine allocation figures shared across active requests. [Five-user VRAM reconciliation](matched-memory.md)

On the 20 Czech customer prompts with 400 output tokens, INT4 returned visible text on 19 and hit the cap on four. FP8 returned visible text on all 20 and hit the cap on five. These counts establish response availability. The blinded review found 9/20 INT4 replies and 11/20 FP8 replies ready to send.

## Completed latency and job comparison

At five agents with independent 16K inputs, the three cold p95 measurements ranged from **28.84–28.95 s for INT4** and **23.27–23.82 s for FP8**. Follow-ups reversed that ordering: **7.38–7.89 s for INT4** and **30.88–34.85 s for FP8**. Neither configuration passed the assignment timing target at this operating point. FP8 peak cache occupancy reached 78.5%, with zero engine preemptions in all three bursts. These counters alone do not establish that cache pressure caused the follow-up slowdown.

Across both input lengths, both loads and three repeats, INT4 completed 1/36 whole jobs correctly and FP8 completed 0/36. The 50/50 official Czech score is therefore insufficient to choose FP8 for agents. FP8 advances to the higher-load measurement on Czech customer quality. [Matched grades and decision](matched-selection.md) [FP8 raw evidence](27b-fp8-low/screening-evidence.tar.gz) · [INT4 report](27b-awq-low/)
