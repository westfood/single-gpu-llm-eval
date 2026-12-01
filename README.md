# Single-GPU language model evaluation

How does a language model that fits on one NVIDIA L40S behave as agent concurrency rises? This experiment pairs capacity measurements with quality checks so the final report can explain what each serving choice costs.

The [evaluation requirements](openspec/specs/inference-evaluation/spec.md) capture the initial brief. Implementation and measurements are pending.

## Decisions still open

The model and serving framework are implementation choices. The evaluation guide, sample request, installation script, and test sets are expected inputs. Once available, use them to confirm the request format, what an agent session does, which metrics to collect, how quality is scored, and how measurement files should be submitted.

Service security is an optional follow-up. The hand-in date is still open.

## Working with OpenSpec

When the evaluation materials arrive, run `openspec new change refine-evaluation-protocol` to propose updates to the baseline. Review the affected requirements and scenarios before implementing the change. Run `openspec validate --all --strict` to check the specifications.
