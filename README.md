# Single-GPU language model evaluation

**One NVIDIA L40S met both service targets at five concurrent agent sessions** with Qwen3.6-35B-A3B AWQ and vLLM prefix caching. At five simultaneous starts, time to first token was 1.46 s at p95 and the slowest session generated 33.06 tokens/s. At ten, p95 rose to 2.67 s. During a separate sustained 20-session trial, generation speed fell below 15 tokens/s per user.

[Three-page report in Czech](submission/report.pdf) · [Defense notes](submission/review.md) · [Complete evidence archive](submission/CRA-Qwen35B-L40S.tar.xz) · [Detailed reproduction guide](test-suites/assignment-35b/README.md)

[Czech presentation with speaker notes](presentation/CRA-Obhajoba.pptx) · [Defense preparation guide](presentation/Priprava-na-obhajobu.docx) · [vLLM launch parameters](test-suites/assignment-35b/README.md#parametry-spuštění-vllm)

## Reproduce the submitted result without a GPU

On Linux or macOS, install [mise](https://mise.jdx.dev/getting-started.html) and Git. Review [mise.toml](mise.toml) before trusting the checkout. The first install downloads Python and uv. Verification uses the saved measurements and needs no GPU, model download, Ansible or API key.

```bash
git clone https://github.com/westfood/single-gpu-llm-eval.git
cd single-gpu-llm-eval
mise trust
mise install
mise run verify
```

Expect 37 verified bundle members, 744 archive checksums, and **M = 5**. The verification task extracts the archive into a temporary directory, compares the scorer and report files with this checkout, and recomputes capacity from the recorded requests. It also checks 20 paired cases from a [supplementary gateway test](test-suites/assignment-35b/README.md#vlastní-doplňkový-test-prompt-injection), verifies the 60 records in the [shipment extraction comparison](test-suites/assignment-35b/README.md#oddělení-zadání-od-dokumentu) and regenerates the expected codes for 72 additional agent sessions. These checks do not run inference.

To see how the capacity calculation works on invented timings, run `mise run demo`. The demo intentionally produces a different result from the measured benchmark.

### Runtime and commands

Run `mise tasks` to list the commands and `mise run runtime` to check the selected executables. The same [runtime configuration](mise.toml) supplies versions to the laptop, the GPU setup scripts and the gateway.

| Component | Runtime | Dependencies |
| --- | --- | --- |
| Verification, load generator, reports and tests | Python 3.13.7 | `mise run verify`, `mise run test` and `mise run demo` use the standard library |
| CRA quality replay | Python 3.13.7 on Linux x86-64 | CRA's supplied wheels and offline installer |
| vLLM and LiteLLM | Separate Python 3.12.3 environments | uv 0.8.22 syncs each suite's serving lock and the [gateway lock](infra/gateway/requirements.lock) |
| Remote provisioning | Python 3.13.7 | uv runs Ansible in isolation using [the controller lock](infra/requirements.lock) only when provisioning |

The serving dependency lists for [the original model](scripts/serving.lock) and [the two 35B suites](test-suites/czech-agents/serving.lock) remain separate. The evaluator records the runtime configuration and the selected lock file in the run's source hashes.

After a change to the runtime pins, run `mise install` and repeat `mise run prepare SUITE` on the GPU host. If an existing environment has a different Python version, select a fresh `EVAL_STATE` directory and keep it set for subsequent commands. This preserves existing measurements.

<details>
<summary>Offline verification with an existing Python installation</summary>

With Python 3.12 or newer, these commands also work without installing mise, uv or third-party packages.

```bash
./eval verify assignment-35b
python3 -B scripts/check_submission.py
```

</details>

### Recheck all 58 quality runs

On Linux x86-64, run the same mise setup above. The following task creates a temporary environment from the included wheels and scores the saved responses offline. With an existing Python 3.13 installation including venv, the direct command is `python3.13 -B scripts/check_submission.py --replay`.

```bash
mise run replay
```

The archive contains 36 results for the reported comparisons and 22 exploratory results. The replay compares all five suite scores and 1,160 language-detector checks with the recorded audits. To inspect the raw files, extract the archive into a new directory and open its README.

```bash
mkdir -p private/submission
tar -xJf submission/CRA-Qwen35B-L40S.tar.xz -C private/submission
```

### Where the supplied inputs belong

The frozen scorer, datasets, scenarios and wheels are already checked in at [test-suites/assignment/bundle/](test-suites/assignment/bundle/). The required manifest is `test-suites/assignment/bundle/SHA256SUMS`. You do not need a separate ZIP for a normal clone.

If comparing against the original attachment, place it at `private/assignment/balicek-resitel_heslo.zip` in the repository. This path is ignored by Git. Run these commands from the repository root. Enter the password interactively when prompted.

```bash
check=$(mktemp -d)
unzip -q private/assignment/balicek-resitel_heslo.zip -d "$check"
diff -qr "$check/balicek-resitel" test-suites/assignment/bundle
```

No differences are expected in a clean clone. The ZIP itself has SHA-256 `eaa1767775173b13572d5d7bef23c3550710231640661c29282e8156e3675d2f`.

### Run a new GPU evaluation

Run the mise setup above on an idle Linux x86-64 host with one L40S, a compatible NVIDIA driver, CUDA, and enough disk for the weights and runtime. Preparation downloads the pinned checkpoint and serving dependencies. Inference and scoring use the local API and frozen inputs. A full run takes several hours.

```bash
mise run suites
mise run prepare assignment-35b
mise run benchmark assignment-35b trial-01
```

To regenerate the working tables from that run, use `mise run report assignment-35b trial-01`. New data and working tables go to `eval-outputs/assignment-35b/trial-01/`. The [detailed guide](test-suites/assignment-35b/README.md) includes Qwen4 INT4, the gateway, and how to rebuild the submitted report. In that guide paths beginning with `source/` refer to the extracted archive.

The older `assignment` suite and the [historical reports](reports/README.md) cover earlier experiments. The instructions below also cover remote provisioning and those earlier suites.

**Laptop requirements (macOS or Linux)** · [Git](https://git-scm.com/docs), [SSH](https://www.openssh.com/manual.html) and [mise](https://mise.jdx.dev/getting-started.html). You also need a regular SSH account on the GPU server with your public key authorized.

## Repository folders

| Folder | What you'll find |
| --- | --- |
| [openspec/](openspec/) | Assignment requirements and their deliverables in `specs/`. Experiment proposals, plans and tasks in `changes/`. |
| [test-suites/](test-suites/) | The suites you can run with `./eval`. `assignment/` contains the original evaluation bundle and scorer. `czech-agents/` defines the 35B context and cache comparison. |
| [scenarios/](scenarios/) | Czech client prompts used to compare model replies on the same cases. |
| [infra/](infra/) | The host inventory, provisioning wrapper and Ansible playbook. `gateway/` contains the LiteLLM configuration and security pilot. |
| [scripts/](scripts/) | Model serving, load generation, scoring, report generation and hand-in packaging code. |
| [eval-outputs/](eval-outputs/) | Selected results tracked in Git under `published/`. On the evaluation host, each new run writes its own raw measurements and generated report under `<suite>/<run-id>/`. |
| [reports/](reports/) | The assignment report, model comparisons, trade-offs and visual guides for interpreting the measurements. |
| [tests/](tests/) | Automated checks for the evaluation software, including the suite CLI, scoring and capacity calculations. |

## First run on a GPU server

Clone the repository on your laptop. The provisioning task loads Ansible on demand.

```bash
git clone https://github.com/westfood/single-gpu-llm-eval.git
cd single-gpu-llm-eval
mise trust
mise install
```

Set the host under `[gpu]` in [infra/host.ini](infra/host.ini) to your SSH alias. The examples below use `gpu-eval`.

<details>
<summary>Configure SSH for a new server</summary>

Ask the administrator for the hostname, port and login, and have them authorize your public key. Add the connection to `~/.ssh/config` on your laptop, using your own values.

```sshconfig
Host gpu-eval
    HostName gpu.example.org
    User your_login
    Port 22
    IdentityFile ~/.ssh/id_ed25519
```

Confirm the host fingerprint with the administrator on first connection. If your key has a passphrase, load it with `ssh-add ~/.ssh/id_ed25519`. Check the connection and GPU with `ssh gpu-eval 'nvidia-smi -L'`. You can also enter the connection details directly in the inventory as shown in its comments. In that case, use those details for SSH and SCP as well.

</details>

To prepare the final 35B suite and gateway remotely, run these tasks on your laptop.

```bash
mise run provision preflight -e '{"suites":["assignment-35b"]}'
mise run provision prepare -e '{"suites":["assignment-35b"]}'
```

**Prepare** checks the host, checks out the same Git commit as your local clone, verifies suite inputs, and installs the pinned runtimes, model weights and scorer under your SSH account. It also prepares the Assignment 3 LiteLLM gateway and PostgreSQL on the same host. The model uses the GPU. The gateway and its database use CPU and RAM. Setup runs without sudo.

**Preflight** runs the host checks on their own. Use `mise run provision preflight` to check a server before starting downloads. Prepare already includes this step. Without a suite override, the provisioning task prepares the two older suites (`assignment` and `czech-agents`).

<details>
<summary>Host requirements and provisioning options</summary>

The original runs used Ubuntu 24.04 on x86-64, one L40S, NVIDIA driver 570.211.01 and CUDA 12.8. The host needs SSH, Python 3.11+, Git, Bash, curl, tar, gzip, sha256sum, C/C++ compilers, make, flock and a working NVIDIA driver. The 35B suite also needs `nvcc`. Give the preflight output to the host administrator if a system dependency is missing.

The account needs writable storage and outbound HTTPS to GitHub, Hugging Face, PyPI, PostgreSQL, npm and Prisma. The 35B checkpoint alone occupies about 23.3 GiB. Allow additional space for the other model, runtimes, temporary downloads and measurements. Ansible places the checkout at `~/single-gpu-llm-eval` and the environments under `.eval-state/` within it. It installs Python 3.12.3 for serving and 3.13.7 for the offline scorer.

- **Assignment and gateway only** — run `mise run provision prepare -e '{"suites":["assignment"]}'`.
- **Specific published revision** — add `-e revision=FULL_COMMIT_SHA` to `prepare`.
- **Checkout and input verification only** — run `mise run provision checkout`.
- **Separate inventory** — add `-i PATH` after the stage.
- **Alternate storage** — pass `-e checkout=/data/eval/repo -e eval_state=/data/eval/state` during provisioning. Use that checkout and export the same `EVAL_STATE` on the server when running the suites or gateway. Set `EVAL_OUTPUTS` to change where runs and reports are written.

</details>

## Run a provisioned evaluation

On a GPU host with mise, review the checked-out configuration and run `mise trust` and `mise install` there once. To run the final evaluation from your laptop, use your SSH alias.

```bash
ssh gpu-eval 'cd ~/single-gpu-llm-eval && mise run benchmark assignment-35b trial-01'
```

Ansible can also provision a host that has no mise installation. It uses system Python 3.11+ to read the same pins and creates the serving and scoring environments with uv. On that host, the direct equivalents are `./eval prepare SUITE`, `./eval run SUITE RUN_ID` and `./eval report SUITE RUN_ID`.

### Historical suites

After `mise run provision prepare` with its default suite list, repeat the older 1.5B measurement on an idle L40S.

```bash
ssh gpu-eval 'cd ~/single-gpu-llm-eval && mise run benchmark assignment baseline-01'
```

To also repeat the 35B Czech-agent comparison, wait for the assignment to finish. The comparison uses the quality scores from that run:

```bash
ssh gpu-eval 'cd ~/single-gpu-llm-eval && mise run benchmark czech-agents hybrid-01 --reference-run baseline-01'
```

Keep the SSH connection open, or run the same commands inside a `tmux` session on the server. Use fresh run IDs for new measurements. Reuse an ID to resume an interrupted run with matching source and references.

### Retrieve or regenerate a report

On the GPU server, `eval-outputs/<suite>/<run-id>/` contains the run provenance in `run.json`, raw data in `measurements/`, and the generated report in `report/`. Copy the assignment report to your laptop with the following command.

```bash
scp -r gpu-eval:single-gpu-llm-eval/eval-outputs/assignment/baseline-01/report "$HOME/baseline-01-report"
```

To regenerate a report from saved measurements, run `mise run report assignment baseline-01` or `mise run report czech-agents hybrid-01` in the server checkout.

To verify the exact submitted figures, extract the original hand-in archive and run `python3 -B source/scripts/validate_delivery.py .` from its extracted root. This uses the saved measurements and requires no GPU. [Hand-in replay instructions](test-suites/assignment/original-hand-in.md#package-and-validate-the-submission)

## Gateway deployment

For Assignment 3, LiteLLM and PostgreSQL run on the GPU server under your SSH account. Both use host CPU and RAM. For a local setup on the GPU host, run `mise run gateway:prepare`. The remote `mise run provision prepare` task also installs their runtime in `.eval-state/gateway/`. The services start when you launch the pilot.

After the inference benchmarks finish, run the following command on your laptop. It executes the pilot on the server and saves the JSON results on your laptop.

```bash
ssh gpu-eval 'cd ~/single-gpu-llm-eval && mise run gateway' > gateway-pilot.json
```

The pilot starts a private database, a loopback proxy and a synthetic backend. It checks API keys, per-user limits and content masking, then shuts down the services. A successful run exits with status zero and reports `"failed_checks": []`.

To measure gateway latency with the real model, use an exclusive L40S slot with the model server and gateway running on loopback. The measurement sends each Czech prompt directly to the model and through LiteLLM, then compares the time to receive each complete reply. [Live measurement instructions](test-suites/assignment-35b/README.md#litellm-gateway-a-její-omezení) · [Security results and limitations](submission/review.md#co-ověřil-test-litellm-gateway)

### Open the LiteLLM dashboard

With LiteLLM serving its dashboard on port 4400 on the GPU server, run this from your laptop. Replace `gpu-eval` with your SSH alias.

```bash
./infra/tunnel gpu-eval
```

Open [the LiteLLM dashboard](http://127.0.0.1:4400/ui/) on the same laptop. The wrapper starts a background SSH tunnel and checks that the dashboard responds. If the connection drops, run the same command again. Close the tunnel with `./infra/tunnel --stop gpu-eval`. The pilot above shuts down its temporary proxy when it finishes, so dashboard access requires a running LiteLLM instance.

## Reports and evidence

- [Current 35B report (PDF)](submission/report.pdf) — model selection, serving configuration and measured capacity.
- [Follow-up reports and visual guides](reports/README.md) — model comparisons, Czech response quality and context tests.
- [Test suites](test-suites/) · [Evaluation outputs](eval-outputs/) · [Assignment requirements and deliverables](openspec/specs/inference-evaluation/deliverables.md)
- [Research deployment runbook](openspec/changes/evaluate-hybrid-moe-on-l40s/runbook.md)
