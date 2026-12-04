## Why

The evaluation materials now define the workload, quality gates and submission format. The capacity conclusion applies the confirmed 2 s p95 first-token and 15 tok/s per-user targets, with separate evidence for completion, recall and quality.

## What Changes

Specify the local API, memory budget, six-step agent workload, performance measurements, quality comparisons and hand-in artifacts. Model selection and runtime remain implementation decisions. This proposal records requirements only.

## Capabilities

### Modified Capabilities

- `inference-evaluation` gains measurable acceptance criteria for deployment, capacity, quality and reproducibility.

## Impact

The eventual implementation needs a serving configuration, a load generator and measurement scripts. Keep the supplied assessment materials and raw model responses outside the repository.
