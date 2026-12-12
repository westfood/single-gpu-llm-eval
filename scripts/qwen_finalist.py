"""Measure a reviewed finalist with the evaluation GPU lease held."""
import argparse
import json
import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

from experiment import PROFILES, loaded_quality, measure, measure_profile_a, quality, save, serving
from hybrid_bench import histories
from hybrid_compare import loaded_score, ticket_smoke
from load import BUNDLE, smoke
from quality import compare
from qwen_reasoning_comparison import CHECKPOINTS, WORK, configuration, measure_contexts, replay_score


@contextmanager
def launcher(key, out, fp8_kv):
    if key.startswith("qwen4-"):
        from qwen_followup import WORK as previous, cpp_launch, gguf_files

        with gguf_files() as weights:
            shutil.copyfile(previous / "gguf.json", out / "checkpoint.json")
            base = cpp_launch(weights, out, key.split("-")[-1])

            def cpp(profile):
                command = base.copy()
                command.append("--cache-prompt" if profile == "prefix" else "--no-cache-prompt")
                if profile == "slots8":
                    command[command.index("-np") + 1] = "8"
                    command[command.index("-c") + 1] = str(8 * 24576)
                if profile == "prefill2k":
                    # llama.cpp's reference logical batch is already 2,048.
                    command[command.index("-b") + 1] = "1024"
                return command

            yield cpp
    else:
        with configuration(key, out, fp8_kv=fp8_kv) as command:
            yield lambda profile: [*command[:-1], profile]


def open_service(out, profile, launch):
    command = launch(profile)
    save(out / f"{profile}-launch.json", list(map(str, command)))
    return serving(profile, out, launch=command)


def validate_capacity(out, key, launch, tiers):
    with open_service(out, "prefix", launch):
        save(out / "validation-smoke.json", smoke())
        refs_dir = out / "same-size-reference"
        refs_dir.mkdir(exist_ok=True)
        refs = [quality(refs_dir, f"ref-{i}") for i in (1, 2, 3)]
        for ref in refs:
            replay_score(ref)
        measure_contexts(out, (10, 20), tiers)
        for tier in tiers:
            loaded_score(out, key, tier, histories(tier, 20, seed=1), candidate_refs=refs)


def assignment(out, launch):
    os.environ["EVAL_LINKED_TOOL_RESULTS"] = "1"
    qdir = out / "quality"
    qdir.mkdir(exist_ok=True)
    script = str(Path(__file__).with_name("inventory.py"))
    scorer = BUNDLE / ".venv/bin/python"
    runtime = Path(os.environ["EVAL_VLLM"]).with_name("python") if os.environ.get("EVAL_VLLM") else Path(sys.executable)
    for name, python in [("scorer-packages.json", scorer), ("driver-packages.json", runtime)]:
        save(out / name, json.loads(subprocess.check_output([str(python), script, "--packages"], text=True)))
    save(out / "method.json", {"deployment": out.name, "profiles": list(PROFILES),
                               "linked_tool_results": True, "offered_sessions": [1, 5, 10, 20]})
    refs = [qdir / f"baseline-{i}.json" for i in (1, 2, 3)]
    for profile in PROFILES:
        if (out / f"{profile}.done").exists():
            continue
        with open_service(out, profile, launch):
            save(out / f"{profile}-smoke.json", ticket_smoke())
            for n in (1, 5, 10, 20):
                measure(out, profile, n)
            for label in ([p.stem for p in refs] if profile == "baseline" else [profile]):
                replay_score(quality(qdir, label))
        (out / f"{profile}.done").touch()
    checks = {p: compare(refs, qdir / f"{p}.json") for p in PROFILES if p != "baseline"}

    def rank(profile):
        checks_at_load = []
        last_good = 0
        for n in (1, 5, 10, 20):
            stats = json.loads((out / f"{profile}-agent-{n}/summary.json").read_text())
            rates = stats["session_decode_tps"]
            latency = stats["ttft_p95"]
            passed = (len(rates) == n and min(rates.values()) >= 15 and latency is not None
                      and latency <= 2 and stats["recall_pass"] == n and stats["n"] == 6*n
                      and stats.get("timed_turns") == 6*n and stats["statuses"] == {"stop": 6*n})
            if passed:
                last_good = n
            if n in (1, 5):
                checks_at_load.append(latency if latency is not None else float("inf"))
        return last_good, -max(checks_at_load)

    candidates = ["baseline", *(p for p in checks if checks[p]["accepted"])]
    chosen = max(candidates, key=rank)
    save(out / "selection.json", {"profile": chosen, "unloaded_quality": checks})
    with open_service(out, chosen, launch):
        measure_profile_a(out, chosen)
        loaded_quality(out, chosen)
        replay_score(qdir / "loaded20.json")
    save(out / "loaded-gate.json", compare(refs, qdir / "loaded20.json"))
    (out / "full-load.done").touch()
    from finalist_delivery import render
    render(out, out / "report")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("capacity", "assignment"))
    parser.add_argument("model", choices=("35b-awq-off", "35b-awq-thinking", *CHECKPOINTS, "qwen4-off", "qwen4-low"))
    parser.add_argument("--fp8-kv", action="store_true")
    parser.add_argument("--tiers", nargs="+", type=int, choices=(1536, 16000), default=(1536, 16000))
    args = parser.parse_args()
    if os.environ.get("EVAL_PORT") != "8142":
        parser.error("Use the existing exclusive GPU supervisor")
    if args.model.startswith("qwen4") and (args.fp8_kv or args.stage == "capacity"):
        parser.error("The smaller-model KV and capacity follow-up uses vLLM")
    key = args.model + ("-fp8kv" if args.fp8_kv else "")
    out = WORK / ("assignment" if args.stage == "assignment" else "runs") / key
    out.mkdir(parents=True, exist_ok=True)
    with launcher(args.model, out, args.fp8_kv) as launch:
        if args.stage == "capacity":
            validate_capacity(out, key, launch, args.tiers)
        else:
            assignment(out, launch)


if __name__ == "__main__":
    main()
