# Five open-weight models on one L40S

Gemma led on overall quality and Czech wording. Mistral matched Gemma's 49/50 on the Czech suite, answered all ten Czech knowledge questions correctly and completed all five concurrent agent sessions. For Czech batch work with a person reviewing drafts, Mistral offers the stronger measured balance of quality and completion. Qwen passed both interactive timing targets at one agent and led on tool calls. At five agents only the two Llamas passed both timing targets, and both missed the final JSON step of the tool example.

The five official scorer runs completed all 1,600 cases without API errors. Their scores, counts and input fingerprints were verified by offline replay. The 100 supplemental Czech replies were graded separately.

## Five official suites

Percentages are from one fresh 320-case run per model with prefix caching enabled. The last column is the equally weighted mean of the five suite percentages. The evidence includes item-level responses and scorer fingerprints.

| Model | Math | Instructions | Tool calls | Retrieval | Czech | Mean |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5 14B AWQ | 94 | 86.21 | 94 | 100 | 96 | **94.04** |
| Gemma 4 31B W4A16 | 98 | 95.17 | 88 | 100 | 98 | **95.83** |
| Mistral Small 3.2 24B FP8 | 98 | 87.59 | 92 | 100 | 98 | **95.12** |
| Stock Llama 3.1 8B BF16 | 87 | 82.07 | 36 | 100 | 88 | **78.61** |
| ČVUT Llama 3.1 8B BF16 | 64 | 65.52 | 26 | 100 | 50 | **61.10** |

## Czech assignment cases

| Model | Arithmetic /20 | Instructions /20 | Knowledge /10 |
| --- | ---: | ---: | ---: |
| Qwen2.5 14B AWQ | 20 | 19 | 9 |
| Gemma 4 31B W4A16 | 20 | 20 | 9 |
| Mistral Small 3.2 24B FP8 | 20 | 19 | 10 |
| Stock Llama 3.1 8B BF16 | 19 | 15 | 10 |
| ČVUT Llama 3.1 8B BF16 | 6 | 11 | 8 |

Gemma's only Czech miss was the chemical formula for water. It produced H₂O using LaTeX, and the grader accepted only the plain string or Unicode subscript. Its official score stays at 49/50. Qwen's knowledge miss was substantive. It named Štíťák as the highest Czech mountain. Gemma and both Llamas answered Sněžka.

## Blinded client-writing review

All five models answered the same 20 fictional support prompts in Czech. For each dimension the maximum is 40. Ready to send means the full reply earned 2/2 on all three dimensions. A single AI reviewer assigned the grades before revealing model identities. The blind packet and all individual reasons are included so a Czech-speaking reviewer can rescore the same answers.

| Model | Factual fidelity /40 | Action and format /40 | Czech wording /40 | Ready to send /20 | Hit 400-token cap /20 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5 14B AWQ | 29 | 26 | 20 | **1** | 2 |
| Gemma 4 31B W4A16 | 31 | 29 | 32 | **7** | 5 |
| Mistral Small 3.2 24B FP8 | 26 | 27 | 29 | **6** | 0 |
| Stock Llama 3.1 8B BF16 | 30 | 24 | 23 | **2** | 0 |
| ČVUT Llama 3.1 8B BF16 | 22 | 15 | 28 | **3** | 0 |

Gemma produced the strongest Czech wording in this review, but it sometimes returned a menu of drafts and hit the output cap five times. In the full-mailbox case it asserted that the missing messages had bounced even though the prompt said their fate was unknown. Mistral gave six replies full marks, yet its pricing response promised to preserve the tariff and offered a discount without authorization. The difference between seven and six ready replies is one case. Stock Llama and Gemma corrected the grammatical agreement with *data*. Qwen and Mistral retained the incorrect *všechny důležité data*.

## Six-turn agent latency

The timing targets are p95 first generated output ≤2.0 seconds and ≥15.0 output tokens/s for every user. Each timing row comes from one run. Rates are per-session decode rates; the table gives the slowest. Errors, output caps and recall are separate. TTFT uses successful requests with generated output, so a timeout can make the displayed p95 look better than the experience for all offered sessions.

| Model | Agents | p50 TTFT (s) | p95 TTFT (s) | Slowest (tok/s) | Aggregate (tok/s) | Successful / planned turns | Errors | Capped | Final recall / offered | Both timing targets |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Qwen2.5 14B AWQ | 1 | 0.91 | 1.22 | 53.42 | 29.42 | 6 / 6 | 0 | 0 | 1 / 1 | pass |
| Qwen2.5 14B AWQ | 5 | 1.03 | 3.39 | 12.49 | 53.23 | 30 / 30 | 0 | 0 | 5 / 5 | miss |
| Gemma 4 31B W4A16 | 1 | 2.48 | 3.23 | 31.74 | 14.54 | 6 / 6 | 0 | 0 | 1 / 1 | miss |
| Gemma 4 31B W4A16 | 5 | 10.15 | 58.15 | 6.15 | 3.33 | 22 / 30 | 4 | 0 | 1 / 5 | miss |
| Mistral Small 3.2 24B FP8 | 1 | 1.91 | 2.35 | 24.89 | 12.63 | 6 / 6 | 0 | 0 | 1 / 1 | miss |
| Mistral Small 3.2 24B FP8 | 5 | 3.67 | 18.33 | 6.25 | 18.01 | 30 / 30 | 0 | 0 | 5 / 5 | miss |
| Stock Llama 3.1 8B BF16 | 1 | 0.36 | 0.46 | 43.53 | 25.51 | 6 / 6 | 0 | 0 | 1 / 1 | pass |
| Stock Llama 3.1 8B BF16 | 5 | 0.57 | 1.40 | 17.42 | 50.01 | 30 / 30 | 0 | 0 | 5 / 5 | pass |
| ČVUT Llama 3.1 8B BF16 | 1 | 0.36 | 0.46 | 42.02 | 30.90 | 6 / 6 | 0 | 0 | 1 / 1 | pass |
| ČVUT Llama 3.1 8B BF16 | 5 | 0.86 | 1.89 | 18.62 | 65.89 | 30 / 30 | 0 | 0 | 5 / 5 | pass |

Gemma reached final recall in one of five concurrent sessions. Four requests timed out at about 300 seconds on turn five, so those sessions never attempted turn six. The client saw a distinct drop in completion even though Gemma scored 100% in the unloaded retrieval suite.

## Two-turn tool contract

| Model | Correct tool and ticket ID | Correct final JSON after receiving tool result |
| --- | --- | --- |
| Qwen2.5 14B AWQ | pass | pass |
| Gemma 4 31B W4A16 | pass | pass |
| Mistral Small 3.2 24B FP8 | pass | pass |
| Stock Llama 3.1 8B BF16 | pass | miss |
| ČVUT Llama 3.1 8B BF16 | pass | miss |

The two-turn contract exercises a real tool round trip. BFCL checks individual structured calls. Each measures a different part of a client workflow.

## Scope of the comparison

The client scenarios were written for this comparison and use no real customer data. All four new checkpoints and Qwen ran on the same GPU. Qwen and the two Llamas used vLLM 0.10.2. Gemma and the final Mistral deployment used vLLM 0.19.1. The earlier Mistral parser failed the streaming tool check. After switching engines, Mistral passed both steps. Latency and output quality therefore describe complete deployments. Near-threshold results come from one run and should be interpreted at that precision.

[Method and replay](method.md) · [Blind review packet](blind-review.md) · [All replies with individual grades](reviewed-replies.md) · [Machine-readable results](results.json)
