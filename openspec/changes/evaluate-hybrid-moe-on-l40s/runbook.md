# Run the Qwen selection on the provisioned L40S

The existing supervisor finishes the 14B reference, then holds the exclusive GPU lease while the queue runs 35B thinking, 27B INT4, 27B FP8, 30B thinking, and the Qwen4 GGUF in off and low modes. Results are private until collected and reviewed.

Install the runner on the provisioned host from the repository root. The assignment bundle, provisioned vLLM environments, pinned llama.cpp binary and existing hybrid and frontier references must be available. Install when the reasoning queue lock is free.

```sh
ssh cra-gpu-eval 'mkdir -p ~/llm-eval/reasoning-comparison/scripts'
rsync -a --include='*.py' --include='serve.sh' --exclude='*' scripts/ cra-gpu-eval:llm-eval/reasoning-comparison/scripts/
scp scripts/qwen_reasoning_queue.sh cra-gpu-eval:llm-eval/reasoning-comparison/
```

The supervisor invokes the installed queue after the reference finishes. To replay later, run the following on the host. A completed screening arm is skipped. Read the queue ledger and each arm’s logs to diagnose an incomplete run.

```sh
work=$HOME/llm-eval/reasoning-comparison
supervisor=$HOME/llm-eval/frontier/scripts/frontier_service.sh
bash "$supervisor" bash "$work/qwen_reasoning_queue.sh"
```

Each screening arm records the launch, ticket exchange, official quality and 20 customer replies. It measures three bursts at each combination of 1/5 sessions and 1,536/16,000 opening tokens. vLLM isolates bursts with a fresh cache salt. llama.cpp erases its slots between bursts. Qwen4 uses a shared staging of the pinned GGUF for its two modes and records file placement.

Generate the blind packet after collecting all client replies. Give the reviewer only `blind.json` until grades are recorded. For the strongest smaller finalist, run `capacity`. Repeat it for a competitive 27B if 30B advances. Add `--fp8-kv --tiers 16000` only when evidence identifies that tier as cache-limited. Run `assignment` on the selected model and cache precision. The commands below illustrate the 27B INT4 deployment. For the historical 35B direct-answer candidate, pass `35b-awq-off` to the finalist runner. Include its saved customer replies from `qwen-followup/runs/batch-8192` alongside the six new deployments in the blind review when comparing against the incumbent.

```sh
python3 "$work/scripts/czech_review.py" "$work/runs" "$HOME/llm-eval/czech-comparison/scenarios/czech-client.jsonl" "$work/blind" --models 35b-awq-thinking 27b-awq-low 27b-fp8-low 30b-awq-thinking qwen4-off qwen4-low
bash "$supervisor" python3 "$work/scripts/qwen_finalist.py" capacity 27b-awq-low
bash "$supervisor" python3 "$work/scripts/qwen_finalist.py" assignment 27b-awq-low
```

Compute the context table from raw streams with `python3 scripts/hybrid_report.py REASONING_COMPARISON OUTPUT BASELINE_REFERENCE_DIRECTORY`. The selection report uses each finalist’s own unloaded scores for the precision comparison and the historical assignment reference for cross-deployment comparisons. The assignment stage records the three tuning changes, selected profile, natural and controlled Czech chat, linked tool-result histories at 1/5/10/20, loaded quality, and scorer overlap under `assignment/<deployment>/`. The [checklist](tasks.md) covers the report, VRAM reconciliation and hand-in.

## Produce and check the selected assignment report

The assignment runner renders tables under `assignment/<deployment>/report/` after the selected launch finishes loaded scoring. For the hand-in, collect the run, review the trade-offs against the raw data, and save four paragraphs in a JSON object with the keys `model_choice`, `vram`, `bottleneck` and `scale`. Include the rejected alternative, target-context budget, first failing load, path to 20 and design for 100. Use the same reviewed file to regenerate the archive. From a clean source checkout, with `run` and `notes` pointing to the collected directory and reviewed JSON:

```sh
python3 scripts/finalist_delivery.py "$run" "$run/report" --notes "$notes"
bash scripts/print-report.sh "$run/report"
python3 scripts/package.py . "$run" test-suites/assignment/bundle "$run/report" "$run/hand-in.tar.gz"
check=$(mktemp -d)
tar -xzf "$run/hand-in.tar.gz" -C "$check"
(cd "$check" && shasum -a 256 -c SHA256SUMS)
python3 "$check/source/scripts/finalist_delivery.py" "$check/measurements" "$check/replay" --notes "$check/report-notes.json"
diff "$check/recomputed.json" "$check/replay/recomputed.json"
diff "$check/deployment.json" "$check/replay/deployment.json"
diff "$check/report.html" "$check/replay/report.html"
```

The [14B reference](../../../eval-outputs/published/assignment/qwen-14b-fp8-reference/) includes the completed concurrent score and standalone timings. Replay its archived inputs to regenerate the two-page reference report.

# Running the 35B comparison

The runner uses the existing evaluation installation, the private assignment bundle, one L40S, and the same three assignment reference scorer files as the dense comparison. The review endpoint and the dense sweep already share an exclusive GPU supervisor. Run one deployment at a time in its assigned slot. The commands below assume the repository scripts have been copied to `$HOME/llm-eval/hybrid/scripts` on that host.

## Checkpoint and serving settings

Stage the pinned public checkpoint with `python3 scripts/hybrid_weights.py weights` from the hybrid directory. The process verifies every object and keeps the tensor files available in sealed anonymous memory on the host. Keep it alive until both cache arms have finished. The serving worker loads the model on the GPU. A complete copy of the same pinned checkpoint on ordinary storage can also be used at `weights/` with its verified provenance manifest.

The hybrid runs use vLLM 0.19.1, the checkpoint's native chat template, text-only serving, the Qwen3 Coder tool parser, and the native direct-answer setting. The two arms share BF16 activations, the four-bit expert weights, prefix caching, a 32,768-token window, 32 sequence slots and an 8,192-token scheduling budget. `35b-bf16kv` names the BF16 **attention cache**. `35b-fp8` requests E4M3 attention cache and calculated KV scales. On the measured vLLM 0.19.1 deployment, the engine disabled scale calculation for the recurrent model and used the default scale of 1.0. The per-arm server log records the effective launch flags and kernel selection.

## Measurements

Inside an exclusive GPU slot, set `EVAL_PORT` to the loopback port assigned to that job. Run each command from the hybrid directory.

```sh
python3 -u scripts/hybrid_compare.py 35b-bf16kv capacity
python3 -u scripts/hybrid_compare.py 35b-fp8 capacity
python3 -u scripts/hybrid_compare.py 35b-bf16kv quality
python3 -u scripts/hybrid_compare.py 35b-fp8 quality
```

The first call in each six-step task starts with the advertised number of formatted input tokens. Subsequent requests retain the conversation, including generated calls and tool results. The derived report displays the starting allowance. The request files record actual usage on every subsequent turn. The service reserves 400 output tokens at each request.

The three specified tiers are 8,192, 16,000 and 26,000. Either phase passing at 20 agents advances the next tier. A missed joint target also triggers lower-concurrency trials at the same tier. Supplemental 4,096, 2,048 and 1,024-token trials look for a usable smaller starting window after a missed joint target at 8,192. When two smaller measured tiers bracket the joint timing boundary, the quality stage tests additional points at 256-token resolution before selecting its loaded scoring tiers. Each repeat gets a new cache salt. Every slot receives a distinct archive and the same task seed across matched arms.

`scripts/hybrid_finish.sh` picks up the dense deployment and settings from the completed dense evaluation, replays the same trials and fills in unfinished arms. It uses the existing supervisor to restore the review endpoint. From the local checkout, collect and recompute the report with `scripts/hybrid_collect.sh "$EVAL_SSH_HOST" "$EVAL_SSH_PORT"`. The review files are `delivery/hybrid/comparison.md` and `delivery/hybrid/comparison.json`. Raw replies, task checks, GPU samples, launch logs and official scorer output are retained under `runs/hybrid/runs/`.

## Supplemental reasoning-budget test

Use the Qwen3.6-35B AWQ checkpoint, BF16 KV, prefix caching and vLLM 0.19.1. Install the current `load.py`, `frontier_workload.py`, `serve.sh`, `reasoning_budget.py`, `reasoning_budget_service.py` and `reasoning_budget_run.sh` under `~/llm-eval/reasoning-budget/scripts/` on the provisioned host. Run `bash ~/llm-eval/reasoning-budget/scripts/reasoning_budget_run.sh` when the review endpoint is idle. The wrapper acquires the existing exclusive GPU lease and restores the endpoint afterward.

The first two requests check the generated closing-token position at 16 and 64 thinking tokens. The three matched settings use a total allowance of 2,048 tokens with thinking off, capped at 256, or capped at 1,024. Score 20 customer cases and five six-step jobs per setting at one and five active users. The one-user capability probe uses four fixed customer IDs (01, 04, 16, 19) and one job with 8,192 total tokens and unrestricted thinking. All arms use seed 42, temperature zero, identical opening histories and distinct cache salts for independent customers and job batches. Input lengths can differ slightly across thinking templates. A reasoning-first chunk does not count as a visible answer or a tool argument.

Copy the run to an ignored local directory. Run `python3 scripts/reasoning_budget_report.py RUN --cases scenarios/czech-client.jsonl --blind-packet PACKET.json`. Score distinct replies once per case using the existing facts/action/Czech rubric. Store the three ordered grades by packet reply ID and run `python3 scripts/reasoning_budget_report.py RUN --grades GRADES.json` to compute readiness, caps, p95 latencies and completed jobs. The published assignment scores continue to use the supplied scorer's own limits.
