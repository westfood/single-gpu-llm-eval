# Qwen3.8-27B · AWQ INT4 weights, BF16 KV, low reasoning

The unloaded model passed **49/50 Czech cases** and **46/50 tool cases**. Of 20 Czech customer prompts with 400 output tokens, 19 received visible text and four reached the token cap. Blinded grading of the drafts is pending. The separate streamed ticket and final JSON checks passed.

| Unloaded official suite | Score |
| --- | ---: |
| GSM8K | 98.00% |
| IFEval | 75.86% |
| Tool calls | 92.00% |
| Retrieval | 100.00% |
| Czech | 98.00% |
| Equal-weight mean | 92.77% |

All 320 case decisions and scores were independently replayed. On the reasoning probe the first reasoning event arrived at 0.52 s and the first visible answer at 1.88 s.

| Opening tokens per session | Sessions | Cold first output, p95 range across 3 bursts | Follow-up first output, p95 range | Fully correct jobs | Capped requests |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1,536 | 1 | 1.41–1.42 s | 4.54 s | 0/3 | 0/36 |
| 1,536 | 5 | 3.53–3.58 s | 6.39–6.61 s | 1/15 | 5/180 |
| 16,000 | 1 | 6.51–6.56 s | 4.89 s | 0/3 | 0/36 |
| 16,000 | 5 | 28.84–28.95 s | 7.38–7.89 s | 0/15 | 0/180 |

Each job has six tool calls and six replies. First output counts visible content or tool arguments. All twelve bursts opened at the exact requested length. All 36 jobs passed the final tool-call check, but only one returned the required final JSON. No requests failed at the transport layer. Five fresh 16K sessions missed both the official 2 s threshold and the additional 5 s service preference.

vLLM reported 18.23 GiB for model loading and 18.08 GiB available for KV cache. At five 16K sessions peak reported cache usage was 36.4–37.0% with zero recorded preemptions in each burst. These measurements give no evidence that cache exhaustion caused the long cold wait at this point. The FP8 **weight** run will test a second precision on the same architecture and cache setting.

The twelve burst summaries were independently recomputed from per-request, session and resource records. [Raw timing, official scores and per-case client outcomes](screening-evidence.tar.gz)
