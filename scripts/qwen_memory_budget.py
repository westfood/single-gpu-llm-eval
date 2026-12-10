"""Reconcile the matched vLLM launches using startup counters and five-user samples."""
import argparse
import hashlib
import json
import re
from pathlib import Path


def capture(text, pattern):
    values = set(re.findall(pattern, text))
    if len(values) != 1:
        raise ValueError(f"Expected one distinct value for {pattern}, found {values}")
    return values.pop()


def budget(run):
    model = json.loads((run / "model-config.json").read_text())
    text = model.get("text_config", model)
    weights = json.loads((run / "configuration.json").read_text())["weights"]
    log = (run / "thinking-server.log").read_text()
    weights_gib = float(capture(log, r"Model loading took ([\d.]+) GiB"))
    pool = float(capture(log, r"Available KV cache memory: ([\d.]+) GiB"))
    graph = float(capture(log, r"CUDA graph pool memory: ([\d.]+) GiB \(actual\)"))
    layers = text.get("layer_types", ["full_attention"] * text["num_hidden_layers"])
    assert set(layers) <= {"linear_attention", "full_attention"}
    per_layer_token = 2 * text["num_key_value_heads"] * text["head_dim"] * 2
    attention = per_layer_token * layers.count("full_attention") * 16400 * 5 / 2**30
    state = 0
    if "linear_attention" in layers:
        block = int(capture(log, r"Setting attention block size to (\d+) tokens"))
        state = per_layer_token * block * layers.count("linear_attention") * 5 / 2**30
    files = sorted(run.glob("t16000-n5-r*/resources.jsonl"))
    assert len(files) == 3
    rows = [json.loads(line) for path in files for line in path.read_text().splitlines()]
    total_mib, = {r["total_mib"] for r in rows}
    peak_mib = max(r["used_mib"] for r in rows)
    first = [f for f in weights["files"] if f["path"] == "tokenizer.json"]
    tokenizer, = first
    return dict(model=weights["model"], revision=weights["revision"], tokenizer_oid=tokenizer["oid"],
                model_config_sha256=hashlib.sha256((run / "model-config.json").read_bytes()).hexdigest(),
                full_layers=layers.count("full_attention"), recurrent_layers=layers.count("linear_attention"),
                weights_gib=weights_gib, pool_gib=pool, graph_gib=graph, total_mib=total_mib,
                peak_mib=peak_mib, peak_pool_fraction=max(r["kv_cache_usage_perc"] for r in rows),
                residual_gib=peak_mib/1024-weights_gib-pool, headroom_gib=(total_mib-peak_mib)/1024,
                target_attention_gib=attention, five_state_page_sets_gib=state,
                effective_cache_tokens=int(capture(log, r"GPU KV cache size: ([\d,]+) tokens").replace(",", "")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw_runs", type=Path)
    root = parser.parse_args().raw_runs
    names = ("35b-awq-thinking", "27b-awq-low", "27b-fp8-low", "30b-awq-thinking")
    print(json.dumps({name: budget(root / name) for name in names}, indent=2))
