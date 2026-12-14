"""Run CRA's complete protocol on the prepared Qwen3.6 AWQ deployment."""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from comparison_weights import CHECKPOINTS
from experiment import save
from load import BUNDLE, ROOT
from qwen_finalist import assignment


def run(out):
    weights = ROOT / "runtime/qwen35-moe"
    provenance = json.loads((weights / "provenance.json").read_text())
    if (provenance["model"], provenance["revision"]) != CHECKPOINTS["qwen35-moe"]:
        raise ValueError("Unexpected checkpoint revision")
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=BUNDLE, check=True)
    runtime = ROOT / "runtime/serving/bin/vllm"
    settings = {
        "EVAL_FAMILY": "qwen35-moe",
        "EVAL_WEIGHTS": str(weights),
        "EVAL_VLLM": str(runtime),
        "EVAL_ENABLE_THINKING": "0",
        "EVAL_ATTENTION_BACKEND": "FLASHINFER",
        "EVAL_RECORD_LAUNCH": "1",
        "EVAL_STREAM_GAPS": "1",
    }
    os.environ.update(settings)
    scripts = Path(__file__).resolve().parent
    sources = ["assignment_35b.py", "qwen_finalist.py", "experiment.py", "load.py",
               "cra_protocol.py", "capacity.py", "cra_checks.py",
               "profile_a.py", "quality.py", "hybrid_compare.py", "serve.sh"]
    config = {
        "weights": provenance,
        "environment": settings,
        "enable_thinking": False,
        "source_sha256": {
            name: hashlib.sha256((scripts / name).read_bytes()).hexdigest() for name in sources
        },
        "bundle_sha256": hashlib.sha256((BUNDLE / "SHA256SUMS").read_bytes()).hexdigest(),
    }
    identity = out / "configuration.json"
    if identity.exists():
        if json.loads(identity.read_text()) != config:
            raise ValueError("Run inputs changed. Use a fresh measurement directory.")
    elif any(out.glob("*.done")) or (out / "quality").exists():
        raise ValueError("Unidentified measurements in output directory")
    save(identity, config)
    shutil.copyfile(weights / "config.json", out / "model-config.json")
    shutil.copyfile(weights / "LICENSE", out / "LICENSE.model")
    gpu = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv"],
        text=True,
    )
    (out / "hardware.txt").write_text(gpu)
    assignment(out, lambda profile: ["bash", str(scripts / "serve.sh"), profile])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(args.out.resolve())
