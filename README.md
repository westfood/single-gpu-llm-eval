# Single-GPU language model evaluation

## First run on a GPU server

Start on your **laptop** with Git, curl and OpenSSH. You need a regular SSH account on the GPU server and your public key authorized for that account. The [first-time setup guide](infra/README.md) includes an SSH config example, the server prerequisites and instructions for retrieving reports.

```bash
git clone --branch main https://github.com/westfood/single-gpu-llm-eval.git
cd single-gpu-llm-eval
```

On a new laptop, install mise once. If it is already installed, continue with `mise trust`. [mise installation guide](https://mise.jdx.dev/getting-started.html)

```bash
curl -fsSL https://mise.run | sh
export PATH="$HOME/.local/bin:$PATH"
```

Read `mise.toml`, then install the project tools and create your private inventory:

```bash
mise trust
mise install
mkdir -p private
cp infra/inventory.example.ini private/hosts.ini
```

Set the host under `[gpu]` in `private/hosts.ini` to your SSH alias. From the same laptop, run:

```bash
./infra/provision preflight
./infra/provision prepare
```

The wrapper uses the mise-managed Ansible on your laptop. It prepares the two suites in your account on the server without sudo. When the GPU is idle, run the assignment from your laptop with `ssh gpu-eval 'cd ~/single-gpu-llm-eval && ./eval run assignment baseline-01'`, substituting your SSH alias. [35B run and report download](infra/README.md#4-run-from-your-laptop-or-over-ssh)

## Evaluation results

**We favor Qwen3.6-35B-A3B with four-bit expert weights and a BF16 KV cache for Czech agent work.** Choose the deployment for correct, usable Czech replies, completed tasks and responsiveness at one and five active sessions. These are planning scenarios. How often real traffic reaches each level is unknown. Test all four required loads and accept a lower measured capacity when it buys better answers. The 35B scored 48/50 on the unloaded Czech suite and 95.53% across all five suites. Qwen4 with reasoning off scored 50/50 and 94.30% respectively. In a shuffled review of 20 historical customer replies per deployment, 7 were ready to send for Qwen3.6 thinking off and 5 each for Qwen4 off and low. The new comparison measures the reasoning-enabled candidates on the same L40S. [Case review](reports/qwen-35b-test-suite.md#supplemental-blind-review-of-60-saved-czech-replies) · [Evaluation proposal and queue](openspec/changes/evaluate-hybrid-moe-on-l40s/proposal.md)

At 16,000 input tokens per independent history, the 35B delivered first output at 1.07 s p95 with one agent. With five it finished 15/15 jobs, but simultaneous fresh histories took 4.82 s p95, above the 2 s target. Follow-ups took 0.38 s. At the 20-agent stress point, 1,536 starting tokens per agent was the largest tested tier passing both timing targets on cold starts and follow-ups as well as loaded quality scoring. This is a workload-specific result. The supplied assignment replay has a separate capacity verdict below. [Context and concurrency measurements](eval-outputs/published/czech-agents/comparison.md)

**For one-user Czech chat, the matched comparison favors Qwen2.5-14B AWQ over the submitted 1.5B BF16.** On five identical prompts their p95 times to first output were 0.215 s and 0.226 s respectively. On the separate 50-case Czech quality suite they scored 96% and 50%. The 1.5B submission prioritized KV-cache headroom. [Chat timings and quality measurements](reports/model-comparison.json)

**The December 7 assignment used Qwen2.5-1.5B-Instruct.** It served 20 agents on the supplied replay. The 35B follow-up tested independent Czech histories and tool calls. The three-page report explains which workload supports each result. [Assignment report](reports/report.pdf) · [Requirements and evidence](openspec/specs/inference-evaluation/deliverables.md) · [All reports and visual guides](reports/README.md)

## Reproduce an evaluation

| Location | Contents |
| --- | --- |
| [Test suites](test-suites/) | Assignment inputs and scorer, 35B Czech-agent workload, setup and run instructions |
| [Evaluation outputs](eval-outputs/) | Published results by suite and the directory layout for new raw measurements and reports |
| [Ansible playbook](infra/provision.yml) | Provision a fresh GPU host from a pinned Git revision |

Run `./eval list` to discover suites and `./eval verify assignment` to verify the original bundle offline. On an idle GPU host, `./eval prepare assignment` installs the runtime and `./eval run assignment baseline-01` measures and reports into `eval-outputs/assignment/baseline-01/`. [35B workflow and reference runs](test-suites/README.md#execute-and-review)

## Submitted 1.5B result

The confirmed targets are p95 first-token latency ≤ 2.0 s and ≥ 15.0 output tok/s for every user. The untuned 1.5B baseline met both through 10 sessions. Prefix caching reached **M = 20** on the L40S. It produced 569.2 output tokens/s with p95 time to first token of 1.50 s. The slowest session generated 36.4 tokens/s. All 20 sessions recalled the hidden value, while 25 of the 120 responses reached the 400-token cap.

| At 20 sessions | p95 first token (s) | Aggregate output (tok/s) | Capped responses / 120 | Unloaded quality mean (%) |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 2.20 | 312.4 | 30 | 72.42 |
| Prefix caching | 1.50 | 569.2 | 25 | 72.02 |
| Eight sequences | 13.74 | 293.2 | 32 | 72.42 |
| 2,048-token prefill budget | 3.87 | 261.1 | 24 | 72.42 |

All three reference quality runs scored 72.42%. The complete scorer under continuous 20-session load scored **72.94%** and passed the overall and individual-suite thresholds. All seven saved evaluations replayed against the frozen scorer. The loaded run sustained 20 offered sessions for 99.8% of its scoring window.

Across the configurations that passed unloaded quality, five sessions was the highest tested level where every reply finished below the cap and every session passed final recall. The smaller prefill budget reached that level with p95 first-token latency of 1.40 s and a slowest-session rate of 58.7 tok/s. The selected one-user chat results use the supplied Czech questions and disclose actual reply lengths.

## Original hand-in commands for the submitted 1.5B experiment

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

On the single L40S, the largest input tier passing all checks in three repetitions was as follows. Add 400 tokens to each value for the tested total context window.

| Simultaneous users | Qwen2.5 1.5B BF16, vLLM | Qwen2.5 14B W4A8, TensorRT-LLM |
| ---: | ---: | ---: |
| 1 | 32,368* | 7,792 |
| 5 | 15,984 | 1,648 |
| 10 | 7,792 | 1,648 |
| 20 | 3,696* | 624 |

\* At one and twenty users, the 1.5B model missed exact retrieval in some 624- and 1,648-input-token requests. The starred tiers passed independently. The entire range from the smallest tier did not qualify. These figures describe simultaneous fresh inputs on a warm engine. Reusable history in the six-turn agent workload has a different prefill cost.

### Measure context capacity and typical request lengths

The submitted 1.5B configuration uses a configured 32,768-token window shared by input and output. In separate single-user tests on this L40S, Qwen3.5-4B admitted 250,000 input tokens natively and 1,000,000 with positional scaling. The smaller points below represent workload demand within a window. A 4,096-token chat benchmark carries no implication that users need a 4,096-token service limit.

Use the length of one complete request, including system instructions, history and tool output. In Azure’s 2023 conversation trace, 4,096 input tokens covered 97.9% of 19,366 requests. In the supplied 20-agent replay, the median was 15,403, p95 was 25,800 and the largest was 26,079. TraceLab’s coding agents carried median reused prefixes of 116k–126k tokens per step. These workloads motivate distinct tiers for conversation, the supplied agents and agents with substantial history. [Azure dataset](https://github.com/Azure/AzurePublicDataset/blob/master/AzureLLMInferenceDataset2023.md) · [TraceLab study](https://arxiv.org/html/2606.30560v1)

On one L40S, Qwen3.5-4B returned all three buried Czech reference codes for every tested input from 1,024 through 131,072 tokens. Median first output took 0.20 s at 4,096, 1.38 s at 24,576, 1.87 s at 32,000, 4.60 s at 65,536 and 12.39 s at 131,072. Qwen2.5-1.5B retrieved all three codes in 3/3 prompts at 25,800, in 2/3 at 26,080 and in 0/3 at 32,000. Each prompt had a separate 400-token reply allowance.

```bash
python scripts/long_context.py --url http://127.0.0.1:8141/v1 --tokenizer ~/llm-eval/runtime/weights \
  --deployment review --profile review --warmup --repetitions 3 --output ~/llm-eval/runs/context-review
```

Use the serving environment’s Python. The `review` profile tests 1,024, 4,096, 8,192, 16,384, 24,576 and 32,000 input tokens. The `review-tail` follow-up tests the supplied agent replay’s p95 and upper end. The `native` profile adds 65,536 and 131,072 to the review profile for a deployment with a sufficiently large window. Each profile uses one user. Cached multi-turn and concurrent fresh-input timings are reported separately above.

### Test 250,000 and 1,000,000 input tokens

Use `scripts/long_context.py` to test the absolute size of one request. It sends a fully formatted prompt as token IDs to the serving engine, reserves a separate reply allowance, and records the server’s input count. Three independently chosen codes at 10%, 50%, and 90% of the input test retrieval. Each requested size runs even if a smaller tier exceeds the interactive latency target or receives an HTTP rejection.

```bash
~/llm-eval/runtime/serving/bin/python scripts/long_context.py --url http://127.0.0.1:8141/v1 \
  --deployment review --tokenizer ~/llm-eval/runtime/weights \
  --input-tokens 4096 250000 1000000 --reserve 400 --output ~/llm-eval/runs/long-context-review
```

Record the checkpoint revision, engine version, positional scaling and actual launch window alongside each probe. A one-million-input test with a 400-token reply allowance needs a total window of at least 1,000,400 tokens. The saved output distinguishes exact input acceptance, generated text, ordered retrieval and client-visible time to first output.

On one L40S, Qwen3.5-4B in BF16 processed **250,000 input tokens** in its native configuration and **1,000,000 input tokens** with 4× YaRN. Server-reported usage matched both full inputs. It returned all three codes in order at both lengths. First output took **34.74 seconds** and **424.35 seconds** respectively. Each result is one single-user retrieval probe with 400 output tokens allowed and 30 actually generated. The 32,768-window Qwen2.5-1.5B review service rejected both long prompts with HTTP 400. [Qwen3.5-4B long-context configuration](https://huggingface.co/Qwen/Qwen3.5-4B/blob/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/README.md)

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

[Larger-model comparison plan](openspec/changes/refine-evaluation-protocol/larger-model-comparison.md) · [Acceptance criteria](openspec/changes/refine-evaluation-protocol/specs/inference-evaluation/spec.md) · [Experiment design](openspec/changes/refine-evaluation-protocol/design.md) · [Delivery checklist](openspec/changes/refine-evaluation-protocol/tasks.md)
