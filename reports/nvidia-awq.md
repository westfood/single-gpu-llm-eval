# NVIDIA AWQ on one L40S

**W4A8 is the better TensorRT configuration for Qwen2.5-14B-Instruct on this GPU.** Across three synchronized five-agent runs, its p95 time to first output was 2.32 seconds. W4A16 took 3.74–3.85 seconds. That is a 39% reduction using the median of the three run-level p95s. The slowest W4A8 user received 13.51–14.33 output tokens/s. Five simultaneous agents still missed both assignment targets in every run.

One agent met both performance targets in every run with either precision. For five agents arriving two seconds apart, W4A8 met both targets and passed final recall in one of three runs. Its slowest user in that run received 15.011 tokens/s. This margin and the two misses make five staggered agents an unreliable commitment on this configuration.

W4A8 scored 93.21% on the unloaded five-suite mean and W4A16 scored 92.28%. The Czech suite favored W4A8 by two questions. The blind client-writing review favored W4A16 by one send-ready response. Both engines failed the separate streamed tool-call sample. For an endpoint that needs to run the supplied agent flow today, retain the previously tested vLLM service. Its published AWQ checkpoint scored 48/50 on Czech and passed the streamed tool sample. Its five-agent burst p95 was slower at 3.78–3.88 seconds. That historical comparison also changes calibration and serving software.

## Agent performance

The ranges cover three repetitions per workload. The five-agent burst starts all sessions together. The spaced workload starts one session every two seconds.

| Precision | Agents | p95 first output (s) | Slowest user (tok/s) | Met both targets and recall | Completed turns | Capped at 400 | Exact final recalls |
| --- | --- | --- | --- | --- | --- | --- | --- |
| W4A16 | 1 | 1.44–1.47 | 53.14–53.18 | 3/3 | 18 | 0 | 3 |
| W4A16 | 5 burst | 3.74–3.85 | 11.14–12.05 | 0/3 | 90 | 0 | 15 |
| W4A16 | 5 spaced | 1.63–2.68 | 11.45–11.95 | 0/3 | 90 | 0 | 15 |
| W4A8 | 1 | 1.11–1.13 | 53.48–53.54 | 3/3 | 18 | 0 | 3 |
| W4A8 | 5 burst | 2.32 | 13.51–14.33 | 0/3 | 90 | 0 | 15 |
| W4A8 | 5 spaced | 1.17–1.85 | 14.03–15.01 | 1/3 | 90 | 0 | 15 |

## Unloaded quality

The official scorer ran all 320 items at concurrency one with greedy decoding and seed 42. The IFEval percentage uses the supplied scorer’s instruction-level calculation.

| Suite | W4A16 (%) | W4A8 (%) | W4A8 change (pp) |
| --- | --- | --- | --- |
| GSM8K | 96.00 | 96.00 | +0.00 |
| IFEval | 81.38 | 82.07 | +0.69 |
| BFCL | 96.00 | 96.00 | +0.00 |
| Long-context retrieval | 100.00 | 100.00 | +0.00 |
| Czech | 88.00 | 92.00 | +4.00 |
| Five-suite mean | 92.28 | 93.21 | +0.94 |

## Czech support replies

One AI reviewer graded 20 blinded response pairs for factual fidelity, action and format, and Czech wording. Each dimension earned 0–2 points. A reply was send-ready only when it earned 2 on all three.

| Precision | Send-ready | Sequential GPU time (s) | Send-ready replies per GPU-hour |
| --- | --- | --- | --- |
| W4A16 | 3/20 | 45.4 | 238 |
| W4A8 | 2/20 | 46.6 | 155 |

W4A8 answered 20/20 Czech math questions, 9/10 factual questions and 17/20 exact-instruction prompts. W4A16 scored 18/20, 8/10 and 18/20 respectively. W4A8 corrected a train-duration problem, a book-length problem and the planet nearest the Sun. It lost the prompt asking for a router description in at most 20 words.

Both engines got 77/100 IFEval prompts entirely correct. Their original instruction counts were 119/145 for W4A8 and 118/145 for W4A16. Replaying all cases with evaluator seed 42 reproduced both original runs. Across seeds 0–9 and 42, a language-identification check in W4A8 case `ifeval_3669` changed its verdict on identical saved text. W4A8’s replayed instruction score was 81.38–82.07%, and W4A16’s stayed at 81.38%. The original one-instruction margin is within the observed scoring variation.

Both engines returned a first-turn text response on the assignment’s streamed tool sample. Neither emitted the structured tool call needed to continue to the second turn. The 48/50 scores are from the nonstreaming BFCL requests with the common Qwen parser. The earlier vLLM AWQ and FP8 deployments passed this two-turn sample. The current TensorRT service would need support for streamed automatic tool calls before substituting it for that endpoint.

The only reply judged send-ready for one engine alone was W4A16’s internal handoff. It retained the call directions, failed restart and callback restriction in the requested three bullets. W4A8 returned a paragraph. Both engines produced the correct single-sentence data-recovery rewrite and correctly calculated that eight devices remained offline.

Several failures would be visible to a Czech customer. Both engines addressed paní Nováková with the wrong grammatical case. W4A8 mixed Russian into a delayed-repair update and added an erroneous division by 1024 after giving the correct 37.5 MB/s conversion. W4A16 gave the correct conversion and caveat within three sentences. On this 20-prompt sample, one reply changes the readiness rate by five percentage points. Treat the human-editing examples as more informative than the one-reply difference.

## What changed

Both engines use Qwen2.5-14B-Instruct at revision `cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8` on one 46,068 MiB NVIDIA L40S. NVIDIA Model Optimizer 0.27.1 produced both AWQ checkpoints from the same BF16 weights. Both use groups of 128, exclude the output head from the engine’s groupwise recipe, and keep the KV cache in BF16. W4A8 adds FP8 E4M3 activation quantization to the groupwise linear layers. The engine configs, checkpoint scales, and hashes of the serialized engines are in the evidence archive. [NVIDIA groupwise plugin](https://github.com/NVIDIA/TensorRT-LLM/blob/v0.19.0/cpp/tensorrt_llm/plugins/weightOnlyGroupwiseQuantMatmulPlugin/weightOnlyGroupwiseQuantMatmulPlugin.cpp#L240-L260)

I generated 64 synthetic Czech technical-support examples separately from the evaluation prompts. NVIDIA’s converter selected the first 32 entries, covering 16 fictional cases in plain chat and tool-transcript form. Both runs used seed 1234, batch size one, and a 384-token calibration length limit. A different calibration corpus could affect this comparison. [NVIDIA converter](https://github.com/NVIDIA/TensorRT-LLM/blob/v0.19.0/tensorrt_llm/quantization/quantize_by_modelopt.py#L717-L728)

TensorRT-LLM 0.19.0 and TensorRT 10.9 built both engines on the target GPU. The common serving configuration uses a 32,768-token context, 32 sequence slots, an 8,192-token scheduling budget, chunked prefill, and reusable KV blocks. The cache is capped at 131,072 tokens and 82% of free GPU memory, whichever is smaller. Each timing run starts a fresh engine process, then sends one short warm-up request. The six-turn sessions use the supplied scenario, identical seeds, a 400-token cap, and actual client-arrival timestamps. A fresh process prevents cache contamination between repetitions.

Time to first output runs through the first nonempty streamed text or tool-argument event. The nearest-rank p95 is the slowest of six turns at one agent and the second slowest of 30 at five agents. Per-user decode rate divides all tokens after that user’s first output events by their combined decode time. A repetition qualifies when all turns complete, every session retrieves its exact final value, p95 is at most 2.0 seconds, and every user gets at least 15.0 output tokens/s. These are measurements of one and five agents. Full assignment qualification would also require its higher concurrency and under-load quality checks.

For the nonstreaming tool suite, a small transport adapter converts the model's well-formed Qwen `<tool_call>` JSON into OpenAI tool-call fields. Both engines use identical parsing. The adapter leaves names and argument values as generated, has no access to expected answers, and forwards unparseable content with an empty tool-call list. The separate streamed two-turn sample records the behavior of NVIDIA's streaming API with this adapter configuration. The evidence includes the adapter and the unmodified scorer's saved responses.

The 20 client replies per engine were generated sequentially. The reviewer graded randomized A/B pairs independently for each scenario before opening the assignment key. The hourly figure extrapolates from the first request to the last completion on a reserved warm GPU. It excludes human editing and infrastructure costs.

Both serialized engines are 9,962,619,404 bytes. They have different SHA-256 hashes. The exported W4A8 checkpoint contains activation scales for all five first-block projections inspected. W4A16 has none of those activation scales. The output head is stored as a 152,064 × 5,120 BF16 tensor in both checkpoints.

The isolated serving environment used Python 3.12, PyTorch 2.6.0+cu124, NVIDIA driver 570.211.01, Open MPI loopback transport, and the TensorRT-LLM 0.19.0 Linux x86-64 CPython 3.12 wheel with SHA-256 `198cab5acfc3666954f86a9918ba57c98197ee9cf8b17d0764f82bc81f67b0f6`. The exact resolved packages are in `analysis/environment.txt`. The offline assignment scorer ran in its original independent environment. [NVIDIA package index](https://pypi.nvidia.com/tensorrt-llm/)

To recompute the comparison from the extracted evidence, run `python3 scripts/results.py` and `python3 scripts/tables.py` from its root. `python3 scripts/verify_timing.py` replays the timing arithmetic from every request. With the original evaluator environment and bundle, run `python scripts/verify_scores.py /path/to/bundle runs/w4a8/score.json runs/w4a16/score.json` to validate all saved suite scores at fixed evaluator seed 42. The archived IFEval sensitivity check records the outcomes of the additional seeds.

## Verification

The saved case IDs and scorer fingerprints matched the original bundle. Replaying the 640 saved quality responses at evaluator seed 42 reproduced all ten suite results. Recomputing the 18 timing summaries reproduced all 396 turns. All 66 final recalls were correct. The original review service was restored and returned generated text followed by a stream completion event.
