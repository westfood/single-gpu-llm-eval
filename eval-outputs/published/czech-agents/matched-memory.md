# What fits on one L40S at five independent 16K inputs?

The 27B FP8 and INT4 launches used the same architecture and BF16 KV. FP8 weights used **9.41 GiB more GPU memory**, and vLLM allocated **9.33 GiB less to the cache pool**. At the busiest sampled point in the three five-user runs, FP8 reached **78.5% pool occupancy**, compared with **37.0% for INT4**. Neither incurred a new preemption during these bursts. The 10- and 20-user measurements will show whether cache pressure limits the FP8 deployment. [Measured timing and quality](27b-weight-precision.md)

## Device budget

The card reported 46,068 MiB, or 44.99 GiB. Each row uses the highest sampled GPU memory across three synchronized bursts at five users with 16,000 input tokens each. GPU weights and the reserved cache pool come from the startup log. The runtime residual is peak device use minus those two allocations. It includes CUDA graphs, buffers, allocator and driver overhead. One-second samples can miss a brief peak.

| Deployment with reasoning enabled | GPU weights, GiB | Cache pool, GiB | Runtime residual, GiB | Of which CUDA graphs, GiB | Peak device use, GiB | Free at peak, GiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3.6-35B AWQ | 22.03 | 15.99 | 3.70 | 0.69 | 41.72 | 3.26 |
| Qwen3.8-27B INT4 | 18.23 | 18.08 | 5.78 | 0.66 | 42.09 | 2.90 |
| Qwen3.8-27B FP8 | 27.64 | 8.75 | 5.94 | 0.70 | 42.33 | 2.66 |
| Qwen3-30B-A3B INT4 | 16.94 | 21.35 | 2.31 | 0.24 | 40.60 | 4.39 |

All four launches used vLLM 0.19.1 with the FlashInfer attention backend and one GPU. The two 27B runs used Triton/FLA for recurrent-layer prefill. INT4 reported Marlin linear kernels, while FP8 reported the default W8A8 block-FP8 configuration. The 30B run also reported a Marlin MoE kernel. Each checkpoint supplied its own tokenizer. Exact revisions, tokenizer object IDs and configuration hashes are in the [measurement data](matched-memory.json). The direct-answer 35B service and Qwen4 GGUF have their own measured budgets, including Qwen4 host placement. [35B deployment budgets](../../../reports/qwen-35b-vram.md)

## Context contents and cache reservation

The target allows 400 new tokens for each 16,000-token input. Logical attention storage is independent histories × 16,400 × full-attention layers × KV heads × head dimension × two tensors × two bytes. For recurrent layers, one padded state page per layer per session is a planning allowance. Prefix checkpoints and page rounding can consume more. The measured occupied-pool estimate multiplies the maximum reported cache fraction by the reserved pool. The resource samples span all six steps as histories grow, so that peak and the opening-length estimate describe different moments.

| Deployment | Full / recurrent layers | Logical attention at target, GiB | Five sets of recurrent state pages, GiB | Estimated occupied pool at peak, GiB | Peak pool occupancy |
| --- | ---: | ---: | ---: | ---: | ---: |
| 35B AWQ | 10 / 30 | 1.56 | 0.30 | 2.16 | 13.5% |
| 27B INT4 | 16 / 48 | 5.00 | 0.72 | 6.68 | 37.0% |
| 27B FP8 | 16 / 48 | 5.00 | 0.72 | 6.86 | 78.5% |
| 30B INT4 | 48 / 0 | 7.51 | 0 | 8.38 | 39.3% |

For the 27B architecture, BF16 attention and one set of recurrent pages at **20 × 16,400** would require about **22.9 GiB** for independent, fully resident histories. The FP8-weight launch reserved 8.75 GiB. The server may serialize, share prefixes or preempt requests. Completion of 20 submitted jobs therefore cannot by itself establish simultaneous residency. The selected 35B architecture spends substantially less memory per independent history.

A simple upper bound for **resident weight bytes** at five users subtracts the measured runtime residual and target-content estimate from 88% of card memory. This gives approximately **28 GiB** on either 27B launch, **34 GiB** on the hybrid 35B and **30 GiB** on the full-attention 30B. These estimates preserve the planned 12% reserve and assume the cache pool can be sized to the logical contents. Extra checkpoints, allocator overhead or a wider model can reduce those ceilings. Each of the four observed launches consumed some of the planned reserve.

## Reproduce the table

The archive contains both configuration files, relevant startup lines and the three resource traces per launch. From the repository root, run the following.

```sh
out=$(mktemp -d)
src=eval-outputs/published/czech-agents
tar -xzf "$src/matched-memory-evidence.tar.gz" -C "$out"
python3 scripts/qwen_memory_budget.py "$out" > "$out/replay.json"
diff "$src/matched-memory.json" "$out/replay.json"
```

[Memory evidence archive](matched-memory-evidence.tar.gz) · [Customer grades and model decision](matched-selection.md)
