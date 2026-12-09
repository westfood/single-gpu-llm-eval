# Czech agent deployment decision on one L40S

A decision requires three repeated 20-session bursts, the same deployment’s concurrent 320-case scorer, and both quality gates. A full table for every completed workload and paired case IDs is in `frontier-results.json`.

## Decision among completed finalists

4 of 4 selected deployments have results from the concurrent scorer and all three 20-agent bursts.

| Question | Measured result |
|---|---|
| Highest loaded mean meeting 20-session speed | 1.5b-bf16 |
| Highest loaded Czech score meeting 20-session speed | 1.5b-bf16 |
| Fastest quality-eligible by positive correct tasks/minute | Undemonstrated |
| Fastest quality-eligible by raw output tokens/s | 1.5b-bf16 |
| Highest repeated all-correct, uncapped concurrency within targets | Undemonstrated |
| Highest repeated all-correct, uncapped concurrency at any speed | Undemonstrated |

## What the original explicit-tool replay establishes

| Agents | Capped replies | Agents with a cap | Agents with six uncapped replies | Final recall |
|---|---|---|---|---|
| 1 | 1 | 1 | 0 | 1 |
| 5 | 7 | 3 | 2 | 5 |
| 10 | 27 | 8 | 2 | 10 |
| 20 | 36 | 15 | 5 | 20 |

These are exact counts of distinct sessions in the original logs. The uncapped count is an upper bound on correct uncapped tasks because the original run supplied the tool calls and checked only final recall.

## Quality available at lower offered concurrency

| Offered | Configuration | Mean under 20-agent scoring | Czech / 50 | Tools / 50 | Worst burst p95 s | Slowest tok/s | Median correct/min | Uncapped correct |
|---|---|---|---|---|---|---|---|---|
| 1 | 14b-awq | 93.50 | 47 | 47 | 1.32 | 53.51 | 0.00 | 0/3 |
| 1 | 3b-bf16 | 79.74 | 24 | 46 | 0.38 | 89.36 | 0.00 | 0/3 |
| 1 | 1.5b-bf16 | 73.08 | 25 | 45 | 0.22 | 152.21 | 0.00 | 0/3 |
| 5 | 3b-bf16 | 79.74 | 24 | 46 | 0.78 | 38.25 | 0.00 | 0/15 |
| 5 | 1.5b-bf16 | 73.08 | 25 | 45 | 0.61 | 87.95 | 0.00 | 0/15 |
| 10 | 3b-bf16 | 79.74 | 24 | 46 | 1.43 | 23.65 | 0.00 | 0/30 |
| 10 | 1.5b-bf16 | 73.08 | 25 | 45 | 0.99 | 58.80 | 0.00 | 0/30 |
| 20 | 1.5b-bf16 | 73.08 | 25 | 45 | 1.91 | 30.95 | 0.00 | 0/60 |

Each displayed load met both speed targets in all three repetitions. Official quality was measured on the same deployment under twenty agents. Task correctness and speed in this table were measured at the indicated load.

| Model | Loaded mean | Czech | Tools | 20-session speed | Worst user tok/s | Correct / 60 | Correct/min | Uncapped levels |
|---|---|---|---|---|---|---|---|---|
| 1.5b-bf16 | 73.08 | 25/50 | 45/50 | True | 30.95 | 0 | 0.00 | [] |
| 7b-int8 | 5.41 | 2/50 | 0/50 | False | 24.59 | 0 | 0.00 | [] |
| 14b-awq | 93.50 | 47/50 | 47/50 | False | 2.38 | 0 | 0.00 | [] |
| 3b-bf16 | 79.74 | 24/50 | 46/50 | False | 12.28 | 0 | 0.00 | [] |

## Official quality

| Deployment / run | Mean % | Math | Instructions | Tools | Retrieval | Czech | Same-size gate |
|---|---|---|---|---|---|---|---|
| references/1.5b-bf16/baseline-1.json | 72.42 | 69/100 | 77/145 | 45/50 | 20/20 | 25/50 | True |
| references/1.5b-bf16/prefix.json | 72.02 | 67/100 | 77/145 | 45/50 | 20/20 | 25/50 | True |
| references/14b-awq/score-1.json | 93.23 | 92/100 | 122/145 | 47/50 | 20/20 | 48/50 | True |
| references/14b-awq/unloaded.json | 92.95 | 94/100 | 120/145 | 47/50 | 20/20 | 47/50 | True |
| references/14b-bf16/score-1.json | 92.61 | 97/100 | 119/145 | 48/50 | 20/20 | 44/50 | True |
| runs/1.5b-bf16/grid-prefix-8192-32-kv16/final/full-quality.json | 73.08 | 73/100 | 76/145 | 45/50 | 20/20 | 25/50 | True |
| runs/1.5b-bf16/grid-prefix-8192-32-kv16/final/unloaded.json | 72.02 | 67/100 | 77/145 | 45/50 | 20/20 | 25/50 | True |
| runs/14b-awq/grid-prefix-8192-32-kv16/final/full-quality.json | 93.50 | 94/100 | 124/145 | 47/50 | 20/20 | 47/50 | True |
| runs/14b-awq/grid-prefix-8192-32-kv16/final/unloaded.json | 92.95 | 94/100 | 120/145 | 47/50 | 20/20 | 47/50 | True |
| runs/3b-awq/score.json | 79.40 | 83/100 | 87/145 | 48/50 | 20/20 | 29/50 | False |
| runs/3b-bf16/grid-prefix-2048-32-kv16/final/full-quality.json | 79.74 | 87/100 | 104/145 | 46/50 | 20/20 | 24/50 | True |
| runs/3b-bf16/grid-prefix-2048-32-kv16/final/unloaded.json | 80.47 | 86/100 | 102/145 | 46/50 | 20/20 | 27/50 | True |
| runs/3b-bf16/ref-1.json | 80.47 | 86/100 | 102/145 | 46/50 | 20/20 | 27/50 | True |
| runs/3b-bf16/score.json | 80.47 | 86/100 | 102/145 | 46/50 | 20/20 | 27/50 | True |
| runs/3b-int8/score.json | 80.39 | 89/100 | 100/145 | 46/50 | 20/20 | 26/50 | True |
| runs/7b-awq/score.json | 87.39 | 93/100 | 113/145 | 49/50 | 20/20 | 34/50 | True |
| runs/7b-bf16/ref-1.json | 87.80 | 91/100 | 116/145 | 47/50 | 20/20 | 37/50 | True |
| runs/7b-bf16/score.json | 88.28 | 90/100 | 118/145 | 48/50 | 20/20 | 37/50 | True |
| runs/7b-int4/score.json | 88.06 | 89/100 | 115/145 | 48/50 | 20/20 | 38/50 | True |
| runs/7b-int8/kv-prefix-8192-32-kv8/final/full-quality.json | 5.41 | 1/100 | 32/145 | 0/50 | 0/20 | 2/50 | False |
| runs/7b-int8/kv-prefix-8192-32-kv8/final/unloaded.json | 6.66 | 1/100 | 41/145 | 0/50 | 0/20 | 2/50 | False |
| runs/7b-int8/score.json | 89.43 | 91/100 | 122/145 | 48/50 | 20/20 | 38/50 | True |
| runs/ctu/ref-1.json | 62.52 | 67/100 | 98/145 | 14/50 | 20/20 | 25/50 | True |
| runs/ctu/score.json | 62.44 | 68/100 | 96/145 | 14/50 | 20/20 | 25/50 | True |

IFEval uses satisfied instructions. The JSON reports prompt-level decisions gained and lost against same-size BF16 repeat one. Quality gates compare with the mean of three repeats. Losses greater than four points overall or ten on any suite fail.

## Six-step traffic

| Run | First p50/p95 s | Slowest tok/s | Task p95 s | Peak input | Correct / offered | Correct uncapped | Correct/min | Raw tok/s | Caps |
|---|---|---|---|---|---|---|---|---|---|
| 1.5b-bf16/admit-prefix-8192-16-kv16/burst20 | 0.75/1.59 | 28.09 | 34.93 | 26773 | 0/20 | 0 | 0.00 | 472.14 | 24 |
| 1.5b-bf16/admit-prefix-8192-8-kv16/burst20 | 2.04/4.38 | 52.22 | 42.55 | 25929 | 0/20 | 0 | 0.00 | 470.08 | 21 |
| 1.5b-bf16/grid-baseline-2048-32-kv16/burst20 | 5.27/13.29 | 22.90 | 120.30 | 26729 | 0/20 | 0 | 0.00 | 161.61 | 23 |
| 1.5b-bf16/grid-baseline-8192-32-kv16/burst20 | 1.93/6.67 | 11.07 | 117.15 | 26773 | 0/20 | 0 | 0.00 | 161.10 | 24 |
| 1.5b-bf16/grid-prefix-2048-32-kv16/burst20 | 0.39/1.64 | 31.77 | 32.91 | 25696 | 0/20 | 0 | 0.00 | 518.38 | 19 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/burst20 | 0.49/1.74 | 32.03 | 32.70 | 25553 | 0/20 | 0 | 0.00 | 576.39 | 18 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/extensions/cap-400-False | 0.44/1.88 | 31.40 | 32.28 | 25696 | 0/20 | 0 | 0.00 | 537.50 | 20 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/extensions/cap-400-True | 0.47/1.85 | 31.22 | 33.59 | 25696 | 0/20 | 0 | 0.00 | 512.10 | 20 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/extensions/cap-800-False | 0.42/1.90 | 39.10 | 38.15 | 26027 | 0/20 | 0 | 0.00 | 679.39 | 18 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/extensions/cap-800-True | 0.50/1.99 | 38.67 | 37.35 | 28751 | 0/20 | 0 | 0.00 | 511.67 | 23 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/extensions/mixed-fcfs | 0.45/1.76 | 32.43 | 37.74 | 26730 | 0/20 | 0 | 0.00 | 502.10 | 26 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/extensions/mixed-priority | 0.43/1.64 | 32.45 | 32.89 | 25605 | 0/20 | 0 | 0.00 | 523.71 | 18 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/loaded | 0.31/0.85 | 25.29 | 70.97 | 26871 | 0/1310 | 0 | 0.00 | 583.22 | 1592 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n1-r1 | 0.14/0.22 | 152.72 | 7.68 | 25404 | 0/1 | 0 | 0.00 | 128.16 | 1 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n10-r1 | 0.25/0.83 | 59.24 | 22.68 | 25696 | 0/10 | 0 | 0.00 | 443.75 | 10 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n20-r1 | 0.47/1.81 | 33.60 | 36.66 | 25623 | 0/20 | 0 | 0.00 | 549.58 | 21 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n5-r1 | 0.20/0.58 | 87.95 | 12.81 | 25547 | 0/5 | 0 | 0.00 | 381.47 | 5 |
| 1.5b-bf16/screen-1 | 0.14/0.22 | 152.95 | 7.58 | 25404 | 0/1 | 0 | 0.00 | 129.76 | 1 |
| 1.5b-bf16/screen-20 | 0.40/1.83 | 32.73 | 36.64 | 26735 | 0/20 | 0 | 0.00 | 481.61 | 22 |
| 1.5b-bf16/screen-5 | 0.21/0.62 | 91.20 | 12.85 | 25547 | 0/5 | 0 | 0.00 | 382.21 | 5 |
| 1.5b-preview-1 | 0.13/0.22 | 151.06 | 7.69 | 25404 | 0/1 | 0 | 0.00 | 127.98 | 1 |
| 14b-awq/grid-baseline-2048-32-kv16/burst20 | 45.06/111.02 | 2.36 | 879.57 | 25255 | 0/20 | 0 | 0.00 | 13.97 | 0 |
| 14b-awq/grid-baseline-8192-32-kv16/burst20 | 39.90/143.29 | 1.46 | 1006.12 | 25378 | 0/20 | 0 | 0.00 | 12.11 | 0 |
| 14b-awq/grid-prefix-2048-32-kv16/burst20 | 37.58/89.81 | 2.65 | 777.01 | 25437 | 0/20 | 0 | 0.00 | 24.50 | 5 |
| 14b-awq/grid-prefix-8192-32-kv16/burst20 | 33.07/75.14 | 2.94 | 750.55 | 25584 | 0/20 | 0 | 0.00 | 26.28 | 8 |
| 14b-awq/grid-prefix-8192-32-kv16/final/loaded | 42.51/62.67 | 1.66 | 897.64 | 25490 | 0/1289 | 0 | 0.00 | 16.14 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n1-r1 | 0.37/1.30 | 53.51 | 17.34 | 25067 | 0/1 | 0 | 0.00 | 35.94 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n10-r1 | 2.78/24.06 | 2.97 | 266.48 | 25420 | 0/10 | 0 | 0.00 | 24.47 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n20-r1 | 29.21/82.06 | 2.38 | 773.46 | 25571 | 0/20 | 0 | 0.00 | 27.36 | 13 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n5-r1 | 1.10/2.42 | 13.78 | 50.60 | 25162 | 0/5 | 0 | 0.00 | 57.35 | 0 |
| 14b-awq/kv-prefix-8192-32-kv16/burst20 | 29.46/78.23 | 2.37 | 670.43 | 25331 | 0/20 | 0 | 0.00 | 18.40 | 0 |
| 14b-awq/kv-prefix-8192-32-kv16/target-10000 | 8.84/32.67 | 2.47 | 344.13 | 16570 | 0/20 | 0 | 0.00 | 30.34 | 0 |
| 14b-awq/kv-prefix-8192-32-kv16/target-16000 | 29.70/78.34 | 2.39 | 671.67 | 25255 | 0/20 | 0 | 0.00 | 17.89 | 0 |
| 14b-awq/kv-prefix-8192-32-kv8/burst20 | 4.05/45.27 | 1.80 | 541.92 | 25452 | 0/20 | 0 | 0.00 | 27.73 | 0 |
| 14b-awq/kv-prefix-8192-32-kv8/target-10000 | 0.77/3.30 | 8.25 | 97.10 | 16915 | 0/20 | 0 | 0.00 | 154.04 | 0 |
| 14b-awq/kv-prefix-8192-32-kv8/target-16000 | 2.72/35.38 | 2.22 | 517.04 | 25508 | 0/20 | 0 | 0.00 | 34.91 | 0 |
| 14b-awq/screen-1 | 0.37/1.30 | 53.01 | 17.73 | 25091 | 0/1 | 0 | 0.00 | 35.99 | 0 |
| 14b-awq/screen-20 | 33.34/77.22 | 2.82 | 783.01 | 25526 | 0/20 | 0 | 0.00 | 27.62 | 10 |
| 14b-awq/screen-5 | 0.95/3.13 | 12.72 | 48.32 | 25097 | 0/5 | 0 | 0.00 | 56.85 | 0 |
| 3b-awq/screen-1 | 0.15/0.38 | 155.91 | 14.80 | 26145 | 0/1 | 0 | 0.00 | 137.44 | 4 |
| 3b-awq/screen-20 | 0.53/2.43 | 13.53 | 47.68 | 25618 | 0/20 | 0 | 0.00 | 253.92 | 2 |
| 3b-awq/screen-5 | 0.29/0.84 | 45.09 | 12.69 | 25099 | 0/5 | 0 | 0.00 | 206.00 | 0 |
| 3b-bf16/grid-baseline-2048-32-kv16/burst20 | 8.17/21.42 | 8.45 | 215.49 | 26428 | 0/20 | 0 | 0.00 | 70.56 | 6 |
| 3b-bf16/grid-baseline-8192-32-kv16/burst20 | 2.82/9.82 | 3.82 | 209.68 | 26571 | 0/20 | 0 | 0.00 | 67.52 | 3 |
| 3b-bf16/grid-prefix-2048-32-kv16/burst20 | 0.66/2.53 | 13.01 | 54.74 | 26685 | 0/20 | 0 | 0.00 | 212.92 | 5 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/loaded | 0.75/1.90 | 10.71 | 86.08 | 26986 | 0/1773 | 0 | 0.00 | 241.49 | 290 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n1-r1 | 0.22/0.37 | 89.50 | 7.42 | 24907 | 0/1 | 0 | 0.00 | 66.88 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n10-r1 | 0.44/1.35 | 24.71 | 31.19 | 25352 | 0/10 | 0 | 0.00 | 219.43 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n20-r1 | 0.71/2.36 | 12.78 | 54.78 | 26685 | 0/20 | 0 | 0.00 | 202.65 | 6 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n5-r1 | 0.32/0.72 | 47.78 | 24.18 | 25557 | 0/5 | 0 | 0.00 | 155.46 | 2 |
| 3b-bf16/grid-prefix-8192-32-kv16/burst20 | 0.58/2.38 | 12.60 | 51.66 | 26855 | 0/20 | 0 | 0.00 | 204.02 | 5 |
| 3b-bf16/screen-1 | 0.22/0.37 | 88.51 | 8.48 | 24979 | 0/1 | 0 | 0.00 | 69.38 | 0 |
| 3b-bf16/screen-20 | 0.58/2.34 | 13.27 | 53.48 | 26428 | 0/20 | 0 | 0.00 | 223.33 | 4 |
| 3b-bf16/screen-5 | 0.30/0.75 | 40.44 | 17.62 | 25243 | 0/5 | 0 | 0.00 | 162.87 | 0 |
| 3b-int8/screen-1 | 0.18/0.40 | 123.93 | 5.61 | 24903 | 0/1 | 0 | 0.00 | 80.55 | 0 |
| 3b-int8/screen-20 | 0.59/2.68 | 12.65 | 56.76 | 26685 | 0/20 | 0 | 0.00 | 212.88 | 5 |
| 3b-int8/screen-5 | 0.29/0.80 | 45.43 | 29.30 | 26759 | 0/5 | 0 | 0.00 | 154.40 | 5 |
| 7b-awq/screen-1 | 0.20/0.66 | 106.49 | 9.66 | 25150 | 0/1 | 0 | 0.00 | 71.86 | 0 |
| 7b-awq/screen-20 | 1.23/6.76 | 7.20 | 86.96 | 25282 | 0/20 | 0 | 0.00 | 151.30 | 0 |
| 7b-awq/screen-5 | 0.51/1.96 | 33.51 | 24.82 | 25395 | 0/5 | 0 | 0.00 | 131.35 | 0 |
| 7b-bf16/screen-1 | 0.39/0.61 | 46.05 | 17.28 | 25117 | 0/1 | 0 | 0.00 | 37.67 | 0 |
| 7b-bf16/screen-20 | 1.73/9.40 | 3.72 | 194.41 | 25615 | 0/20 | 0 | 0.00 | 76.70 | 0 |
| 7b-bf16/screen-5 | 0.57/2.09 | 23.52 | 32.54 | 25292 | 0/5 | 0 | 0.00 | 104.77 | 0 |
| 7b-int4/screen-1 | 0.20/0.64 | 106.40 | 12.24 | 25427 | 0/1 | 0 | 0.00 | 79.73 | 0 |
| 7b-int4/screen-20 | 0.83/4.22 | 8.32 | 92.72 | 25591 | 0/20 | 0 | 0.00 | 172.59 | 0 |
| 7b-int4/screen-5 | 0.51/1.82 | 37.86 | 28.51 | 25601 | 0/5 | 0 | 0.00 | 166.87 | 0 |
| 7b-int8/grid-baseline-2048-32-kv16/burst20 | 24.65/54.74 | 3.63 | 524.80 | 25499 | 0/20 | 0 | 0.00 | 27.50 | 0 |
| 7b-int8/grid-baseline-8192-32-kv16/burst20 | 9.87/32.06 | 1.54 | 537.72 | 25499 | 0/20 | 0 | 0.00 | 26.77 | 0 |
| 7b-int8/grid-prefix-2048-32-kv16/burst20 | 1.40/5.96 | 6.45 | 110.26 | 25482 | 0/20 | 0 | 0.00 | 129.24 | 0 |
| 7b-int8/grid-prefix-8192-32-kv16/burst20 | 1.13/7.25 | 6.50 | 112.25 | 25900 | 0/20 | 0 | 0.00 | 136.66 | 0 |
| 7b-int8/kv-prefix-8192-32-kv16/burst20 | 1.04/5.80 | 7.89 | 92.31 | 25683 | 0/20 | 0 | 0.00 | 159.03 | 0 |
| 7b-int8/kv-prefix-8192-32-kv16/target-10000 | 0.85/3.64 | 11.40 | 57.80 | 16975 | 0/20 | 0 | 0.00 | 220.66 | 0 |
| 7b-int8/kv-prefix-8192-32-kv16/target-16000 | 1.05/6.81 | 8.12 | 92.19 | 25650 | 0/20 | 0 | 0.00 | 157.55 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/burst20 | 0.34/5.11 | 25.71 | 181.57 | 26718 | 0/20 | 0 | 0.00 | 476.48 | 213 |
| 7b-int8/kv-prefix-8192-32-kv8/final/loaded | 0.18/0.91 | 19.81 | 200.42 | 26906 | 0/1131 | 0 | 0.00 | 481.38 | 11484 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n1-r1 | 0.13/0.84 | 82.30 | 50.67 | 25934 | 0/1 | 0 | 0.00 | 75.76 | 9 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n10-r1 | 0.18/2.41 | 40.18 | 116.75 | 26623 | 0/10 | 0 | 0.00 | 344.39 | 96 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n20-r1 | 0.24/4.38 | 24.59 | 177.98 | 26774 | 0/20 | 0 | 0.00 | 452.11 | 195 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n5-r1 | 0.15/1.85 | 58.74 | 80.06 | 26540 | 0/5 | 0 | 0.00 | 222.37 | 43 |
| 7b-int8/kv-prefix-8192-32-kv8/target-10000 | 0.22/3.72 | 30.55 | 122.53 | 17952 | 0/20 | 0 | 0.00 | 548.18 | 149 |
| 7b-int8/kv-prefix-8192-32-kv8/target-16000 | 0.32/5.63 | 25.53 | 178.31 | 26767 | 0/20 | 0 | 0.00 | 471.64 | 206 |
| 7b-int8/screen-1 | 0.27/0.80 | 73.51 | 12.79 | 25117 | 0/1 | 0 | 0.00 | 50.90 | 0 |
| 7b-int8/screen-20 | 1.45/8.84 | 6.31 | 108.85 | 25509 | 0/20 | 0 | 0.00 | 129.93 | 0 |
| 7b-int8/screen-5 | 0.75/2.73 | 25.13 | 31.01 | 25272 | 0/5 | 0 | 0.00 | 109.07 | 0 |
| ctu/screen-1 | 0.41/0.50 | 42.23 | 9.63 | 19326 | 0/1 | 0 | 0.00 | 31.46 | 0 |
| ctu/screen-20 | 1.72/22.41 | 2.03 | 225.23 | 21271 | 0/20 | 0 | 0.00 | 52.41 | 16 |
| ctu/screen-5 | 0.52/1.62 | 16.53 | 31.26 | 19459 | 0/5 | 0 | 0.00 | 63.32 | 1 |

## Interpretation

Each agent performs five two-call log steps and a two-call ticket step. Each call must select the named tool with the required arguments. Each linked log answer must mention the first host and stay within the two-sentence check. The ticket answer must parse as JSON with the ticket, exact returned status, a nonempty next step and the recall code from log two. A repaired tool envelope keeps the remaining traffic running and counts as a failed task. This deterministic task checks observable facts and format. The Czech quality suite separately measures language and instruction following.

p95 uses nearest rank. First output is the first nonempty text or tool-argument delta. Decode excludes tokens already buffered in that event. A run uses one new cache salt and a simultaneous burst, with seed-specific histories. Correct/min includes waiting, generation and failed sessions. Cap and client errors remain in the denominator. The 1.5B preview predates the common scheduled launch barrier and is excluded from all finalist decisions.

## Resource use and failures

| Run | Peak MiB | KV fraction | Cache hit fraction | Mean queue s | Mean prefill s | Preemptions | Server aborts | Rejected | API errors | Incomplete |
|---|---|---|---|---|---|---|---|---|---|---|
| 1.5b-bf16/admit-prefix-8192-16-kv16/burst20 | 41115 | 0.29 | 0.87 | 0.401 | 0.105 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/admit-prefix-8192-8-kv16/burst20 | 41027 | 0.15 | 0.87 | 1.830 | 0.090 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-baseline-2048-32-kv16/burst20 | 40861 | 0.14 | — | 5.186 | 0.552 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-baseline-8192-32-kv16/burst20 | 41153 | 0.32 | — | 1.079 | 0.608 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-2048-32-kv16/burst20 | 40865 | 0.32 | 0.87 | 0.152 | 0.128 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/burst20 | 41121 | 0.35 | 0.87 | 0.123 | 0.160 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/extensions/cap-400-False | 41119 | 0.34 | 0.87 | 0.079 | 0.156 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/extensions/cap-400-True | 41119 | 0.34 | 0.87 | 0.078 | 0.157 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/extensions/cap-800-False | 41119 | 0.34 | 0.87 | 0.099 | 0.155 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/extensions/cap-800-True | 41119 | 0.35 | 0.87 | 0.071 | 0.160 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/extensions/mixed-fcfs | 41121 | 0.35 | 0.87 | 0.089 | 0.143 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/extensions/mixed-priority | 41121 | 0.31 | 0.87 | 0.070 | 0.142 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/loaded | 41285 | 0.36 | 0.87 | 0.003 | 0.111 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n1-r1 | 40999 | 0.02 | 0.86 | 0.000 | 0.069 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n1-r2 | 41001 | 0.02 | 0.86 | 0.000 | 0.067 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n1-r3 | 41001 | 0.02 | 0.86 | 0.000 | 0.068 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n10-r1 | 41283 | 0.16 | 0.87 | 0.038 | 0.120 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n10-r2 | 41283 | 0.18 | 0.87 | 0.038 | 0.122 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n10-r3 | 41283 | 0.18 | 0.87 | 0.032 | 0.116 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n20-r1 | 41285 | 0.33 | 0.87 | 0.118 | 0.165 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n20-r2 | 41285 | 0.32 | 0.87 | 0.070 | 0.151 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n20-r3 | 41285 | 0.35 | 0.87 | 0.075 | 0.153 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n5-r1 | 41283 | 0.09 | 0.87 | 0.016 | 0.108 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n5-r2 | 41283 | 0.09 | 0.87 | 0.018 | 0.104 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/grid-prefix-8192-32-kv16/final/n5-r3 | 41283 | 0.09 | 0.87 | 0.012 | 0.096 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/screen-1 | 41005 | 0.02 | 0.86 | 0.000 | 0.066 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/screen-20 | 41285 | 0.30 | 0.87 | 0.098 | 0.140 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-bf16/screen-5 | 41285 | 0.09 | 0.87 | 0.017 | 0.114 | 0 | 0 | 0 | 0 | 0 |
| 1.5b-preview-1 | 41087 | 0.02 | 0.86 | 0.000 | 0.066 | 0 | — | 0 | 0 | 0 |
| 14b-awq/grid-baseline-2048-32-kv16/burst20 | 40833 | 0.98 | — | 42.016 | 4.064 | 30 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-baseline-8192-32-kv16/burst20 | 41527 | 1.00 | — | 40.763 | 5.072 | 115 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-2048-32-kv16/burst20 | 40837 | 1.00 | 0.38 | 33.278 | 3.489 | 17 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/burst20 | 41741 | 0.99 | 0.33 | 25.343 | 4.072 | 95 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/loaded | 41571 | 1.00 | 0.29 | 33.013 | 4.577 | 6693 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n1-r1 | 41137 | 0.16 | 0.86 | 0.000 | 0.443 | 0 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n1-r2 | 41137 | 0.16 | 0.86 | 0.000 | 0.452 | 0 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n1-r3 | 41139 | 0.16 | 0.86 | 0.000 | 0.453 | 0 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n10-r1 | 41571 | 1.00 | 0.40 | 2.842 | 2.619 | 21 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n10-r2 | 41571 | 1.00 | 0.34 | 4.431 | 3.016 | 28 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n10-r3 | 41571 | 1.00 | 0.35 | 2.404 | 2.407 | 15 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n20-r1 | 41571 | 1.00 | 0.29 | 26.979 | 4.311 | 97 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n20-r2 | 41571 | 1.00 | 0.34 | 25.304 | 4.137 | 97 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n20-r3 | 41571 | 1.00 | 0.29 | 25.743 | 4.050 | 94 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n5-r1 | 41571 | 0.78 | 0.86 | 0.045 | 0.544 | 0 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n5-r2 | 41571 | 0.78 | 0.86 | 0.023 | 0.586 | 0 | 0 | 0 | 0 | 0 |
| 14b-awq/grid-prefix-8192-32-kv16/final/n5-r3 | 41571 | 0.75 | 0.86 | 0.045 | 0.561 | 0 | 0 | 0 | 0 | 0 |
| 14b-awq/kv-prefix-8192-32-kv16/burst20 | 40935 | 0.99 | 0.04 | 27.587 | 3.509 | 0 | 0 | 0 | 0 | 0 |
| 14b-awq/kv-prefix-8192-32-kv16/target-10000 | 40935 | 1.00 | 0.11 | 8.839 | 2.089 | 0 | 0 | 0 | 0 | 0 |
| 14b-awq/kv-prefix-8192-32-kv16/target-16000 | 40935 | 0.99 | 0.04 | 27.605 | 3.520 | 0 | 0 | 0 | 0 | 0 |
| 14b-awq/kv-prefix-8192-32-kv8/burst20 | 40993 | 1.00 | 0.18 | 9.313 | 3.250 | 0 | 0 | 0 | 0 | 0 |
| 14b-awq/kv-prefix-8192-32-kv8/target-10000 | 40993 | 0.91 | 0.87 | 0.105 | 0.538 | 0 | 0 | 0 | 0 | 0 |
| 14b-awq/kv-prefix-8192-32-kv8/target-16000 | 40993 | 1.00 | 0.16 | 6.207 | 2.948 | 1 | 0 | 0 | 0 | 0 |
| 14b-awq/screen-1 | 41137 | 0.16 | 0.86 | 0.000 | 0.444 | 0 | 0 | 0 | 0 | 0 |
| 14b-awq/screen-20 | 41571 | 1.00 | 0.30 | 26.784 | 4.239 | 95 | 0 | 0 | 0 | 0 |
| 14b-awq/screen-5 | 41569 | 0.78 | 0.86 | 0.045 | 0.573 | 0 | 0 | 0 | 0 | 0 |
| 3b-awq/screen-1 | 40881 | 0.02 | 0.86 | 0.000 | 0.124 | 0 | 0 | 0 | 0 | 0 |
| 3b-awq/screen-20 | 40881 | 0.37 | 0.86 | 0.133 | 0.226 | 0 | 0 | 0 | 0 | 0 |
| 3b-awq/screen-5 | 40881 | 0.11 | 0.86 | 0.011 | 0.164 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-baseline-2048-32-kv16/burst20 | 40877 | 0.31 | — | 7.538 | 0.958 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-baseline-8192-32-kv16/burst20 | 41141 | 0.48 | — | 1.007 | 1.116 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/burst20 | 40883 | 0.49 | 0.86 | 0.237 | 0.225 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/loaded | 40883 | 0.45 | 0.86 | 0.076 | 0.259 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n1-r1 | 40881 | 0.03 | 0.86 | 0.000 | 0.125 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n1-r2 | 40881 | 0.03 | 0.86 | 0.000 | 0.123 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n1-r3 | 40881 | 0.03 | 0.86 | 0.000 | 0.125 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n10-r1 | 40883 | 0.24 | 0.86 | 0.081 | 0.173 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n10-r2 | 40883 | 0.23 | 0.86 | 0.106 | 0.167 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n10-r3 | 40883 | 0.22 | 0.86 | 0.089 | 0.174 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n20-r1 | 40883 | 0.48 | 0.86 | 0.223 | 0.226 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n20-r2 | 40883 | 0.47 | 0.86 | 0.219 | 0.227 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n20-r3 | 40883 | 0.47 | 0.86 | 0.208 | 0.230 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n5-r1 | 40881 | 0.11 | 0.86 | 0.037 | 0.143 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n5-r2 | 40883 | 0.13 | 0.86 | 0.037 | 0.142 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/n5-r3 | 40883 | 0.13 | 0.86 | 0.027 | 0.143 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/grid-prefix-8192-32-kv16/burst20 | 41103 | 0.45 | 0.86 | 0.122 | 0.229 | 0 | 0 | 0 | 0 | 0 |
| 3b-bf16/screen-1 | 41079 | 0.03 | 0.86 | 0.000 | 0.121 | 0 | — | 0 | 0 | 0 |
| 3b-bf16/screen-20 | 41079 | 0.45 | 0.86 | 0.097 | 0.224 | 0 | — | 0 | 0 | 0 |
| 3b-bf16/screen-5 | 41079 | 0.13 | 0.86 | 0.010 | 0.149 | 0 | — | 0 | 0 | 0 |
| 3b-int8/screen-1 | 40959 | 0.02 | 0.86 | 0.000 | 0.139 | 0 | 0 | 0 | 0 | 0 |
| 3b-int8/screen-20 | 40959 | 0.44 | 0.86 | 0.154 | 0.262 | 0 | 0 | 0 | 0 | 0 |
| 3b-int8/screen-5 | 40959 | 0.10 | 0.86 | 0.013 | 0.169 | 0 | 0 | 0 | 0 | 0 |
| 7b-awq/screen-1 | 41315 | 0.04 | 0.86 | 0.000 | 0.232 | 0 | 0 | 0 | 0 | 0 |
| 7b-awq/screen-20 | 41315 | 0.74 | 0.86 | 0.304 | 0.466 | 0 | 0 | 0 | 0 | 0 |
| 7b-awq/screen-5 | 41315 | 0.19 | 0.86 | 0.025 | 0.332 | 0 | 0 | 0 | 0 | 0 |
| 7b-bf16/screen-1 | 41433 | 0.06 | 0.86 | 0.000 | 0.224 | 0 | 0 | 0 | 0 | 0 |
| 7b-bf16/screen-20 | 41433 | 0.99 | 0.55 | 0.773 | 0.980 | 11 | 0 | 0 | 0 | 0 |
| 7b-bf16/screen-5 | 41433 | 0.28 | 0.86 | 0.023 | 0.280 | 0 | 0 | 0 | 0 | 0 |
| 7b-int4/screen-1 | 41367 | 0.04 | 0.86 | 0.000 | 0.228 | 0 | 0 | 0 | 0 | 0 |
| 7b-int4/screen-20 | 41367 | 0.63 | 0.86 | 0.295 | 0.422 | 0 | 0 | 0 | 0 | 0 |
| 7b-int4/screen-5 | 41367 | 0.20 | 0.86 | 0.025 | 0.276 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/grid-baseline-2048-32-kv16/burst20 | 40935 | 0.42 | — | 22.299 | 2.441 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/grid-baseline-8192-32-kv16/burst20 | 41577 | 0.89 | — | 4.560 | 3.045 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/grid-prefix-2048-32-kv16/burst20 | 40931 | 0.84 | 0.86 | 0.595 | 0.499 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/grid-prefix-8192-32-kv16/burst20 | 41193 | 0.85 | 0.86 | 0.381 | 0.570 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv16/burst20 | 41533 | 0.86 | 0.86 | 0.281 | 0.629 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv16/target-10000 | 41533 | 0.53 | 0.87 | 0.110 | 0.485 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv16/target-16000 | 41533 | 0.86 | 0.86 | 0.265 | 0.696 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/burst20 | 41579 | 0.42 | 0.86 | 0.281 | 0.635 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/final/loaded | 42017 | 0.40 | 0.86 | 0.005 | 0.372 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n1-r1 | 41425 | 0.02 | 0.86 | 0.000 | 0.308 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n1-r2 | 41425 | 0.02 | 0.86 | 0.000 | 0.306 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n1-r3 | 41425 | 0.02 | 0.86 | 0.000 | 0.307 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n10-r1 | 42017 | 0.20 | 0.86 | 0.076 | 0.461 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n10-r2 | 42017 | 0.19 | 0.86 | 0.144 | 0.739 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n10-r3 | 42017 | 0.21 | 0.86 | 0.060 | 0.585 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n20-r1 | 42017 | 0.42 | 0.86 | 0.257 | 0.552 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n20-r2 | 42017 | 0.42 | 0.86 | 0.288 | 0.669 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n20-r3 | 42017 | 0.39 | 0.86 | 0.290 | 0.594 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n5-r1 | 42017 | 0.09 | 0.86 | 0.015 | 0.450 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n5-r2 | 42017 | 0.11 | 0.86 | 0.001 | 0.397 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/final/n5-r3 | 42017 | 0.09 | 0.86 | 0.003 | 0.515 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/target-10000 | 41579 | 0.26 | 0.86 | 0.143 | 0.385 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/kv-prefix-8192-32-kv8/target-16000 | 41579 | 0.40 | 0.86 | 0.269 | 0.680 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/screen-1 | 41377 | 0.05 | 0.86 | 0.000 | 0.296 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/screen-20 | 41377 | 0.88 | 0.86 | 0.405 | 0.605 | 0 | 0 | 0 | 0 | 0 |
| 7b-int8/screen-5 | 41377 | 0.22 | 0.86 | 0.033 | 0.376 | 0 | 0 | 0 | 0 | 0 |
| ctu/screen-1 | 41527 | 0.10 | 0.86 | 0.000 | 0.184 | 0 | 0 | 0 | 0 | 0 |
| ctu/screen-20 | 41527 | 0.98 | 0.47 | 2.173 | 1.035 | 13 | 0 | 0 | 0 | 0 |
| ctu/screen-5 | 41527 | 0.50 | 0.86 | 0.012 | 0.245 | 0 | 0 | 0 | 0 | 0 |

Queue and prefill means are computed from server histogram deltas. A dash means the engine did not expose a counter. Peak VRAM is sampled at one-second intervals.

## Raising the cap from 400 to 800

| Model | Final schema | Sessions capped at 400 | Previously capped failures now correct | Correct tasks lost | Δ task p95 s | Δ raw tok/s |
|---|---|---|---|---|---|---|
| 1.5b-bf16 | False | 19 | 0 | 0 | 5.86 | 141.90 |
| 1.5b-bf16 | True | 19 | 0 | 0 | 3.76 | -0.43 |

## Cold distinct histories and warm follow-up turns

| Turn | Offered | Input tier | Actual input | p95 s | Slowest tok/s | Recall | Hit fraction | Queue s | Prefill s |
|---|---|---|---|---|---|---|---|---|---|
| cold | 1 | 1000 | 978–978 | 0.03 | 168.08 | 0 | 0.00 | 0.000 | 0.017 |
| followup | 1 | 1000 | 1400–1400 | 0.02 | 168.04 | 0 | 0.98 | 0.000 | 0.008 |
| cold | 20 | 1000 | 958–997 | 0.22 | 91.78 | 0 | 0.43 | 0.000 | 0.088 |
| followup | 20 | 1000 | 1016–1380 | 0.06 | 135.87 | 8 | 0.97 | 0.000 | 0.016 |
| cold | 1 | 16384 | 16350–16350 | 0.43 | 146.64 | 0 | 0.00 | 0.000 | 0.393 |
| followup | 1 | 16384 | 16772–16772 | 0.04 | 146.80 | 0 | 1.00 | 0.000 | 0.018 |
| cold | 20 | 16384 | 16339–16384 | 8.60 | 4.80 | 0 | 0.03 | 3.538 | 0.646 |
| followup | 20 | 16384 | 16403–16800 | 0.46 | 53.02 | 0 | 1.00 | 0.000 | 0.070 |
| cold | 1 | 26000 | 25994–25994 | 0.81 | 154.35 | 0 | 0.00 | 0.000 | 0.753 |
| followup | 1 | 26000 | 26023–26023 | 0.06 | 161.27 | 0 | 1.00 | 0.000 | 0.024 |
| cold | 20 | 26000 | 25962–25999 | 16.49 | 3.56 | 0 | 0.02 | 7.013 | 1.121 |
| followup | 20 | 26000 | 25999–26415 | 0.70 | 54.50 | 0 | 1.00 | 0.000 | 0.064 |
| cold | 1 | 8192 | 8164–8164 | 0.18 | 155.04 | 0 | 0.00 | 0.000 | 0.161 |
| followup | 1 | 8192 | 8586–8586 | 0.04 | 159.13 | 0 | 1.00 | 0.000 | 0.014 |
| cold | 20 | 8192 | 8153–8191 | 3.43 | 11.12 | 0 | 0.05 | 1.345 | 0.333 |
| followup | 20 | 8192 | 8218–8613 | 0.24 | 82.89 | 1 | 1.00 | 0.000 | 0.042 |

A fresh salt isolates each trial. The first turn retrieves from distinct logs sharing the same system and tools. The warm follow-up also sees the previous answer. Full end-to-end sessions independently grade recall.

## One Czech chat sharing the GPU with twenty agents

| Policy | Chats | Chat p95 s | Agent p95 s | Slowest agent tok/s | Correct tasks |
|---|---|---|---|---|---|
| mixed-fcfs | 12 | 0.24 | 1.76 | 32.43 | 0 |
| mixed-priority | 9 | 0.59 | 1.64 | 32.45 | 0 |

## Checkpoints

| Deployment | Publisher revision | Activation type | Kernel or backend from startup |
|---|---|---|---|
| 1.5b-bf16 | base inventory | BF16 (vLLM configuration) | Using Flash Attention backend on V1 engine. |
| 14b-awq | 539535859b135b0244c91f3e59816150c8056698 | BF16 (vLLM configuration) | The model is convertible to awq_marlin during runtime. Using awq_marlin kernel., Using Flash Attention backend on V1 engine. |
| 3b-awq | 3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd | BF16 (vLLM configuration) | The model is convertible to awq_marlin during runtime. Using awq_marlin kernel., Using Flash Attention backend on V1 engine. |
| 3b-bf16 | aa8e72537993ba99e69dfaafa59ed015b17504d1 | BF16 (vLLM configuration) | Using Flash Attention backend on V1 engine. |
| 3b-int8 | 1fed15cb34975bc0bd699e62b95a539bb06eed42 | BF16 (vLLM configuration) | The model is convertible to gptq_marlin during runtime. Using gptq_marlin kernel., Using Flash Attention backend on V1 engine., Using MarlinLinearKernel for GPTQMarlinLinearMethod |
| 7b-awq | b25037543e9394b818fdfca67ab2a00ecc7dd641 | BF16 (vLLM configuration) | The model is convertible to awq_marlin during runtime. Using awq_marlin kernel., Using Flash Attention backend on V1 engine. |
| 7b-bf16 | a09a35458c702b33eeacc393d103063234e8bc28 | BF16 (vLLM configuration) | Using Flash Attention backend on V1 engine. |
| 7b-int4 | e9c932ac1893a49ae0fc497ad6e1e86e2e39af20 | BF16 (vLLM configuration) | The model is convertible to gptq_marlin during runtime. Using gptq_marlin kernel., Using Flash Attention backend on V1 engine., Using MarlinLinearKernel for GPTQMarlinLinearMethod |
| 7b-int8 | 6711f2b6fc95545efe6018c469eca6832e28cefd | BF16 (vLLM configuration) | The model is convertible to gptq_marlin during runtime. Using gptq_marlin kernel., Using Flash Attention backend on V1 engine., Using MarlinLinearKernel for GPTQMarlinLinearMethod |
| ctu | 6087c9ab5d24c4b716994d9e38c51a983ddf507b | BF16 (vLLM configuration) | Using Flash Attention backend on V1 engine. |

The quantizer metadata and startup messages are preserved in the raw run directory. Calibration examples are undisclosed unless recorded in the publisher metadata.

## Offline replay of variable IFEval cases

The frozen evaluator uses a language detector for some instruction checks. Identical replies can receive different verdicts. The table keeps the original scores and shows 100 new checks per affected reply. The counts give the number of times each instruction-credit total occurred.

| Saved run | Case | Saved credit | Repeat counts by credit |
|---|---|---|---|
| 3b-bf16/grid-prefix-2048-32-kv16/final/full-quality.json | ifeval_2908 | 1 | 1: 96, 2: 4 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/full-quality.json | ifeval_3204 | 1 | 1: 73, 2: 27 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/full-quality.json | ifeval_3608 | 2 | 1: 38, 2: 62 |
| 3b-bf16/grid-prefix-2048-32-kv16/final/unloaded.json | ifeval_2908 | 1 | 1: 100 |
| 3b-int8/score.json | ifeval_3608 | 2 | 1: 23, 2: 77 |
| 7b-awq/score.json | ifeval_2517 | 0 | 0: 63, 1: 37 |
| 7b-int4/score.json | ifeval_3623 | 1 | 1: 10, 2: 90 |
| ctu/score.json | ifeval_1781 | 1 | 1: 12, 2: 88 |

## Finalist launch commands

### 1.5b-bf16

Raw trial files: `runs/1.5b-bf16/grid-prefix-8192-32-kv16/final/`.

```bash
"${EVAL_ROOT}"/runtime/serving/bin/vllm serve "${EVAL_ROOT}"/runtime/weights --served-model-name local-model --host 127.0.0.1 --port 8142 --dtype bfloat16 --max-model-len 32768 --gpu-memory-utilization 0.88 --max-num-seqs 32 --max-num-batched-tokens 8192 --enable-chunked-prefill --enable-prefix-caching --enable-auto-tool-choice --tool-call-parser hermes --generation-config vllm --disable-log-requests
```

### 7b-int8

Raw trial files: `runs/7b-int8/kv-prefix-8192-32-kv8/final/`.

```bash
"${EVAL_ROOT}"/czech-comparison/gemma-env/bin/vllm serve "${MODEL_STAGE}"/7b-int8 --served-model-name local-model --host 127.0.0.1 --port 8142 --dtype bfloat16 --max-model-len 32768 --gpu-memory-utilization 0.88 --max-num-seqs 32 --max-num-batched-tokens 8192 --enable-chunked-prefill --enable-prefix-caching --kv-cache-dtype fp8_e4m3 --calculate-kv-scales --quantization gptq_marlin --attention-backend FLASHINFER --enable-auto-tool-choice --tool-call-parser hermes --generation-config vllm
```

### 14b-awq

Raw trial files: `runs/14b-awq/grid-prefix-8192-32-kv16/final/`.

```bash
"${EVAL_ROOT}"/runtime/serving/bin/vllm serve "${EVAL_ROOT}"/comparison/models/14b-awq --served-model-name local-model --host 127.0.0.1 --port 8142 --dtype bfloat16 --max-model-len 32768 --gpu-memory-utilization 0.88 --max-num-seqs 32 --max-num-batched-tokens 8192 --enable-chunked-prefill --enable-prefix-caching --quantization awq_marlin --enable-auto-tool-choice --tool-call-parser hermes --generation-config vllm --disable-log-requests
```

### 3b-bf16

Raw trial files: `runs/3b-bf16/grid-prefix-2048-32-kv16/final/`.

```bash
"${EVAL_ROOT}"/runtime/serving/bin/vllm serve "${MODEL_STAGE}"/3b-bf16 --served-model-name local-model --host 127.0.0.1 --port 8142 --dtype bfloat16 --max-model-len 32768 --gpu-memory-utilization 0.88 --max-num-seqs 32 --max-num-batched-tokens 2048 --enable-chunked-prefill --enable-prefix-caching --enable-auto-tool-choice --tool-call-parser hermes --generation-config vllm --disable-log-requests
```

## Execution ledger

- screen/3b-bf16 — complete
- screen/3b-awq — complete
- screen/3b-int8 — complete
- screen/7b-bf16 — complete
- screen/7b-awq — complete
- screen/7b-int8 — complete
- screen/ctu — complete
- screen/1.5b-bf16 — complete
- screen/14b-awq — complete
- screen/7b-int4 — complete
- 7b-bf16 — eliminated · Did not lead its size or the measured speed and quality extremes
- 7b-int4 — eliminated · Did not lead its size or the measured speed and quality extremes
- 7b-awq — eliminated · Did not lead its size or the measured speed and quality extremes
- 3b-int8 — eliminated · Did not lead its size or the measured speed and quality extremes
- 3b-awq — eliminated · Quality gate failed
- ctu — eliminated · Quality gate failed
- runs/1.5b-bf16/grid-baseline-2048-32-kv16 — complete
- runs/1.5b-bf16/grid-baseline-8192-32-kv16 — complete
- runs/1.5b-bf16/grid-prefix-2048-32-kv16 — complete
- runs/1.5b-bf16/grid-prefix-8192-32-kv16 — complete
- runs/7b-int8/grid-baseline-2048-32-kv16 — complete
- runs/7b-int8/grid-baseline-8192-32-kv16 — complete
- runs/7b-int8/grid-prefix-2048-32-kv16 — complete
- runs/7b-int8/grid-prefix-8192-32-kv16 — complete
- runs/14b-awq/grid-baseline-2048-32-kv16 — complete
- runs/14b-awq/grid-baseline-8192-32-kv16 — complete
- runs/14b-awq/grid-prefix-2048-32-kv16 — complete
- runs/14b-awq/grid-prefix-8192-32-kv16 — complete
- runs/3b-bf16/grid-baseline-2048-32-kv16 — complete
- runs/3b-bf16/grid-baseline-8192-32-kv16 — complete
- runs/3b-bf16/grid-prefix-2048-32-kv16 — complete
- runs/3b-bf16/grid-prefix-8192-32-kv16 — complete
- runs/7b-int8/kv-prefix-8192-32-kv16 — complete
- runs/7b-int8/kv-prefix-8192-32-kv8 — complete
- runs/14b-awq/kv-prefix-8192-32-kv16 — complete
- runs/14b-awq/kv-prefix-8192-32-kv8 — complete
- runs/1.5b-bf16/admit-prefix-8192-8-kv16 — complete
- runs/1.5b-bf16/admit-prefix-8192-16-kv16 — complete
- final/1.5b-bf16 — complete
- final/7b-int8 — complete
- final/14b-awq — complete
- final/3b-bf16 — complete
- cap-400-False — complete
- cap-400-True — complete
- cap-800-False — complete
- cap-800-True — complete
- mixed-fcfs — complete
- context-by-turn — complete
- mixed-priority — complete
- vllm matrix — complete
- llama.cpp — failed · HTTP Error 503: Service Unavailable
- Initial 3B BF16 reference · 3/3 full scorer runs collected.
- Second engine · CUDA llama.cpp built at revision 3d07caa. Latest trial status: failed.
