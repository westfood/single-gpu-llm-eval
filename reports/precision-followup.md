# Quantization on one L40S

**Mistral Small 3.2 is the stronger Czech candidate of these two deployments at five simultaneous agents.** Using the same FP8 weights with an FP8 E4M3 KV cache preserved 49/50 on Czech and 20/20 on retrieval. Across three five-agent runs, the first-output p95 fell from 9.44–12.29 s to 4.04–5.14 s. The slowest user still received only 6.05–6.26 tok/s. The trade-off includes two fewer correct math answers out of 100 and two fewer correct tool calls out of 50. For one agent, first output became slightly slower, from 2.33–2.41 s to 2.58–2.60 s.

Holding FlashInfer fixed confirmed the cache effect at five agents. BF16 KV gave 15.49–20.79 s first-output p95 and 98.3–98.5% peak cache occupancy. FP8 KV gave 4.04–5.14 s and 65.5–68.3% occupancy. The original FlashAttention BF16 configuration remained faster for first output at one agent.

**Keep AWQ as the default Qwen 14B configuration for single-user generation or exact Czech instructions.** Qwen FP8 improved five-agent burst p95 from 3.78–3.88 s to 2.55–2.90 s and the slowest user's decode rate from 12.87–12.92 to 13.71–13.89 tok/s. For one agent, FP8 reduced decode from 53.42 to about 33.45 tok/s. It improved GSM8K from 94% to 98%. On the Czech set, both variants got 20/20 math and 9/10 factual questions; exact instruction following dropped from 19/20 to 15/20. The five-suite mean declined 0.80 percentage points.

**Customer replies show a different trade-off.** In the new paired review, Mistral had 5/20 send-ready replies with FP8 KV and 4/20 with BF16 KV. The extra ready reply gave the three steps to report an outage. Both variants offered unauthorized discounts in a billing dispute. Qwen FP8 had 3/20 ready versus 1/20 with AWQ; the additional ready replies handled an expired repair estimate and a customer offering a password. Both Qwen variants mangled the customer's name in the address-change case. These rates come from one AI reviewer and 20 sequential cases per variant. An earlier review gave the same Mistral BF16 responses 6/20; this one-case paired margin is too small to establish a writing-quality advantage.

The automatic Czech suite sometimes rewards precise form independently of readability. On its no-comma prompt, AWQ received credit for garbled mixed-language text. FP8 gave an understandable explanation of the blue sky but used commas and lost the point. FP8 also translated “Good morning” as “Dobrý den”, where AWQ supplied “Dobré ráno”.

Across all six new burst timing runs, both models completed every planned turn, with exact final recall and no capped responses. Both missed the five-agent targets of p95 first output ≤2.0 s and ≥15.0 output tokens/s for every user. On the 320-case unloaded scorer, both new deployments had zero API errors.

## Qwen 2.5 14B

### Agent timing

Each range is the minimum and maximum across runs. First output is the first nonempty text or tool-argument chunk at the client. The slowest rate is the minimum session decode rate in each run. Each agent has six turns.

| Precision | Agents | Runs | p95 first output (s) | Slowest user (tok/s) | Turns | Final recall | Capped | Target met |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AWQ 4-bit | 1 | 1 | 1.22 | 53.42 | 6/6 | 1/1 | 0 | 1/1 |
| FP8 W8A8 | 1 | 3 | 1.08–1.10 | 33.44–33.47 | 18/18 | 3/3 | 0 | 3/3 |
| AWQ 4-bit | 5 burst | 3 | 3.78–3.88 | 12.87–12.92 | 90/90 | 15/15 | 0 | 0/3 |
| FP8 W8A8 | 5 burst | 3 | 2.55–2.90 | 13.71–13.89 | 90/90 | 15/15 | 0 | 0/3 |
| AWQ 4-bit | 5 spaced | 3 | 1.40–1.62 | 14.26–14.72 | 90/90 | 15/15 | 0 | 0/3 |
| FP8 W8A8 | 5 spaced | 3 | 1.48–1.59 | 12.86–13.91 | 90/90 | 15/15 | 0 | 0/3 |

### Official quality

| Suite | AWQ 4-bit | FP8 W8A8 | Change (pp) |
| --- | --- | --- | --- |
| GSM8K | 94.00 | 98.00 | +4.00 |
| IFEval | 86.21 | 86.21 | +0.00 |
| BFCL | 94.00 | 94.00 | +0.00 |
| Long-context retrieval | 100.00 | 100.00 | +0.00 |
| Czech | 96.00 | 88.00 | -8.00 |
| **Mean** | 94.04 | 93.24 | -0.80 |

The two-turn smoke check (correct tool call, correct follow-up JSON) scored True, True for AWQ 4-bit and True, True for FP8 W8A8.

### Blinded Czech support replies

| Precision | Facts /40 | Action and format /40 | Czech /40 | Ready | Capped | Elapsed (s) | Ready / GPU-hour |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AWQ 4-bit | 26 | 22 | 20 | 1/20 | 2 | 52.6 | 68.5 |
| FP8 W8A8 | 28 | 29 | 22 | 3/20 | 1 | 86.5 | 124.9 |

AWQ 4-bit send-ready case IDs: 12.
FP8 W8A8 send-ready case IDs: 12, 16, 17.

## Mistral Small 3.2 24B

### Agent timing

Each range is the minimum and maximum across runs. First output is the first nonempty text or tool-argument chunk at the client. The slowest rate is the minimum session decode rate in each run. Each agent has six turns.

| Precision | Agents | Runs | p95 first output (s) | Slowest user (tok/s) | Turns | Final recall | Capped | Target met |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BF16 KV | 1 | 3 | 2.33–2.41 | 24.86–24.90 | 18/18 | 3/3 | 0 | 0/3 |
| FP8 KV | 1 | 3 | 2.58–2.60 | 25.90–25.91 | 18/18 | 3/3 | 0 | 0/3 |
| BF16 KV | 5 burst | 3 | 9.44–12.29 | 5.64–6.60 | 90/90 | 15/15 | 0 | 0/3 |
| FP8 KV | 5 burst | 3 | 4.04–5.14 | 6.05–6.26 | 90/90 | 15/15 | 0 | 0/3 |

### Official quality

| Suite | BF16 KV | FP8 KV | Change (pp) |
| --- | --- | --- | --- |
| GSM8K | 98.00 | 96.00 | -2.00 |
| IFEval | 87.59 | 86.90 | -0.69 |
| BFCL | 92.00 | 88.00 | -4.00 |
| Long-context retrieval | 100.00 | 100.00 | +0.00 |
| Czech | 98.00 | 98.00 | +0.00 |
| **Mean** | 95.12 | 93.78 | -1.34 |

The two-turn smoke check (correct tool call, correct follow-up JSON) scored True, True for BF16 KV and True, True for FP8 KV.

### Blinded Czech support replies

| Precision | Facts /40 | Action and format /40 | Czech /40 | Ready | Capped | Elapsed (s) | Ready / GPU-hour |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BF16 KV | 24 | 25 | 30 | 4/20 | 0 | 102.3 | 140.7 |
| FP8 KV | 26 | 24 | 27 | 5/20 | 0 | 102.0 | 176.4 |

BF16 KV send-ready case IDs: 04, 05, 06, 17.
FP8 KV send-ready case IDs: 04, 05, 06, 11, 17.

### Mistral with the attention backend held fixed

The original BF16 setting selected FlashAttention. Selecting FP8 automatically selected FlashInfer. The additional control explicitly selected FlashInfer with BF16 KV and repeated the same one- and five-agent workloads three times. This control isolates cache precision within the tested FlashInfer implementation. The full quality and Czech comparisons describe the two automatically selected deployments.

| FlashInfer KV | Agents | p95 first output (s), runs 1 / 2 / 3 | Slowest user (tok/s), runs 1 / 2 / 3 | Peak KV use, range | Successful turns | Recall |
| --- | ---: | --- | --- | ---: | ---: | ---: |
| BF16 | 1 | 2.34 / 2.33 / 2.37 | 24.83 / 24.83 / 24.83 | 27.5–27.5% | 18/18 | 3/3 |
| BF16 | 5 | 20.79 / 18.48 / 15.49 | 5.67 / 5.58 / 5.07 | 98.3–98.5% | 90/90 | 15/15 |
| FP8 | 1 | 2.59 / 2.58 / 2.60 | 25.91 / 25.90 / 25.90 | 13.8–13.8% | 18/18 | 3/3 |
| FP8 | 5 | 4.04 / 5.14 / 5.06 | 6.26 / 6.20 / 6.05 | 65.5–68.3% | 90/90 | 15/15 |
## Method and evidence

Both candidates ran on the same NVIDIA L40S as the saved controls. The engine served one model at a time on loopback. All runs used prefix caching, chunked prefill, a 32,768-token maximum context, 32 sequence slots, an 8,192-token scheduler budget and 88% GPU memory utilization. The one- and five-agent workloads used the same six-turn scenarios, seeds and 400-token response cap. Each timed workload had a fresh cache salt. Staggered Qwen arrivals were spaced two seconds apart. Each request's timer starts at its actual arrival. Adding a delay in front of a simultaneous request would count toward its user-visible wait.

Qwen used vLLM 0.10.2. The control was the published Qwen2.5-14B-Instruct-AWQ checkpoint with AWQ-Marlin. For the FP8 candidate, vLLM quantized the original BF16 instruction checkpoint at startup and used dynamic FP8 activations on the L40S. The tokenizer, vocabulary, merges and chat-template configuration matched across checkpoints. Both deployments used the default BF16 KV cache and vLLM generation configuration. Mistral used vLLM 0.19.1 with the same pinned FP8 weight checkpoint; the candidate selected FP8 E4M3 KV storage with default scale handling.

The timing controls are saved runs on the same GPU. Each new candidate had one warm server lifetime and three repetitions at each load. The earlier Mistral controls restarted the server between repetitions. The Qwen one-agent control shown here is a single same-harness run. First-output p95 uses nearest rank; with six turns at one agent this is the maximum. The timing gate uses unrounded values, p95 ≤2.0 s and ≥15.0 output tokens/s for every user, with completed turns and correct final recall.

The frozen five-suite scorer ran at concurrency one with temperature zero and seed 42. Every configuration has one 320-case quality result; the report compares the same case IDs and scorer fingerprints. The comparison measures unloaded quality. It is separate from the assignment's under-load qualification.

For each family, a single AI reviewer graded 20 pairs of answers. A random A/B order for each individual scenario hid the precision variant. The reviewer finished all grades for a family before decoding its key. Each reply earned 0–2 for factual fidelity, action and format, and Czech wording; send-ready requires 2 in all three. Both controls were regraded alongside their contenders so the paired comparison uses the same rubric and review pass. The measured client window spans the first request through the last completion on a warm, reserved GPU. Hourly rates extrapolate those 20 sequential cases and exclude human review. They are sensitive to a single grade.

The evidence package includes the anonymized packets, reasons for each grade, keys, raw timing and scores, and scripts to recompute the comparison. From its root, run `python3 scripts/results.py`, `python3 scripts/tables.py` and `python3 scripts/backend_results.py` in that order. The official replay script uses the assignment’s original scorer bundle.
