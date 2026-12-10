# Single-GPU language model evaluation

**Laptop requirements** · [Git](https://git-scm.com/docs), [SSH](https://www.openssh.com/manual.html) and [mise](https://mise.jdx.dev/getting-started.html). You also need a regular SSH account on the GPU server with your public key authorized.

## First run on a GPU server

Clone the repository on your laptop. Mise sets up the project's pinned Ansible tooling.

```bash
git clone https://github.com/westfood/single-gpu-llm-eval.git
cd single-gpu-llm-eval
mise trust
mise install
```

Set the host under `[gpu]` in [infra/host.ini](infra/host.ini) to your SSH alias. If you already use `gpu-eval`, the file is ready to use. Then run:

```bash
./infra/provision prepare
```

**Prepare** checks the server prerequisites, checks out your local Git revision on the server, verifies the suite inputs, and installs the pinned runtimes and model weights under your account without sudo. **Preflight** runs just the prerequisite checks. Use `./infra/provision preflight` when you want to check a host before committing to the downloads. Prepare already includes those checks.

When the GPU is idle, run the assignment from your laptop with `ssh gpu-eval 'cd ~/single-gpu-llm-eval && ./eval run assignment baseline-01'`, substituting your SSH alias. [SSH setup, 35B run and report download](infra/README.md)

## Reports and evidence

- [Assignment report (PDF)](reports/report.pdf) — model selection, serving configuration and measured capacity.
- [Follow-up reports and visual guides](reports/README.md) — model comparisons, Czech response quality and context tests.
- [Test suites](test-suites/) · [Evaluation outputs](eval-outputs/) · [Assignment requirements and deliverables](openspec/specs/inference-evaluation/deliverables.md)
