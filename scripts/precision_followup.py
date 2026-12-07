"""Measure the FP8 KV change for Mistral and online FP8 W8A8 for Qwen."""

import argparse
import json
import os

from experiment import measure, quality, save, serving
from load import ROOT, complete, smoke


def run(model):
    out = ROOT / "precision-followup/runs" / model
    out.mkdir(parents=True, exist_ok=True)
    if (out / ".done").exists():
        return
    qwen = model == "qwen"
    weights = ROOT / (
        "comparison/models/14b-bf16" if qwen else "czech-comparison/models/mistral"
    )
    manifest = json.loads((weights / "provenance.json").read_text())
    expected = (
        ("Qwen/Qwen2.5-14B-Instruct", "cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8")
        if qwen
        else (
            "RedHatAI/Mistral-Small-3.2-24B-Instruct-2506-FP8",
            "4b2b248b4b452f7ba93e1c7c757c3df261672d67",
        )
    )
    if (manifest["model"], manifest["revision"]) != expected:
        raise ValueError("Unexpected checkpoint")
    os.environ.update(
        EVAL_FAMILY=model,
        EVAL_WEIGHTS=str(weights),
        EVAL_KV_CACHE_DTYPE="" if qwen else "fp8_e4m3",
        EVAL_QUANTIZATION="fp8" if qwen else "",
        EVAL_STREAM_GAPS="1",
        EVAL_ARRIVAL_SPACING_S="0",
    )
    if not qwen:
        os.environ["EVAL_VLLM"] = str(ROOT / "czech-comparison/gemma-env/bin/vllm")
    save(
        out / "configuration.json",
        {
            "weights": manifest,
            "engine": "0.10.2" if qwen else "0.19.1",
            "weight_quantization": "online fp8" if qwen else "checkpoint fp8",
            "kv_cache": "auto" if qwen else "fp8_e4m3",
            "profile": "prefix",
            "max_num_seqs": 32,
            "max_num_batched_tokens": 8192,
        },
    )
    with serving("prefix", out):
        save(out / "smoke.json", smoke())
        if not (out / "clients.json").exists():
            responses = []
            for line in (
                (ROOT / "czech-comparison/scenarios/czech-client.jsonl")
                .read_text()
                .splitlines()
            ):
                case = json.loads(line)
                timing, reply = complete(
                    {
                        "messages": [{"role": "user", "content": case["prompt"]}],
                        "max_tokens": 400,
                        "temperature": 0,
                        "seed": 42,
                    },
                    0,
                    case["id"],
                )
                responses.append(
                    {"id": case["id"], "reply": reply["content"], "timing": timing}
                )
            save(out / "clients.json", responses)
        for rep in range(1, 4):
            path = out / f"rep{rep}"
            path.mkdir(exist_ok=True)
            for n in (5, 1) if rep == 2 else (1, 5):
                measure(path, "prefix", n)
            if qwen:
                stagger = path / "stagger"
                stagger.mkdir(exist_ok=True)
                os.environ["EVAL_ARRIVAL_SPACING_S"] = "2"
                measure(stagger, "prefix", 5)
                os.environ["EVAL_ARRIVAL_SPACING_S"] = "0"
        quality(out, "score")
    (out / ".done").touch()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=("mistral", "qwen"))
    run(parser.parse_args().model)
