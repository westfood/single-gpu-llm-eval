# Single-GPU language model evaluation

The [35B assignment](test-suites/assignment-35b/README.md) runs the full protocol on Qwen3.6-35B-A3B AWQ. It measures its own three-run reference, the four concurrency levels for each setting, single-user chat and a separate quality test under sustained load. Use `./eval verify assignment-35b`, `./eval prepare assignment-35b` and `./eval run assignment-35b trial-01` on an idle GPU host. The original `assignment` suite and its published results describe the earlier 1.5B deployment.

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

Clone the repository on your laptop. Mise sets up the project's pinned Ansible tooling.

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

Prepare the server from your laptop.

```bash
./infra/provision prepare
```

**Prepare** checks the host, checks out the same Git commit as your local clone, verifies suite inputs, and installs the pinned runtimes, model weights and scorer under your SSH account. It also prepares the Assignment 3 LiteLLM gateway and PostgreSQL on the same host. The model uses the GPU. The gateway and its database use CPU and RAM. Setup runs without sudo.

**Preflight** runs the host checks on their own. Use `./infra/provision preflight` to check a server before starting downloads. Prepare already includes this step.

<details>
<summary>Host requirements and provisioning options</summary>

The original runs used Ubuntu 24.04 on x86-64, one L40S, NVIDIA driver 570.211.01 and CUDA 12.8. The host needs SSH, Python 3, Git, Bash, curl, tar, gzip, sha256sum, C/C++ compilers, make, flock and a working NVIDIA driver. The 35B suite also needs `nvcc`. Give the preflight output to the host administrator if a system dependency is missing.

The account needs writable storage and outbound HTTPS to GitHub, Hugging Face, PyPI, PostgreSQL, npm and Prisma. The 35B checkpoint alone occupies about 23.3 GiB. Allow additional space for the other model, runtimes, temporary downloads and measurements. Ansible places the checkout at `~/single-gpu-llm-eval` and the environments under `.eval-state/` within it. It installs Python 3.12.3 for serving and 3.13.7 for the offline scorer.

- **Assignment and gateway only** — run `./infra/provision prepare -e '{"suites":["assignment"]}'`.
- **Specific published revision** — add `-e revision=FULL_COMMIT_SHA` to `prepare`.
- **Checkout and input verification only** — run `./infra/provision checkout`.
- **Separate inventory** — add `-i PATH` after the stage.
- **Alternate storage** — pass `-e checkout=/data/eval/repo -e eval_state=/data/eval/state` during provisioning. Use that checkout and export the same `EVAL_STATE` on the server when running the suites or gateway. Set `EVAL_OUTPUTS` to change where runs and reports are written.

</details>

## Reproduce an evaluation

To repeat the submitted 1.5B assignment on an idle L40S, run this from your laptop using your SSH alias:

```bash
ssh gpu-eval 'cd ~/single-gpu-llm-eval && ./eval run assignment baseline-01'
```

To also repeat the 35B Czech-agent comparison, wait for the assignment to finish. The comparison uses the quality scores from that run:

```bash
ssh gpu-eval 'cd ~/single-gpu-llm-eval && ./eval run czech-agents hybrid-01 --reference-run baseline-01'
```

Keep the SSH connection open, or run the same commands inside a `tmux` session on the server. Use fresh run IDs for new measurements. Reuse an ID to resume an interrupted run with matching source and references.

### Retrieve or regenerate a report

On the GPU server, `eval-outputs/<suite>/<run-id>/` contains the run provenance in `run.json`, raw data in `measurements/`, and the generated report in `report/`. Copy the assignment report to your laptop with the following command.

```bash
scp -r gpu-eval:single-gpu-llm-eval/eval-outputs/assignment/baseline-01/report "$HOME/baseline-01-report"
```

To regenerate a report from saved measurements, run `./eval report assignment baseline-01` or `./eval report czech-agents hybrid-01` in the server checkout.

To verify the exact submitted figures, extract the original hand-in archive and run `python3 -B source/scripts/validate_delivery.py .` from its extracted root. This uses the saved measurements and requires no GPU. [Hand-in replay instructions](test-suites/assignment/original-hand-in.md#package-and-validate-the-submission)

## Gateway deployment

For Assignment 3, LiteLLM and PostgreSQL run on the GPU server under your SSH account. Both use host CPU and RAM. The `./infra/provision prepare` step above installs their runtime in `.eval-state/gateway/`. The services start when you launch the pilot.

After the inference benchmarks finish, run the following command on your laptop. It executes the pilot on the server and saves the JSON results on your laptop.

```bash
ssh gpu-eval 'cd ~/single-gpu-llm-eval && bash infra/gateway/run-pilot.sh' > gateway-pilot.json
```

The pilot starts a private database, a loopback proxy and a synthetic backend. It checks API keys, per-user limits and content masking, then shuts down the services. A successful run exits with status zero and reports `"failed_checks": []`.

To measure gateway latency with the real model, use an exclusive L40S slot with the model server and gateway running on loopback. The measurement sends each Czech prompt directly to the model and through LiteLLM, then compares the time to receive each complete reply. [Live measurement instructions](infra/gateway/README.md) · [Security bonus report](reports/security-bonus-research.md)

### Open the LiteLLM dashboard

With LiteLLM serving its dashboard on port 4400 on the GPU server, run this from your laptop. Replace `gpu-eval` with your SSH alias.

```bash
./infra/tunnel gpu-eval
```

Open [the LiteLLM dashboard](http://127.0.0.1:4400/ui/) on the same laptop. The wrapper starts a background SSH tunnel and checks that the dashboard responds. If the connection drops, run the same command again. Close the tunnel with `./infra/tunnel --stop gpu-eval`. The pilot above shuts down its temporary proxy when it finishes, so dashboard access requires a running LiteLLM instance.

## Reports and evidence

- [Assignment report (PDF)](reports/report.pdf) — model selection, serving configuration and measured capacity.
- [Follow-up reports and visual guides](reports/README.md) — model comparisons, Czech response quality and context tests.
- [Test suites](test-suites/) · [Evaluation outputs](eval-outputs/) · [Assignment requirements and deliverables](openspec/specs/inference-evaluation/deliverables.md)
- [Research deployment runbook](openspec/changes/evaluate-hybrid-moe-on-l40s/runbook.md)
