# Set up a GPU evaluation from your laptop

You need a macOS or Linux computer with Git, curl, Bash and OpenSSH, and a regular SSH account on a Linux x86-64 GPU server. Run steps 1–3 **on your computer**. Ansible connects over SSH and installs the evaluation in your account on the server. GPU benchmarks start in step 4.

## 1. Clone the latest main and install local tools

```bash
git clone --branch main https://github.com/westfood/single-gpu-llm-eval.git
cd single-gpu-llm-eval
```

If you are starting without mise, install it once and put it on the current shell's path. [Official mise installation instructions](https://mise.jdx.dev/getting-started.html)

```bash
curl -fsSL https://mise.run | sh
export PATH="$HOME/.local/bin:$PATH"
```

Read the repository's `mise.toml`, then install its tools. Mise uses uv to install Ansible Core 2.19.5 locally. The wrapper selects the tools from this checkout, so shell activation is optional.

```bash
mise trust
mise install
mise exec -- ansible-playbook --version
```

## 2. Configure SSH and the inventory

Ask the server administrator for the hostname, port and login, and have them authorize your **public** key (for example, `~/.ssh/id_ed25519.pub`). The corresponding private key stays on your computer. Reuse an existing working SSH alias or add one to `~/.ssh/config`. Replace the example hostname and username and set the port and key path for your account.

```sshconfig
Host gpu-eval
    HostName gpu.example.org
    User your_login
    Port 22
    IdentityFile ~/.ssh/id_ed25519
```

Verify the SSH host fingerprint with the administrator on first connection. If your key has a passphrase, load it into your SSH agent with `ssh-add ~/.ssh/id_ed25519` before using Ansible.

```bash
ssh gpu-eval 'hostname; id -un; nvidia-smi -L'
mkdir -p private
cp infra/inventory.example.ini private/hosts.ini
```

Under `[gpu]` in `private/hosts.ini`, enter the same SSH alias. The example already uses `gpu-eval`. The inventory is ignored by Git. Alternatively, the example shows a single inventory line with host, user, port and key path. If you choose inventory-only settings, use those connection details for the manual SSH and SCP commands below as well.

## 3. Prepare the server as your SSH user

```bash
./infra/provision preflight
./infra/provision prepare
```

Preflight is read-only and can run on a busy GPU. Preparation checks out the same Git commit as your local clone, verifies the supplied input checksums, and downloads the pinned runtimes and weights for the 1.5B assignment and 35B Czech-agent suites. Both commands run as your SSH user without sudo. A second preparation at the same revision reuses completed environments.

| Supplied by the GPU host | Installed in your account by the playbook |
| --- | --- |
| Linux x86-64, SSH, system Python 3 for Ansible and scripts, Git, Bash, curl, tar/gzip, sha256sum, C/C++ and make | Checkout at `~/single-gpu-llm-eval`; suite runtimes, weights and scorer under `.eval-state/<suite>/` |
| A working NVIDIA driver visible to `nvidia-smi`; the 35B suite also uses `nvcc` | Python 3.12.3 for new serving environments, pinned serving packages, Python 3.13.7 for the scorer and the bundled offline wheels |
| A writable home or allocated volume, and outbound HTTPS to GitHub, Hugging Face and the Python package indexes | Download caches and, when you run a benchmark, per-run evidence and reports |

The measurements used Ubuntu 24.04, one L40S, driver 570.211.01 and CUDA toolkit 12.8. The 35B checkpoint alone occupies about 23.3 GiB. Allow additional room for both environments, temporary downloads and measurements. If preflight reports a missing system tool, driver or CUDA compiler, give that output to the host administrator. If the account cannot write files or download dependencies, arrange a writable volume or download access before preparing.

For a revision already published on GitHub, add `-e revision=FULL_COMMIT_SHA` to `prepare`. To prepare just the submitted reference, run `./infra/provision prepare -e '{"suites":["assignment"]}'`. To fetch and verify only the checkout and bundle, use `./infra/provision checkout`. For another writable volume, pass `-e checkout=/data/eval/repo -e eval_state=/data/eval/state` during provisioning. Use that checkout and export the same `EVAL_STATE` when running the suite. `EVAL_OUTPUTS` can likewise point to an alternate output directory for both runs and reports.

## 4. Run from your laptop or over SSH

For a first evaluation, use the SSH alias from your laptop. These commands start the work **on the GPU server** and display progress in your terminal. Keep the connection open. Start the 35B comparison after the assignment has produced its three quality references.

```bash
ssh gpu-eval 'cd ~/single-gpu-llm-eval && ./eval list'
ssh gpu-eval 'cd ~/single-gpu-llm-eval && ./eval run assignment baseline-01'
ssh gpu-eval 'cd ~/single-gpu-llm-eval && ./eval run czech-agents hybrid-01 --reference-run baseline-01'
```

For long runs on an unreliable connection, log in with `ssh gpu-eval` and use a persistent terminal such as `tmux` if it is available. Inside that session, run `cd ~/single-gpu-llm-eval` and the same `./eval run …` commands. Each run needs an idle GPU. Use a fresh run ID for a new measurement, or the same ID to resume an interrupted run with matching source and references.

## 5. Read the report

Each successful benchmark generates a report. On your laptop, copy the report for the run you want to review:

```bash
mkdir -p private/reports
scp -r gpu-eval:single-gpu-llm-eval/eval-outputs/assignment/baseline-01/report private/reports/baseline-01
```

On the server, `eval-outputs/<suite>/<run-id>/` contains `run.json` (Git commit, model revision and hashes), `measurements/` (raw evidence), and `report/`. To regenerate the baseline report from saved measurements, run `./eval report assignment baseline-01` inside the server checkout. The equivalent 35B command is `./eval report czech-agents hybrid-01`.

[Suite catalog](../test-suites/) · [Published outputs](../eval-outputs/) · [Research deployments](../openspec/changes/evaluate-hybrid-moe-on-l40s/runbook.md) · [CPU gateway pilot](gateway/README.md)
