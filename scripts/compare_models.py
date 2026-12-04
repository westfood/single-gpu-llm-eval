"""Run the checkpoint comparison on one GPU with isolated, resumable run directories."""

import fcntl
import json
import os
import subprocess
import time
from contextlib import contextmanager

from capacity import MAX_TTFT_SECONDS, MIN_USER_TPS
from comparison_weights import CHECKPOINTS
from experiment import SCRIPTS, loaded_quality, measure, quality, save, serving
from load import ROOT, smoke

WORK = ROOT / "comparison"
RUNS = WORK / "runs"
REFERENCE = ROOT / "runs/evaluation"
LEVELS = (1, 5, 10, 20)


@contextmanager
def session(model, profile, label):
    out = RUNS / model / label
    out.mkdir(parents=True, exist_ok=True)
    if (out / ".done").exists():
        yield None
        return
    weights = ROOT / "runtime/weights"
    model_id = "Qwen/Qwen2.5-1.5B-Instruct"
    revision = "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
    if model in CHECKPOINTS:
        weights = WORK / "models" / model
        manifest = weights / "provenance.json"
        deadline = time.monotonic() + 7200
        while not manifest.is_file():
            if time.monotonic() > deadline:
                raise TimeoutError(f"Waiting for verified weights: {model}")
            time.sleep(5)
        spec = json.loads(manifest.read_text())
        model_id, revision = spec["model"], spec["revision"]
        assert (model_id, revision) == (
            "Qwen/" + CHECKPOINTS[model][0],
            CHECKPOINTS[model][1],
        )
    os.environ.update(
        EVAL_WEIGHTS=str(weights), EVAL_MODEL_ID=model_id, EVAL_REVISION=revision
    )
    if model.endswith("-awq"):
        os.environ["EVAL_QUANTIZATION"] = "awq_marlin"
    else:
        os.environ.pop("EVAL_QUANTIZATION", None)
    print("Starting", model, profile, label, flush=True)
    with serving(profile, out):
        save(out / "smoke.json", smoke())
        info = subprocess.check_output(
            [ROOT / "runtime/serving/bin/python", SCRIPTS / "inventory.py"]
        )
        save(out / "inventory.json", json.loads(info))
        yield out
    (out / ".done").touch()


def boundary_levels(model):
    """Repeat the largest passing level and its next tested level, or the first miss."""
    folder = RUNS / model / "prefix-1"
    passed = []
    for n in LEVELS:
        row = json.loads((folder / f"prefix-agent-{n}/summary.json").read_text())
        rates = row["session_decode_tps"].values()
        if (
            row["ttft_p95"] is not None
            and row["ttft_p95"] <= MAX_TTFT_SECONDS
            and len(rates) == n
            and min(rates) >= MIN_USER_TPS
            and row["recall_pass"] == n
            and row["n"] == 6 * n
        ):
            passed.append(n)
    if not passed:
        return [1]
    index = LEVELS.index(max(passed))
    return LEVELS[index : index + 2]


def main():
    RUNS.mkdir(parents=True, exist_ok=True)
    lock = (WORK / "comparison.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    chat = REFERENCE / "chat-inputs.jsonl"
    for model, profile in [
        ("1.5b-bf16", "prefix"),
        ("14b-awq", "prefix"),
        ("14b-awq", "baseline"),
        ("1.5b-bf16", "baseline"),
    ]:
        with session(model, profile, profile + "-1") as out:
            if out is not None:
                measure(out, profile, 1, chat)
                for n in LEVELS:
                    measure(out, profile, n)
    for rep in (2, 3):
        for model in ("1.5b-bf16", "14b-awq"):
            with session(model, "prefix", f"prefix-{rep}") as out:
                if out is not None:
                    for n in boundary_levels(model):
                        measure(out, "prefix", n)
    for model in ("14b-awq", "14b-bf16", "1.5b-awq"):
        with session(model, "baseline", "precision") as out:
            if out is not None:
                if model == "14b-bf16":
                    measure(out, "baseline", 1, chat)
                    measure(out, "baseline", 1)
                for rep in (1, 2, 3):
                    quality(out, f"score-{rep}")
    with session("14b-awq", "prefix", "operating-quality") as out:
        if out is not None:
            (out / "quality").mkdir(exist_ok=True)
            quality(out / "quality", "unloaded")
            loaded_quality(out, "prefix")
    (RUNS / "comparison.done").touch()
    print("Comparison complete", flush=True)


if __name__ == "__main__":
    main()
