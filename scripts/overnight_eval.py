"""Measure one pinned hybrid checkpoint with the same CRA generator and evaluator as 35B."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path
from statistics import mean

from capacity import decide
from experiment import (
    PROFILES,
    loaded_quality,
    measure,
    measure_profile_a,
    quality,
    save,
    serving,
)
from hybrid_compare import ticket_smoke
from load import BUNDLE, MODEL, OPENER, URL, summarize
from overnight_weights import MODELS
from quality import compare, scores
from results import lines, prepare, read, scoring_overlap

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
LEVELS = (1, 5, 10, 20)


def command(key, engine, weights, profile, args):
    parser = {"q4": "qwen4", "granite": "granite4", "nano": "qwen3_coder"}[key]
    disable = (
        "--disable-prefix-caching" if key == "q4" else "--no-enable-prefix-caching"
    )
    cmd = [
        str(engine),
        "serve",
        str(weights),
        "--served-model-name",
        "local-model",
        "--host",
        "127.0.0.1",
        "--port",
        "8142",
        "--dtype",
        "bfloat16",
        "--generation-config",
        "vllm",
        "--max-model-len",
        str(args.context),
        "--gpu-memory-utilization",
        str(args.memory),
        "--enable-chunked-prefill",
        "--max-num-batched-tokens",
        str(2048 if profile == "prefill2k" else args.batch),
        "--max-num-seqs",
        str(8 if profile == "slots8" else args.sequences),
        "--enable-prefix-caching" if profile == "prefix" else disable,
        "--enable-auto-tool-choice",
        "--tool-call-parser",
        parser,
    ]
    if key == "q4":
        cmd += [
            "--trust-remote-code",
            "--language-model-only",
            "--reasoning-parser",
            "qwen4",
            "--default-chat-template-kwargs",
            '{"reasoning_effort":"none","enable_thinking":false}',
            "--disable-flashinfer-autotune",
            "--kv-cache-dtype",
            "nvfp4",
            "--attention-config.indexer_kv_dtype",
            "fp8",
        ]
    if key == "nano":
        cmd += [
            "--trust-remote-code",
            "--default-chat-template-kwargs",
            '{"enable_thinking":false}',
            "--kv-cache-dtype",
            args.nano_kv,
        ]
    return cmd + args.extra


def describe(path, n):
    rows = lines(path / "requests.jsonl")
    s = summarize(rows)
    rates = list(s["session_decode_tps"].values())
    minimum = min(rates) if len(rates) == n else None
    t = s["ttft_p95"]
    peak = [
        max((r.get("prompt_tokens") or 0 for r in rows if r["session"] == i), default=0)
        for i in range(n)
    ]
    complete = (
        s["statuses"] == {"stop": 6 * n}
        and s["timed_turns"] == n * 6
        and s["recall_pass"] == n
        and min(peak) >= 16000
    )
    return {
        "p95": t,
        "minimum": minimum,
        "peak_min": min(peak),
        "recall": s["recall_pass"],
        "statuses": s["statuses"],
        "valid": complete,
        "passed": bool(
            complete
            and t is not None
            and t <= 2
            and minimum is not None
            and minimum >= 15
        ),
    }


def check_nonstream():
    # The official evaluator reads non-streaming message.content and tool_calls.
    # A working stream alone won't catch a reasoning parser consuming the answer.
    payload = {
        "model": MODEL,
        "temperature": 0,
        "max_tokens": 64,
        "seed": 42,
        "messages": [
            {"role": "user", "content": "Kolik je 3 + 2? Odpověz pouze číslem."}
        ],
    }
    request = urllib.request.Request(
        URL + "/v1/chat/completions",
        json.dumps(payload).encode(),
        {"Content-Type": "application/json"},
    )
    with OPENER.open(request, timeout=120) as response:
        message = json.load(response)["choices"][0]["message"]
    if not (message.get("content") or "").strip():
        raise ValueError("Non-streaming API returned no visible text")


def check_score(path):
    sets = read(path)["sets"]
    errors = sum(s["errors"] for s in sets.values())
    print(
        path.stem,
        "mean",
        round(mean(scores(path).values()), 3),
        "errors",
        errors,
        flush=True,
    )
    if errors:
        raise ValueError(f"{path.name}: API errors in the CRA evaluation")
    if any(
        not any(r.get("content") or r.get("tool_calls") for r in suite["records"])
        for suite in sets.values()
    ):
        raise ValueError(f"{path.name}: an entire suite had no visible responses")


def prepare_run(out, weights, engine, args):
    meta = read(weights / "provenance.json")
    if (meta["model"], meta["revision"]) != MODELS[args.model]:
        raise ValueError("Unexpected checkpoint")
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=BUNDLE, check=True)
    out.mkdir(parents=True, exist_ok=True)
    (out / "quality").mkdir(exist_ok=True)
    os.environ.update(
        EVAL_FINAL_CODE_SCHEMA="1" if args.final_code_schema else "0",
        EVAL_LINKED_TOOL_RESULTS="1",
        EVAL_STREAM_GAPS="1",
        EVAL_ARRIVAL_SPACING_S="0",
    )
    src = [
        "load",
        "profile_a",
        "experiment",
        "quality",
        "hybrid_compare",
        "frontier_workload",
        "overnight_eval",
        "overnight_weights",
        "capacity",
        "results",
        "cra_checks",
    ]
    config = {
        "weights": meta,
        "warmup": args.warmup,
        "final_code_schema": args.final_code_schema,
        "launches": {
            p: command(args.model, engine, weights, p, args) for p in PROFILES
        },
        "source_sha256": {
            k + ".py": hashlib.sha256((HERE / (k + ".py")).read_bytes()).hexdigest()
            for k in src
        },
        "bundle_sha256": hashlib.sha256(
            (BUNDLE / "SHA256SUMS").read_bytes()
        ).hexdigest(),
    }
    for name, python in [
        ("scorer", BUNDLE / ".venv/bin/python"),
        ("driver", engine.with_name("python")),
    ]:
        packages = json.loads(
            subprocess.check_output([python, HERE / "inventory.py", "--packages"])
        )
        config[name + "_sha256"] = hashlib.sha256(
            json.dumps(packages, sort_keys=True).encode()
        ).hexdigest()
        if not (out / f"{name}-packages.json").exists():
            save(out / f"{name}-packages.json", packages)
    if (out / "configuration.json").exists():
        if read(out / "configuration.json") != config:
            raise ValueError("Refusing to mix different experiments")
    else:
        save(out / "configuration.json", config)
    shutil.copyfile(weights / "config.json", out / "model-config.json")
    (out / "hardware.txt").write_bytes(
        subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,driver_version,memory.total,compute_cap",
                "--format=csv",
            ]
        )
    )
    return config["launches"]


def warmup_session(out, profile):
    # Keep compilation delays visible, with an independent cache salt per run.
    warmup = out / "warmup" / str(time.time_ns())
    warmup.mkdir(parents=True)
    measure(warmup, profile, 1)


def run(args):
    out = args.output.resolve()
    engine = Path(os.environ["EVAL_VLLM"])
    launches = prepare_run(out, WORK / "models" / args.model, engine, args)
    qdir = out / "quality"
    refs = [qdir / f"baseline-{i}.json" for i in range(1, 4)]
    summaries = {}
    for profile in PROFILES if args.stage == "full" else ["prefix"]:
        labels = [r.stem for r in refs] if profile == "baseline" else [profile]
        if not (out / f"{profile}.done").exists():
            save(out / f"{profile}-launch.json", launches[profile])
            with serving(profile, out, launch=launches[profile]):
                check_nonstream()
                smoke = ticket_smoke()
                save(out / f"{profile}-smoke.json", smoke)
                print(
                    "Ticket tool + final:",
                    smoke["tool_ok"],
                    smoke["final_ok"],
                    flush=True,
                )
                if args.warmup:
                    warmup_session(out, profile)
                for n in args.levels:
                    measure(out, profile, n)
                    status = describe(out / f"{profile}-agent-{n}", n)
                    print(profile, n, status, flush=True)
                    if status["statuses"].keys() - {"stop", "length"}:
                        raise ValueError("Check API errors in agent requests")
                if args.stage == "probe":
                    return
                for label in labels:
                    check_score(quality(qdir, label))
            (out / f"{profile}.done").touch()
        summaries[profile] = {
            n: describe(out / f"{profile}-agent-{n}", n) for n in LEVELS
        }
    save(out / "performance.json", summaries)
    if args.stage == "screen":
        return

    gates = {p: compare(refs, qdir / f"{p}.json") for p in PROFILES[1:]}

    def rank(p):
        return (
            max((n for n, s in summaries[p].items() if s["passed"]), default=0),
            -max(summaries[p][n]["p95"] or float("inf") for n in (1, 5)),
        )

    eligible = []
    for p in PROFILES:
        smoke = read(out / f"{p}-smoke.json")
        if (
            smoke["tool_ok"]
            and smoke["final_ok"]
            and (p == "baseline" or gates[p]["accepted"])
        ):
            eligible.append(p)
    if not eligible:
        raise ValueError("No tool-capable profile within quality limits")
    best = max(eligible, key=rank)
    save(out / "selection.json", {"profile": best, "unloaded_quality": gates})
    if args.stage == "full" and not (out / "full-load.done").exists():
        print("Selected for profile A and loaded quality:", best, flush=True)
        with serving("selected", out, launch=launches[best]):
            check_nonstream()
            if args.warmup:
                warmup_session(out, best)
            measure_profile_a(out, best)
            loaded_quality(out, best)
        check_score(qdir / "loaded20.json")
        scoring_overlap(out)
        save(out / "loaded-gate.json", compare(refs, qdir / "loaded20.json"))
        (out / "full-load.done").touch()
    evidence = prepare(out)
    save(out / "recomputed.json", evidence)
    save(out / "capacity.json", decide(evidence))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("model", choices=MODELS)
    cli.add_argument("stage", choices=("probe", "screen", "full"))
    cli.add_argument("output", type=Path)
    cli.add_argument("--context", type=int, default=32768)
    cli.add_argument("--batch", type=int, default=8192)
    cli.add_argument("--sequences", type=int, default=32)
    cli.add_argument("--memory", type=float, default=0.88)
    cli.add_argument("--warmup", action="store_true")
    cli.add_argument("--final-code-schema", action="store_true")
    cli.add_argument("--nano-kv", choices=["fp8", "auto"], default="fp8")
    cli.add_argument("--levels", type=int, nargs="+", default=LEVELS, choices=LEVELS)
    cli.add_argument("--extra", nargs=argparse.REMAINDER, default=[])
    args = cli.parse_args()
    if os.environ.get("EVAL_PORT") != "8142" or (
        args.stage != "probe" and tuple(args.levels) != LEVELS
    ):
        cli.error(
            "Use an exclusive lease on port 8142 and all four levels for screen/full"
        )
    run(args)
