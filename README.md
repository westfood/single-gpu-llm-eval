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

Set the host under `[gpu]` in [infra/host.ini](infra/host.ini) to your SSH alias. If you already use `gpu-eval`, the file is ready to use. Prepare the server from your laptop.

```bash
./infra/provision prepare
```

**Prepare** checks the server prerequisites, checks out your local Git revision on the server, verifies the suite inputs, and installs the model weights, serving runtimes, and the Assignment 3 LiteLLM gateway with private PostgreSQL under your account. The model uses the GPU. The gateway and its database use the same host’s CPU and RAM. Setup runs without sudo. **Preflight** runs just the prerequisite checks. Use `./infra/provision preflight` when you want to check a host before committing to the downloads. Prepare already includes those checks.

## Reproduce an evaluation

To repeat the submitted 1.5B assignment on an idle L40S, run this from your laptop using your SSH alias:

```bash
ssh gpu-eval 'cd ~/single-gpu-llm-eval && ./eval run assignment baseline-01'
```

To also repeat the 35B Czech-agent comparison, wait for the assignment to finish. The comparison uses the quality scores from that run:

```bash
ssh gpu-eval 'cd ~/single-gpu-llm-eval && ./eval run czech-agents hybrid-01 --reference-run baseline-01'
```

Each command writes raw data to `eval-outputs/<suite>/<run-id>/measurements/` and a generated report to the adjacent `report/` directory on the server. Use fresh run IDs for another measurement. [Copy a report to your laptop](infra/README.md#5-read-the-report)

To verify the exact submitted figures, extract the original hand-in archive and run `python3 -B source/scripts/validate_delivery.py .` from its extracted root. This uses the saved measurements and requires no GPU. [Hand-in replay instructions](test-suites/assignment/original-hand-in.md#package-and-validate-the-submission)

To repeat the Assignment 3 security checks, run the CPU gateway pilot after the inference benchmarks. It starts private loopback services, prints the results as JSON and shuts the services down.

```bash
ssh gpu-eval 'cd ~/single-gpu-llm-eval && bash infra/gateway/run-pilot.sh'
```

[Gateway setup and live inference overhead measurement](infra/gateway/README.md)

## Reports and evidence

- [Assignment report (PDF)](reports/report.pdf) — model selection, serving configuration and measured capacity.
- [Follow-up reports and visual guides](reports/README.md) — model comparisons, Czech response quality and context tests.
- [Test suites](test-suites/) · [Evaluation outputs](eval-outputs/) · [Assignment requirements and deliverables](openspec/specs/inference-evaluation/deliverables.md)
