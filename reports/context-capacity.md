# Per-user context on one L40S

For five simultaneous users, the 1.5B deployment passed with 15,984 input tokens per user and the 14B deployment passed with 1,648. Each request reserved a further 400 tokens for its reply. Input budgets include chat formatting, system text and any supplied history or tools.

The table gives the largest individually passing input tier. Every user had to finish streaming and retrieve the code from their own log. Each of three repetitions also had to meet p95 first output ≤2.0 s and every user’s decode speed ≥15 tokens/s.

| Users | 1.5B BF16 input | 14B W4A8 input |
| ---: | ---: | ---: |
| 1 | 32,368† | 7,792 |
| 5 | 15,984 | 1,648 |
| 10 | 7,792 | 1,648 |
| 20 | 3,696† | 624 |

† The 1.5B model missed exact retrieval at two smaller tiers for one and twenty users. At one user it retrieved the code in 2/3 requests at both 624 and 1,648 input tokens. At twenty users it retrieved the code in 57/60 and 59/60 requests respectively. A blanket range from the smallest tier did not qualify for these two rows.

The 771 requests used independent synthetic Czech logs on a warm engine, with a marker near the beginning, middle or end of the distractor text. Word choice and numerical codes varied by request. The test checks exact code retrieval and counts tokens generated while the model explains a follow-up action. It does not score the quality of that explanation. The reply allowance is an API limit and the model can stop early.

The earlier six-turn workload reused conversation prefixes and grew to roughly 25,000 input tokens per user on the 1.5B deployment at twenty agents. A synchronized burst of fresh prompts must prefill each new history. Use the measurements matching the traffic the service will receive. Intermediate sizes and tiers above the first timing failure need a separate measurement.

## Qwen2.5-1.5B-Instruct vLLM review

Configured window 32,768 tokens. Each request reserves 400 tokens for its reply. Input includes the chat template, system text and history.

| Simultaneous users | Input through consecutive passing tiers | Reply allowance | Highest individually passing input budget | Input through timing-passing tiers |
| ---: | ---: | ---: | ---: | ---: |
| 1 | — | 400 | 32,368 | 32,368 |
| 5 | 15,984 | 400 | 15,984 | 15,984 |
| 10 | 7,792 | 400 | 7,792 | 7,792 |
| 20 | — | 400 | 3,696 | 3,696 |

A dash means no qualifying tested tier. The conservative input budget requires every tested tier from the smallest through the reported window to pass. Timing-only figures omit the retrieval check.

| Users | Window | Input budget | Repetitions | Worst run p95 (s) | Slowest user (tok/s) | Correct recalls | Outputs at cap | Result | Failed checks |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 1 | 1,024 | 624 | 3/3 | 0.024 | 169.94 | 2/3 | 2 | fail | recall |
| 1 | 2,048 | 1,648 | 3/3 | 0.038 | 167.77 | 2/3 | 2 | fail | recall |
| 1 | 4,096 | 3,696 | 3/3 | 0.078 | 164.81 | 3/3 | 0 | pass | none |
| 1 | 8,192 | 7,792 | 3/3 | 0.165 | 156.87 | 3/3 | 0 | pass | none |
| 1 | 16,384 | 15,984 | 3/3 | 0.393 | 143.62 | 3/3 | 2 | pass | none |
| 1 | 24,576 | 24,176 | 3/3 | 0.681 | 139.35 | 3/3 | 0 | pass | none |
| 1 | 32,768 | 32,368 | 3/3 | 1.031 | 131.01 | 3/3 | 1 | pass | none |
| 5 | 1,024 | 624 | 3/3 | 0.061 | 151.62 | 15/15 | 9 | pass | none |
| 5 | 2,048 | 1,648 | 3/3 | 0.152 | 141.00 | 15/15 | 3 | pass | none |
| 5 | 4,096 | 3,696 | 3/3 | 0.354 | 121.66 | 15/15 | 6 | pass | none |
| 5 | 8,192 | 7,792 | 3/3 | 0.805 | 92.23 | 15/15 | 1 | pass | none |
| 5 | 16,384 | 15,984 | 3/3 | 1.950 | 64.08 | 15/15 | 0 | pass | none |
| 5 | 24,576 | 24,176 | 3/3 | 3.450 | 40.20 | 15/15 | 2 | fail | ttft |
| 5 | 32,768 | 32,368 | 0/3 | — | — | — | — | untested | — |
| 10 | 1,024 | 624 | 3/3 | 0.121 | 147.56 | 30/30 | 8 | pass | none |
| 10 | 2,048 | 1,648 | 3/3 | 0.290 | 128.88 | 30/30 | 16 | pass | none |
| 10 | 4,096 | 3,696 | 3/3 | 0.696 | 99.79 | 30/30 | 7 | pass | none |
| 10 | 8,192 | 7,792 | 3/3 | 1.634 | 61.28 | 30/30 | 9 | pass | none |
| 10 | 16,384 | 15,984 | 3/3 | 4.068 | 42.10 | 30/30 | 4 | fail | ttft |
| 10 | 24,576 | 24,176 | 0/3 | — | — | — | — | untested | — |
| 10 | 32,768 | 32,368 | 0/3 | — | — | — | — | untested | — |
| 20 | 1,024 | 624 | 3/3 | 0.233 | 123.28 | 57/60 | 31 | fail | recall |
| 20 | 2,048 | 1,648 | 3/3 | 0.580 | 99.69 | 59/60 | 27 | fail | recall |
| 20 | 4,096 | 3,696 | 3/3 | 1.393 | 67.91 | 60/60 | 11 | pass | none |
| 20 | 8,192 | 7,792 | 3/3 | 3.337 | 37.48 | 60/60 | 7 | fail | ttft |
| 20 | 16,384 | 15,984 | 0/3 | — | — | — | — | untested | — |
| 20 | 24,576 | 24,176 | 0/3 | — | — | — | — | untested | — |
| 20 | 32,768 | 32,368 | 0/3 | — | — | — | — | untested | — |

Each repetition sends one fresh independent prompt per user in a synchronized burst. The p95 is calculated within each repetition. Rates exclude the first output event. After the first tier with a timing, transfer or token-count failure, higher tiers are untested. Retrieval failures remain visible even when timing passes. The reply allowance is a maximum. Raw records include the actual generated token count for each user.
## Qwen2.5-14B-Instruct TRT-LLM W4A8

Configured window 32,768 tokens. Each request reserves 400 tokens for its reply. Input includes the chat template, system text and history.

| Simultaneous users | Input through consecutive passing tiers | Reply allowance | Highest individually passing input budget | Input through timing-passing tiers |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 7,792 | 400 | 7,792 | 7,792 |
| 5 | 1,648 | 400 | 1,648 | 1,648 |
| 10 | 1,648 | 400 | 1,648 | 1,648 |
| 20 | 624 | 400 | 624 | 624 |

A dash means no qualifying tested tier. The conservative input budget requires every tested tier from the smallest through the reported window to pass. Timing-only figures omit the retrieval check.

| Users | Window | Input budget | Repetitions | Worst run p95 (s) | Slowest user (tok/s) | Correct recalls | Outputs at cap | Result | Failed checks |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 1 | 1,024 | 624 | 3/3 | 0.065 | 72.43 | 3/3 | 0 | pass | none |
| 1 | 2,048 | 1,648 | 3/3 | 0.163 | 70.46 | 3/3 | 0 | pass | none |
| 1 | 4,096 | 3,696 | 3/3 | 0.385 | 67.04 | 3/3 | 1 | pass | none |
| 1 | 8,192 | 7,792 | 3/3 | 0.972 | 61.19 | 3/3 | 0 | pass | none |
| 1 | 16,384 | 15,984 | 3/3 | 2.469 | 52.10 | 3/3 | 2 | fail | ttft |
| 1 | 24,576 | 24,176 | 0/3 | — | — | — | — | untested | — |
| 1 | 32,768 | 32,368 | 0/3 | — | — | — | — | untested | — |
| 5 | 1,024 | 624 | 3/3 | 0.292 | 58.02 | 15/15 | 4 | pass | none |
| 5 | 2,048 | 1,648 | 3/3 | 0.837 | 49.24 | 15/15 | 6 | pass | none |
| 5 | 4,096 | 3,696 | 3/3 | 2.049 | 37.31 | 15/15 | 5 | fail | ttft |
| 5 | 8,192 | 7,792 | 0/3 | — | — | — | — | untested | — |
| 5 | 16,384 | 15,984 | 0/3 | — | — | — | — | untested | — |
| 5 | 24,576 | 24,176 | 0/3 | — | — | — | — | untested | — |
| 5 | 32,768 | 32,368 | 0/3 | — | — | — | — | untested | — |
| 10 | 1,024 | 624 | 3/3 | 0.595 | 51.13 | 30/30 | 12 | pass | none |
| 10 | 2,048 | 1,648 | 3/3 | 1.699 | 38.09 | 30/30 | 13 | pass | none |
| 10 | 4,096 | 3,696 | 3/3 | 4.192 | 25.12 | 29/30 | 16 | fail | recall, ttft |
| 10 | 8,192 | 7,792 | 0/3 | — | — | — | — | untested | — |
| 10 | 16,384 | 15,984 | 0/3 | — | — | — | — | untested | — |
| 10 | 24,576 | 24,176 | 0/3 | — | — | — | — | untested | — |
| 10 | 32,768 | 32,368 | 0/3 | — | — | — | — | untested | — |
| 20 | 1,024 | 624 | 3/3 | 1.204 | 40.56 | 60/60 | 27 | pass | none |
| 20 | 2,048 | 1,648 | 3/3 | 3.442 | 26.35 | 60/60 | 26 | fail | ttft |
| 20 | 4,096 | 3,696 | 0/3 | — | — | — | — | untested | — |
| 20 | 8,192 | 7,792 | 0/3 | — | — | — | — | untested | — |
| 20 | 16,384 | 15,984 | 0/3 | — | — | — | — | untested | — |
| 20 | 24,576 | 24,176 | 0/3 | — | — | — | — | untested | — |
| 20 | 32,768 | 32,368 | 0/3 | — | — | — | — | untested | — |

Each repetition sends one fresh independent prompt per user in a synchronized burst. The p95 is calculated within each repetition. Rates exclude the first output event. After the first tier with a timing, transfer or token-count failure, higher tiers are untested. Retrieval failures remain visible even when timing passes. The reply allowance is a maximum. Raw records include the actual generated token count for each user.
