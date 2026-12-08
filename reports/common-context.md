# Context available to a user on one L40S

The Qwen2.5-1.5B review endpoint is configured for a 32,768-token total window. The separate Qwen3.5-4B experiment used a 262,144-token native window and a 1,010,000-token window with 4× YaRN. A request shares its window between formatted input and generated output. For example, reserving 400 tokens for the reply leaves up to 32,368 formatted input tokens on the review endpoint. Retrieval accuracy and waiting time also affect what users can do with that budget.

For capacity planning, read the 4B results across the full range. One fresh user request took a median 1.87 s to first output at 32,000 input tokens, 4.60 s at 65,536, and 12.39 s at 131,072 (three trials each). The 250,000-token native probe took 34.74 s, and the 1,000,000-token extended probe took 424.35 s (one trial each). Every one of these prompts returned all three reference codes. Large codebase reasoning, document synthesis, and simultaneous users at those long lengths remain unverified.

The shorter input tiers below reproduce observed chat and agent workloads. They establish the latency users might see on requests of those sizes. The full window remains available to shorter requests on the same deployment.

## Evidence for choosing lengths

| Workload | Requests | p50 input | p90 input | p95 input | Interpretation |
| --- | ---: | ---: | ---: | ---: | --- |
| Azure conversation, 2023 sample | 19,366 | 1,020 | 2,735 | 4,083 | 4,096 covers 97.9% of this historical sample. |
| Azure code, 2023 sample | 8,819 | 1,469 | 5,194 | 7,315 | 8,192 covers the entire sample. |
| Supplied six-turn replay on the review deployment, 20 agents | 120 | 15,403 | 25,371 | 25,800 | 24,576 covers 72.5%. The largest request had 26,079 tokens. |
| Provisional short chat in the delivery | 5 | 117 | 128 | 128 | Existing smoke workload, with a median first output of 0.015 s. |

The Azure figures are nearest-rank percentiles calculated from the published per-invocation ContextTokens column. The supplied agent figures count each turn once, including its accumulated history. The traffic mix of future Czech clients remains unknown. The 2025 OpenRouter study adds a cross-check for the middle range. Its overall mean prompt length rose to over 6,000 tokens. [Azure data](https://github.com/Azure/AzurePublicDataset/blob/master/AzureLLMInferenceDataset2023.md) · [Patel et al., Splitwise](https://www.microsoft.com/en-us/research/publication/splitwise-efficient-generative-llm-inference-using-phase-splitting/) · [OpenRouter study](https://openrouter.ai/state-of-ai)

In TraceLab v1, the median *replayed prefix* per coding-agent step was 126k tokens for Claude and 116k for Codex. The median fresh addition was 857 and 886 tokens respectively. A 131,072-token fresh prompt measures the cost of loading a history of that order from scratch. Continuing with a cached history has a different cost. The 65,536 tier shows how first-output time changes on the way to that size. [TraceLab, per-step input length](https://arxiv.org/html/2606.30560v1)

## Single-user measurements

Each cell gives median time to first streamed text in seconds, the observed minimum–maximum, and the number of prompts that returned all three codes in order. Each measured cell uses three distinct Czech log prompts after a separate engine warm-up. First output is timed from local submission after tokenization. All 48 measured prompts completed and the server confirmed the exact input length.

| Input tokens | Qwen2.5-1.5B BF16 review | Qwen3.5-4B BF16 native |
| ---: | --- | --- |
| 1,024 | 0.021 s (0.019–0.021), 3/3 | 0.064 s (0.063–0.233), 3/3 |
| 4,096 | 0.074 s (0.074–0.075), 3/3 | 0.202 s (0.199–0.204), 3/3 |
| 8,192 | 0.163 s (0.162–0.165), 3/3 | 0.411 s (0.407–0.414), 3/3 |
| 16,384 | 0.388 s (0.382–0.388), 3/3 | 0.875 s (0.865–0.881), 3/3 |
| 24,576 | 0.671 s (0.662–0.673), 3/3 | 1.384 s (1.360–1.393), 3/3 |
| 25,800 | 0.729 s (0.728–0.735), 3/3 | — |
| 26,080 | 0.732 s (0.731–0.737), 2/3 | — |
| 32,000 | 0.981 s (0.974–0.982), 0/3 | 1.868 s (1.862–1.876), 3/3 |
| 65,536 | — | 4.601 s (4.571–4.650), 3/3 |
| 131,072 | — | 12.392 s (12.257–12.399), 3/3 |

A dash marks an unmeasured combination. The 1.5B endpoint has a 32,768-token total window and prefix caching enabled. The native 4B deployment has a 262,144-token total window, one sequence slot and prefix caching disabled. Both ran vLLM on the same L40S, with distinct synthetic document bodies for each measured request. The archive records engine versions and launch arguments. Each prompt placed independent reference codes at 10%, 50% and 90% of the input. The test measures ordered retrieval in a synthetic Czech log. Broader Czech answer quality and multi-document reasoning need their own tasks.

The review model returned all three codes in all three trials at the supplied replay’s p95 of 25,800 tokens. At 26,080 it passed twice. At 32,000 it skipped the middle code in all three trials despite returning its first output in under a second. The 4B model passed every tested tier, with all three 32,000-token trials below two seconds and all three 65,536-token trials above four seconds. Three trials per tier support reporting individual times and medians. A production p95 or concurrent-user service level needs more observations under the intended load.

## Reused history and maximum-size checks

The original 1.5B six-turn replay exercised reusable history. With lengths reaching roughly 26k, p95 first output over all turns was 0.22 s for one agent, 0.49 s for five, and 1.50 s for twenty. These numbers include queueing and shorter early turns. The existing per-user fresh-input concurrency benchmark uses a different retrieval task and reports 1, 5, 10 and 20 users separately.

On the same L40S, the earlier 4B probes returned all three codes at 250,000 input tokens with native positions (34.74 s to first output), and at 1,000,000 with 4× YaRN (424.35 s). Each was measured once. Treat these as batch feasibility evidence. The available traces do not establish how frequently this deployment's users will need either length.

## Reproduction

Run the probe with the mounted local tokenizer and serving endpoint. Select `review`, `review-tail` or `native` via `--profile`, and pass `--warmup --repetitions 3 --seed 42 --reserve 400`. Each output directory holds individual replies, token counts, prompt hashes and timings. In the extracted common-context evidence archive, run `python3 context_profile_results.py .` to regenerate the JSON summary using only the standard library. The source notes in `reference/SOURCES.md` identify the trace versions and the original replay files.
