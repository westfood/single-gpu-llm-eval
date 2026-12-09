# Qwen follow-up on one L40S

Each burst starts 20 independent Czech agent sessions at the same time. Cold latency measures time to the first visible answer or tool argument. Warm latency covers the eleven linked follow-ups per session. The table shows the worst repeat for p95 latency and the slowest user's rate. Each request reserves 400 output tokens.

| Configuration | Input tokens per agent | Repeats | Cold p95 s | Warm p95 s | Slowest cold tok/s | Slowest warm tok/s | Correct tasks | Mean correct/min |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen3.6 BF16 cache, existing 8,192 budget | 1536 | 3 | 1.95 | 0.72 | 65.09 | 24.28 | 47/60 | 35.15 |
| Qwen3.6 BF16 cache, existing 8,192 budget | 2048 | 3 | 2.27 | 1.05 | 52.29 | 24.41 | 42/60 | 30.85 |
| Qwen3.6 BF16 cache, existing 8,192 budget | 4096 | 3 | 4.49 | 0.76 | 11.55 | 24.00 | 52/60 | 35.09 |
| Qwen3.6 BF16 cache, existing 8,192 budget | 16000 | 3 | 19.46 | 0.83 | 2.69 | 19.90 | 50/60 | 19.95 |
| Qwen3.6 BF16 cache, existing 8,192 budget | 26000 | 3 | 36.09 | 20.42 | 2.44 | 2.17 | 55/60 | 2.68 |
| qwen4-off bounded memory | 1536 | 3 | 7.23 | 1.06 | 4.36 | 12.61 | 33/60 | 12.75 |
| qwen4-off bounded memory | 2048 | 3 | 9.25 | 1.03 | 3.09 | 12.14 | 34/60 | 13.45 |
| qwen4-off bounded memory | 4096 | 3 | 18.92 | 1.81 | 2.39 | 8.34 | 28/60 | 8.28 |
| qwen4-off bounded memory | 16000 | 3 | 91.25 | 4.05 | 2.13 | 4.22 | 28/60 | 4.11 |
| qwen4-low bounded memory | 1536 | 3 | 21.88 | 9.22 | 3.86 | 5.41 | 39/60 | 5.52 |
| qwen4-low bounded memory | 2048 | 3 | 22.93 | 11.03 | 3.36 | 4.77 | 42/60 | 5.23 |
| qwen4-low bounded memory | 4096 | 3 | 40.78 | 15.74 | 2.37 | 3.42 | 51/60 | 4.51 |

A timing pass requires three repeats with p95 at most 2.0 seconds and at least 15 tokens/s per user in both phases. A deployment recommendation also requires its official quality gate under load. Whole-task correctness is measured separately.

## Low reasoning at 16,000 input tokens

The original burst returned exact input usage for 17/20 agents. 3 cold streams hit the 300-second socket timeout and returned no final usage. That attempt is archived separately. The retry uses a 900-second socket timeout with the same model, prompts, output budget and latency targets.

## Qwen4 execution

The reasoning-off timing trials completed. A repeat with verified 1,536-token agent openings during the official scorer is queued.

Verified both Qwen4 shards; ready for inference.

## Measurement isolation and storage

The 2026-12-09 18:32 UTC sample saw GPU clients: VLLM::EngineCor. The host had 3.5 GiB free on the persistent volume and 39.3 GiB of available RAM. GPU-process sampling runs every ten seconds from 8 December at 11:28 UTC.

Standalone latency runs use the GPU exclusively for the selected deployment. In the loaded-quality test the official scorer shares the same deployment with the agent traffic by design. During the original 14B AWQ KV comparison, CPU compilation overlapped the BF16-cache 16K workload, and checkpoint staging overlapped the FP8-cache burst. The two configurations are scheduled for separate repeats after staging, preserving the original measurements.

## Official quality at one request at a time

| Deployment | Math | Instructions | Tool calls | Retrieval | Czech | Mean |
| --- | --- | --- | --- | --- | --- | --- |
| Qwen3.6 BF16 cache | 98.00 | 89.66 | 94.00 | 100.00 | 96.00 | 95.53 |
| Qwen4 reasoning off | 98.00 | 85.52 | 88.00 | 100.00 | 100.00 | 94.30 |
| Qwen4 low reasoning | 98.00 | 80.00 | 90.00 | 100.00 | 98.00 | 93.20 |
| Qwen4 reasoning off, bounded memory | 98.00 | 88.28 | 86.00 | 100.00 | 98.00 | 94.06 |

The Czech column covers 50 supplied checks.

## Official quality with 20 agents

| Deployment | Starting tokens per agent | Math | Instructions | Tool calls | Retrieval | Czech | Mean | Quality gate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen3.6 BF16 cache, existing 8,192 budget | 1536 | 99.00 | 89.66 | 96.00 | 100.00 | 96.00 | 96.13 | pass |
| Qwen3.6 BF16 cache, existing 8,192 budget | 16000 | 97.00 | 88.97 | 94.00 | 100.00 | 96.00 | 95.19 | pass |
| qwen4-off bounded memory | 498 | 98.00 | 84.14 | 90.00 | 100.00 | 100.00 | 94.43 | pass |

The official scorer sent one request at a time alongside the 20-agent workload. The table uses opening lengths from actual traffic. The original Qwen4 score used 498-token agent openings and the original Qwen3.6 runs used 597. The synchronized timing trials independently verified their longer inputs.

## Czech customer replies

One AI reviewer assessed the 20 matched scenarios with reasoning settings visible. A send-ready draft earned full marks for factual accuracy, requested action and written Czech. These replies used the original single-request configuration.

With reasoning off, 6/20 drafts were ready to send. 2/20 reached the 400-token limit and 0/20 returned no visible reply.
With reasoning low, 4/20 drafts were ready to send. 5/20 reached the 400-token limit and 2/20 returned no visible reply.

In the pricing dispute, reasoning off promised an unauthorized three-month discount and a five-day deadline. Low reasoning returned an unfinished internal plan. Both modes correctly calculated the remaining device count and provided the three steps for reporting an outage. [Case-by-case judgments](approach-audit/qwen4-czech-review.json).

## Connection failure in the original 20-agent bursts

The Linux benchmark control group recorded 2 out-of-memory kills. SSH access recovered and both single-request quality runs completed. The per-process I/O telemetry permission error was observed when the server disappeared. The retry reduces the configured per-slot window from 32,768 to 24,576, uses a 2,048-token batch and 256-token microbatch, and disables context checkpoints.

Reasoning off recorded cold p95 of 6.20 seconds for the first 20 calls at 1,536 input tokens each. The rest of the burst was interrupted, so this one observation cannot qualify capacity.

Reasoning low recorded cold p95 of 11.88 seconds for the first 20 calls at 1,536 input tokens each. The rest of the burst was interrupted, so this one observation cannot qualify capacity.

## Model attribution

Qwen4-35B-A3B by the Qwen team, quantized by Unsloth as UD-Q4_K_XL. Both model cards identify Apache License 2.0. [Original model license](https://huggingface.co/Qwen/Qwen4-35B-A3B/blob/main/LICENSE) · [Quantized checkpoint](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) · [License terms](https://www.apache.org/licenses/LICENSE-2.0).

qwen4-off: peak sampled server RSS 22.94 GiB and 16537.0 MiB of process disk reads during the observed interval. Model-file storage is recorded separately below.

qwen4-off bounded memory: peak sampled server RSS 12.26 GiB and 48.0 MiB of process disk reads during the observed interval. Model-file storage is recorded separately below.

qwen4-low: peak sampled server RSS 46.23 GiB and 48.8 MiB of process disk reads during the observed interval. Model-file storage is recorded separately below.

qwen4-low bounded memory: peak sampled server RSS 8.96 GiB and 0.0 MiB of process disk reads during the observed interval. Model-file storage is recorded separately below.

## Awaiting completed evidence

batch-4096, batch-8192, batch-16384, qwen4-off, qwen4-off bounded memory, qwen4-low, qwen4-low bounded memory, sglang-no_buffer, sglang-extra_buffer.

## Qwen4 weight placement

- Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf used host RAM (24,719,106,144 bytes).
- Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf used host RAM (11,520,258,240 bytes).

qwen4-off unloaded official quality gate: True.

qwen4-off bounded memory unloaded official quality gate: True.

qwen4-low unloaded official quality gate: True.
