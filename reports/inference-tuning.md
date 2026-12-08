# Inference tuning on one NVIDIA L40S

**Mistral Small 3.2.** Keep the 8,192-token budget for this workload. At five agents, the median of the three run-level first-output p95s rose from 11.41 s to 17.33 s when the budget doubled. The worst visible streaming pause in each run increased from 1.91–2.01 s to 3.54–3.69 s. Pooled within-run p95 gaps varied across repetitions. At one agent, both budgets decoded at about 25 tok/s and missed the 2.0 s first-output target in all six runs.

**Qwen2.5.** When arrivals were naturally spread two seconds apart, the all-turn p95 fell from 3.78–3.88 s to 1.40–1.62 s. Slowest-user decode rose from 12.87–12.92 to 14.26–14.72 tok/s, just below the 15.0 target. Makespan increased from 41.82–42.41 s to 43.31–43.87 s. Cache hits were 75.8% in both patterns to one decimal place. The change is consistent with spreading prompt-processing demand. If a gateway holds an already-arrived request, the user's wait includes that delay.

**Gemma 4.** At five offered agents, changing the KV cache from BF16 to FP8 E4M3 at 32 slots raised completed turns from 22/30 to 30/30 and final recall from 1/5 to 5/5. Elapsed time dropped from 420.4 s to 65.7 s. On BF16, 285 of 409 resource samples had waiting requests and none running. FP8 had zero such samples in 64. vLLM's estimate for concurrent 32K requests rose from 1.99 to 3.69. These are startup estimates for a hybrid-attention model. Measured five-agent FP8 performance was 8.12 s p95 and 6.67 tok/s for the slowest user. Reducing the BF16 admission limit to two slots gave 24/30 completed turns and three timeouts. Each Gemma configuration had one five-agent performance run.

**FP8 setup.** The first launch requested dynamic KV scales. Gemma's Triton attention backend aborted during initialization because it requires a query scale of 1.0. The successful run used the same weight revision with FP8 E4M3 KV cache and vLLM's default scale handling. Both steps of the tool-use smoke check passed. The failure log is preserved under `gemma/fp8-dynamic-slots32` in the raw results.

## Gemma quality with the FP8 cache

The frozen scorer tested 320 cases at concurrency one, temperature 0 and seed 42. The BF16 reference uses the same checkpoint and engine. Both runs had zero scorer errors. Offline replay verified the case order, dataset and scorer fingerprints, scores and counts in both saved result files.

| Suite | BF16 cache | FP8 cache | Change (percentage points) |
| --- | ---: | ---: | ---: |
| GSM8K, 100 math problems | 98.00 | 98.00 | 0.00 |
| IFEval, 100 instruction-following prompts | 95.17 | 93.10 | −2.07 |
| BFCL, 50 tool calls | 88.00 | 88.00 | 0.00 |
| Long-context retrieval, 20 prompts | 100.00 | 100.00 | 0.00 |
| Czech, 50 prompts | 98.00 | 98.00 | 0.00 |
| **Mean of five suite scores** | **95.83** | **95.42** | **−0.41** |

Both caches answered all 20 retrieval cases correctly and missed the same single Czech item, `cs_z06`. IFEval's prompt-level pass count went from 93 to 90. Its official score gives credit for individual instructions. This is one unloaded quality comparison per cache. The project’s formal quality gate uses three single-user references and an under-load scorer run.

The send-ready Czech replies in the table below were graded on the earlier deployments, including Gemma with BF16 KV cache. The new FP8 run covers the official Czech suite and the agent workload.

## Measurements

Each run used a single NVIDIA L40S, a 32,768-token context, 88% GPU memory budget, chunked prefill, prefix caching and the same six-turn agent scenario. Sessions used fixed scenario seeds, temperature 0, decoding seed 42, a 400-token output cap and a new cache salt per workload. The gate requires p95 time to first visible content or tool arguments ≤2.0 s and ≥15.0 output tokens/s for every user. Completions and exact final recall are shown separately.

First-output time starts when the client sends each HTTP request and includes engine queueing. Time between visible chunks is measured at the client. A chunk can contain multiple tokens. Gap p95 pools the within-response gaps in one run. Slowest-user rate counts tokens after the first visible chunk and excludes time spent waiting for that chunk. Each p95 uses nearest rank. At one agent, six turns make p95 the slowest turn.

### Mistral Small 3.2 24B FP8

vLLM 0.19.1 with 32 sequence slots and automatic BF16 KV cache. The scheduler budgets are maximum tokens per batch. Each budget and repetition started a fresh engine and ran the two-turn tool warmup. Budget order reversed in repetition 2, as did the order of the one- and five-agent workloads. Gemma checkpoint staging overlapped part of repetition 1 on the host. The GPU served Mistral exclusively.

| Rep | Token budget | Agents | p95 first output (s) | Slowest tok/s | p95 gap (ms) | Longest gap (s) | Gaps >1 s | Turns | Recall |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 16384 | 1 | 2.37 | 24.74 | 44 | 0.05 | 0 | 6/6 | 1/1 |
| 1 | 16384 | 5 | 17.88 | 5.43 | 872 | 3.54 | 81 | 30/30 | 5/5 |
| 1 | 8192 | 1 | 2.33 | 24.86 | 44 | 0.04 | 0 | 6/6 | 1/1 |
| 1 | 8192 | 5 | 9.44 | 5.90 | 1348 | 1.91 | 92 | 30/30 | 5/5 |
| 2 | 16384 | 1 | 2.42 | 24.78 | 44 | 0.05 | 0 | 6/6 | 1/1 |
| 2 | 16384 | 5 | 17.32 | 5.60 | 1613 | 3.69 | 76 | 30/30 | 5/5 |
| 2 | 8192 | 1 | 2.41 | 24.90 | 44 | 0.04 | 0 | 6/6 | 1/1 |
| 2 | 8192 | 5 | 12.29 | 5.64 | 1443 | 2.01 | 97 | 30/30 | 5/5 |
| 3 | 16384 | 1 | 2.42 | 24.78 | 44 | 0.04 | 0 | 6/6 | 1/1 |
| 3 | 16384 | 5 | 17.33 | 5.58 | 890 | 3.67 | 75 | 30/30 | 5/5 |
| 3 | 8192 | 1 | 2.40 | 24.86 | 44 | 0.04 | 0 | 6/6 | 1/1 |
| 3 | 8192 | 5 | 11.41 | 6.60 | 560 | 2.00 | 84 | 30/30 | 5/5 |

### Qwen2.5 14B AWQ

vLLM 0.10.2 with AWQ-Marlin, 32 sequence slots and 8,192 scheduled tokens. In the staggered scenario, the five agents became eligible at 0, 2, 4, 6 and 8 seconds. The burst released everyone together. Later turns followed the previous reply immediately in both scenarios. Elapsed time spans the first request to the last completion, including the stagger. The hit percentage is the difference in engine prefix-cache hit tokens divided by queried tokens over the workload.

| Rep | Spacing (s) | Observed opening spread (s) | Opening median (s) | All-turn p95 (s) | Slowest tok/s | Elapsed (s) | Prefix hits (%) | Turns | Recall |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 0 | 0.00 | 2.58 | 3.78 | 12.89 | 41.82 | 75.8 | 30/30 | 5/5 |
| 1 | 2 | 8.00 | 1.04 | 1.41 | 14.72 | 43.31 | 75.8 | 30/30 | 5/5 |
| 2 | 0 | 0.00 | 2.65 | 3.88 | 12.92 | 42.41 | 75.8 | 30/30 | 5/5 |
| 2 | 2 | 8.00 | 1.16 | 1.62 | 14.26 | 43.41 | 75.8 | 30/30 | 5/5 |
| 3 | 0 | 0.00 | 2.66 | 3.88 | 12.87 | 41.85 | 75.8 | 30/30 | 5/5 |
| 3 | 2 | 8.00 | 1.03 | 1.40 | 14.69 | 43.87 | 75.8 | 30/30 | 5/5 |

### Gemma 4 31B W4A16

vLLM 0.19.1, five offered sessions, 8,192 scheduled tokens. The slot limit controls the number of sequences admitted to the engine at once. All five clients sent requests together. A 300-second socket timeout ends that session and leaves later turns unattempted. The p95 and slowest decode rate describe completed streams. The queue-only column counts roughly one-second snapshots with waiting requests and zero running requests.

| Configuration | Successful-stream p95 (s) | Slowest tok/s | Turns | Request errors | Recall | Elapsed (s) | Queue-only samples / total | Peak KV use (%) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bf16-slots2 | 289.58 | 8.00 | 24/30 | 3 | 2/5 | 429.1 | 279/417 | 60 |
| bf16-slots32 | 42.68 | 3.96 | 22/30 | 4 | 1/5 | 420.4 | 285/409 | 70 |
| fp8-slots32 | 8.12 | 6.67 | 30/30 | 0 | 5/5 | 65.7 | 0/64 | 48 |

### Send-ready Czech client replies per GPU-hour

The earlier blind review graded the same 20 Czech support prompts for factual fidelity, action and format, and Czech wording. A send-ready reply earned 2/2 on all three from one AI reviewer. Each model served one prompt at a time after warmup. The denominator spans the first submission through the last completion, including unsuccessful drafts. The hourly rate extrapolates that observed window on one reserved GPU and excludes model startup and human review.

| Model | Send-ready / 20 | Measured window (s) | Send-ready / GPU-hour |
| --- | --- | --- | --- |
| stock Llama 3.1 8B | 2 | 57.44 | 125.4 |
| ČVUT Llama 3.1 8B | 3 | 28.96 | 373.0 |
| Qwen2.5 14B | 1 | 52.57 | 68.5 |
| Mistral Small 3.2 24B | 6 | 102.34 | 211.1 |
| Gemma 4 31B | 7 | 110.57 | 227.9 |

At this sample size, each additional send-ready answer changes the acceptance rate by five percentage points. The ČVUT model's high hourly estimate comes from three accepted replies in a short run. Gemma had the highest acceptance count and Mistral was one reply behind.


[Machine-readable results](inference-tuning.json)
