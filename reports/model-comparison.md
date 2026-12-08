# Model comparison on one NVIDIA L40S

Complete run.

## Measured capacity

Targets are p95 first-token latency ≤ 2 seconds and ≥ 15 output tokens/s for the slowest user. Each timing row uses the six-step agent workload. Recall is measured on its final step. A capped response remains visible even when the session retrieved the expected value.

| Checkpoint | Serving profile | Sessions | p95 (s) | Slowest (tok/s) | Total (tok/s) | Capped / requests | Errors | Recall | Timing |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1.5b-bf16 | baseline | 1 | 0.76 | 146.65 | 122.02 | 5 / 6 | 0 | 1 / 1 | pass |
| 1.5b-bf16 | baseline | 5 | 0.78 | 65.50 | 212.00 | 5 / 30 | 0 | 5 / 5 | pass |
| 1.5b-bf16 | baseline | 10 | 1.50 | 35.63 | 262.11 | 10 / 60 | 0 | 10 / 10 | pass |
| 1.5b-bf16 | baseline | 20 | 1.87 | 17.84 | 261.31 | 9 / 120 | 0 | 20 / 20 | pass |
| 1.5b-bf16 | prefix | 1 | 0.21 | 148.32 | 140.02 | 5 / 6 | 0 | 1 / 1 | pass |
| 1.5b-bf16 | prefix | 5 | 0.46 | 94.26 | 289.92 | 5 / 30 | 0 | 5 / 5 | pass |
| 1.5b-bf16 | prefix | 10 | 0.74 | 65.53 | 453.55 | 15 / 60 | 0 | 10 / 10 | pass |
| 1.5b-bf16 | prefix | 20 | 1.40 | 33.96 | 521.15 | 10 / 120 | 0 | 20 / 20 | pass |
| 14b-awq | baseline | 1 | 5.23 | 54.48 | 12.79 | 0 / 6 | 0 | 1 / 1 | fail |
| 14b-awq | baseline | 5 | 5.47 | 5.07 | 18.86 | 0 / 30 | 0 | 5 / 5 | fail |
| 14b-awq | baseline | 10 | 49.70 | 1.67 | 11.86 | 0 / 60 | 0 | 10 / 10 | fail |
| 14b-awq | baseline | 20 | 188.81 | 1.23 | 10.64 | 0 / 120 | 0 | 20 / 20 | fail |
| 14b-awq | prefix | 1 | 1.25 | 54.17 | 29.46 | 0 / 6 | 0 | 1 / 1 | pass |
| 14b-awq | prefix | 5 | 3.75 | 12.91 | 51.43 | 0 / 30 | 0 | 5 / 5 | fail |
| 14b-awq | prefix | 10 | 14.91 | 3.57 | 27.96 | 0 / 60 | 0 | 10 / 10 | fail |
| 14b-awq | prefix | 20 | 51.20 | 2.51 | 27.95 | 8 / 120 | 0 | 20 / 20 | fail |
| 14b-bf16 | baseline | 1 | 5.58 | 22.80 | 13.24 | 0 / 6 | 0 | 1 / 1 | fail |

## Resource pressure at twenty sessions

Each row summarizes one-second samples. Preemptions are the change in the engine counter from first to last sample.

| Checkpoint | Serving profile | Peak GPU (%) | Peak KV (%) | Max queued | Preemptions |
| --- | --- | ---: | ---: | ---: | ---: |
| 1.5b-bf16 | baseline | 100.00 | 23.63 | 11.00 | 0.00 |
| 1.5b-bf16 | prefix | 100.00 | 20.74 | 10.00 | 0.00 |
| 14b-awq | baseline | 100.00 | 99.58 | 16.00 | 226.00 |
| 14b-awq | prefix | 100.00 | 98.62 | 17.00 | 59.00 |

## Boundary repetitions with prefix caching

| Checkpoint | Sessions | Run | p95 (s) | Slowest (tok/s) | Capped / requests | Timing and workload |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1.5b-bf16 | 20 | 1 | 1.40 | 33.96 | 10 / 120 | pass |
| 1.5b-bf16 | 20 | 2 | 1.42 | 39.07 | 25 / 120 | pass |
| 1.5b-bf16 | 20 | 3 | 1.42 | 41.72 | 29 / 120 | pass |
| 14b-awq | 1 | 1 | 1.25 | 54.17 | 0 / 6 | pass |
| 14b-awq | 1 | 2 | 1.26 | 53.59 | 0 / 6 | pass |
| 14b-awq | 1 | 3 | 1.26 | 54.19 | 0 / 6 | pass |
| 14b-awq | 5 | 1 | 3.75 | 12.91 | 0 / 30 | fail |
| 14b-awq | 5 | 2 | 3.85 | 12.59 | 0 / 30 | fail |
| 14b-awq | 5 | 3 | 3.83 | 12.48 | 0 / 30 | fail |

## Quality on the supplied offline suites

Each entry reports mean scores in percent. Precision-control runs use one scorer worker and disabled prefix caching. The 1.5B BF16 reference uses the original three saved runs. Quality passes when the five-suite mean drops by at most 4 percentage points and each suite drops by at most 10 points relative to that reference.

| Checkpoint / load | Runs | Math | Instructions | Tool calls | Recall | Czech | Mean | Quality passes | API errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.5b-bf16 | 3 | 69.00 | 53.10 | 90.00 | 100.00 | 50.00 | 72.42 | 3/3 | 0 |
| 14b-awq | 3 | 92.00 | 84.14 | 94.00 | 100.00 | 96.00 | 93.23 | 3/3 | 0 |
| 14b-bf16 | 3 | 97.00 | 82.07 | 96.00 | 100.00 | 88.00 | 92.61 | 3/3 | 0 |
| 1.5b-awq | 3 | 64.00 | 47.59 | 84.00 | 100.00 | 36.00 | 66.32 | 0/3 | 0 |
| 14b-awq-prefix-unloaded | 1 | 94.00 | 82.76 | 94.00 | 100.00 | 94.00 | 92.95 | 1/1 | 0 |
| 14b-awq-prefix-loaded20 | 1 | 92.00 | 84.14 | 94.00 | 100.00 | 94.00 | 92.83 | 1/1 | 0 |

**1.5b-bf16 to 14b-awq.** bfcl: +5 and −3, +5 and −3, +5 and −3 / cs: +24 and −1, +24 and −1, +24 and −1 matched items by repeat.

**14b-bf16 to 14b-awq.** bfcl: +1 and −2, +1 and −2, +1 and −2 / cs: +5 and −1, +5 and −1, +5 and −1 matched items by repeat.

**1.5b-bf16 to 1.5b-awq.** bfcl: +0 and −3, +0 and −3, +0 and −3 / cs: +4 and −11, +4 and −11, +4 and −11 matched items by repeat.

### Effect of 4-bit quantization at 1.5B

Each difference is AWQ minus BF16 in percentage points. The ranges show the minimum and maximum across the available repeats using fixed inputs and seed.

| Suite | BF16 range (%) | AWQ range (%) | Mean change (pp) |
| --- | ---: | ---: | ---: |
| gsm8k | 69.00–69.00 | 64.00–64.00 | -5.00 |
| ifeval | 53.10–53.10 | 47.59–47.59 | -5.51 |
| bfcl | 90.00–90.00 | 84.00–84.00 | -6.00 |
| needle | 100.00–100.00 | 100.00–100.00 | +0.00 |
| cs | 50.00–50.00 | 36.00–36.00 | -14.00 |

The five-suite mean changed by -6.10 percentage points.

### Effect of 4-bit quantization at 14B

Each difference is AWQ minus BF16 in percentage points. The ranges show the minimum and maximum across the available repeats using fixed inputs and seed.

| Suite | BF16 range (%) | AWQ range (%) | Mean change (pp) |
| --- | ---: | ---: | ---: |
| gsm8k | 97.00–97.00 | 92.00–92.00 | -5.00 |
| ifeval | 82.07–82.07 | 84.14–84.14 | +2.07 |
| bfcl | 96.00–96.00 | 94.00–94.00 | -2.00 |
| needle | 100.00–100.00 | 100.00–100.00 | +0.00 |
| cs | 88.00–88.00 | 96.00–96.00 | +8.00 |

The five-suite mean changed by +0.61 percentage points.

All 20 agent sessions were active for 99.985% of the 775.5-minute loaded scorer window.
