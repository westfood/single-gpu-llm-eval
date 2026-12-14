# Single-GPU language model evaluation

**One NVIDIA L40S met both CRA targets at five concurrent agent sessions.** With Qwen3.6-35B-A3B AWQ and vLLM prefix caching, p95 time to first token was 1.46 s and the slowest session generated 33.06 tokens/s. At ten simultaneous starts p95 rose to 2.67 s. During sustained load at twenty sessions, even the fastest session fell short of 15 tokens/s.

[Three-page report](submission/report.pdf) · [Defense notes](submission/review.md) · [Submission archive](submission/CRA-Qwen35B-L40S.tar.xz) · [Presentation](presentation/CRA-Obhajoba.pptx) · [Preparation guide](presentation/Priprava-na-obhajobu.docx)

## Reproduce the submitted result without a GPU

On Linux or macOS, install Git and [mise](https://mise.jdx.dev/getting-started.html). Review [mise.toml](mise.toml) before trusting it. The first install downloads Python and uv.

```bash
git clone https://github.com/westfood/single-gpu-llm-eval.git
cd single-gpu-llm-eval
mise trust
mise install
mise run verify
```

Expect **37 input files, 744 archive checksums and M = 5**. Verification uses recorded requests, checks the report against the archive and recomputes capacity. The [CRA bundle](test-suites/assignment/bundle/) is included. No model download, API key or Ansible installation is needed.

Already have Python 3.12 or newer? Run `./eval verify assignment-35b` and `python3 -B scripts/check_submission.py` for the same checks offline.

### Recheck all 58 quality runs

Run `mise run replay` on Linux x86-64. The frozen scorer uses the supplied wheels in a temporary environment and checks 1,160 detector passes. With an existing Python 3.13 installation including venv, use `python3.13 -B scripts/check_submission.py --replay`.

## Run a new GPU evaluation

On an idle Linux x86-64 L40S host with CUDA, complete the mise setup above. For remote setup, follow the [Ansible guide](infra/README.md).

```bash
mise run prepare assignment-35b
mise run benchmark assignment-35b trial-01
```

Preparation downloads the model and locked dependencies. Allow several hours for measurement. Results go to `eval-outputs/assignment-35b/trial-01/`. To regenerate the tables without repeating inference, run `mise run report assignment-35b trial-01`.

## Runtime and commands

mise selects Python 3.13.7 and uv 0.8.22. uv manages separate Python 3.12.3 environments for vLLM and LiteLLM. The scorer uses Python 3.13.7. Run `mise tasks` to see all commands.

| Task | Command |
| --- | --- |
| Check runtime versions | `mise run runtime` |
| List evaluation suites | `mise run suites` |
| Run unit tests | `mise run test` |
| Try synthetic timings | `mise run demo` |
| Prepare and test the optional gateway | `mise run gateway:prepare` then `mise run gateway` |

## Guides and evidence

- [Detailed CRA reproduction guide in Czech](test-suites/assignment-35b/README.md) · [vLLM launch parameters](test-suites/assignment-35b/README.md#parametry-spuštění-vllm)
- [Suites and historical runs](test-suites/README.md) · [Original ZIP verification](test-suites/README.md#where-the-supplied-inputs-belong)
- [Gateway setup and checks](infra/gateway/README.md) · [Security results](submission/review.md#co-ověřil-test-litellm-gateway)
- [Published measurements](eval-outputs/) · [Earlier reports](reports/README.md) · [Assignment requirements](openspec/specs/inference-evaluation/deliverables.md)
