"""Measure synchronized first calls and their eleven linked follow-ups on one endpoint."""

import concurrent.futures
import importlib.util
import json
import random
import threading
import time
import uuid

from experiment import save
from frontier_context import tokens
from frontier_workload import LOG_QUESTION, counters, delta, session
from load import BUNDLE, percentile, sampler, summarize


def scenario():
    spec = importlib.util.spec_from_file_location(
        "hybrid_case", BUNDLE / "agent_scenar.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def observed_start_tokens(traffic):
    """Return one verified opening length shared by every recorded session."""
    with (traffic / "sessions.jsonl").open() as stream:
        sessions = {json.loads(line)["session"] for line in stream}
    starts = {}
    with (traffic / "requests.jsonl").open() as stream:
        for line in stream:
            row = json.loads(line)
            if row["step"] == 1 and row["phase"] == "call":
                if row["session"] in starts:
                    return None
                starts[row["session"]] = row.get("prompt_tokens")
    if set(starts) != sessions or len(sessions) < 20:
        return None
    counts = set(starts.values())
    return counts.pop() if len(counts) == 1 else None


def histories(target, n, seed, *, count_tokens=tokens):
    mod = scenario()
    ticket = json.loads((BUNDLE / "vzor_request.json").read_text())

    def build(i):
        case = mod.build_session(seed=i + 1, target_tokens=1000)
        rng = random.Random(seed + i)
        lines = mod.gen_log(rng, 4 * target).splitlines()
        tools = case["tools"] + ticket["tools"]

        def history(k, pad=0):
            return [
                {"role": "system", "content": case["system"]},
                {
                    "role": "user",
                    "content": f"Archiv relace {seed + i}.\n"
                    + "\n".join(lines[:k])
                    + " x" * pad,
                },
                {"role": "assistant", "content": "Archiv jsem přijal."},
            ]

        def count(messages):
            return count_tokens(messages + [{"role": "user", "content": LOG_QUESTION}], tools)

        lo, hi = 0, len(lines)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if count(history(mid)) <= target:
                lo = mid
            else:
                hi = mid - 1
        pad = target - count(history(lo))
        if pad < 0:
            raise ValueError(f"{target} tokens do not fit the native template")
        for _ in range(5):
            h = history(lo, pad)
            diff = target - count(h)
            if diff == 0:
                return h
            pad += diff
            if pad < 0:
                break
        raise ValueError(f"Unable to construct exactly {target} input tokens")

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        initial = list(pool.map(build, range(n)))
    return initial


def analyze(rows, tasks, target, n, resources):
    if (
        len(rows) != n * 12
        or len(tasks) != n
        or len({r["session"] for r in tasks}) != n
    ):
        raise ValueError("Incomplete six-step evidence")
    cold = [r for r in rows if r["step"] == 1 and r["phase"] == "call"]
    warm = [r for r in rows if (r["step"], r["phase"]) != (1, "call")]
    expected_tokens = [target] * n if isinstance(target, int) else target
    exact = len(cold) == n and len(expected_tokens) == n and all(
        r["prompt_tokens"] == expected_tokens[r["session"]] for r in cold
    )
    expected = {
        (i, step, phase)
        for i in range(n)
        for step in range(1, 7)
        for phase in ("call", "answer")
    }
    if {(r["session"], r["step"], r["phase"]) for r in rows} != expected:
        raise ValueError("Missing or repeated session step")
    phases = {}
    for name, group in (("cold", cold), ("followup", warm), ("all", rows)):
        s = summarize(group)
        rates = list(s["session_decode_tps"].values())
        s["slowest_tps"] = min(rates) if len(rates) == n else None
        s["all_outputs"] = all(
            r["ttft"] is not None and r["status"] in ("stop", "length", "tool_calls")
            for r in group
        )
        phases[name] = s

    def phase_pass(label):
        s = phases[label]
        return bool(
            exact
            and s["all_outputs"]
            and s["ttft_p95"] is not None
            and s["ttft_p95"] <= 2
            and s["slowest_tps"] is not None
            and s["slowest_tps"] >= 15
        )

    duration = max(t["end"] for t in tasks) - min(t["scheduled"] for t in tasks)
    correct = sum(t["correct"] for t in tasks)
    return {
        "target": target,
        "sessions": n,
        "output_reserve": 400,
        "exact": exact,
        "phases": phases,
        "correct": correct,
        "uncapped": sum(t["uncapped"] for t in tasks),
        "correct_per_minute": 60 * correct / duration,
        "task_duration_p95_s": percentile(
            [t["end"] - t["scheduled"] for t in tasks], 0.95
        ),
        "cold_pass": phase_pass("cold"),
        "warm_pass": phase_pass("followup"),
        "caps": sum(r["status"] == "length" for r in rows),
        "failures": sum(
            r["status"] not in ("stop", "length", "tool_calls") for r in rows
        ),
        "peak_vram_mib": max(
            (r["used_mib"] for r in resources if "used_mib" in r), default=None
        ),
        "peak_kv": max(
            (r["kv_cache_usage_perc"] for r in resources if "kv_cache_usage_perc" in r),
            default=None,
        ),
    }


def trial(out, target, initial, seed=1, *, transform=None):
    if (out / "summary.json").is_file():
        return json.loads((out / "summary.json").read_text())
    if out.exists():
        out.rename(out.with_name(out.name + f".partial-{time.time_ns()}"))
    out.mkdir(parents=True)
    save(
        out / "inputs.json",
        {"histories": initial, "generator_seed": seed, "chunk_target": 1000},
    )
    n = len(initial)
    mod = scenario()
    ticket = json.loads((BUNDLE / "vzor_request.json").read_text())
    cases = [mod.build_session(seed=seed + i, target_tokens=1000) for i in range(n)]
    stopped = threading.Event()
    sampler_thread = threading.Thread(
        target=sampler, args=(out / "resources.jsonl", stopped)
    )
    sampler_thread.start()
    salt = uuid.uuid4().hex
    start = []
    barrier = threading.Barrier(n, action=lambda: start.append(time.time()))

    def work(i):
        barrier.wait()
        history = initial[i] if transform is None else transform(initial[i])
        return session(cases[i], ticket, i, 400, False, salt, out, start[0], history)

    try:
        before = counters()
        with concurrent.futures.ThreadPoolExecutor(n) as pool:
            tasks = list(pool.map(work, range(n)))
        metrics = delta(before, counters())
    finally:
        stopped.set()
        sampler_thread.join()

    def read(name):
        return [json.loads(s) for s in (out / name).read_text().splitlines()]

    result = analyze(read("requests.jsonl"), tasks, target, n, read("resources.jsonl"))
    result["metrics"] = metrics
    save(out / "summary.json", result)
    print(
        out.name,
        n,
        target,
        "exact",
        result["exact"],
        "p95",
        [round(result["phases"][p]["ttft_p95"] or 0, 2) for p in ("cold", "followup")],
        flush=True,
    )
    return result
