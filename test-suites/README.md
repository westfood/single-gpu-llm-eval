# Evaluation suites

| Suite ID | What runs on one L40S | Published results |
| --- | --- | --- |
| [assignment-35b](assignment-35b/) | Final CRA measurement with Qwen3.6-35B-A3B AWQ and its own three-run baseline. | [Submitted report](../submission/report.pdf) |
| [assignment](assignment/) | Qwen2.5-1.5B BF16. One Czech chat user, six-turn agent sessions at 1/5/10/20 users, four serving configurations, three baseline quality runs and a quality run under load. | [Three-page report](../reports/report.pdf) |
| [czech-agents](czech-agents/) | Qwen3.6-35B-A3B with four-bit expert weights. Independent Czech histories, native tool calls, BF16 and FP8 attention caches, three repetitions, cold and follow-up timing and five-suite scoring under load. | [35B measurements](../eval-outputs/published/czech-agents/comparison.md) |

The [assignment bundle](assignment/bundle/) contains the 38 original files from the ZIP, including five scoring datasets, the scorer, scenario generator, offline wheels, checksum manifest and source notices. All three suites use the same scorer. Only `czech-agents` needs three baseline score files from an assignment run. It copies them into its own output so its report can be regenerated independently.

## Execute and review

Use the [local setup and 35B commands](../README.md#run-a-new-gpu-evaluation) or [provision a remote host](../infra/README.md). Each suite reads its own serving lock. The 1.5B model uses [scripts/serving.lock](../scripts/serving.lock), and both 35B suites use [czech-agents/serving.lock](czech-agents/serving.lock). If a runtime changes, repeat `mise install` and `mise run prepare SUITE`. For an incompatible Python environment, set `EVAL_STATE` to a new directory before preparation and keep it set for the benchmark.

For the two historical suites, run the reference first.

```bash
mise run prepare assignment
mise run prepare czech-agents
mise run benchmark assignment baseline-01
mise run benchmark czech-agents bf16-fp8-01 --reference-run baseline-01
mise run report assignment baseline-01
mise run report czech-agents bf16-fp8-01
```

A successful run automatically generates its report. Use the same ID to resume an interrupted measurement with matching source and references. Use a new ID for an independent repetition. All three suites take the same user-level GPU lock and check for existing GPU compute processes. Run records include the Git revision, source and manifest hashes, model revision and any reference hashes. Wall-clock timings can vary between runs.

The [original hand-in runbook](assignment/original-hand-in.md) preserves the manual reproduction and packaging commands for the submitted 1.5B experiment.

### Where the supplied inputs belong

The frozen scorer, datasets, scenarios and wheels are already checked in at [test-suites/assignment/bundle/](assignment/bundle/). The required manifest is `test-suites/assignment/bundle/SHA256SUMS`. You do not need a separate ZIP for a normal clone.

If comparing against the original attachment, place it at `private/assignment/balicek-resitel_heslo.zip` in the repository. This path is ignored by Git. Run these commands from the repository root. Enter the password interactively when prompted.

```bash
check=$(mktemp -d)
unzip -q private/assignment/balicek-resitel_heslo.zip -d "$check"
diff -qr "$check/balicek-resitel" test-suites/assignment/bundle
```

No differences are expected in a clean clone. The ZIP itself has SHA-256 `eaa1767775173b13572d5d7bef23c3550710231640661c29282e8156e3675d2f`.

## Add a suite

Add a directory under `test-suites/` with a `suite.json` descriptor and a `suite.sh` implementing `prepare`, `run` and `report`. Use the assignment files as an example. The descriptor identifies the model revision, dependency lock, input bundle with SHA256SUMS, and files expected after preparation. Write raw results under `$EVAL_RUN/measurements` and derived results under `$EVAL_RUN/report`. Each suite owns its runtime under `$EVAL_ROOT`. The CLI discovers descriptors automatically. Add a row above and a link in the [output index](../eval-outputs/).
