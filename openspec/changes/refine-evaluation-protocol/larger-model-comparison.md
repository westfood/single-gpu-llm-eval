# Comparing 1.5B BF16 with 14B AWQ on one L40S

**Decision.** Does Qwen2.5-14B-Instruct at 4 bits improve tool use and Czech answers enough to justify the change in first-token latency, per-user speed and session capacity? The saved 1.5B BF16 experiment supplies the reference. The comparison driver records each new workload and repeated scorer run under its own checkpoint and serving profile.

## Checkpoints and controls

| Qwen2.5-Instruct checkpoint | Role | Measurement |
| --- | --- | --- |
| [1.5B BF16](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/tree/989aa7980e4cf806f80c7fef2b1adb7bc71aa306) | Current service and small-model reference | Reuse the saved workload matrix and three full reference scores. Repeat the matched operating point on the same host during comparison. |
| [14B AWQ, 4-bit](https://huggingface.co/Qwen/Qwen2.5-14B-Instruct-AWQ/tree/539535859b135b0244c91f3e59816150c8056698) | Larger deployment candidate | Measure the full workload matrix, unloaded quality and quality under load. |
| [14B BF16](https://huggingface.co/Qwen/Qwen2.5-14B-Instruct/tree/cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8) | Same-size reference for the effect of AWQ on 14B | Run the same full scorer at one user and the single-session workload where they fit. |
| [1.5B AWQ, 4-bit](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-AWQ/tree/3ecffa0ceb27851800f45519bab9c457a04405e1) | Check whether quantization changes the small model's scores | Run the same full scorer at one user. |

Compare 1.5B BF16 with 14B AWQ to make the deployment decision. Compare BF16 with AWQ **within each size** to estimate the effect of quantization. Compare the two BF16 references at one user for a size comparison. Report the scope of any missing pair if a control cannot run.

## What fits

The host reported 46,068 MiB. The existing 88% runtime budget is 39.59 GiB. Checkpoint tensor sizes are 2.88 GiB for 1.5B BF16, 9.29 GiB for 14B AWQ and 27.51 GiB for 14B BF16. The 14B model has 48 layers, eight KV heads and 128 dimensions per head. At two bytes per cache element, keys and values cost 196,608 bytes per cached token, or 2.93 GiB per 16,000-token history. Twenty independent histories would use 58.59 GiB for KV alone. The 1.5B model needs 8.54 GiB for those same histories. [14B configuration](https://huggingface.co/Qwen/Qwen2.5-14B-Instruct-AWQ/blob/539535859b135b0244c91f3e59816150c8056698/config.json) · [AWQ tensor index](https://huggingface.co/Qwen/Qwen2.5-14B-Instruct-AWQ/blob/539535859b135b0244c91f3e59816150c8056698/model.safetensors.index.json) · [BF16 tensor index](https://huggingface.co/Qwen/Qwen2.5-14B-Instruct/blob/cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8/model.safetensors.index.json)

Before runtime overhead, 14B AWQ leaves 30.30 GiB for KV and other allocations. Shared prefixes, staggered context growth and scheduling change the number of resident tokens. Record actual free disk, startup allocation, KV blocks and token capacity, peak KV use, preemptions and queue depth. Preserve any OOM, context rejection or timeout at its offered load.

## Run order

1. **Prepare each model separately.** Parameterize the current fixed weight path, revision, inventory and serving dtype before running a new checkpoint. Keep the current measurement archive intact. Give each checkpoint and replicate its own output directory and record model and tokenizer hashes, template, quantization group size, actual kernel, activation and KV dtype. Keep vLLM 0.10.2. Try AWQ-Marlin with BF16 activations and BF16 KV, and confirm the startup log. If a dtype change is necessary, repeat the reference at the matched dtype or declare the difference. [Pinned vLLM kernel](https://github.com/vllm-project/vllm/blob/v0.10.2/vllm/model_executor/layers/quantization/awq_marlin.py)
2. **Check the API and inputs.** Serve one model at a time on the same otherwise-idle L40S. Exercise the supplied tool call, validate its name and arguments, return the tool result and check the final JSON. Record failures. Use identical prompt text, templates where compatible, scorer hashes, sampling, seed, warm-up and cache isolation. Record actual input and output token counts. Use the same labeled chat proxy until the official fixture is supplied.
3. **Measure capacity.** Compare 1.5B BF16 and 14B AWQ first with prefix caching enabled, 32 sequence slots, 8,192 scheduled tokens, 32,768 context and the same 88% budget. Repeat with prefix caching disabled to measure its contribution. Drive chat and 1, 5, 10 and 20 six-step agent sessions with the existing scenario and 400-token response cap. Repeat the boundary loads three times, alternating model order. Report each run's p50/p95 first-token time, slowest user's decode rate, aggregate throughput, caps, errors, recall and resource counters. Preserve the first failure if a larger checkpoint cannot sustain a level.
4. **Measure quality and variation.** For the precision comparison, match the saved reference serving settings, including disabled prefix caching. Use three full single-worker scorer runs per checkpoint at temperature 0 and seed 42. Score the operating configuration separately with prefix caching enabled. Record per-suite scores and the mean of the five suites. The saved 1.5B BF16 reference scored 90% on tool calls (BFCL) and 50% on Czech in each of three runs. Compare matched item outcomes and report each suite's repeat range alongside the BF16-to-AWQ difference. Zero observed spread across three runs is limited evidence. If the difference is comparable to the spread, report it as unresolved. Run the full scorer once alongside 20 continuously offered agent sessions on the candidate and measure overlap and failures.
5. **Choose the operating point.** Calculate M at p95 first-token latency ≤ 2.0 s and ≥ 15.0 output tok/s for every user. Show the largest qualifying load, six-step coverage, recall and output caps, plus the largest load where every response finished uncapped. Apply the existing quality limits of 4 percentage points overall and 10 per suite against the three-run reference. Report both the replacement's change from 1.5B BF16 and the same-size precision deltas. If the larger model improves quality while reducing M, give both operating points and the measured cost per additional gain in tool or Czech accuracy. Keep raw runs, launch settings and scorer outputs together for replay.

## Measured operating points

On the same L40S with prefix caching enabled, **1.5B BF16 met both timing targets at 20 agents**. The slowest user received 33.96 output tokens/s and p95 time to first token was 1.40 s. All 20 agents recalled the expected value. Ten of 120 responses reached the 400-token cap. Every tested load on this checkpoint included at least one capped response. The two additional 20-agent runs also passed both timing targets.

**14B AWQ met both targets at one agent** in all three repetitions (p95 1.25–1.26 s, slowest user 53.59–54.19 tokens/s). At five agents all three runs missed both targets (3.75–3.85 s and 12.48–12.91 tokens/s). Two to four agents were untested. Ten was the largest tested load at which every response finished before the cap. At 20 agents, all 20 recalled the expected value and all 120 requests succeeded, but p95 rose to 51.20 s, the slowest user received 2.51 tokens/s and eight responses reached the cap. The engine used up to 98.62% of its KV cache and recorded 59 preemptions during that run. Disabling prefix caching increased p95 to 188.81 s and preemptions to 226 at the same load.

The five-request Czech chat proxy gave a different picture from the long agent histories. At one chat user, p95 time to first token was 0.19 s on 1.5B BF16 and 0.20 s on 14B AWQ. The respective decode rates were 173.08 and 70.75 tokens/s. All ten chat responses finished before the cap.

| Three-run unloaded average, prefix caching disabled | 1.5B BF16 | 1.5B AWQ | 14B BF16 | 14B AWQ |
| --- | ---: | ---: | ---: | ---: |
| Math | 69.00% | 64.00% | 97.00% | 92.00% |
| Instruction following | 53.10% | 47.59% | 82.07% | 84.14% |
| Tool calls | 90.00% | 84.00% | 96.00% | 94.00% |
| Recall | 100.00% | 100.00% | 100.00% | 100.00% |
| Czech | 50.00% | 36.00% | 88.00% | 96.00% |
| Mean of the five suites | 72.42% | 66.32% | 92.61% | 93.23% |

Suite scores repeated exactly across three fixed-input, fixed-seed runs per checkpoint. Moving from 1.5B BF16 to 14B AWQ gained 23 net correct Czech answers and two net correct tool calls out of 50 cases each. Those gains cost 19 qualifying simultaneous agents across the tested levels. For a service committed to 20 agents, retain 1.5B BF16 and disclose the response caps. For a single agent where Czech accuracy matters more, 14B AWQ improved quality and finished all six steps uncapped in each repeat.

Within the 14B pair, AWQ reduced tensor storage from 27.51 to 9.29 GiB and increased the runtime's KV capacity from 53,952 to 153,296 tokens at the same 88% memory budget. At one agent with prefix caching disabled, decode rose from 22.80 to 54.48 tokens/s. AWQ gained eight percentage points on Czech and lost five on math and two on tool calls. The small model responded differently to quantization, losing 6.10 points on the mean and 14 on Czech. Both losses exceeded the respective quality limits.

With prefix caching enabled, 14B AWQ averaged **92.95% idle and 92.83% under 20 offered agents**. Each run scored all 320 cases with zero API errors and passed both quality limits. Under load it scored 92% on math, 84.14% on instruction following, 94% on tool calls, 100% on recall and 94% on Czech. All 20 agent sessions were active for 99.985% of the 775.5-minute scorer window. The other 6.95 seconds had 19 active sessions. Across the background workload, including startup and drain, 12,360 requests finished, seven reached the response cap and none failed. The private evidence archive includes the raw requests, session events and offline replay of all 14 scorer outputs.

## Reproduce the comparison

Use the serving and scorer environments from the original run on the L40S. From the repository directory, download the pinned checkpoints to the comparison directory and keep the original run at `~/llm-eval/runs/evaluation`. The downloader checks each tensor shard against its published SHA-256. With the GPU free, run the comparison driver on a separate loopback port. The driver writes progress under `~/llm-eval/comparison/runs` and skips finished phases when restarted.

```bash
python3 scripts/comparison_weights.py ~/llm-eval/comparison/models 14b-awq 14b-bf16 1.5b-awq
EVAL_PORT=8142 python3 -u scripts/compare_models.py
python3 scripts/comparison_results.py ~/llm-eval/comparison/runs ~/llm-eval/runs/evaluation \
  --report ~/llm-eval/comparison/model-comparison.md > ~/llm-eval/comparison/comparison-results.json
```
