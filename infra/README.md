# Recreate the evaluation host with Ansible

This playbook checks out a specific Git commit and prepares either or both runnable suites under the SSH user. The assignment suite reproduces the Qwen2.5-1.5B reference. The Czech-agent suite runs the Qwen3.6-35B-A3B AWQ comparison with BF16 and FP8 KV caches. Each gets its own model, serving environment and offline scorer. [Suite catalog](../test-suites/) · [Published outputs](../eval-outputs/)

## 1. Connect the controller to the host

On the controller, use Git, OpenSSH and Python 3.12 or 3.13. The measured target was Ubuntu 24.04 x86-64 with one NVIDIA L40S, driver 570.211.01 and CUDA toolkit 12.8. The target needs working SSH access, system Python 3.12 at `/usr/bin/python3`, and a driver visible to `nvidia-smi`. The 35B suite also uses the CUDA compiler. Provision these GPU components in the host image.

```bash
git clone https://github.com/westfood/single-gpu-llm-eval.git
cd single-gpu-llm-eval
python3.13 -m venv .venv
.venv/bin/python -m pip install -r infra/requirements.txt
mkdir -p private
cp infra/inventory.example.ini private/hosts.ini
```

Replace `evaluation-host` in the inventory with your working SSH alias. If you connect with an explicit user and key, put those settings in the alias in `~/.ssh/config`. The following command verifies the same login and lets you check the host's SSH fingerprint before using Ansible.

```bash
ssh evaluation-host 'hostname; /usr/bin/python3 --version'
```

The remaining controller commands assume the inventory is at `private/hosts.ini`. This directory is ignored by Git. If your controller uses Python 3.12, substitute `python3.12` in the virtual-environment command.

## 2. Check prerequisites and choose the revision

Run these commands in the same controller shell. Use a commit already available from GitHub. To reproduce an older run, check out the commit recorded in its `run.json` before setting `REV`, and use the provisioning instructions from that revision.

```bash
REV=$(git rev-parse HEAD)
SUITES='{"suites":["assignment","czech-agents"]}'
.venv/bin/ansible-playbook -i private/hosts.ini infra/provision.yml \
  --tags preflight -e "revision=$REV" -e "$SUITES"
```

Preflight reads the host architecture, GPU, driver, Python headers and build tools. It also checks for `nvcc` when you select `czech-agents`. It can run while the GPU is busy. For a fresh Ubuntu 24.04 host missing system packages, use the optional command below, then rerun preflight. This is the only step that uses sudo. Omit `--ask-become-pass` on hosts with passwordless sudo.

```bash
.venv/bin/ansible-playbook -i private/hosts.ini infra/provision.yml \
  --tags packages --ask-become-pass
```

The host needs outbound HTTPS to GitHub, Hugging Face and the Python package indexes. Allow disk for each selected runtime, its checkpoint, the package download cache and raw measurements. The 35B checkpoint alone is about 23.3 GiB. Downloading its shards also uses temporary disk space. Run on a volume with room for both suites, or select `SUITES='{"suites":["assignment"]}'` for the submitted baseline alone.

## 3. Provision the selected suites

```bash
.venv/bin/ansible-playbook -i private/hosts.ini infra/provision.yml \
  --tags prepare -e "revision=$REV" -e "$SUITES"
```

The default target checkout is `~/single-gpu-llm-eval`. Ansible verifies the supplied bundle checksums, installs the locked serving packages and pinned checkpoints, and builds the Python 3.13.7 scorer from the bundled wheels. A second invocation at the same revision reuses a complete prepared environment. To fetch and verify just the source and bundle, use `--tags checkout`.

To use another disk, pass absolute remote paths such as `-e checkout=/data/eval/repo -e eval_state=/data/eval/state` during provisioning. The SSH user needs write access there. On the target, run from that checkout and export `EVAL_STATE=/data/eval/state` for subsequent runs. You can also export `EVAL_OUTPUTS=/data/eval/outputs` for raw evidence and reports. Keep that value for both the reference run and its dependent 35B run.

## 4. Run and verify an evaluation

On the **GPU host**, start the benchmark when the device is idle. Provisioning and benchmarking are separate operations. With the default paths, the commands are:

```bash
cd ~/single-gpu-llm-eval
git rev-parse HEAD
./eval list
./eval verify assignment
./eval run assignment baseline-01
./eval run czech-agents hybrid-01 --reference-run baseline-01
```

Compare the displayed commit with `$REV` on the controller. The first run produces the three baseline quality references consumed by the second. Use a new run ID for an independent repetition. Reuse an ID to resume an interrupted run with matching inputs and source. If a service or benchmark already occupies the GPU, the runner will report it. Wait for the device to become idle.

| Path on the target | Contents |
| --- | --- |
| `.eval-state/<suite>/` | Prepared model, serving environment, scorer and preparation record |
| `eval-outputs/<suite>/<run-id>/run.json` | Git commit, source hashes, model revision and any reference hashes |
| `eval-outputs/<suite>/<run-id>/measurements/` | Raw requests, scores, timing and GPU samples |
| `eval-outputs/<suite>/<run-id>/report/` | Regenerated results for that run |

Rebuild either report from the saved evidence, including on a machine without a GPU:

```bash
./eval report assignment baseline-01
./eval report czech-agents hybrid-01
```

The [research runbook](../openspec/changes/evaluate-hybrid-moe-on-l40s/runbook.md) covers additional experimental deployments. The [gateway pilot](gateway/README.md) has its own CPU-only setup.
