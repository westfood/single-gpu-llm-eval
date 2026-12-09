# Evaluation outputs

| Experiment | Published evidence |
| --- | --- |
| Submitted assignment, Qwen2.5-1.5B | [Recomputed metrics](published/assignment/recomputed.json) · [Assignment report](../reports/report.pdf) · [Requirement-to-evidence mapping](../reports/assignment-validation.md) |
| Czech agent context, Qwen3.6-35B-A3B | [Recomputed comparison](published/czech-agents/comparison.md) · [Machine-readable measurements](published/czech-agents/comparison.json) |
| Historical model, backend, quantization and context experiments | [Catalog of reports](../reports/README.md) · [Approach comparison](../reports/pdf/l40s-approach-comparison.pdf) |

The published 35B snapshot also includes the historical 1.5B dense control. Fresh runs of the Czech-agent suite repeat the two 35B cache configurations.

New runs write the following structure on the evaluation host. Run IDs and raw outputs are local. Selected recomputed summaries are tracked in `published/`. The report library is under `reports/`.

```text
eval-outputs/<suite>/<run-id>/
  run.json       source revision, hashes, model and reference identity
  measurements/  request streams, session timings, quality results and GPU samples
  references/    frozen input scores when a suite uses another run
  report/        derived Markdown or HTML and machine-readable JSON
```

For the assignment, open `report/report.html` or read `report/recomputed.json`. For the 35B study, open `report/comparison.md` or read `report/comparison.json`. [Provision, run and regenerate](../test-suites/README.md)
