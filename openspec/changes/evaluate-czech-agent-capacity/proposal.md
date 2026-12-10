## Why

The original twenty-agent run measured latency and final recall. It supplied tool calls in the replay and did not grade every observation or the final ticket response. It therefore cannot determine the rate of correctly completed Czech agent tasks.

## What Changes

Measure end-to-end Czech agent work at 1, 5, 10 and 20 offered sessions. Screen Qwen2.5 1.5B, 3B, 7B and 14B, the requested weight and cache precisions, and a Czech Llama 8B checkpoint. Tune promising deployments and compare the selected configuration across serving engines. Preserve the existing assignment hand-in for review.

## Impact

New GPU measurements, case-level scorer comparisons, launch records, per-request traces and a separate decision report.
