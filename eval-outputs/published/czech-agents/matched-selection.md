# Which deployment should serve Czech customers?

**Use Qwen3.6-35B-A3B AWQ with BF16 KV and direct answers for the assignment measurements. Advance Qwen3.8-27B FP8 with low reasoning as the smaller capacity challenger.** The 27B FP8 gave the most send-ready Czech replies. Its measured single-customer p95 wait of 17.72 seconds and 0/36 correct agent jobs make it a poor interactive default. With five independent 16K histories, Qwen3.6 completed 15/15 jobs, with worst cold p95 of 4.82 s and follow-up p95 of 0.38 s. The cold result meets the user's five-second preference and exceeds the assignment's two-second target. [Five-agent reference](comparison.md#decision-by-starting-context) · [27B precision comparison](27b-weight-precision.md)

## Czech client replies

Each configuration received the same 20 prompts with temperature zero, seed 42 and 400 total generated tokens. One AI reviewer scored facts, requested action and format, and Czech wording from 0 to 2 each. A send-ready reply earned 2 on all three. Case-level model labels were withheld until grading was locked. Identical replies for the same case retained earlier grades. The reviewer knew earlier aggregate results. These are judgments on 20 scenarios. The earlier direct-answer deployment supplies the Qwen3.6 reference. Latency is nearest-rank p95 among replies with visible text. The visible count gives its denominator.

| Deployment | Send-ready / 20 | Visible / 20 | Hit token cap / 20 | First visible p95 | Cases gained / lost vs 35B direct |
| --- | ---: | ---: | ---: | ---: | --- |
| Qwen3.6-35B AWQ direct | 7 | 20 | 0 | 0.08 s | Reference |
| Qwen3.6-35B AWQ thinking | 0 | 4 | 19 | 3.17 s | None / 01, 03, 04, 08, 10, 11, 12 |
| Qwen4-35B Q4 off | 8 | 20 | 3 | 0.05 s | 17, 18 / 08 |
| Qwen4-35B Q4 low | 6 | 20 | 7 | 2.08 s | 14 / 01, 08 |
| Qwen3.8-27B AWQ low | 9 | 19 | 4 | 7.73 s | 06, 13, 14, 16, 17 / 03, 08, 10 |
| Qwen3.8-27B FP8 low | 11 | 20 | 5 | 17.72 s | 06, 14, 16, 17, 18 / 03 |
| Qwen3-30B-A3B AWQ thinking | 1 | 1 | 19 | 1.43 s | None / 01, 03, 04, 08, 10, 11 |

FP8 improved four net cases over the 35B direct reference. Its gains included appointment scheduling, correcting a repair estimate and password-reset guidance. INT4 delivered its first visible text sooner than FP8 and passed one whole agent job out of 36. We advanced FP8 on customer quality. Its weights left 8.75 GiB for KV, making the 10/20-user measurement important. [Case grades and hashes](matched-selection.json) · [35B reasoning-budget experiment](35b-reasoning-budget/)

## Time to first reasoning event and first customer-visible text

These are p95 times on the same single-customer prompts using the shared 400-token limit. Each percentile uses only the requests on which that type of event occurred. A first reasoning token can arrive quickly even when a customer never receives an answer. Nearest-rank p95 for a single visible reply is just that one observation.

| Deployment | First reasoning p95 | Reasoning observed | First visible p95 | Visible replies |
| --- | ---: | ---: | ---: | ---: |
| Qwen3.6-35B AWQ direct | Uninstrumented | — | 0.08 s | 20/20 |
| Qwen3.6-35B AWQ thinking | 0.08 s | 20/20 | 3.17 s | 4/20 |
| Qwen4-35B Q4 off | — | 0/20 | 0.05 s | 20/20 |
| Qwen4-35B Q4 low | 0.05 s | 20/20 | 2.08 s | 20/20 |
| Qwen3.8-27B AWQ low | 0.09 s | 20/20 | 7.73 s | 19/20 |
| Qwen3.8-27B FP8 low | 0.13 s | 20/20 | 17.72 s | 20/20 |
| Qwen3-30B-A3B AWQ thinking | 0.04 s | 20/20 | 1.43 s | 1/20 |

[Per-case timing and finish reasons](matched-first-events.json) · [Separate thinking and response budget experiment](35b-reasoning-budget/)

## Qwen4 on the five official suites

Both modes used the same pinned UD-Q4_K_XL checkpoint in llama.cpp. The official scorer used its supplied suite-specific budgets. Offline replay verified scores, counts and fingerprints for both runs.

| Mode | GSM8K | IFEval | Tool calls | Retrieval | Czech | Mean |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Off | 98% | 88.28% | 86% | 100% | 49/50 | 94.06% |
| Low | 98% | 80% | 94% | 100% | 50/50 | 94.40% |

## Qwen4 with fresh and continuing agents

Each row combines three bursts. Times are the worst of the three per-burst p95 values for first visible content or tool arguments. A job had to pass all six steps. All 24 summaries were recomputed from raw events and every opening matched its token target.

| Opening tokens per agent | Agents | Off, correct | Low, correct | Off, cold / follow-up | Low, cold / follow-up |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1,536 | 1 | 0/3 | 3/3 | 0.32 / 0.41 s | 0.89 / 2.18 s |
| 1,536 | 5 | 7/15 | 10/15 | 1.78 / 0.66 s | 10.62 / 3.18 s |
| 16,000 | 1 | 0/3 | 3/3 | 3.36 / 0.13 s | 3.62 / 3.95 s |
| 16,000 | 5 | 10/15 | 12/15 | 20.08 / 3.24 s | 36.63 / 18.42 s |

Qwen4 low completed more agent jobs at every tested point. Its five-agent latency exceeded even the five-second cold preference at both context sizes. Qwen4 off gave the quickest first text on short customer prompts, with one more send-ready reply than Qwen3.6 direct. Neither Qwen4 deployment matched the Qwen3.6 five-user 16K result. These are comparisons of deployable configurations including their different engines. [Qwen4 off raw measurements](qwen4-off/screening-evidence.tar.gz) · [Qwen4 low raw measurements](qwen4-low/screening-evidence.tar.gz)
