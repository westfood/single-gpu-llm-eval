# Reproducing the original 1.5B hand-in

The target is Linux x86-64 with an NVIDIA L40S, a CUDA 12.8-compatible driver and Python 3.12. All files and processes belong to the invoking user. For the original directory layout, copy `test-suites/assignment/bundle/` to `~/llm-eval/private/bundle/` and the repository under `~/llm-eval/src/`. The bundle directory should directly contain its checksum manifest, data, wheels, scorer and scenario builder. Use `EVAL_ROOT` to choose another working directory.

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

Profile A on the selected prefix configuration uses unchanged items from the supplied Czech dataset. The report gives four separate one-user runs: five prose/list prompts, twenty arithmetic prompts, ten adjacent pairs of those arithmetic prompts, and the same pairs with generation fixed to 200 tokens. Only the last run sets a minimum output length. The earlier five-longest-prompt result is retained as a historical tuning reference. For a separately designated chat fixture, use `--chat /path/to/chat.jsonl`.

To reproduce the selected workloads on an otherwise idle prefix endpoint, use `python3 scripts/profile_a.py BUNDLE/data/cs_50.jsonl INPUTS`, then `python3 scripts/load.py --chat INPUTS/prose.jsonl --sessions 1 --profile prefix --out RUN/profile-a-prose`. Repeat with the single and paired fixtures in fresh directories. For the controlled run reuse the paired fixture, add `--fixed-chat-tokens 200` and write to `RUN/profile-a-200`. The normal experiment driver performs these runs automatically on a fresh evaluation without a separate chat file.

## Inspect the 1.5B assignment service

After setup, run `bash scripts/serve.sh prefix` on an idle GPU host. From a second shell, `curl -fsS http://127.0.0.1:8141/v1/models` lists the served model as `local-model` on the default port. Stop the foreground server before starting the experiment driver.

## Inspect and reproduce the results

`requests.jsonl` contains per-request wall and monotonic timing-derived durations, session and step IDs, actual API token usage, terminal status and final recall. Continuous usage gives the number of generated tokens already present at the first timed content or tool-argument event. Queue time counts toward first-token latency. Per-session generation speed uses tokens and time after that first event. `length` means the output hit the 400-token cap. It is counted explicitly even when the history continued. `sessions.jsonl` contains offered session boundaries. `resources.jsonl` contains one-second GPU, KV-cache and scheduler samples. Quality results retain item-level outputs and errors in the private run directory.

```bash
python3 scripts/results.py ~/llm-eval/runs/evaluation ~/llm-eval/delivery
```

Run `python3 scripts/capacity.py RUN` to apply the confirmed targets. `highest_capacity` gives M for the selected profile, including workload, recall and quality checks. `highest_passing` additionally requires every reply to finish uncapped. The default profile is the one tested under continuous scorer load. Use `--profile baseline` for the untuned reference.

### Track per-user context budgets

The regular workload summary records each session’s peak serialized input, peak input plus generated output, and peak input plus requested reply allowance when available. The context sweep measures which budgets meet the service targets.

With the target endpoint running, use its local tokenizer and a separate output directory per deployment. The sweep sends fresh Czech service logs to 1, 5, 10 and 20 simultaneous users. It tests total context tiers from 1,024 to 32,768 tokens in three repetitions, with 400 tokens reserved for the reply. Input includes any system text, history and chat-template tokens.

```bash
~/llm-eval/runtime/serving/bin/python scripts/context_capacity.py run \
  --deployment "Qwen 1.5B BF16 prefix" --tokenizer ~/llm-eval/runtime/weights \
  --model-window 32768 --out ~/llm-eval/runs/context-prefix
python3 scripts/context_capacity.py report --out ~/llm-eval/runs/context-prefix
```

The Markdown and JSON reports show timing-only input budgets, exact-retrieval outcomes and individually verified tiers. The conservative budget stops at the first missing or failing tier. Higher tiers can still pass retrieval independently. A timing or request failure ends escalation at that concurrency. The original six-turn workload measures growing, reusable conversation histories separately. Use `--tiers`, `--users`, and `--reply-reserve` to test another allocation.

### Measure context capacity and typical request lengths

```bash
python scripts/long_context.py --url http://127.0.0.1:8141/v1 --tokenizer ~/llm-eval/runtime/weights \
  --deployment review --profile review --warmup --repetitions 3 --output ~/llm-eval/runs/context-review
```

Use the serving environment’s Python. The `review` profile tests 1,024, 4,096, 8,192, 16,384, 24,576 and 32,000 input tokens. The `review-tail` follow-up tests the supplied agent replay’s p95 and upper end. The `native` profile adds 65,536 and 131,072 to the review profile for a deployment with a sufficiently large window. Each profile uses one user.

### Test 250,000 and 1,000,000 input tokens

Use `scripts/long_context.py` to test the absolute size of one request. It sends a fully formatted prompt as token IDs to the serving engine, reserves a separate reply allowance, and records the server’s input count. Three independently chosen codes at 10%, 50%, and 90% of the input test retrieval. Each requested size runs even if a smaller tier exceeds the interactive latency target or receives an HTTP rejection.

```bash
~/llm-eval/runtime/serving/bin/python scripts/long_context.py --url http://127.0.0.1:8141/v1 \
  --deployment review --tokenizer ~/llm-eval/runtime/weights \
  --input-tokens 4096 250000 1000000 --reserve 400 --output ~/llm-eval/runs/long-context-review
```

Record the checkpoint revision, engine version, positional scaling and actual launch window alongside each probe. A one-million-input test with a 400-token reply allowance needs a total window of at least 1,000,400 tokens. The saved output distinguishes exact input acceptance, generated text, ordered retrieval and client-visible time to first output.

## Package and validate the submission

For the December 7 hand-in, the results command independently recomputes tables from the raw evidence and writes `recomputed.json` and a three-page print layout in `report.html`. Print the HTML to A4 PDF with browser headers and footers disabled and save it alongside the HTML as `report.pdf`. If Chromium is installed locally, `scripts/print-report.sh ~/llm-eval/delivery` performs this step.

```bash
python3 scripts/package.py . ~/llm-eval/runs/evaluation ~/llm-eval/private/bundle \
  ~/llm-eval/delivery ~/llm-eval/delivery/single-gpu-hand-in.tar.gz
```

The final validated hand-in is `delivery/single-gpu-hand-in.tar.gz`. It includes the source revision, file hashes, raw measurements, recomputed evidence and the matched checkpoint comparison using the supplied scenarios. On fresh extraction, run `python3 -B source/scripts/validate_delivery.py .` to verify the manifest and reproduce the report. Run `python3 source/scripts/results.py measurements regenerated` and compare the regenerated JSON, HTML and defense notes with the packaged copies. For the official item-level scores, run `BUNDLE/.venv/bin/python source/scripts/replay.py BUNDLE measurements/quality/*.json`. Install the original bundle from its supplied wheels.

To reproduce the tool-role check, start the selected prefix configuration, run the supplied tool-call smoke once, then run the following command separately for N = 1, 5, 10 and 20 with a fresh output directory each time.

```bash
python3 scripts/load.py --profile prefix --sessions "$N" --tool-results --out "tool-agent-$N"
```

For the assignment hand-in, the original scenario generator and tool request live under `scenarios/` at the archive root. The custom client-writing fixture is distributed separately with the research materials.

The controlled tool-call envelopes replay the supplied log bodies as linked tool results. The model generates the six measured replies. Actual model-generated tool selection is checked in the separate smoke test. The full concurrent quality benchmark uses the original fixture encoding.

Build the email hand-in with `python3 scripts/package.py . RUN BUNDLE DELIVERY NEW_ARCHIVE` from the committed source. Add `--working-tree` to capture local edits if needed. Verify it from a fresh extraction with `python3 -B source/scripts/validate_delivery.py . --bundle BUNDLE`. Use `--supplements` only for a separate research archive that also contains the custom client-writing and context tests. Local run archives and correspondence stay outside Git. The original test bundle is tracked under `test-suites/assignment/bundle/`.

[Larger-model comparison plan](../../openspec/changes/refine-evaluation-protocol/larger-model-comparison.md) · [Acceptance criteria](../../openspec/changes/refine-evaluation-protocol/specs/inference-evaluation/spec.md) · [Experiment design](../../openspec/changes/refine-evaluation-protocol/design.md) · [Delivery checklist](../../openspec/changes/refine-evaluation-protocol/tasks.md)
