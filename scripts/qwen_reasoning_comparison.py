"""Run one thinking-enabled finalist under the assignment host's exclusive GPU lease."""
import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

from assignment_backfill import configure, weights_for
from comparison_weights import fetch
from experiment import measure, quality, save, serving
from load import BUNDLE, OPENER, ROOT, URL, complete, smoke

WORK = ROOT / "reasoning-comparison"


CHECKPOINTS = {
    "27b-awq-low": ("cyankiwi/Qwen3.8-27B-AWQ-INT4", "e3a700906e6a73ba4290b1873dc2ba8198527ab5"),
    "27b-fp8-low": ("Qwen/Qwen3.8-27B-FP8", "c3a462cc3d38cf351f3b26cbd763469eeb74ef81"),
    "30b-awq-thinking": ("cyankiwi/Qwen3-30B-A3B-Thinking-2507-AWQ-4bit", "e35a8ccd8d0ca84840d9d1a95712f3c11086c95e"),
}


@contextmanager
def checkpoint(key):
    if key in ("35b-awq-thinking", "35b-awq-off"):
        with weights_for("35b-bf16kv") as path:
            yield path
        return
    # Stage one checkpoint at a time. Results live outside this temporary directory.
    if shutil.disk_usage(WORK).free < 40 * 1024**3:
        raise RuntimeError("Less than 40 GiB free for checkpoint staging")
    with tempfile.TemporaryDirectory(prefix="weights-", dir=WORK) as temp:
        fetch(Path(temp), key, CHECKPOINTS[key])
        yield Path(temp) / key


@contextmanager
def configuration(key, out, *, fp8_kv=False):
    with checkpoint(key) as path:
        env, profile = configure("35b-fp8" if fp8_kv else "35b-bf16kv", path)
        thinking = key != "35b-awq-off"
        env["EVAL_ENABLE_THINKING"] = "1" if thinking else "0"
        if key.startswith("27b-"):
            env["EVAL_FAMILY"] = "qwen38-low"
        if key.startswith("30b-"):
            env["EVAL_FAMILY"] = "qwen3-thinking"
        os.environ.update(env)
        shutil.copyfile(path / "config.json", out / "model-config.json")
        save(out / "configuration.json", dict(profile=profile, environment=env, enable_thinking=thinking,
                                               weights=json.loads((path / "provenance.json").read_text())))
        yield ["bash", str(Path(__file__).with_name("serve.sh")), profile]


def measure_contexts(out, levels=(1, 5), tiers=(1536, 16000), *, count_tokens=None, reset=None):
    from hybrid_bench import histories, trial

    for target in tiers:
        initial = histories(target, max(levels), seed=1, **({"count_tokens": count_tokens} if count_tokens else {}))
        for rep in range(1, 4):
            for sessions in levels:
                path = out / f"t{target}-n{sessions}-r{rep}"
                # trial assigns a fresh cache salt to every burst.
                if reset and not (path / "summary.json").exists():
                    reset()
                result = trial(path, target, initial[:sessions])
                if not result["exact"]:
                    raise ValueError(f"Unmatched observed input lengths in {path}")


def reasoning_probe():
    payload = dict(model="local-model", messages=[{"role": "user", "content":
                   "V balíku je 17 kusů po 23 Kč. Kolik stojí celý balík? Uveď pouze výsledek."}],
                   temperature=0, seed=42, max_tokens=400, stream=True)
    request = urllib.request.Request(URL + "/v1/chat/completions", json.dumps(payload).encode(),
                                     {"Content-Type": "application/json"})
    start = time.monotonic()
    first_reasoning = first_visible = finish = None
    with OPENER.open(request, timeout=300) as response:
        for line in response:
            if not line.startswith(b"data:") or line[5:].strip() == b"[DONE]":
                continue
            for choice in json.loads(line[5:]).get("choices", []):
                delta = choice.get("delta", {})
                elapsed = time.monotonic() - start
                if first_reasoning is None and (delta.get("reasoning_content") or delta.get("reasoning")):
                    first_reasoning = elapsed
                if first_visible is None and delta.get("content"):
                    first_visible = elapsed
                finish = choice.get("finish_reason") or finish
    return dict(first_reasoning_s=first_reasoning, first_visible_s=first_visible, finish_reason=finish)


def evaluate_qwen4():
    from qwen_followup import WORK as previous, cache_reset, clients, cpp_launch, cpp_tokens, gguf_files

    pending = [mode for mode in ("off", "low")
               if not (WORK / "runs" / f"qwen4-{mode}" / "complete").is_file()]
    if not pending:
        return
    with gguf_files() as model:
        for mode in pending:
            out = WORK / "runs" / f"qwen4-{mode}"
            out.mkdir(parents=True, exist_ok=True)
            launch = cpp_launch(model, out, mode)
            shutil.copyfile(previous / "gguf.json", out / "checkpoint.json")
            with serving(f"qwen4-{mode}", out, launch=launch):
                if mode == "low":
                    probe = reasoning_probe()
                    save(out / "reasoning-probe.json", probe)
                    if probe["first_reasoning_s"] is None:
                        raise RuntimeError("Qwen4 low reasoning event missing")
                save(out / "smoke.json", smoke())
                clients(out)
                score = quality(out, "official")
                replay_score(score)
                os.environ["EVAL_STREAM_TIMEOUT_S"] = "900"
                measure_contexts(out, count_tokens=cpp_tokens, reset=lambda: cache_reset("cpp"))
            (out / "complete").touch()


def replay_score(score):
    subprocess.run([str(BUNDLE / ".venv/bin/python"), str(Path(__file__).with_name("replay.py")),
                    "--record-ifeval-variation", str(BUNDLE), str(score)], check=True)


def evaluate(key):
    out = WORK / "runs" / key
    out.mkdir(parents=True, exist_ok=True)
    if (out / "complete").is_file():
        return
    cases = [json.loads(line) for line in (ROOT / "czech-comparison/scenarios/czech-client.jsonl").read_text().splitlines()]
    if len(cases) != 20:
        raise ValueError("Expected the 20 matched Czech client prompts")
    with configuration(key, out) as launch, serving("thinking", out, launch=launch):
        probe = reasoning_probe()
        save(out / "reasoning-probe.json", probe)
        if probe["first_reasoning_s"] is None:
            raise RuntimeError("The engine did not expose a reasoning event on the verification prompt")
        save(out / "smoke.json", smoke())
        replies = []
        for case in cases:
            stats, answer = complete(dict(messages=[{"role": "user", "content": case["prompt"]}],
                                          max_tokens=400, seed=42, temperature=0), 0, case["id"])
            replies.append(dict(id=case["id"], reply=answer["content"], timing=stats))
            save(out / "clients.json", replies)
        for rep in range(1, 4):
            for sessions in (1, 5):
                measure(out / f"repeat-{rep}", "prefix", sessions)
        score = quality(out, "official")
        replay_score(score)
        measure_contexts(out)
    (out / "complete").touch()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key", choices=["35b-awq-thinking", *CHECKPOINTS, "qwen4-matched"])
    args = parser.parse_args()
    if os.environ.get("EVAL_PORT") != "8142":
        parser.error("Use the existing evaluation GPU supervisor")
    if args.key == "qwen4-matched":
        evaluate_qwen4()
    else:
        evaluate(args.key)
