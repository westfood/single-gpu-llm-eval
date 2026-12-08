# Single-request context on one NVIDIA L40S

Qwen3.5-4B processed a full million-token input and retrieved codes from three widely separated positions. First output took 7 minutes 4 seconds. The ordinary review endpoint rejected both large inputs.

| Deployment | Input tokens | HTTP outcome | Verified input tokens | Codes in order | First output | Total time |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Qwen2.5-1.5B review | 4,096 | Generated | 4,096 | 3/3 | 0.09 s | 0.27 s |
| Qwen2.5-1.5B review | 250,000 | 400, rejected | — | — | — | 0.03 s |
| Qwen2.5-1.5B review | 1,000,000 | 400, rejected | — | — | — | 0.07 s |
| Qwen3.5-4B native | 4,096 | Generated | 4,096 | 3/3 | 2.37 s | 2.98 s |
| Qwen3.5-4B native | 250,000 | Generated | 250,000 | 3/3 | 34.74 s | 35.41 s |
| Qwen3.5-4B with 4× YaRN | 1,000,000 | Generated | 1,000,000 | 3/3 | 424.35 s | 425.84 s |

## What the long requests exercised

The client submitted a single text-only completion with an already formatted prompt encoded as token IDs. Each request reserved a separate 400-token reply allowance. The generated synthetic Czech log contained independent seven-digit codes at 10%, 50%, and 90% of the serialized input. The output had to return those codes in order. Server-reported usage confirmed all 250,000 and all 1,000,000 input tokens, and both replies used 30 tokens. Hash checks reproduced the submitted token sequences.

The native run had a 262,144-token total window. The extended run used the same pinned weights with Qwen’s published static YaRN factor of four and a 1,010,000-token total window. vLLM 0.19.1 used BF16 weights, default BF16 attention KV, FlashAttention 2, one sequence slot, chunked prefill in batches of up to 4,096 tokens, and disabled prefix caching on one L40S. The review endpoint and the previously measured 14B W4A8 TensorRT engine each have a 32,768-token configured window. HTTP rejection was directly tested on the review endpoint. [Qwen model card](https://huggingface.co/Qwen/Qwen3.5-4B/blob/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/README.md)

Each long input has one measured request. These measurements establish input admission, generation, and exact retrieval for the tested documents. Multi-user concurrency, summarization quality and latency distributions at these lengths remain unmeasured. The ordinary review endpoint was restored and passed a streaming check.

The evidence archive contains the probe, saved replies, rejection messages, model and engine settings, token-sequence hashes, and verification logs. The recorded latency starts at submission after the client constructs the token IDs.
