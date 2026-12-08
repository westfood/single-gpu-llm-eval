# How to reproduce the five-model L40S comparison

## Inputs and serving

Each checkpoint served the same local OpenAI-compatible API on one NVIDIA L40S. The full scorer ran once per checkpoint with a single worker, temperature 0, seed 42 and all 320 supplied cases. Each checkpoint used its own tokenizer and tool-call parser. The stock Meta Llama 3.1 8B Instruct weights came from the NousResearch distribution. Both Llamas used the same vLLM 3.1 JSON tool template. The inference settings were 32,768 tokens of context, an 88% GPU memory budget, BF16 activations and KV where supported by the model's kernels, prefix caching, 32 sequence slots and an 8,192-token scheduling budget. Mistral's compressed-tensors FP8 checkpoint also quantizes linear-layer activations. Original engine flags and model revisions are recorded in each run's server log and provenance file.

Qwen and both Llamas ran on vLLM 0.10.2. Gemma and Mistral ran on vLLM 0.19.1 in a separate environment. An earlier diagnostic on Mistral identified incompatible streaming tool parsing in vLLM 0.10.2. Its outputs are excluded from all tables. Qwen's primary measurements in this comparison were collected afresh with prefix caching enabled. The older Qwen precision-control results were measured with caching disabled.

Each checkpoint received the two-turn tool example first. The harness then measured the six-step agent scenario once at one and five concurrent sessions, with separate cache salts per workload. The service counts queueing in time to first generated output. Session decode speed is the sum of tokens after the first timed event divided by the summed time spent generating those tokens for that user. The reported rate is the slowest user's rate. First-token percentiles cover completed requests that produced an output. Errors and missing final recall are shown separately. The one-agent p95 is the slowest of just six requests. Background checkpoint staging and dependency installation overlapped early runs. Timing estimates represent these deployments, including engine, parser and tokenizer differences.

The extra 20 support prompts are synthetic Czech cases, separate from the official scorer. Each received the same user prompt, temperature 0, seed 42 and 400-output-token limit. There was no additional instruction to suppress multiple drafts. The blind packet shuffles model order separately for each case. The AI reviewer saw the full prompt, the case-specific criterion and the five unedited answers, then assigned 0–2 points for fidelity to the source facts, requested action and format, and Czech language quality. All 100 grades and notes were recorded before revealing the key. A maximum on all three dimensions counts as ready to send. A cutoff, an extra draft, an unsupported promise, or language needing edits can affect that judgment. These ratings come from one AI reviewer and 20 cases.

## Replay the archive

From the extracted archive root, use Python 3 to recompute the comparison JSON and compare it with the supplied result. The original, separately supplied offline evaluation bundle is needed to independently re-score the saved model outputs.

```bash
sha256sum -c SHA256SUMS
python3 scripts/czech_results.py runs review > recomputed.json
cmp recomputed.json report/results.json
BUNDLE=../private/bundle
"$BUNDLE/.venv/bin/python" scripts/replay.py "$BUNDLE" runs/*/score.json
```

To collect new GPU runs on a host with the original user-space serving and scorer environments, copy the packaged scripts and scenarios to ~/llm-eval/czech-comparison. Stage the published revisions with scripts/czech_models.py and the existing Qwen downloader. Use the original serving environment for Qwen and the two Llamas. For Gemma and Mistral, create the additional environment at ~/llm-eval/czech-comparison/gemma-env from the package list in environment/gemma-packages.txt. With the GPU free, run each checkpoint sequentially in a fresh output directory. Set GEMMA_WEIGHTS to the staged Gemma checkpoint directory for that run.

```bash
cd ~/llm-eval/czech-comparison
python3 scripts/czech_models.py models ctu llama mistral gemma
python3 scripts/comparison_weights.py ../comparison/models 14b-awq
export EVAL_PORT=8142 GEMMA_WEIGHTS="$PWD/models/gemma"
for model in qwen ctu llama gemma mistral; do
  python3 -u scripts/czech_comparison.py "$model"
done
python3 scripts/czech_review.py runs scenarios/czech-client.jsonl review
```

The Llama template is examples/tool_chat_template_llama3.1_json.jinja from vLLM revision 01efc7ef781391e744ed08c3292817a773d654e6. Its SHA-256 is 8aedd05f7ab549b897b929c89da9b62e537f4f4197f33736e9d2f10fea53b1bf. Weights and Python environments are excluded from the archive.
