# GPU memory budget for the two 35B deployments

One NVIDIA L40S reported **46,068 MiB (44.99 GiB)**. The sizing example uses 16,000 input tokens and reserves 400 output tokens per independent request. All sizes below are binary GiB. The twenty-request column is a memory-planning scenario. Timing and answer quality have their own measurements.

Qwen3.6 used the AWQ checkpoint on vLLM. Qwen4 used a GGUF checkpoint on llama.cpp with its large per-layer embedding table placed in host RAM. The totals answer how much VRAM each configured service occupied. The difference combines model architecture, weight format, CPU placement and engine cache allocation. A model-only comparison would need those deployment choices controlled. The brief allows either engine.

## What fits on the card

| Memory component | Qwen3.6-35B-A3B · vLLM | Qwen4-35B-A3B · llama.cpp |
| --- | ---: | ---: |
| GPU model weights | 22.03, reported by vLLM | ≈22.19, calculated from GGUF tensors and placement |
| Attention KV, including the Qwen4 indexer, at 16,400 tokens × 1 | 0.313 | 0.391 |
| Same token-dependent storage at 16,400 × 20 | 6.26 | 7.82 |
| Recurrent state | One padded state page per recurrent layer per sequence is about 0.060 per sequence, 1.21 for 20. Prefix checkpoints and page allocation affect actual usage. | About 0.061 per slot, 1.23 for 20 |
| Cache **allocated by the tested launch** | 15.99 shared pool for attention and recurrent state | ≈12.95 combined, comprising 11.72 attention/indexer and 1.23 recurrent state in 20 slots of 24,576 tokens |
| Other GPU usage at the sampled workload peak, by subtraction | ≈2.89 | ≈0.93 |
| **Measured GPU use at 16K inputs × 20** | **40.91** (41,893 MiB) | **36.07** (36,935 MiB) |
| **Free VRAM at that sampled peak** | **4.08** | **8.92** |

The target-context rows describe the contents of the allocated cache. Adding them again to the allocation would double-count them. The residual includes compute buffers, allocator and driver overhead, rounding and any difference between estimated and actual tensor placement. The runs recorded total device memory through NVIDIA telemetry. Only vLLM also reported the loaded model and total cache pool separately. One-second samples can miss short peaks.

### Qwen3.6 calculation

The four-bit AWQ checkpoint quantizes routed expert weights. Its ten full-attention layers use two KV heads of dimension 256 and BF16 K and V. Each token therefore costs `10 × 2 (K,V) × 2 heads × 256 × 2 bytes = 20,480 bytes`. The 30 recurrent layers use separate state. The startup metrics report float32 SSM state, 1,056-token attention blocks and padded recurrent pages of 2,162,688 bytes. A single set of pages costs `30 × 2,162,688` bytes per sequence. Block rounding and prefix-state retention explain why logical per-request storage and pool occupancy differ. [Cache allocation and measured trials](hybrid/comparison.md)

The engine targeted 88% of the card, or 39.59 GiB. Startup telemetry showed 39.54 GiB used. At the sampled workload peak the reconciliation is `22.03 + 15.99 + 2.89 = 40.91 GiB`. The observed free memory was smaller than the nominal 12% planning reserve. [Serving parameters](../scripts/serve.sh)

### Qwen4 calculation

The measured configuration used the UD-Q4_K_XL GGUF, reasoning off, flash attention, 20 independent slots and zero context checkpoints. The two GGUF shards total 33.75 GiB. Their tensor directories identify 10.73 GiB of per-layer token embeddings explicitly assigned to CPU, 0.27 GiB of ordinary input embeddings assigned to CPU, and about 0.55 GiB in an unused draft layer. Summing the main GPU blocks and output tensors gives approximately 22.19 GiB. Both shards were backed by host RAM during this run. [Checkpoint and tensor files](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c/UD-Q4_K_XL) · [Measured configuration](qwen-followup.md#qwen4-weight-placement)

The ten full-attention layers use the same 20,480 bytes/token for ordinary FP16 K and V. The sparse-attention indexer also keeps a raw and a pooled 128-element FP16 key per layer, adding `10 × 2 × 128 × 2 = 5,120 bytes/token`. The result is **25,600 bytes/token**. The fixed-slot launch reserved `20 × 24,576 × 25,600 bytes = 11.72 GiB`. For each of the 30 recurrent layers, one slot stores `128 × 4,096` state elements plus `3 × (4,096 + 2 × 16 × 128)` convolution elements, all float32. At 20 slots that adds 1.23 GiB. The resulting reconciliation is `22.19 + 11.72 + 1.23 + 0.93 = 36.07 GiB`. [Pinned model implementation](https://github.com/ggml-org/llama.cpp/blob/b40e0def70e260e59b1e065c9877db04197a2b08/src/models/qwen4exp.cpp) · [Indexer allocation](https://github.com/ggml-org/llama.cpp/blob/b40e0def70e260e59b1e065c9877db04197a2b08/src/llama-memory-hybrid-idx.cpp)
