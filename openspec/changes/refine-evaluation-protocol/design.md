## Runtime and inputs

Plan for one L40S, 46 GB VRAM, driver family 570, 16 vCPUs and 94 GiB RAM. The brief estimated 144 GB of disk free. Check actual disk, GPU state, available weights and permissible model downloads before choosing a model. Use user-space environments on Ubuntu 24.04. The offline scorer needs Linux x86-64 and Python 3.13. The serving runtime can use its own environment.

Select an open-weights model and precision that leave room for concurrent KV caches. Compare at least one alternative using weight size, context support and tool-call behavior. Record versions, revision and licenses. vLLM and llama.cpp are candidate runtimes. Verify the untuned service with the supplied tool-call example before collecting the reference measurements.

## Experiment plan

| Run | Workload | Evidence |
| --- | --- | --- |
| Deployment | One example tool-call exchange | Launch configuration, tool name and argument check, structured final response check, VRAM estimate and observed allocation |
| Quality reference | First working configuration, three complete single-user runs | Three original scorer JSON files and per-suite variation |
| Chat reference | One user, short Czech prompts and responses | First-token latency, decode rate, throughput, utilization and failure counts |
| Agent capacity | 1, 5, 10 and 20 independent six-step sessions | Per-step timings and token counts, sampled utilization, completion and final recall, grouped by configured and achieved load |
| Tuning | At least three permitted adjustments, with a comparable performance run and full quality evaluation for each | Configuration differences, effects on speed and quality, accepted or rejected decision |
| Full-load quality | Full scorer against the same endpoint while the generator maintains an offered load of 20 agent sessions | Original scorer output, workload and scorer time windows, realized concurrency, errors and quality deltas |

Use the supplied deterministic scenario builder for agent traffic. Preserve each session's history, shared prefix and expected final answer. The builder estimates tokens from characters. Verify the realized prompt length from API usage or the serving tokenizer and record the source. Keep quality requests distinguishable from agent requests when counting sessions and throughput. Maintain the offered load for the duration of the full scorer run and retain failures if the service cannot sustain it.

## Measurement conventions

These are project choices for reproducibility. Use the same conventions before and after each change and record any deviation.

- Measure first-token latency with a monotonic clock from request submission to the first generated text or tool-call argument delta. Ignore role-only, empty and usage-only chunks. Record which content was timed. Keep failed attempts and timeouts in the denominator of the error rate.
- Record request, session, step and configuration IDs, input and output tokens, request start, first output and end times, terminal status and rejection or early-stop reason. State warm-up policy, sample counts, timed interval and percentile method. Preserve raw events so summary statistics can be recalculated.
- Report per-user decode speed in output tokens per second. For each session divide tokens generated after first output by measured decode time across its requests. State how multi-token chunks were counted and mark insufficient timing samples as unavailable. Compute total throughput as output tokens divided by elapsed benchmark wall time, including waiting. Label the population for every metric.
- Sample GPU utilization and memory, plus runtime KV-cache usage, against the same timeline. If the engine cannot expose a requested counter, document the gap and label any estimate with its method. Preserve evidence to distinguish memory pressure, compute saturation and queuing.
- Compare matching workloads with fixed inputs and document which setting changed. Record poor or interrupted runs alongside successes. Keep latency and throughput by context size and concurrency so an aggregate cannot hide a late-step failure.

## Quality and capacity decisions

Use the supplied installer and verify the checksum manifest. Run all five unmodified suites in fixed order with temperature 0 and seed 42. A limited smoke run provides installation feedback only. Explicitly set the scorer to one worker for the single-user reference. Record and keep scorer concurrency comparable for the tuning comparisons. The full-load run adds scorer traffic to the 20 offered agent sessions.

As a project convention, average each suite's three baseline percentages and retain all three raw scores. Compare candidates with these suite references and with their unweighted mean. Use the scorer's instruction-level IFEval score. A decline of exactly 4 percentage points overall or 10 points on one suite is within the limit. A larger decline on either measure rejects the configuration. Preserve original scorer records, including API failures. An omitted suite or incomplete run cannot establish a pass.

Report the highest tested concurrency supported by the evidence and explain what counts as a successful session. Give the observed first-token latency, slowest per-user generation rate, completion, recall and quality at that load. The confirmed Profile B timing targets are p95 time to first generated output ≤ 2.0 seconds and generation speed ≥ 15.0 output tokens/s for every user. Apply both inclusively to unrounded measurements at each tested concurrency. Include capped responses in timing when they returned usable measurements. Report their count and the highest concurrency passing with all outputs uncapped. Include a measured bottleneck, the change needed to reach 20 if it fell short, and a design-only path to 100 users.

The [larger-model comparison plan](larger-model-comparison.md) specifies checkpoints, memory estimates, controlled runs and decision criteria.

## Unresolved inputs

| Question | Effect on delivery |
| --- | --- |
| Which supplied prompts form the one-user chat workload? | The bundle has quality data and an agent generator. The report names the supplied Czech items used for Profile A and identifies the length-controlled run. The ZIP lists no separate chat file. |
| Where are the optional security fixtures and synthetic-secret prompt? | Needed only for the bonus. The required deployment and capacity work can proceed independently. |
| Which weights are available on the host or obtainable for the run? | Check availability, disk, model license and runtime support before committing to a deployment configuration. |

## Delivery and review

The December 4 progress update should summarize completed work, remaining work and an estimated finish by end of day. December 8 is the preferred hand-in for independent recalculation, and December 10 is the tentative review. The hand-in deadline remains open.

The emailed hand-in is one archive. Include a reproducible repository snapshot, configuration and source, used scenarios, all full quality JSON files, raw load and resource measurements, version/license inventory and a report of up to three pages. Include gateway code and evidence only if the bonus is attempted. Keep original correspondence, access details and private test assets outside Git. Identify supplied assets by filename and checksum so the reviewer can reproduce the run with their copy.

Use the report space for the model decision and VRAM reconciliation, the measured capacity and quality table, and the bottleneck, limitations and next steps. In the five-minute opening of the 20-minute review, show why the chosen operating point is defensible, which alternative was rejected, and what would change with longer contexts or more GPU memory.
