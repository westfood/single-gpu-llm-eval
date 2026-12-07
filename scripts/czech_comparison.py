"""Measure one checkpoint with the same offline scorer, Czech prompts and two loads."""

import argparse
import json
import os
import subprocess
from pathlib import Path

from czech_models import CHECKPOINTS
from experiment import measure, quality, save, serving
from load import ROOT, complete, smoke

WORK = ROOT / "czech-comparison"


def main(model):
    out = WORK / "runs" / model
    out.mkdir(parents=True, exist_ok=True)
    if (out / ".done").exists():
        return
    if model == "qwen":
        weights = ROOT / "comparison/models/14b-awq"
    elif model == "gemma":
        weights = Path(os.environ["GEMMA_WEIGHTS"])
    else:
        weights = WORK / "models" / model
    manifest = json.loads((weights / "provenance.json").read_text())
    expected = CHECKPOINTS.get(
        model,
        ("Qwen/Qwen2.5-14B-Instruct-AWQ", "539535859b135b0244c91f3e59816150c8056698"),
    )
    if (manifest["model"], manifest["revision"]) != expected:
        raise ValueError(f"Unexpected checkpoint for {model}")
    os.environ.update(
        EVAL_WEIGHTS=str(weights),
        EVAL_FAMILY="llama" if model in ("ctu", "llama") else model,
    )
    if model in ("ctu", "llama"):
        os.environ["EVAL_LLAMA_TEMPLATE"] = str(WORK / "scenarios/llama3.1-json.jinja")
    if model == "qwen":
        os.environ["EVAL_QUANTIZATION"] = "awq_marlin"
    if model in ("gemma", "mistral"):
        os.environ["EVAL_VLLM"] = str(WORK / "gemma-env/bin/vllm")
    executable = Path(os.environ.get("EVAL_VLLM", ROOT / "runtime/serving/bin/vllm"))
    version = subprocess.check_output(
        [
            str(executable.with_name("python")),
            "-c",
            "import importlib.metadata as m; print(m.version('vllm'))",
        ],
        text=True,
    ).strip()
    save(out / "provenance.json", {**manifest, "engine": "vllm", "version": version})
    cases = [
        json.loads(line)
        for line in (WORK / "scenarios/czech-client.jsonl").read_text().splitlines()
    ]
    with serving("prefix", out):
        check = smoke()
        save(out / "smoke.json", check)
        print(model, "tool smoke:", check["tool_ok"], check["final_ok"], flush=True)
        for n in (1, 5):
            measure(out, "prefix", n)
        if not (out / "clients.json").exists():
            responses = []
            for case in cases:
                stats, reply = complete(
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
                    {"id": case["id"], "reply": reply["content"], "timing": stats}
                )
            save(out / "clients.json", responses)
        quality(out, "score")
    (out / ".done").touch()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=["qwen", *CHECKPOINTS])
    main(parser.parse_args().model)
