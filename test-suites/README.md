# Evaluation suites

| Suite ID | What runs on one L40S | Published results |
| --- | --- | --- |
| [assignment](assignment/) | Qwen2.5-1.5B BF16. One Czech chat user, six-turn agent sessions at 1/5/10/20 users, four serving configurations, three baseline quality runs and a quality run under load. | [Three-page report](../reports/report.pdf) |
| [czech-agents](czech-agents/) | Qwen3.6-35B-A3B with four-bit expert weights. Independent Czech histories, native tool calls, BF16 and FP8 attention caches, three repetitions, cold and follow-up timing and five-suite scoring under load. | [35B measurements](../eval-outputs/published/czech-agents/comparison.md) |

The [assignment bundle](assignment/bundle/) contains the 38 original files from the ZIP, including five scoring datasets, the scorer, scenario generator, offline wheels, checksum manifest and source notices. Both suites use the same scorer. The 35B suite needs three baseline score files from an assignment run. It copies them into its own output so its report can be regenerated independently.

## Prepare a fresh host

Use Linux x86-64 with one L40S, a compatible NVIDIA driver, Python 3.12 at `/usr/bin/python3`, Git, Bash, curl, tar and sha256sum. Preparing downloads pinned model weights, serving dependencies and Python 3.13.7 for the offline scorer. Provide disk space for the environment and checkpoint on the target volume. The 35B path stores the 23.3 GiB checkpoint on disk, including temporary space during download. The original host used temporary RAM storage.

From a checkout on the controller, install Ansible in a virtual environment and provision the target. Replace `evaluation-host` in your inventory with your SSH alias. The default revision is the controller's current Git commit and must be available on the remote. No sudo is used.

```bash
python3 -m venv .venv
.venv/bin/pip install -r infra/requirements.txt
cp infra/inventory.example.ini /tmp/eval-hosts.ini
# Edit /tmp/eval-hosts.ini to name your target.
.venv/bin/ansible-playbook -i /tmp/eval-hosts.ini infra/provision.yml --tags checkout
.venv/bin/ansible-playbook -i /tmp/eval-hosts.ini infra/provision.yml -e '{"suites":["assignment","czech-agents"]}'
```

The first command using Ansible verifies the source and bundle on the target. The second also prepares both runtimes. You can run `./eval prepare SUITE` directly from a clone on the GPU host instead. Use `EVAL_STATE=/volume/eval-state` and `EVAL_OUTPUTS=/volume/eval-outputs` to choose another volume. For Ansible, pass `-e eval_state=/volume/eval-state` to choose that runtime volume. Set the same `EVAL_STATE` when running the suite, and the same `EVAL_OUTPUTS` when regenerating reports.

## Execute and review

On the target, run the following from the checkout. Choose your own run IDs. Run each GPU benchmark on an idle device. Setup and offline report generation do not start a GPU benchmark.

```bash
cd ~/single-gpu-llm-eval
./eval list
./eval verify assignment
./eval run assignment baseline-01
./eval run czech-agents bf16-fp8-01 --reference-run baseline-01
./eval report assignment baseline-01
./eval report czech-agents bf16-fp8-01
```

A successful run automatically generates its report. Use the same ID to resume an interrupted measurement with matching source and references. Use a new ID for an independent repetition. Both suites take the same user-level GPU lock and check for existing GPU compute processes. Run records include the Git revision, source and manifest hashes, model revision and any reference hashes. Wall-clock timings can vary between runs.

## Add a suite

Add a directory under `test-suites/` with a `suite.json` descriptor and a `suite.sh` implementing `prepare`, `run` and `report`. Use the assignment files as an example. The descriptor identifies the model revision, dependency lock, input bundle with SHA256SUMS, and files expected after preparation. Write raw results under `$EVAL_RUN/measurements` and derived results under `$EVAL_RUN/report`. Each suite owns its runtime under `$EVAL_ROOT`. The CLI discovers descriptors automatically. Add a row above and a link in the [output index](../eval-outputs/).
