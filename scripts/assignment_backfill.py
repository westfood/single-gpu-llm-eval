"""Fill missing assignment measurements on the evaluation host under its GPU supervisor."""
import argparse
import json
import os
import subprocess
import sys
import time
import tempfile
from contextlib import contextmanager
from pathlib import Path

from czech_models import CHECKPOINTS
from experiment import loaded_quality, measure, measure_profile_a, quality, save, serving
from load import BUNDLE, ROOT, smoke

OUT = ROOT / "assignment-backfill"
NEW_ENGINE = ROOT / "czech-comparison/gemma-env/bin/vllm"
# Existing one/five-agent replays and official scores are reused where applicable.
ARMS = {
    "llama": (10, 20), "ctu": (10, 20), "mistral": (10, 20),
    "mistral-fp8kv": (10, 20), "mistral-flashinfer": (10, 20),
    "mistral-16kbudget": (10, 20), "qwen-fp8": (10, 20),
    "14b-bf16": (5, 10, 20), "1.5b-awq": (1, 5, 10, 20),
    "gemma": (10, 20), "gemma-fp8kv": (1, 10, 20), "gemma-slots2": (1, 10, 20),
    "35b-bf16kv": (1, 5, 10, 20), "35b-fp8": (1, 5, 10, 20),
    "trt-w4a8": (10, 20), "trt-w4a16": (10, 20),
}
NEED_SCORE = {"mistral-16kbudget", "gemma-slots2", "mistral-flashinfer"}


@contextmanager
def weights_for(arm):
    if arm.startswith(("3b-", "7b-")):
        sys.path.append(str(ROOT / "frontier/scripts"))
        from frontier_screen import REVS
        from comparison_weights import fetch
        size, precision = arm.split("-")
        suffix = {"awq": "-AWQ", "int4": "-GPTQ-Int4", "int8": "-GPTQ-Int8", "bf16": ""}[precision]
        repo = "Qwen/Qwen2.5-" + size.upper() + "-Instruct" + suffix
        old = Path("/dev/shm/rudolf-frontier") / arm
        if (old / "provenance.json").is_file() and json.loads((old / "provenance.json").read_text())["revision"] == REVS[arm]:
            yield old
        else:
            with tempfile.TemporaryDirectory(prefix="assignment-weights-", dir="/dev/shm") as temp:
                fetch(Path(temp), arm, (repo, REVS[arm]))
                yield Path(temp) / arm
        return
    if arm.startswith("35b"):
        repo, rev = "cyankiwi/Qwen3.6-35B-A3B-AWQ-4bit", "f1e8415c4f29508fe281da4e256df26573213bfd"
    elif arm.startswith("gemma"):
        repo, rev = CHECKPOINTS["gemma"]
    else:
        yield None
        return
    original = ROOT / "hybrid/weights" if arm.startswith("35b") else Path("/dev/shm/rudolf-czech-checkpoints/gemma")
    manifest = original / "provenance.json"
    if manifest.exists():
        doc = json.loads(manifest.read_text())
        if (doc["model"], doc["revision"]) == (repo, rev) and all((original / f["path"]).is_file() for f in doc["files"]):
            yield original
            return
    # Stage into anonymous RAM. The child owns and releases its tensors on exit.
    dest = OUT / "staging" / arm.split("-")[0]
    proc = subprocess.Popen([sys.executable, __file__, "stage", repo, rev, str(dest)])
    try:
        by = time.monotonic() + 7200
        while time.monotonic() < by and proc.poll() is None:
            marker = dest / "provenance.json"
            if marker.exists():
                doc = json.loads(marker.read_text())
                tensors = [dest / e["path"] for e in doc["files"] if e["path"].endswith(".safetensors")]
                if tensors and all(t.is_file() and str(t.readlink()).startswith(f"/proc/{proc.pid}/") for t in tensors):
                    yield dest
                    return
            time.sleep(3)
        raise RuntimeError(f"Staging failed for {repo}")
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.wait()


def configure(arm, staged):
    env = {"EVAL_RECORD_LAUNCH": "1", "EVAL_STREAM_GAPS": "1"}
    profile = "prefix"
    if arm.startswith("35b"):
        env.update(EVAL_FAMILY="qwen35-moe", EVAL_WEIGHTS=str(staged), EVAL_VLLM=str(NEW_ENGINE),
                   EVAL_ATTENTION_BACKEND="FLASHINFER", EVAL_KV_CACHE_DTYPE="fp8_e4m3" if arm.endswith("fp8") else "",
                   EVAL_CALCULATE_KV_SCALES="1" if arm.endswith("fp8") else "0")
    elif arm.startswith(("3b-", "7b-")):
        env.update(EVAL_WEIGHTS=str(staged), EVAL_QUANTIZATION="awq_marlin" if arm.endswith("awq")
                   else "gptq_marlin" if arm.endswith(("int8","int4")) else "")
    elif arm.startswith("gemma"):
        env.update(EVAL_FAMILY="gemma", EVAL_WEIGHTS=str(staged), EVAL_VLLM=str(NEW_ENGINE),
                   EVAL_KV_CACHE_DTYPE="fp8_e4m3" if arm.endswith("fp8kv") else "",
                   EVAL_MAX_NUM_SEQS="2" if arm.endswith("slots2") else "32")
    elif arm.startswith("mistral"):
        env.update(EVAL_FAMILY="mistral", EVAL_WEIGHTS=str(ROOT / "czech-comparison/models/mistral"),
                   EVAL_VLLM=str(NEW_ENGINE), EVAL_MAX_BATCHED_TOKENS="16384" if arm.endswith("16kbudget") else "8192")
        if arm.endswith(("fp8kv", "flashinfer")):
            env["EVAL_ATTENTION_BACKEND"] = "FLASHINFER"
        if arm.endswith("fp8kv"):
            env["EVAL_KV_CACHE_DTYPE"] = "fp8_e4m3"
    elif arm in {"llama", "ctu"}:
        env.update(EVAL_FAMILY="llama", EVAL_WEIGHTS=str(ROOT / "czech-comparison/models" / arm),
                   EVAL_LLAMA_TEMPLATE=str(ROOT / "czech-comparison/scenarios/llama3.1-json.jinja"))
    elif arm.startswith("trt-"):
        env["EVAL_ENGINE"] = str(ROOT / "nvidia-awq/engines" / arm[4:] / "local-model")
    else:
        env["EVAL_WEIGHTS"] = str(ROOT / "comparison/models" / ("14b-bf16" if arm == "qwen-fp8" else arm))
        if arm == "qwen-fp8":
            env["EVAL_QUANTIZATION"] = "fp8"
        else:
            profile = "baseline"
            if arm == "1.5b-awq":
                env["EVAL_QUANTIZATION"] = "awq_marlin"
    return env, profile


def compare_compaction(out):
    from archive_compaction_probe import compact, expand
    sys.path.append(str(ROOT / "hybrid/scripts"))
    from hybrid_bench import trial, scenario
    from frontier_context import tokens
    from frontier_workload import LOG_QUESTION
    from load import percentile

    histories = json.loads((ROOT / "hybrid/runs/35b-bf16kv/histories-16000.json").read_text())
    ticket = json.loads((BUNDLE / "vzor_request.json").read_text())
    tools = scenario().build_session(seed=1, target_tokens=1000)["tools"] + ticket["tools"]

    def transform(history):
        result = [dict(msg) for msg in history]
        result[1]["content"] = compact(history[1]["content"])
        return result

    targets = []
    for history in histories:
        short = transform(history)
        if expand(short[1]["content"]) != history[1]["content"]:
            raise ValueError("Compressed input lost data")
        targets.append(tokens(short + [{"role": "user", "content": LOG_QUESTION}], tools))
    for rep in range(1, 4):
        for arm in (("raw", "compact") if rep != 2 else ("compact", "raw")):
            path = out / f"archive-{arm}-{rep}"
            result = trial(path, 16000 if arm == "raw" else targets, histories,
                           transform=transform if arm == "compact" else None)
            if not result["exact"]:
                raise ValueError(f"Unexpected first-request input lengths in {path}")
            scheduled = {v["session"]:v["scheduled"] for v in
                         map(json.loads,(path / "sessions.jsonl").read_text().splitlines())}
            cold = [v for v in map(json.loads,(path / "requests.jsonl").read_text().splitlines())
                    if v["step"] == 1 and v["phase"] == "call"]
            times = [v["start"] + v["ttft"] - scheduled[v["session"]] for v in cold if v["ttft"] is not None]
            save(path / "end-to-end.json", {"offered":len(histories),"first_outputs":len(times),
                 "end_to_end_cold_p95_s":percentile(times,0.95),"model_inputs":[v["prompt_tokens"] for v in cold],
                 "correct":result["correct"],"correct_per_minute":result["correct_per_minute"]})


def run_arm(arm):
    out = OUT / "runs" / arm
    out.mkdir(parents=True, exist_ok=True)
    if (out / "complete").exists():
        return
    with weights_for(arm) as staged:
        env, profile = configure(arm, staged)
        os.environ.update(env)
        save(out / "configuration.json", {"arm": arm, "profile": profile, "env": env, "port": os.environ["EVAL_PORT"]})
        launch = None
        if arm.startswith("trt-"):
            command = 'source "$1/env.sh"; exec bash "$1/scripts/serve.sh"'
            launch = ["bash", "-c", command, "trt", str(ROOT / "nvidia-awq")]
        with serving(profile, out, launch=launch):
            save(out / "smoke.json", smoke())
            if arm == "35b-bf16kv":
                compare_compaction(out)
            measure_profile_a(out)
            for n in ARMS.get(arm, (1, 5, 10, 20)):
                measure(out, profile, n)
            (out / "quality").mkdir(exist_ok=True)
            if arm in NEED_SCORE or arm == "3b-int8":
                quality(out / "quality", "unloaded")
            loaded_quality(out, profile)
        subprocess.run([str(BUNDLE / ".venv/bin/python"), str(Path(__file__).with_name("replay.py")),
                        str(BUNDLE), *map(str, sorted((out / "quality").glob("*.json")))], check=True)
    (out / "complete").touch()


def repeat_long_context(mode):
    tier = 250000 if mode == "native" else 1000000
    source = ROOT / "long-context" / mode
    out = OUT / "runs" / ("context-" + mode)
    out.mkdir(exist_ok=True, parents=True)
    if (out / "complete").exists():
        return
    launch = (source / "launch.txt").read_text().splitlines()
    if launch[0] != str(NEW_ENGINE) or launch[launch.index("--port") + 1] != os.environ["EVAL_PORT"]:
        raise ValueError("Archived launch differs from expected endpoint")
    if mode == "extended":
        os.environ["VLLM_ALLOW_LONG_MAX_MODEL_LEN"] = "1"
    with serving("baseline", out, launch=launch):
        for seed in (73, 91):
            block = out / str(seed)
            result = block / (str(tier) + ".json")
            if not result.exists():
                subprocess.run([str(NEW_ENGINE.with_name("python")), str(Path(__file__).with_name("long_context.py")),
                                "--url", "http://127.0.0.1:" + os.environ["EVAL_PORT"], "--tokenizer", launch[2],
                                "--deployment", "qwen35-4b-" + mode, "--input-tokens", str(tier), "--output",
                                str(block), "--seed", str(seed)], check=True)
            data = json.loads(result.read_text())
            if data["status"] != "generated":
                raise RuntimeError(f"Probe failed at {tier} tokens. Inspect {result}")
    (out / "complete").touch()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["stage", "arm", "context", "all"])
    parser.add_argument("args", nargs="*")
    args = parser.parse_args()
    if args.command == "stage":
        import hybrid_weights
        hybrid_weights.REPO, hybrid_weights.REV, dest = args.args
        hybrid_weights.stage(Path(dest))
    elif args.command == "context":
        repeat_long_context(args.args[0])
    elif args.command == "arm":
        run_arm(args.args[0])
    else:
        failed = []
        frontier = ROOT / "frontier"
        backend_exit = frontier / "backend.exit"
        if backend_exit.is_file() and backend_exit.read_text().strip() != "0":
            # This entry point already owns the exclusive GPU slot.
            with (frontier / "backend-retry.log").open("a") as log:
                retry = subprocess.run([sys.executable, "-u", "scripts/frontier_backend.py"],
                                       cwd=frontier, stdout=log, stderr=subprocess.STDOUT)
            backend_exit.write_text(str(retry.returncode) + "\n")
            if retry.returncode:
                failed.append("llama.cpp")
        for mode in ("native", "extended"):
            result = subprocess.run([sys.executable, "-u", __file__, "context", mode])
            if result.returncode:
                failed.append("context-" + mode)
        screened = sorted(p.name for p in (ROOT / "frontier/runs").iterdir()
                          if p.name.startswith(("3b-", "7b-")) and (p / "screen.done").is_file())
        for arm in [*ARMS, *screened]:
            result = subprocess.run([sys.executable, "-u", __file__, "arm", arm])
            if result.returncode:
                failed.append(arm)
        if failed:
            raise SystemExit("Unfinished arms: " + ", ".join(failed))

if __name__ == "__main__":
    main()
