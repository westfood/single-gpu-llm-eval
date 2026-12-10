# Context per agent on one L40S

Highest verified 20-agent starting context: **4,608 input tokens each** on 1.5b-bf16, with 400 output tokens reserved per request.

Cold start: 4,608 starting input tokens per agent on 1.5b-bf16 passed this phase and its concurrent quality gate.

Warm follow-up: 16,000 starting input tokens per agent on 1.5b-bf16, 35b-bf16kv, 35b-fp8 passed this phase and its concurrent quality gate.

The highest qualifying loaded mean was 96.13% on 35b-bf16kv at 1,536 tokens. The fastest qualifying point delivered 35.15 correct tasks/minute on 35b-bf16kv at 1,536.

The highest offered concurrency with every task correct and uncapped across three repeats was 5 on 35b-bf16kv at 16,000 starting tokens.

## Decision by starting context

| Input per agent | Best loaded quality at 20 within both speed targets | Fastest at 20 passing loaded quality (correct jobs/min) | Highest tested load with every job correct and uncapped |
|---:|---|---|---|
| 1,024 | No verified qualifier | No verified qualifier | No verified qualifier |
| 1,536 | 35b-bf16kv (96.13%) | 35b-bf16kv (35.15) | No verified qualifier |
| 1,792 | No verified qualifier | No verified qualifier | No verified qualifier |
| 2,048 | No verified qualifier | No verified qualifier | No verified qualifier |
| 4,096 | No verified qualifier | No verified qualifier | No verified qualifier |
| 4,608 | 1.5b-bf16 (72.48%) | 1.5b-bf16 (0.00) | No verified qualifier |
| 4,864 | No verified qualifier | No verified qualifier | No verified qualifier |
| 5,120 | No verified qualifier | No verified qualifier | No verified qualifier |
| 6,144 | No verified qualifier | No verified qualifier | No verified qualifier |
| 8,192 | No verified qualifier | No verified qualifier | 1 (35b-bf16kv) |
| 16,000 | No verified qualifier | 35b-bf16kv (19.95) | 5 (35b-bf16kv) |
| 26,000 | No verified qualifier | No verified qualifier | 1 (35b-bf16kv) |

The first call submits an independently seeded Czech archive sized with the native chat template. Its API usage must equal the tier exactly. Five linked log lookups and a ticket lookup follow. History grows through the remaining eleven requests. Each repetition isolates the cold start using the engine’s cache reset or a fresh cache salt. All figures below are measured on the L40S.

| Model and cache | Input per agent | Agents | Repeats | Cold p95 s | Follow-up p95 s | Cold slowest tok/s | Follow-up slowest tok/s | Correct / tasks | Correct uncapped | Correct/min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1.5b-bf16 | 4,096 | 20 | 3 | 1.65 | 0.25 | 62.05 | 86.70 | 0/60 | 0 | 0.00 |
| 1.5b-bf16 | 4,608 | 20 | 3 | 1.94 | 0.27 | 71.14 | 80.32 | 0/60 | 0 | 0.00 |
| 1.5b-bf16 | 4,864 | 20 | 3 | 2.06 | 0.26 | 48.93 | 80.82 | 0/60 | 0 | 0.00 |
| 1.5b-bf16 | 5,120 | 20 | 3 | 2.18 | 0.27 | 60.34 | 77.70 | 0/60 | 0 | 0.00 |
| 1.5b-bf16 | 6,144 | 20 | 3 | 2.45 | 0.27 | 11.23 | 73.90 | 0/60 | 0 | 0.00 |
| 1.5b-bf16 | 8,192 | 10 | 3 | 1.91 | 0.21 | 83.58 | 96.03 | 0/30 | 0 | 0.00 |
| 1.5b-bf16 | 8,192 | 20 | 3 | 3.74 | 0.34 | 15.97 | 63.72 | 0/60 | 0 | 0.00 |
| 1.5b-bf16 | 16,000 | 1 | 3 | 0.52 | 0.16 | 438.15 | 147.87 | 0/3 | 0 | 0.00 |
| 1.5b-bf16 | 16,000 | 5 | 3 | 2.24 | 0.22 | 135.43 | 98.99 | 0/15 | 0 | 0.00 |
| 1.5b-bf16 | 16,000 | 10 | 3 | 4.37 | 0.32 | 15.14 | 70.95 | 0/30 | 0 | 0.00 |
| 1.5b-bf16 | 16,000 | 20 | 3 | 9.00 | 0.57 | 4.76 | 43.50 | 0/60 | 0 | 0.00 |
| 1.5b-bf16 | 26,000 | 1 | 3 | 0.81 | 0.19 | 140.17 | 137.94 | 0/3 | 0 | 0.00 |
| 1.5b-bf16 | 26,000 | 5 | 3 | 4.08 | 0.28 | 4.28 | 81.71 | 0/15 | 0 | 0.00 |
| 1.5b-bf16 | 26,000 | 10 | 3 | 8.28 | 0.40 | 3.88 | 54.22 | 0/30 | 0 | 0.00 |
| 1.5b-bf16 | 26,000 | 20 | 3 | 16.38 | 2.07 | 3.62 | 30.15 | 0/60 | 0 | 0.00 |
| 35b-bf16kv | 1,024 | 20 | 3 | 1.21 | 1.27 | 67.42 | 24.92 | 48/60 | 48 | 38.02 |
| 35b-bf16kv | 1,536 | 20 | 3 | 1.95 | 0.72 | 65.09 | 24.28 | 47/60 | 47 | 35.15 |
| 35b-bf16kv | 1,792 | 20 | 3 | 2.04 | 0.77 | 52.81 | 25.79 | 51/60 | 51 | 39.38 |
| 35b-bf16kv | 2,048 | 20 | 3 | 2.27 | 1.05 | 52.29 | 24.41 | 42/60 | 42 | 30.85 |
| 35b-bf16kv | 4,096 | 20 | 3 | 4.49 | 0.76 | 11.55 | 24.00 | 52/60 | 52 | 35.09 |
| 35b-bf16kv | 8,192 | 1 | 3 | 0.53 | 0.17 | 138.52 | 120.88 | 3/3 | 3 | 9.20 |
| 35b-bf16kv | 8,192 | 5 | 3 | 2.34 | 0.40 | 81.61 | 53.73 | 12/15 | 12 | 16.35 |
| 35b-bf16kv | 8,192 | 10 | 3 | 4.64 | 0.44 | 18.15 | 35.51 | 27/30 | 27 | 23.26 |
| 35b-bf16kv | 8,192 | 20 | 3 | 9.33 | 0.68 | 3.21 | 23.01 | 46/60 | 46 | 24.87 |
| 35b-bf16kv | 16,000 | 1 | 3 | 1.07 | 0.24 | 135.18 | 116.20 | 2/3 | 2 | 5.00 |
| 35b-bf16kv | 16,000 | 5 | 3 | 4.82 | 0.38 | 52.03 | 53.20 | 15/15 | 15 | 16.90 |
| 35b-bf16kv | 16,000 | 10 | 3 | 9.57 | 0.51 | 3.99 | 33.76 | 28/30 | 28 | 19.11 |
| 35b-bf16kv | 16,000 | 20 | 3 | 19.46 | 0.83 | 2.69 | 19.90 | 50/60 | 50 | 19.95 |
| 35b-bf16kv | 26,000 | 1 | 3 | 1.74 | 0.28 | 130.59 | 114.32 | 3/3 | 3 | 7.01 |
| 35b-bf16kv | 26,000 | 5 | 3 | 8.34 | 0.46 | 7.06 | 47.85 | 14/15 | 14 | 12.03 |
| 35b-bf16kv | 26,000 | 10 | 3 | 16.94 | 0.70 | 2.51 | 28.84 | 29/30 | 29 | 14.54 |
| 35b-bf16kv | 26,000 | 20 | 3 | 36.09 | 20.42 | 2.44 | 2.17 | 55/60 | 55 | 2.68 |
| 35b-fp8 | 1,024 | 20 | 3 | 1.22 | 1.23 | 70.41 | 19.58 | 45/60 | 45 | 29.83 |
| 35b-fp8 | 1,536 | 20 | 3 | 1.72 | 1.25 | 66.47 | 19.47 | 42/60 | 42 | 24.93 |
| 35b-fp8 | 1,792 | 20 | 3 | 2.00 | 1.69 | 55.32 | 21.77 | 45/60 | 45 | 29.95 |
| 35b-fp8 | 2,048 | 20 | 3 | 2.24 | 1.49 | 53.53 | 19.88 | 42/60 | 42 | 26.85 |
| 35b-fp8 | 4,096 | 20 | 3 | 4.51 | 0.93 | 9.62 | 19.97 | 48/60 | 48 | 27.80 |
| 35b-fp8 | 8,192 | 1 | 3 | 0.53 | 0.23 | 140.61 | 121.44 | 3/3 | 3 | 8.08 |
| 35b-fp8 | 8,192 | 5 | 3 | 2.39 | 0.60 | 83.32 | 51.20 | 13/15 | 13 | 17.02 |
| 35b-fp8 | 8,192 | 10 | 3 | 4.72 | 0.76 | 12.50 | 30.79 | 19/30 | 19 | 14.79 |
| 35b-fp8 | 8,192 | 20 | 3 | 9.82 | 0.85 | 3.50 | 18.53 | 44/60 | 44 | 20.89 |
| 35b-fp8 | 16,000 | 1 | 3 | 1.07 | 0.26 | 137.34 | 119.82 | 3/3 | 3 | 7.39 |
| 35b-fp8 | 16,000 | 5 | 3 | 5.01 | 0.58 | 34.64 | 45.50 | 15/15 | 15 | 15.22 |
| 35b-fp8 | 16,000 | 10 | 3 | 10.06 | 0.84 | 3.49 | 26.44 | 24/30 | 24 | 14.08 |
| 35b-fp8 | 16,000 | 20 | 3 | 21.18 | 1.63 | 2.66 | 15.58 | 53/60 | 53 | 17.76 |
| 35b-fp8 | 26,000 | 1 | 3 | 1.86 | 0.31 | 136.05 | 118.69 | 3/3 | 3 | 6.70 |
| 35b-fp8 | 26,000 | 5 | 3 | 9.01 | 0.82 | 5.04 | 43.68 | 14/15 | 14 | 11.14 |
| 35b-fp8 | 26,000 | 10 | 3 | 18.62 | 1.18 | 2.62 | 23.49 | 27/30 | 27 | 12.15 |
| 35b-fp8 | 26,000 | 20 | 3 | 37.34 | 4.14 | 2.52 | 13.56 | 56/60 | 56 | 14.11 |

Timing takes the worst p95 and the lowest per-user rate across repeats. A dash means the stream did not expose a measurable decode interval for every user. Qualification requires three complete repeats, p95 ≤2.0 s and ≥15 tokens/s per user in both phases, and the concurrent quality gate at that tier.

## Quality under 20-agent load

Context is the opening token count from the traffic API records. Earlier runs requested at 1,536 and 16,000 tokens used 597-token openings; their scores cannot qualify the requested tiers.

| Deployment | Context | Math | Instructions | Tools | Retrieval | Czech | Mean | Gate |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1.5b-bf16 | 16000 | 73.00 | 51.72 | 90.00 | 100.00 | 50.00 | 72.94 | pass |
| 1.5b-bf16 | 4608 | 72.00 | 52.41 | 90.00 | 100.00 | 48.00 | 72.48 | pass |
| 35b-bf16kv | 1536 | 99.00 | 89.66 | 96.00 | 100.00 | 96.00 | 96.13 | pass |
| 35b-bf16kv | 16000 | 97.00 | 88.97 | 94.00 | 100.00 | 96.00 | 95.19 | pass |
| 35b-fp8 | 1536 | 97.00 | 89.66 | 94.00 | 100.00 | 96.00 | 95.33 | pass |
| 35b-fp8 | 16000 | 97.00 | 91.03 | 96.00 | 100.00 | 98.00 | 96.41 | pass |

## Device allocation

| Deployment | Loaded model GiB | Cache budget GiB | Attention block tokens | State page bytes | Recurrent SSM dtype |
|---|---:|---:|---:|---:|---|
| 1.5b-bf16 | 2.8876 | 35.66 | 16 | None | auto |
| 35b-bf16kv | 22.03 | 15.99 | 1056 | 2162688 | float32 |
| 35b-fp8 | 22.03 | 15.99 | 2096 | None | float32 |

The checkpoint recipe applies symmetric four-bit AWQ to routed expert linear weights with groups of 32. It excludes the attention layers, shared experts, routing gates, embeddings and output head. Startup metrics record the recurrent state independently of the attention-cache precision. The checkpoint recipe does not identify a calibration dataset.

## Cache and queue at 20 agents

| Deployment | Start tokens | Repeats | Prefix tokens reused | Mean queue s | Mean prefill s | Preemptions |
|---|---:|---:|---:|---:|---:|---:|
| 1.5b-bf16 | 4,096 | 3 | 91.51% | 0.04 | 0.04 | 0 |
| 1.5b-bf16 | 4,608 | 3 | 91.43% | 0.05 | 0.04 | 0 |
| 1.5b-bf16 | 4,864 | 3 | 91.63% | 0.05 | 0.04 | 0 |
| 1.5b-bf16 | 5,120 | 3 | 91.49% | 0.06 | 0.04 | 0 |
| 1.5b-bf16 | 6,144 | 3 | 91.52% | 0.08 | 0.04 | 0 |
| 1.5b-bf16 | 8,192 | 3 | 91.57% | 0.11 | 0.05 | 0 |
| 1.5b-bf16 | 16,000 | 3 | 91.60% | 0.36 | 0.09 | 0 |
| 1.5b-bf16 | 26,000 | 3 | 91.59% | 0.86 | 0.16 | 0 |
| 35b-bf16kv | 1,024 | 3 | 64.15% | 0.02 | 0.26 | 0 |
| 35b-bf16kv | 1,536 | 3 | 67.50% | 0.02 | 0.25 | 0 |
| 35b-bf16kv | 1,792 | 3 | 75.73% | 0.03 | 0.25 | 0 |
| 35b-bf16kv | 2,048 | 3 | 72.29% | 0.04 | 0.28 | 0 |
| 35b-bf16kv | 4,096 | 3 | 78.73% | 0.12 | 0.27 | 0 |
| 35b-bf16kv | 8,192 | 3 | 80.90% | 0.29 | 0.28 | 0 |
| 35b-bf16kv | 16,000 | 3 | 77.39% | 0.72 | 0.36 | 0 |
| 35b-bf16kv | 26,000 | 3 | 1.16% | 9.27 | 3.02 | 0 |
| 35b-fp8 | 1,024 | 3 | 42.76% | 0.02 | 0.29 | 0 |
| 35b-fp8 | 1,536 | 3 | 46.92% | 0.04 | 0.29 | 0 |
| 35b-fp8 | 1,792 | 3 | 61.79% | 0.07 | 0.29 | 0 |
| 35b-fp8 | 2,048 | 3 | 59.32% | 0.06 | 0.30 | 0 |
| 35b-fp8 | 4,096 | 3 | 70.15% | 0.13 | 0.29 | 0 |
| 35b-fp8 | 8,192 | 3 | 75.45% | 0.29 | 0.32 | 0 |
| 35b-fp8 | 16,000 | 3 | 73.03% | 0.81 | 0.45 | 0 |
| 35b-fp8 | 26,000 | 3 | 67.77% | 1.92 | 0.57 | 0 |

The FP8 launch requested calculated E4M3 scales. vLLM disabled runtime calibration for this recurrent architecture and used its default scale of 1.0. The FP8 quality rows correspond to that effective setting.

## Timing while the scorer shares the GPU

These rows use agent requests submitted and finished inside the official scoring interval. The scorer adds one concurrent client to the 20 renewing agent slots.

| Deployment | Start tokens | Cold p95 s | Follow-up p95 s | Follow-up slowest tok/s | Correct / tasks across offered load |
|---|---:|---:|---:|---:|---:|
| 1.5b-bf16 | 16000 | 0.51 | 0.49 | 41.39 | 0/1301 |
| 1.5b-bf16 | 4608 | 0.26 | 0.25 | 77.67 | 0/1113 |
| 35b-bf16kv | 1536 | 0.76 | 0.64 | 22.91 | 2030/2737 |
| 35b-bf16kv | 16000 | 4.71 | 3.61 | 9.88 | 2301/2520 |
| 35b-fp8 | 1536 | 0.91 | 0.86 | 18.65 | 1933/2723 |
| 35b-fp8 | 16000 | 3.42 | 1.80 | 11.48 | 2210/2488 |

The 35B same-size BF16 weight reference exceeds device memory. Its isolated four-bit quality loss remains unknown. Raw per-request replies, task checks, GPU samples, launch logs and scorer records are in the associated runs directory.
