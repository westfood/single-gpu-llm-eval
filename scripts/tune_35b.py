"""Profile vLLM scheduler combinations on the unchanged six-step CRA assignment."""

import argparse
import hashlib
import json
import os
import subprocess
import time
import traceback
from pathlib import Path
from shlex import join

from comparison_weights import CHECKPOINTS
from experiment import fresh_dir, load_cmd, loaded_quality, measure, quality, save, serving
from hybrid_compare import ticket_smoke
from load import BUNDLE, ROOT
from quality import compare
from results import read, scoring_overlap

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def describe(stats, n):
    rates = list(stats["session_decode_tps"].values())
    slow = min(rates) if len(rates) == n else None
    p95 = stats["ttft_p95"]
    good = (
        stats["n"] == stats["timed_turns"] == n * 6
        and stats["statuses"] == {"stop": 6 * n}
        and stats["recall_pass"] == n
        and slow is not None
        and slow >= 15
        and p95 is not None
        and p95 <= 2
    )
    return {
        "p95": p95,
        "slowest": slow,
        "speed_and_recall": good,
        "recall": stats["recall_pass"],
        "statuses": stats["statuses"],
        "aggregate": stats["aggregate_output_tps"],
        "tokens": stats["max_input_tokens"],
    }


def settings(config, loaded=False):
    tags = config.split("-")
    batch, slots = map(int, tags[:2])
    opts = set(tags[2:])
    spec = {"mtp", "mtp2", "ngram", "ngram1"}
    unknown = opts - spec - {"fa", "awq", "fp8", "sync", "wna", "pace", "ssm"}
    if unknown or len(opts) != len(tags[2:]) or not 1 <= slots <= batch:
        raise ValueError(f"Invalid settings {config}")
    if len(opts & spec) > 1 or {"awq", "wna"} <= opts:
        raise ValueError(f"Conflicting settings {config}")
    if loaded and "pace" in opts:
        raise ValueError("Paced arrivals cannot qualify the simultaneous-start test")
    env = {
        "EVAL_FAMILY": "qwen35-moe",
        "EVAL_ENABLE_THINKING": "0",
        "EVAL_RECORD_LAUNCH": "1",
        "EVAL_WEIGHTS": str(ROOT / "runtime/qwen35-moe"),
        "EVAL_VLLM": str(ROOT / "runtime/serving/bin/vllm"),
        "EVAL_MAX_NUM_SEQS": str(slots),
        "EVAL_MAX_BATCHED_TOKENS": str(batch),
        "EVAL_STREAM_GAPS": "1",
        "EVAL_LINKED_TOOL_RESULTS": "1",
        "EVAL_SCHEDULING_POLICY": "",
        "EVAL_STREAM_BACKEND": "vllm",
        "EVAL_THINKING_BUDGET_CONTROL": "0",
        "EVAL_ATTENTION_BACKEND": "FLASH_ATTN" if "fa" in opts else "FLASHINFER",
        "EVAL_KV_CACHE_DTYPE": "fp8" if "fp8" in opts else "",
        "EVAL_CALCULATE_KV_SCALES": "1" if "fp8" in opts else "0",
        "EVAL_QUANTIZATION": "moe_wna16" if "wna" in opts else "awq" if "awq" in opts else "",
        "EVAL_ARRIVAL_SPACING_S": "0.35" if "pace" in opts else "0",
    }
    command = ["bash", str(HERE / "serve.sh"), "prefix"]
    extra = []
    if "sync" in opts:
        extra += ["--no-async-scheduling"]
    if "ssm" in opts:
        extra += ["--mamba-ssm-cache-dtype", "float16"]
    if "mtp" in opts or "mtp2" in opts:
        extra += [
            "--speculative-config",
            json.dumps({"method": "mtp", "num_speculative_tokens": 2 if "mtp2" in opts else 1}),
        ]
    if opts & {"ngram", "ngram1"}:
        extra += [
            "--speculative-config",
            json.dumps(
                {
                    "method": "ngram",
                    "num_speculative_tokens": 1 if "ngram1" in opts else 3,
                    "prompt_lookup_min": 3,
                    "prompt_lookup_max": 6,
                }
            ),
        ]
    command.extend(extra)
    return command, env


def sustain(out, config, seconds):
    """Keep 20 agents active without a competing scorer, then drain in-flight sessions."""
    path = out / "traffic20"
    if (path / "summary.json").exists() and (path / "window.json").exists():
        return
    fresh_dir(path)
    stop = out / "finish-traffic"
    stop.unlink(missing_ok=True)
    print(f"Continuous traffic: {config}, {seconds} seconds", flush=True)
    with subprocess.Popen(load_cmd(path, config, 20) + ["--until", str(stop)]) as process:
        try:
            deadline = time.monotonic() + 300
            while not (path / "requests.jsonl").exists():
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Traffic failed to start")
                time.sleep(0.25)
            begin = time.time()
            time.sleep(seconds)
            end = time.time()
            if process.poll() is not None:
                raise RuntimeError("Traffic ended early")
        finally:
            stop.touch()
        if process.wait():
            raise RuntimeError("Traffic failed during drain")
    save(path / "window.json", {"start": begin, "end": end})


def test(root, config, refs, repeats, loaded, seconds):
    command, env = settings(config, loaded or seconds > 0)
    out = root / config
    out.mkdir(exist_ok=True)
    args = {
        "command": command,
        "env": env,
        "weights": CHECKPOINTS["qwen35-moe"][1],
        "repeats": repeats,
        "loaded": loaded,
        "sustain_seconds": seconds,
        "files": {
            p.name: digest(p)
            for p in (
                HERE / "load.py",
                HERE / "serve.sh",
                HERE / "experiment.py",
                HERE / "hybrid_compare.py",
                HERE / "tune_35b.py",
            )
        },
        "refs": [digest(p) for p in refs],
        "inputs": digest(BUNDLE / "SHA256SUMS"),
    }
    cfg = out / "config.json"
    if cfg.exists() and read(cfg) != args:
        raise ValueError("Inputs changed, choose a new output directory")
    save(cfg, args)
    os.environ.update(env)
    print(time.asctime(), config, "starting", join(command), flush=True)
    with serving(config, out, launch=command):
        smoke = ticket_smoke()
        save(out / "ticket.json", smoke)
        if not (smoke["tool_ok"] and smoke["final_ok"]):
            raise ValueError("Ticket contract failed")
        for rep in range(1, repeats + 1):
            d = out / f"r{rep}"
            d.mkdir(exist_ok=True)
            for n in (1, 5, 10, 20):
                measure(d, config, n)
                stats = read(d / f"{config}-agent-{n}/summary.json")
                print(config, rep, n, json.dumps(describe(stats, n)), flush=True)
        qdir = out / "quality"
        qdir.mkdir(exist_ok=True)
        score = quality(qdir, config)
        gate = compare(refs, score)
        save(out / "gate.json", gate)
        print(config, "quality", gate["mean"], gate["accepted"], flush=True)
        if (seconds or loaded) and not gate["accepted"]:
            raise ValueError("Unloaded quality failed")
        if seconds:
            sustain(out, config, seconds)
        if loaded:
            loaded_quality(out, config)
            save(out / "overlap-check.json", scoring_overlap(out))
            save(out / "loaded-gate.json", compare(refs, qdir / "loaded20.json"))
    (out / "complete").touch()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "settings",
        nargs="+",
        help="batch-sequences[-fa|-awq|-wna|-sync|-mtp|-mtp2|-ngram|-ngram1|-fp8|-ssm|-pace]",
    )
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument(
        "--loaded", action="store_true", help="Run the full scorer under agent traffic"
    )
    parser.add_argument(
        "--sustain-seconds",
        type=int,
        default=0,
        help="Separately renew 20 agent sessions without scoring, then drain",
    )
    args = parser.parse_args()
    if os.environ.get("EVAL_PORT") != "8142" or args.repeats < 1 or args.sustain_seconds < 0:
        parser.error("Use port 8142, positive repeats and nonnegative sustain duration")
    prior = Path(os.environ.get("EVAL_RUN", ROOT)) / "measurements"
    model = read(ROOT / "runtime/qwen35-moe/provenance.json")
    original = read(prior / "configuration.json")
    if (
        model != original["weights"]
        or (model["model"], model["revision"]) != CHECKPOINTS["qwen35-moe"]
        or digest(BUNDLE / "SHA256SUMS") != original["bundle_sha256"]
    ):
        raise ValueError("Checkpoint or supplied inputs differ from the reference")
    subprocess.run(["sha256sum", "-c", "--quiet", "SHA256SUMS"], cwd=BUNDLE, check=True)
    refs = [prior / f"quality/baseline-{i}.json" for i in range(1, 4)]
    args.out.mkdir(parents=True, exist_ok=True)
    failed = []
    for config in args.settings:
        try:
            test(args.out, config, refs, args.repeats, args.loaded, args.sustain_seconds)
        except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
            traceback.print_exc()
            failed.append(config)
            print(config, "failed", type(exc).__name__, flush=True)
    if failed:
        raise SystemExit(f"Failures: {failed}")


if __name__ == "__main__":
    main()
