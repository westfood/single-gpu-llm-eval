"""Repeat the synthetic agent bursts with verifiable final answers."""

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

from comparison_weights import matches
from experiment import measure, save, serving
from load import BUNDLE, ROOT

LEVELS = (1, 5, 10, 20)


def run(model, out, weights, launch_file):
    if os.environ.get("EVAL_PORT") != "8142":
        raise ValueError("Use the dedicated evaluation port")
    scripts = Path(__file__).resolve().parent
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=BUNDLE, check=True)
    metadata = json.loads((weights / "provenance.json").read_text())
    for entry in metadata["files"]:
        if not matches(weights / entry["path"], entry):
            raise ValueError(f"Checkpoint mismatch: {entry['path']}")
    out.mkdir(parents=True, exist_ok=False)
    os.environ.update(
        EVAL_LINKED_TOOL_RESULTS="1",
        EVAL_STREAM_GAPS="1",
        EVAL_ARRIVAL_SPACING_S="0",
        EVAL_FINAL_CODE_SCHEMA="0",
    )
    if model == "q36":
        os.environ.update(
            EVAL_FAMILY="qwen35-moe",
            EVAL_ENABLE_THINKING="0",
            EVAL_ATTENTION_BACKEND="FLASHINFER",
            EVAL_WEIGHTS=str(weights),
            EVAL_VLLM=str(ROOT / "runtime/serving/bin/vllm"),
        )
        launch = ["bash", str(scripts / "serve.sh"), "prefix"]
    else:
        launch = json.loads(launch_file.read_text())
        launch[:3] = [os.environ["EVAL_VLLM"], "serve", str(weights)]
    sources = [
        "load.py",
        "experiment.py",
        "recall_check.py",
        "serve.sh",
        "comparison_weights.py",
    ]
    save(
        out / "proof.json",
        dict(
            model=metadata["model"],
            revision=metadata["revision"],
            bundle_sha256=hashlib.sha256(
                (BUNDLE / "SHA256SUMS").read_bytes()
            ).hexdigest(),
            source_sha256={
                s: hashlib.sha256((scripts / s).read_bytes()).hexdigest()
                for s in sources
            },
            gpu=subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=name,driver_version,memory.total",
                    "--format=csv,noheader",
                ],
                text=True,
            ).strip(),
            command=launch[3:] if model == "q4" else ["serve.sh", "prefix"],
        ),
    )
    with serving("prefix", out, launch=launch):
        for level in LEVELS:
            measure(out, "prefix", level)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model", choices=["q36", "q4"])
    cli.add_argument("out", type=Path)
    cli.add_argument("weights", type=Path)
    cli.add_argument("--launch", type=Path, help="Local Qwen4 prefix launch JSON")
    args = cli.parse_args()
    if args.model == "q4" and not args.launch:
        cli.error("--launch is required for Qwen4")
    run(args.model, args.out, args.weights.resolve(), args.launch)
