# Evaluation suites

| Suite ID | What runs on one L40S | Published results |
| --- | --- | --- |
| [assignment-35b](assignment-35b/) | Final CRA measurement with Qwen3.6-35B-A3B AWQ and its own three-run baseline. | [Submitted report](../submission/report.pdf) |
| [assignment](assignment/) | Qwen2.5-1.5B BF16. One Czech chat user, six-turn agent sessions at 1/5/10/20 users, four serving configurations, three baseline quality runs and a quality run under load. | [Three-page report](../reports/report.pdf) |
| [czech-agents](czech-agents/) | Qwen3.6-35B-A3B with four-bit expert weights. Independent Czech histories, native tool calls, BF16 and FP8 attention caches, three repetitions, cold and follow-up timing and five-suite scoring under load. | [35B measurements](../eval-outputs/published/czech-agents/comparison.md) |

The [assignment bundle](assignment/bundle/) contains the 38 original files from the ZIP, including five scoring datasets, the scorer, scenario generator, offline wheels, checksum manifest and source notices. All three suites use the same scorer. Only `czech-agents` needs three baseline score files from an assignment run. It copies them into its own output so its report can be regenerated independently.

## Prepare a fresh host

Use Linux x86-64 with one L40S, a compatible NVIDIA driver, system Python 3.11+ for the Ansible bootstrap, Git, Bash, curl, tar and sha256sum. Preparation downloads pinned weights, serving dependencies, Python 3.12.3 for a fresh serving environment and Python 3.13.7 for the offline scorer into user-owned storage. Provide disk space for the environment and checkpoint on the target volume. The 35B path stores the 23.3 GiB checkpoint on disk, including temporary space during download. The original host used temporary RAM storage.

Follow the [Ansible setup guide](../README.md#first-run-on-a-gpu-server) for controller installation, SSH inventory, host checks, suite selection and storage paths. On a GPU host with mise, review [the runtime pins](../mise.toml), run `mise trust` and `mise install`, then use `mise run prepare SUITE` for each suite you plan to measure.

## Execute and review

On the target, run the following from the checkout. Choose your own run IDs. Run each GPU benchmark on an idle device. Setup and offline report generation do not start a GPU benchmark.

```bash
cd ~/single-gpu-llm-eval
mise run suites
mise run verify
mise run prepare assignment-35b
mise run benchmark assignment-35b trial-01
mise run report assignment-35b trial-01
```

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

## Add a suite

Add a directory under `test-suites/` with a `suite.json` descriptor and a `suite.sh` implementing `prepare`, `run` and `report`. Use the assignment files as an example. The descriptor identifies the model revision, dependency lock, input bundle with SHA256SUMS, and files expected after preparation. Write raw results under `$EVAL_RUN/measurements` and derived results under `$EVAL_RUN/report`. Each suite owns its runtime under `$EVAL_ROOT`. The CLI discovers descriptors automatically. Add a row above and a link in the [output index](../eval-outputs/).
