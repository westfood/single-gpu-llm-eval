# Single-GPU language model evaluation

A reproducible one-L40S experiment for chat, growing agent histories and offline quality scoring. The local OpenAI-compatible endpoint serves Qwen2.5-1.5B-Instruct at a fixed revision in BF16. The experiment compares four vLLM configurations with the same model, prompts, seeds and GPU budget.

## Measured result

The confirmed targets are p95 first-token latency ≤ 2.0 s and ≥ 15.0 output tok/s for every user. The untuned 1.5B baseline met both through 10 sessions. Prefix caching reached **M = 20** on the L40S. It produced 569.2 output tokens/s with p95 time to first token of 1.50 s. The slowest session generated 36.4 tokens/s. All 20 sessions recalled the hidden value, while 25 of the 120 responses reached the 400-token cap.

| At 20 sessions | p95 first token (s) | Aggregate output (tok/s) | Capped responses / 120 | Unloaded quality mean (%) |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 2.20 | 312.4 | 30 | 72.42 |
| Prefix caching | 1.50 | 569.2 | 25 | 72.02 |
| Eight sequences | 13.74 | 293.2 | 32 | 72.42 |
| 2,048-token prefill budget | 3.87 | 261.1 | 24 | 72.42 |

All three reference quality runs scored 72.42%. The complete scorer under continuous 20-session load scored **72.94%** and passed the overall and individual-suite thresholds. All seven saved evaluations replayed against the frozen scorer. The loaded run sustained 20 offered sessions for 99.8% of its scoring window.

Across the configurations that passed unloaded quality, five sessions was the highest tested level where every reply finished below the cap and every session passed final recall. The smaller prefill budget reached that level with p95 first-token latency of 1.40 s and a slowest-session rate of 58.7 tok/s. The one-user chat result uses the provisional Czech subset described below.

## Run on the GPU host

The target is Linux x86-64 with an NVIDIA L40S, a CUDA 12.8-compatible driver and Python 3.12. All files and processes belong to the invoking user. Put the **extracted private bundle** under `~/llm-eval/private/bundle/` and the repository under `~/llm-eval/src/`. The bundle directory should directly contain its checksum manifest, data, wheels, scorer and scenario builder. Use `EVAL_ROOT` to choose another working directory.

```bash
cd ~/llm-eval/src
bash scripts/setup.sh
python3 scripts/experiment.py --out ~/llm-eval/runs/evaluation
```

Setup downloads the pinned serving dependencies, Python for the scorer and model weights. The supplied scorer installs offline from its own wheels. All inference, scoring and request generation run locally. The API listens on loopback port 8141. Set `EVAL_PORT` to use another loopback port. To launch a server separately for inspection, run `scripts/serve.sh baseline` and stop it before using the experiment driver.

The driver measures chat and 1, 5, 10 and 20 six-step agent sessions for each configuration. It runs the unmodified scorer in full three times on the reference and once per tuning change. It selects a quality-eligible profile for a final scoring run with 20 continuously offered agent sessions. Allow the full experiment to finish before generating the report. An interrupted run resumes using the same output directory. Incomplete workload directories are preserved with a `.partial` suffix. After an abrupt termination, check for a surviving service before restarting.

| Profile | Difference from baseline |
| --- | --- |
| baseline | 32 sequences, 8,192 scheduled tokens, prefix caching disabled, 32,768 context limit, 88% GPU memory budget |
| prefix | Enable prefix caching |
| slots8 | Reduce the simultaneous sequence limit to eight |
| prefill2k | Reduce the per-iteration scheduling budget to 2,048 tokens with chunked prefill enabled |

The sample tool call checks its name and argument. For the follow-up, the client requests JSON-object mode and checks the returned keys and status. Agent traffic uses the supplied seeded log generator. It delivers each generated observation as instructed by the fixture, disables extra tool calls during those six scripted turns, and checks final recall. Each performance run uses its own vLLM cache salt. Sessions within one run can share common prefixes and reuse their own histories. Earlier concurrency levels cannot warm the next level. The separate tool-call sample and BFCL quality set exercise actual function calls.

For an official chat fixture use `--chat /path/to/chat.jsonl`, one object with a `prompt` string per line. Without it, the driver uses the five longest prompts from the supplied Czech set as a **provisional proxy**.

## Review the live service

The reviewed configuration is `prefix`. On the GPU host, `curl -fsS http://127.0.0.1:8141/v1/models` lists the served model as `local-model`. The review instance runs in the assigned user account and keeps its PID in `~/llm-eval/runtime/demo.pid`. Stop that instance before repeating the benchmark.

## Inspect and reproduce the results

`requests.jsonl` contains per-request wall and monotonic timing-derived durations, session and step IDs, actual API token usage, terminal status and final recall. Continuous usage gives the number of generated tokens already present at the first timed content or tool-argument event. Queue time counts toward first-token latency. Per-session generation speed uses tokens and time after that first event. `length` means the output hit the 400-token cap. It is counted explicitly even when the history continued. `sessions.jsonl` contains offered session boundaries. `resources.jsonl` contains one-second GPU, KV-cache and scheduler samples. Quality results retain item-level outputs and errors in the private run directory.

```bash
python3 scripts/results.py ~/llm-eval/runs/evaluation ~/llm-eval/delivery
```

Run `python3 scripts/capacity.py RUN` to apply the confirmed targets. `highest_capacity` gives M for the selected profile, including workload, recall and quality checks. `highest_passing` additionally requires every reply to finish uncapped. The default profile is the one tested under continuous scorer load. Use `--profile baseline` for the untuned reference.

The results command independently recomputes tables from the raw evidence and writes `recomputed.json` and a three-page print layout in `report.html`. Print the HTML to A4 PDF with browser headers and footers disabled and save it alongside the HTML as `report.pdf`. If Chromium is installed locally, `scripts/print-report.sh ~/llm-eval/delivery` performs this step.

```bash
python3 scripts/package.py . ~/llm-eval/runs/evaluation ~/llm-eval/private/bundle \
  ~/llm-eval/delivery ~/llm-eval/delivery/single-gpu-evaluation.tar.gz
```

The archive contains the committed source, configuration, library versions and licenses, model provenance, scenarios, raw measurements, original full scorer outputs, and report. On extraction, run `sha256sum -c SHA256SUMS`, then `python3 source/scripts/results.py measurements regenerated` and compare the two recomputed JSON files. To independently re-score the saved responses without inference, use the bundle environment: `BUNDLE/.venv/bin/python source/scripts/replay.py BUNDLE measurements/quality/*.json`. The archive and private inputs stay outside Git.

[Larger-model comparison plan](openspec/changes/refine-evaluation-protocol/larger-model-comparison.md) · [Acceptance criteria](openspec/changes/refine-evaluation-protocol/specs/inference-evaluation/spec.md) · [Experiment design](openspec/changes/refine-evaluation-protocol/design.md) · [Delivery checklist](openspec/changes/refine-evaluation-protocol/tasks.md)
