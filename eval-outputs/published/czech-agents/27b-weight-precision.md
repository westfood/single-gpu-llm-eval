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

The two launches used different published weight formats. vLLM reported **18.23 GiB** for INT4 model loading and **27.64 GiB** for FP8. Available KV allocation fell from **18.08 to 8.75 GiB**, and the reported cache token capacity fell from 73,696 to 35,280. These are engine allocation figures shared across active requests.

On the 20 Czech customer prompts with 400 output tokens, INT4 returned visible text on 19 and hit the cap on four. FP8 returned visible text on all 20 and hit the cap on five. These counts establish response availability. The blinded review will assess factual correctness, action and Czech wording.

The FP8 timing sweep was still running when the quality results were recorded. The [INT4 screen](27b-awq-low/) gives the completed context trials and end-to-end job checks. The final precision choice also depends on the matched latency, completed jobs and blind review.
