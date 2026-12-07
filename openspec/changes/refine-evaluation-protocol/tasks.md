## 1. Prepare the run

- [x] 1.1 Confirm the chat inputs and model availability. Record open items with their effect on the verdict.
- [x] 1.2 Verify the supplied manifest and install the scorer offline in user space. Record the observed host resources, disk budget and package versions.
- [x] 1.3 Select the model, quantization and runtime. Calculate weights, KV cache at target length and concurrency, runtime overhead and headroom. Record a rejected alternative.

The README identifies the deployed model and exact supplied Czech source. The delivered ZIP has no separately designated chat file.

## 2. Establish references

- [x] 2.1 Launch the local API, verify streaming usage and the two-turn tool-call example, measure VRAM and reconcile it with the budget.
- [x] 2.2 Save three full one-user quality results and compute the five suite references and overall mean.
- [x] 2.3 Implement and document the load generator and resource sampler. Verify isolated session histories, actual token lengths, expected recall and error recording.

## 3. Measure capacity and trade-offs

- [x] 3.1 Record the chat reference and agent runs at 1, 5, 10 and 20 sessions. Preserve timestamps, raw usage, outcomes and resource samples.
- [x] 3.2 Evaluate at least three eligible tuning changes. For each, save its configuration, comparable performance measurements, complete quality JSON and accept/reject decision.
- [x] 3.3 Keep the full quality check running alongside the 20-session workload and record achieved concurrency throughout.
- [x] 3.4 Tabulate speed, latency, throughput, utilization, failures and quality. Locate the bottleneck by context size and load. State sustainable capacity, what reaching 20 would require and how serving 100 users would change the design.

All four agent levels were measured with both the supplied generator encoding and explicit linked tool-result messages. Profile A includes sequential single-question chats and paired-input measurements with natural and fixed-length replies.

### Larger-model comparison on the L40S

- [x] Pin and stage the 14B checkpoints in separate run directories, verify weight sizes and capture actual KV capacity at startup.
- [x] Run the matched workload and full quality comparisons in the [comparison plan](larger-model-comparison.md), including repeated same-size precision controls.
- [x] Report capacity under the confirmed targets, completion and recall, quality deltas and the observed variation between repetitions.

## 4. Optional security exercise

- [ ] 4.1 If undertaken, verify the supplied fixtures, implement the gateway and demonstrate user isolation under load.
- [ ] 4.2 Record defensive test outcomes, secret handling, logging trade-offs and coverage limits. Mark the bonus omitted if it is skipped.

The optional exercise is omitted for this delivery. Dedicated security fixtures were not present in the supplied bundle.

## 5. Package and review

- [x] 5.1 Supply reproducible startup, measurement and scoring instructions, source and configuration, scenarios, all full scorer outputs, raw measurement files and licenses.
- [x] 5.2 Write the report within three pages. Cross-check each table, quality decision and capacity claim against its underlying runs.
- [x] 5.3 Build one archive, inspect its contents for credentials and unrelated data, and verify independent recomputation from the packaged evidence.
- [x] 5.4 Prepare the five-minute overview and evidence for the 20-minute review.

## 6. Check the hand-in against the complete brief

- [x] 6.1 Check the final report against the follow-up questions. Locate the baseline-derived estimate of what fits, the small model's tool-call and Czech scores, the quantization effect relative to repeat variation, and the rationale for accepting or rejecting a larger quantized model.
- [x] 6.2 Check the defense notes against the five panel topics in the [delivery requirement](../../specs/inference-evaluation/spec.md#scenario-hand-over-and-defend-the-results). Identify which answers use measured evidence and which use estimates.
