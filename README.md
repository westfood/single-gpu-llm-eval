# Single-GPU language model evaluation

This project measures how many concurrent long-context agent sessions one NVIDIA L40S can serve while meeting latency, generation-speed and quality targets. A single-user chat run provides a reference.

## Delivery specification

- [Requirements and acceptance scenarios](openspec/changes/refine-evaluation-protocol/specs/inference-evaluation/spec.md) cover local serving, workload and quality measurements, submission, review and the optional security exercise.
- [Experiment design](openspec/changes/refine-evaluation-protocol/design.md) defines the run matrix, metric calculations, quality comparisons and open questions.
- [Delivery checklist](openspec/changes/refine-evaluation-protocol/tasks.md) follows the work from setup through independent recomputation and review.

The OpenSpec change is ready for implementation. Model, quantization and serving framework remain implementation choices. Numerical latency and per-user generation targets still need confirmation before the final capacity verdict.

The [initial brief](openspec/specs/inference-evaluation/spec.md) is the baseline for this change. Run `openspec validate --all --strict` to validate both specifications. Archive the change after completing the implementation and recording its evidence.
