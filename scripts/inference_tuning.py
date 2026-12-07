"""Run controlled scheduler, arrival, and KV cache comparisons on one GPU."""

import argparse
import json
import os
from pathlib import Path

from czech_models import CHECKPOINTS
from experiment import measure, quality, save, serving
from load import ROOT, smoke

WORK = ROOT / "inference-tuning"
PREVIOUS = ROOT / "czech-comparison"


def settings(model):
    if model == "mistral":
        for rep in range(1, 4):
            for budget in (16384, 8192) if rep == 2 else (8192, 16384):
                yield f"rep{rep}-budget{budget}", budget, 32, False
    elif model == "gemma":
        yield "bf16-slots2", 8192, 2, False
        yield "bf16-slots32", 8192, 32, False
        yield "fp8-slots32", 8192, 32, True
    else:
        yield "arrivals", 8192, 32, False


def execute(model, label, budget, slots, fp8):
    out = WORK / "runs" / model / label
    out.mkdir(parents=True, exist_ok=True)
    if (out / ".done").exists():
        return
    weights = {
        "mistral": PREVIOUS / "models/mistral",
        "gemma": Path("/dev/shm/rudolf-czech-checkpoints/gemma"),
        "qwen": ROOT / "comparison/models/14b-awq",
    }[model]
    checkpoint = json.loads((weights / "provenance.json").read_text())
    expected = CHECKPOINTS.get(
        model,
        ("Qwen/Qwen2.5-14B-Instruct-AWQ", "539535859b135b0244c91f3e59816150c8056698"),
    )
    if (checkpoint["model"], checkpoint["revision"]) != expected:
        raise ValueError(f"Unexpected checkpoint {checkpoint['model']}")
    os.environ.update(
        EVAL_FAMILY=model,
        EVAL_WEIGHTS=str(weights),
        EVAL_MAX_NUM_SEQS=str(slots),
        EVAL_MAX_BATCHED_TOKENS=str(budget),
        EVAL_KV_CACHE_DTYPE="fp8_e4m3" if fp8 else "",
        EVAL_CALCULATE_KV_SCALES="0",
        EVAL_STREAM_GAPS="1",
        EVAL_ARRIVAL_SPACING_S="0",
    )
    if model == "qwen":
        os.environ["EVAL_QUANTIZATION"] = "awq_marlin"
    else:
        os.environ["EVAL_VLLM"] = str(PREVIOUS / "gemma-env/bin/vllm")
    save(
        out / "configuration.json",
        {
            "model": checkpoint["model"],
            "revision": checkpoint["revision"],
            "budget": budget,
            "slots": slots,
            "kv_cache": "fp8_e4m3" if fp8 else "auto",
            "calculate_kv_scales": False,
        },
    )
    with serving("prefix", out):
        save(out / "smoke.json", smoke())
        if model == "mistral":
            for n in (5, 1) if label.startswith("rep2") else (1, 5):
                measure(out, "prefix", n)
        elif model == "gemma":
            measure(out, "prefix", 5)
            if fp8:
                quality(out, "score")
        else:
            for rep in range(1, 4):
                for spacing in (2, 0) if rep == 2 else (0, 2):
                    os.environ["EVAL_ARRIVAL_SPACING_S"] = str(spacing)
                    block = out / f"rep{rep}-spacing{spacing}"
                    block.mkdir(exist_ok=True)
                    measure(block, "prefix", 5)
    (out / ".done").touch()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=("mistral", "gemma", "qwen"))
    args = parser.parse_args()
    failed = []
    for cfg in settings(args.model):
        try:
            print("Starting", args.model, cfg[0], flush=True)
            execute(args.model, *cfg)
        except (OSError, RuntimeError, ValueError, TimeoutError) as error:
            failed.append(cfg[0])
            print(cfg[0], repr(error), flush=True)
    if failed:
        raise SystemExit("Failed configurations: " + ", ".join(failed))
