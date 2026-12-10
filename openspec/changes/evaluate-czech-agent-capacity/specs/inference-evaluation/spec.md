## ADDED Requirements

### Requirement: Compare the quality and useful capacity of complete Czech agent deployments

The study SHALL identify the highest observed loaded quality meeting the twenty-session timing targets, the fastest quality-eligible deployment by correctly completed tasks per minute, and the highest concurrency with repeated fully correct uncapped sessions. It SHALL retain failures and state when the measured candidates provide no qualifying deployment.

#### Scenario: Screen weights and cache precision before tuning

- **WHEN** screening the same-family 1.5B, 3B, 7B and 14B checkpoints and a comparably sized Czech instruct alternative
- **THEN** use the unchanged 320-case scorer, compare absolute Czech and tool scores, and compare quantization with three same-size BF16 references where feasible. Retain model revision, tokenizer, activation type, weight and cache configuration, kernel evidence and available calibration provenance.
- **AND** screen BF16, supported eight-bit and four-bit AWQ mid-size weights, and compare a second four-bit method on the strongest mid-size candidate. Measure 16-bit and FP8 KV on the same weights at approximately 16k and 26k actual inputs, including the 14B AWQ case where feasible.

#### Scenario: Grade the workload and report the decision

- **WHEN** measuring six-step tasks with seeded, distinct logs, explicit tool responses and deterministic arrival traces
- **THEN** record model-generated tool names and arguments, use of each result, final ticket JSON, status, exact recall, finish reason, and separately count fully correct and fully correct uncapped sessions. Preserve the 400-token reference and identify the higher-cap and schema-constrained controls.
- **AND** vary prefix reuse and prefill budget together, test active sequence limits of 8, 16 and 32 with 20 sessions offered, probe cold and warm histories, and compare mixed chat traffic with bounded priority where supported.
- **AND** repeat decisive twenty-session trials at least three times and run the offline scorer during twenty offered explicit-tool sessions. Report p50/p95 client first output, slowest-user decode speed, p95 task duration, correct tasks/minute, raw output rate, resource use and separate failure counts.
- **AND** compare the finalist against a second tool-capable engine on the same GPU. Identify any weight format, KV configuration, template or scheduling difference. Include launch commands and the raw evidence.
