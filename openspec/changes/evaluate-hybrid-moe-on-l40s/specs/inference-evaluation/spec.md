## ADDED Requirements

### Requirement: Evaluate a quantized hybrid model for Czech agent capacity on one L40S

The evaluation SHALL compare a GPU-resident four-bit Qwen3.6-35B-A3B with a measured dense finalist, using the existing workload, quality gates and user-facing timing targets.

#### Scenario: Check device fit and tool compatibility

- **WHEN** preparing a 16-bit or FP8 attention-cache configuration
- **THEN** record checkpoint revision, quantization and calibration provenance where disclosed, activation and recurrent-state precision, serving engine, kernels, launch parameters, allocated cache and observed GPU memory. Preserve any unsupported combination or allocation failure.
- **AND** verify native streamed tool name and argument selection, linked tool result, and final JSON and status before claiming end-to-end capacity.

#### Scenario: Establish the context and concurrency boundary

- **WHEN** offering 20 distinct histories with a shared system/tool prefix at 8,192, 16,000 and 26,000 input tokens per user
- **THEN** record actual input token counts and the 400-token output allowance. Distinguish cold first turns from warm follow-ups. For a missed tier, measure the highest feasible lower load among 10, 5 and 1.
- **AND** use matched seeded workloads, arrival traces, reset policy and at least three decisive repeats. Report p50/p95 first meaningful output, slowest-user decode, task duration, prefix hits, queue and prefill time, peak VRAM, cache occupancy, preemptions, caps and request failures. Mark unavailable counters explicitly.

#### Scenario: Decide whether to deploy the hybrid

- **WHEN** comparing complete deployments
- **THEN** use the unchanged 320-case scorer, the three-run assignment reference, and the original rejection thresholds of more than four percentage points lost on the five-suite mean or more than ten on any suite. Evaluate quantization loss against same-size BF16 only where feasible. Disclose an unavailable same-size reference and leave the isolated quantization loss unresolved.
- **AND** score quality during the same 20-session explicit-tool workload, report absolute Czech and tool results, count all mandatory six-step checks, and report correct uncapped sessions and correct tasks per minute.
- **AND** qualify each measured load and cache state against p95 first output ≤2.0 s and ≥15 output tokens/s for every user across the decisive repeats. Give the highest-quality qualifying deployment, the fastest by correct tasks per minute, and the highest concurrency with repeated fully correct uncapped tasks. Support each verdict with raw evidence and launch commands.


### Requirement: Validate reasoning-enabled Qwen3.6-35B for Czech service

The evaluation SHALL evaluate Qwen3.6-35B-A3B with reasoning enabled, AWQ four-bit expert weights and BF16 KV on one L40S. Existing reasoning-off evidence remains a separate reference.

#### Scenario: Establish that thinking is active

- **WHEN** a candidate has loaded and receives the common reasoning probe
- **THEN** record the effective launch, time to the first structured reasoning event and time to the first visible answer. Withhold a reasoning-enabled score if no reasoning event is observed.

#### Scenario: Select for representative service load

- **WHEN** the reasoning-enabled deployment has been measured at one and five sessions
- **THEN** compare visible-answer timing, minimum per-user output rate, Czech customer replies reviewed blind, tool reliability, official suite scores and completion failures. Preserve the supplied limits and report the whole-deployment trade-off.
- **AND** establish the selected deployment’s assignment capacity separately using the full supplied concurrency sweep and concurrent quality scorer.


### Requirement: Compare the scheduled smaller concurrent-agent deployments

The evaluator SHALL compare the dense hybrid-attention Qwen3.8-27B and full-attention Qwen3-30B-A3B-Thinking against the sparse hybrid-attention Qwen3.6-35B-A3B using matched workloads and explicit memory budgets.

#### Scenario: Isolate precision choices for five simultaneous agents

- **WHEN** running the 27B trial, compare AWQ INT4 and published FP8 weights with BF16 attention KV and identical low reasoning settings. Record the engine, active kernels, weight and cache allocations, runtime overhead and measured peak GPU use.
- **THEN** measure three repeats of one and five sessions at 1,536 and 16,000 input tokens, with separate cold and follow-up latency, minimum per-user output rate, whole-job completion, official quality and blinded Czech reply results.
- **AND** if cache pressure limits concurrency, vary KV precision on fixed weights and repeat the limiting workload. Verify the strongest smaller finalist at 10 and 20 sessions with loaded quality before claiming sustainable capacity. State the assignment threshold and the fresh-prompt service tolerance separately.
