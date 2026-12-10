## Current 35B reasoning evaluation

[Matched Czech customer grades, Qwen4 agent results and deployment selection](../../../eval-outputs/published/czech-agents/matched-selection.md)

- [x] Finish and replay the 14B FP8 reference during 20-agent load. The five-suite mean was 92.55%, with 45/50 Czech and 48/50 tools. [Report and raw evidence](../../../eval-outputs/published/assignment/qwen-14b-fp8-reference/)
- [x] Confirm that the 14B FP8 reference keeps its slot and the reasoning-enabled 35B runs next.
- [x] Verify a nonempty 35B reasoning event. Capture the official suites, 20 matched customer replies and three repeats at one and five agents. [Results and replay evidence](../../../eval-outputs/published/czech-agents/35b-awq-thinking/)
- [x] Blind and grade customer replies and compare visible-response latency with matching prior measurements.
- [x] Include Qwen4 off and low in the model decision. Grade its saved customer replies in the same blind review and collect three matched repeats with one and five sessions at 1,536 and 16,000 starting tokens.
- [ ] Task 1: retain the reproducible launch and ticket/API evidence, reconcile measured and calculated VRAM at the target, and justify the model/quantization against a measured alternative.
- [ ] Task 2: collect the selected deployment’s Profile A and six-step Profile B at 1/5/10/20, with context growth, exact recall, latency distributions, throughput, failures and GPU/cache samples.
- [ ] Task 2: collect three baseline scorer repeats, test three independent eligible tuning changes with timing and quality deltas, and capture the full scorer overlapping 20 offered sessions on the selected configuration.
- [ ] Recompute the formal M, quantify the bottleneck and path to 20, give the design for 100 and assemble the three-page report, evidence archive, license inventory and defense notes.
- [x] Research an open-source route for optional Task 3 and document acceptance tests and fixture availability. Implementation and security results are separate from this research.

## Selection and hand-in

- [x] Grade the 60 available historical 35B service replies in a shuffled packet. Keep the matched new-run blind review open. [Grades](../../../reports/approach-audit/qwen-historical-blind-review.json)

- [ ] **Czech quality and reasoning.** Use the same 20 prompts, seed 42, temperature zero and 400 tokens shared by thinking and visible output. Blind model and mode. Grade facts, requested action and format, and Czech wording. Count send-ready drafts, unsupported promises, caps, empty replies and tool failures. Report paired cases gained or lost. Record time to first reasoning event and first visible answer separately. Include missing observations in the denominator. Preserve the official scorer’s own per-case budgets.
- [ ] **Architecture and VRAM.** For five independent histories of 16,000 inputs plus 400 reserved output tokens, the prior BF16 attention-KV estimates are 1.56 GiB for hybrid MoE 35B, 5.00 GiB for hybrid dense 27B, and 7.51 GiB for full-attention MoE 30B. Verify the estimates against each launch. Itemize weights, recurrent state, occupied and reserved KV, runtime, reserve, and any host placement. Record model/tokenizer revisions, calibration provenance where available, engine, kernels, startup memory and peak under load. Estimate the largest weights that fit with the target cache and reserve.
- [ ] **Model and precision choice.** Compare against a measured rejected alternative. Use existing small-model Czech and tool scores and baseline variation to explain weight-quantization effects. Use same-size BF16 evidence where feasible and label comparisons that also change model, template or engine. Choose a smaller candidate for a measured gain in latency or concurrency and quantify any loss of usable Czech answers.
- [ ] **Context and useful throughput.** Bring forward BF16/FP8 hybrid results at 8,192, 16,000 and 26,000 input tokens, shorter boundary probes, and lower loads where 20 failed. State actual formatted input and reserved output, fresh versus reused history, and failed or untested points. Verify each configuration’s advertised, timing-qualified and retrieval-qualified window separately. Use the existing [common tiers](../../../reports/common-context.md) and [single-request probes](../../../reports/long-context.md) when discussing 250K or 1M.
- [ ] **Capacity decision table.** At each decisive point, match prompt, arrival trace, cache reset and actual offered load across at least three repeats. Publish per-suite counts and deltas, exact recall, completed uncapped jobs, correct jobs/minute and raw tokens/s, median/p95 first visible output, slowest-user rate, p95 whole-task time, queue/prefill time, prefix reuse, preemptions, GPU/KV samples, caps, cancellations, rejections and errors. Give separate winners for quality at 20, useful throughput within the quality gate, and maximum fully correct uncapped concurrency. Show lower-load gains and “none qualifies” wherever applicable.
- [ ] **Assignment evidence on the selected launch.** Record Profile A prompt IDs and lengths for natural replies and controlled timing. For Profile B verify the common prefix, independent growing histories and exact step-two value at step six. Check streamed tool arguments, linked tool result, and parsed final fields and status. Reconcile all three tuning changes against the untuned baseline, including alternatives for rejected changes. Save scorer hashes, overlap timestamps and actual active load for the 20-agent score. Inspect the first failing context and distinguish memory, compute and scheduler limits.
- [ ] **Reviewer hand-in.** Refresh the [assignment evidence index](../../specs/inference-evaluation/deliverables.md) to point to the selected configuration. Replay saved scorer outputs offline, recompute the tables from the archive and check report claims against raw evidence. Include used scenarios, exact launch commands, load generator, versions and licenses. Update the per-approach comparisons and static guide where the conclusion changes. Keep supplemental workloads identifiable. Prepare the five-minute defense, including doubled VRAM/context, scaling to 100 and continuous operation.

## Scheduled smaller-model comparisons

- [x] Complete and replay both 27B formats at one and five agents. Both 16K timing sweeps missed the interactive target. [Precision and latency comparison](../../../eval-outputs/published/czech-agents/27b-weight-precision.md)

- [x] Complete and replay the 27B INT4 screen with BF16 KV. All 12 context bursts passed replay. Official Czech was 49/50 and only 1/36 six-step jobs passed every check. [Timing, quality and evidence](../../../eval-outputs/published/czech-agents/27b-awq-low/)

- [x] Verify the pinned 27B AWQ INT4 and FP8 checkpoints on the host. Record the engine, kernels, reasoning settings and reconciled GPU memory budget. [Replayed budgets](../../../eval-outputs/published/czech-agents/matched-memory.md)
- [x] Hold BF16 KV fixed and compare both formats with one and five agents at 1,536 and 16,000 input tokens, three repeats, plus official quality and the blind Czech reply review.
- [ ] If cache pressure limits capacity, repeat the limiting point with FP8 KV on the same weights. Validate the strongest smaller configuration at 10 and 20 agents with loaded quality. If 30B advances, also validate the best 27B precision when it preserves Czech quality and five-user responsiveness. Explain any elimination against the measured 35B.

- [x] Run and replay the 30B four-bit thinking MoE on the same matched inputs. Only 1/20 customer prompts received visible text, and 0/36 jobs completed correctly. [30B results and comparisons](../../../eval-outputs/published/czech-agents/30b-awq-thinking/)
- [x] Grade the blinded replies, verify the recorded prompt lengths, and link each comparison to its preserved outputs.

## Scheduled security bonus

- [x] Reproduce the private CPU gateway pilot. Check key rotation, contention, input and output limits, benign marker masking and service log files. [Measured results](../../../reports/security-bonus-research.md#measured-cpu-pilot)

- [x] Verify recovery after a buffered CPU client disconnect. Both subsequent same-key requests completed after the synthetic backend handler finished. [Replay results](../../../reports/approach-audit/litellm-cpu-pilot.json)

- [ ] Set up a pinned user-space LiteLLM Proxy and PostgreSQL on loopback. Keep credentials and fixtures private.
- [ ] Record access, rotation, two-user fairness, request limits, synthetic privacy checks, false blocks and metadata-only logging. Measure direct versus gateway overhead in an exclusive GPU slot.
- [ ] Run the supplied security fixtures when available. Publish a redacted evidence table that identifies synthetic coverage and outstanding official cases.

## Previous work

After the 14B reference, the GPU queue runs four vLLM configurations followed by both Qwen4 modes on llama.cpp. Selection, loaded validation and the gateway pilot are follow-up work. Reuse earlier measurements only where launch, reasoning, context, arrivals and cache state match.

The [dense experiments](../../../reports/frontier/frontier-report.md) and [their checklist](../evaluate-czech-agent-capacity/tasks.md) retain the earlier weight/engine screens, prefix-cache × prefill interaction, sequence limits, output cap and JSON schema, and mixed chat/agent traffic. Report measured, unsupported and pending cases separately. Use the [tier-matched hybrid replay](../../../eval-outputs/published/czech-agents/comparison.md) for updated cache scores. The earlier checklist below records the state at the time of those runs.

Earlier queue exclusions covered further 14B BF16, cache sweeps, TensorRT, Qwen4 peak-load retries and SGLang. The scheduled Qwen4 comparison covers representative loads. The batch-budget and secondary-engine studies remain documented below. CPU offload and speculative decoding were conditional investigations if a measured residency or decode bottleneck justified them. Record the evidence for invoking or deferring either. The 80B comparison was withdrawn by request.

## 1. Establish feasibility

- [x] Pin the proposed checkpoint, verify its published tensor-file size and layer layout, and estimate full-attention KV growth at the three requested tiers.
- [x] Verify device residency, kernel and template support, actual memory allocation, and the two-turn streamed tool contract on the L40S.

The BF16-cache launch loaded 22.03 GiB of model weights, allocated 15.78 GiB to cache, and passed both streamed ticket turns. Kernel choices and effective settings are in its server log. The FP8-cache launch also loaded 22.03 GiB of weights and passed both streamed ticket turns. It allocated 15.99 GiB to cache. The engine reported 205,920 cache tokens with BF16 and 419,200 with FP8. Both arms retained float32 SSM state.

## 2. Measure the operating points

- [x] Compare 16-bit and FP8 attention KV on fixed weights and record recurrent-state allocation separately where exposed.
- [x] Measure 20 offered sessions at 8,192 input tokens. Extend passing arms to 16,000 and 26,000. Measure lower concurrency at a missed tier and retain cold and warm results.
- [ ] Run the official scorer and matched six-step tasks, repeat decisive trials, and capture concurrent quality, per-user timing, completion and failures for both candidates.

- [ ] Verify both 35B cache variants with the concurrent scorer at 1,536 and 16,000 starting tokens and three repetitions of the matched six-step workload. Both caches passed timing at 1,536 cold and 16,000 warm. The original concurrent scorer traffic opened at 597 tokens, so each tier needs a matched rerun. All four dense finalists completed repeated bursts and concurrent scoring. The 1.5B BF16 configuration alone met both 20-agent timing targets. All four completed 0/60 whole jobs at that load. The 1.5B is the selected dense control for the tier-matched hybrid comparison.

- [x] Verify BF16 at 20 × 1,536 opening tokens. The concurrent five-suite score was 96.13%, with 48/50 Czech and 48/50 tool calls. The three timed bursts yielded 47/60 whole jobs correct, 1.95 s cold p95 and 0.72 s warm p95. The audit preserves the variable IFEval case 2908.

- [x] Verify BF16 at 20 × 16,000 input tokens. All 2,520 openings matched exactly. Loaded quality was 95.19%, including 48/50 Czech and 47/50 tools, and two independent offline replays matched. The timed bursts passed warm (0.83 s, 19.90 tok/s) and failed cold (19.46 s, 2.69 tok/s), with 50/60 whole jobs correct. With the extra scorer sharing the service, warm p95 rose to 3.61 s and the slowest warm user received 9.88 tok/s.

## 3. Make the decision

- [ ] Recompute the decision table from raw files and verify launch commands, quality references, and the observed context limit at each qualifying concurrency.

The [runbook](runbook.md) gives the commands and evidence layout. The workspace report at `delivery/hybrid/comparison.md` is regenerated from the completed raw trials.

## Historical Qwen serving follow-up

- [ ] Compare 4,096, 8,192 and 16,384 scheduled tokens on the same Qwen3.6 BF16-cache deployment at 20 × 2,048 input tokens. Repeat each budget three times and run concurrent official quality at a qualifying boundary.
- [ ] Compare Qwen4-35B-A3B UD-Q4_K_XL with reasoning off and low. Record checkpoint hashes, llama.cpp revision, embedding-table backing, resident memory and process reads. Measure the five official suites, Czech client replies and 20-agent bursts at 1,536, 2,048, 4,096 and 16,000 input tokens.
- [ ] Complete the reasoning-off arm on the bounded-memory configuration. Each of the four tiers has three recorded bursts. At 498 observed starting tokens the concurrent scorer passed with a 94.43% mean, including 50/50 Czech and 45/50 tool cases. A matched 1,536-token scorer run was proposed and subsequently deferred. None of the four tiers met the joint latency and generation-rate targets. The original single-request configuration also has 20 reviewed Czech customer replies per reasoning mode.
- [x] Verify three low-reasoning bursts at each of 1,536, 2,048 and 4,096 starting tokens. At 16,000 tokens, retain the first failed burst separately. Seventeen streams verified their input length and three hit the 300-second socket timeout. The remaining trials use a 900-second socket timeout with the original timing targets.
- [ ] Compare SGLang no_buffer and extra_buffer recurrent-state caching on the existing Qwen3.6 weights with 20 agents at 16,000 and 26,000 input tokens. Check the serving footprint, whole-task correctness and cold and warm timing on the L40S.
- [ ] Collect the raw streams and summarize all available arms in the assignment review. Mark unsupported configurations explicitly and distinguish measured warm capacity from synchronized cold admission.

## Supplemental reasoning budgets

- [x] Verify the reasoning boundary on the L40S and compare Qwen3.6-35B with thinking off, 256 tokens and 1,024 tokens at equal 2,048-token total limits. Run the fixed 8,192-token capability probe. Grade the Czech replies and replay customer and agent results at one and five active users. [Results and measurements](../../../eval-outputs/published/czech-agents/35b-reasoning-budget/)
