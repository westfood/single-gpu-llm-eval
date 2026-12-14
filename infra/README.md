# Provision a GPU server with Ansible

Complete the [mise setup](../README.md#reproduce-the-submitted-result-without-a-gpu) on your laptop. Only provisioning needs Ansible. uv installs its [locked dependencies](requirements.lock) in isolation.

The target needs an SSH account, Linux x86-64, Python 3.11+, Git, Bash, curl, tar, gzip, sha256sum, C/C++ compilers, make, flock, an NVIDIA driver and CUDA with nvcc. The measured L40S host used Ubuntu 24.04, driver 570.211.01 and CUDA 12.8. Allow tens of GiB of free space for the 23.3 GiB checkpoint, downloads and runtimes. Preparation needs outbound access to GitHub, Hugging Face, PyPI, PostgreSQL, npm and Prisma.

Set the host under `[gpu]` in [host.ini](host.ini) to your SSH alias. The examples below use `gpu-eval`.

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

## Prepare and run

Run these commands from the repository root on your laptop. The optional preflight runs the host checks without downloading the model.

```bash
mise run provision preflight
mise run provision prepare
```

By default, Ansible checks out your local commit from GitHub at `~/single-gpu-llm-eval`, verifies the inputs and prepares the final `assignment-35b` suite and the [gateway](gateway/README.md). Use a commit available on the remote. Preparation runs under the SSH account without sudo.

The server can read the pinned versions without mise. Run the benchmark inside tmux or keep the connection open. Copy the report back after completion.

```bash
ssh gpu-eval 'cd ~/single-gpu-llm-eval && ./eval run assignment-35b trial-01'
scp -r gpu-eval:single-gpu-llm-eval/eval-outputs/assignment-35b/trial-01/report "$HOME/trial-01-report"
```

## Options

- For the two historical suites, run `mise run provision prepare -e '{"suites":["assignment","czech-agents"]}'`.
- For a different published revision, add `-e revision=FULL_COMMIT_SHA`. For another inventory, add `-i PATH`.
- To check out the code and verify inputs only, run `mise run provision checkout`.
- To change storage, pass `-e checkout=/data/eval/repo -e eval_state=/data/eval/state` during provisioning. Use that checkout and export `EVAL_STATE=/data/eval/state` on the host. Set `EVAL_OUTPUTS` to redirect measurements and reports.
