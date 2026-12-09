"""Stage the remaining quality screens, then spend finalist GPU time on measured contenders."""

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from experiment import quality, save, serving
from frontier_context import measure as context_probe
from frontier_screen import REVS, STAGE, WORK, bench, configure, screen
from load import ROOT, append
from quality import compare

DIR = WORK / "runs"
BASE = ROOT / "runs/evaluation/quality"
LEDGER = WORK / "ledger.jsonl"


def event(**data):
    append(LEDGER, dict(time=time.time(), **data))


def attempt(label, fn):
    event(experiment=label, status="starting")
    try:
        fn()
        event(experiment=label, status="complete")
        return True
    except Exception as exc:
        event(experiment=label, status="failed", reason=str(exc))
        print(label, repr(exc), flush=True)
        return False


def stage(key):
    # Only rotate the verified downloads created for this experiment in its own tmpfs directory.
    for other in REVS:
        p = STAGE / other
        if other != key and (p / "provenance.json").is_file():
            shutil.rmtree(p)


def references(key):
    size = key.split("-")[0]
    if size == "1.5b":
        return [BASE / f"baseline-{i}.json" for i in (1, 2, 3)]
    if size == "14b":
        return [
            ROOT / f"comparison/runs/14b-bf16/precision/score-{i}.json"
            for i in (1, 2, 3)
        ]
    return [
        DIR / (size + "-bf16" if size != "ctu" else "ctu") / f"ref-{i}.json"
        for i in (1, 2, 3)
    ]


def scorefile(key):
    if key == "1.5b-bf16":
        return BASE / "prefix.json"
    if key == "14b-awq":
        return ROOT / "comparison/runs/14b-awq/operating-quality/quality/unloaded.json"
    return DIR / key / "score.json"


def timing(s):
    rates = s["session_decode_tps"].values()
    return (
        len(rates) == s["sessions"]
        and s["ttft_p95"] is not None
        and s["ttft_p95"] <= 2
        and min(rates) >= 15
        and all(k in ("stop", "length", "tool_calls") for k in s["statuses"])
    )


def read(path):
    return json.loads(path.read_text())


def loaded(out):
    if (out / "loaded/summary.json").is_file() and (
        out / "full-quality.json"
    ).is_file():
        return
    stop = out / "stop-load"
    stop.unlink(missing_ok=True)
    path = out / "loaded"
    if path.exists():
        path.rename(out / f"loaded.partial-{time.time_ns()}")
    existing = out / "full-quality.json"
    if existing.exists():
        existing.rename(out / f"score.partial-{time.time_ns()}")
    proc = subprocess.Popen(
        [
            sys.executable,
            str(Path(__file__).with_name("frontier_workload.py")),
            str(path),
            "--sessions",
            "20",
            "--until",
            str(stop),
        ]
    )
    try:
        deadline = time.monotonic() + 300
        while not (path / "requests.jsonl").exists():
            if proc.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError("no offered traffic")
            time.sleep(0.5)
        begin = time.time()
        quality(out, "full-quality")
        end = time.time()
        if proc.poll() is not None:
            raise RuntimeError("offered load stopped during scoring")
        save(out / "overlap.json", dict(begin=begin, end=end))
    finally:
        stop.touch()
        code = proc.wait()
    if code:
        raise RuntimeError(f"load process exited {code}")


def main():
    keys = [
        "3b-bf16",
        "3b-awq",
        "3b-int8",
        "7b-bf16",
        "7b-awq",
        "7b-int8",
        "ctu",
        "1.5b-bf16",
        "14b-awq",
    ]

    def do_screen(key):
        if not (DIR / key / "screen.done").exists():
            stage(key)
            screen(key)

    for k in keys:
        attempt("screen/" + k, lambda k=k: do_screen(k))

    def rank(keys):
        rows = []
        for k in keys:
            f = DIR / k / "screen-20/summary.json"
            if not f.exists() or not scorefile(k).exists():
                continue
            gate = compare(references(k), scorefile(k))
            original = compare(references("1.5b-bf16"), scorefile(k))
            rate = read(f)
            rows.append(
                dict(
                    key=k,
                    quality=gate["mean"],
                    accepted=gate["accepted"] and original["accepted"],
                    timing=timing(rate),
                    correct=rate["correct"],
                    useful=rate["correct_per_minute"],
                    slow=min(rate["session_decode_tps"].values(), default=0),
                )
            )
        return sorted(
            rows,
            key=lambda x: (x["accepted"], x["timing"], x["quality"], x["useful"]),
            reverse=True,
        )

    rows = rank(keys)
    mids = [r for r in rows if r["key"] in REVS]
    if not mids:
        raise RuntimeError("No measured mid-size candidate")
    extra = mids[0]["key"].split("-")[0] + "-int4"
    attempt("screen/" + extra, lambda: do_screen(extra))
    keys.append(extra)
    rows = rank(keys)
    save(WORK / "screen-ranking.json", rows)
    eligible = [r for r in rows if r["accepted"]]
    mid = next(r["key"] for r in eligible if r["key"] in REVS)
    # Include the fast and high-quality extremes plus the best mid-size screen.
    finalists = list(
        dict.fromkeys(
            [
                eligible[0]["key"],
                max(eligible, key=lambda x: x["slow"])["key"],
                mid,
                max(eligible, key=lambda x: x["quality"])["key"],
            ]
        )
    )
    for size in ("3b-", "7b-"):
        candidate = next(
            (r["key"] for r in eligible if r["key"].startswith(size)), None
        )
        if candidate and candidate not in finalists:
            finalists.append(candidate)
    for r in rows:
        if r["key"] not in finalists:
            event(
                experiment=r["key"],
                status="eliminated",
                reason="Quality gate failed"
                if not r["accepted"]
                else "Did not lead its size or the measured speed and quality extremes",
            )
    save(WORK / "finalists.json", finalists)
    configs = []

    def config(k, cache, budget, slots=32, fp8=False, mode="grid", flashinfer=False):
        stage(k)
        paired_backend = flashinfer or mode == "kv"
        configure(k, budget, slots, fp8, paired_backend)
        out = DIR / k / f"{mode}-{cache}-{budget}-{slots}-kv{8 if fp8 else 16}"
        out.mkdir(exist_ok=True)
        save(
            out / "runtime.json",
            dict(
                flashinfer=paired_backend,
                fp8=fp8,
                cache=cache,
                budget=budget,
                slots=slots,
            ),
        )
        if not (out / "armed.done").exists():
            with serving(cache, out):
                bench(out / "burst20", 20)
                if mode == "kv":
                    for target in (10000, 16000):
                        bench(out / f"target-{target}", 20, target=target)
            (out / "armed.done").touch()
        return out

    for k in finalists:
        for cache in ("baseline", "prefix"):
            for budget in (2048, 8192):
                out = DIR / k / f"grid-{cache}-{budget}-32-kv16"
                if attempt(
                    str(out.relative_to(WORK)), lambda: config(k, cache, budget)
                ):
                    configs.append((k, cache, budget, 32, False, out))
    for k in {mid, "14b-awq"}:
        for fp8 in (False, True):
            out = DIR / k / f"kv-prefix-8192-32-kv{8 if fp8 else 16}"
            if attempt(
                str(out.relative_to(WORK)),
                lambda: config(k, "prefix", 8192, 32, fp8, "kv"),
            ):
                if k in finalists:
                    configs.append((k, "prefix", 8192, 32, fp8, out))

    def merit(c):
        k, cache, budget, slots, fp8, out = c
        s = read(out / "burst20/summary.json")
        return (
            timing(s),
            s["correct_per_minute"],
            min(s["session_decode_tps"].values(), default=0),
            -s["ttft_p95"],
        )

    def best(k):
        return max((c for c in configs if c[0] == k), key=merit)

    candidates = [best(k) for k in finalists if any(c[0] == k for c in configs)]
    winner = max(
        candidates,
        key=lambda c: (
            merit(c)[0],
            next(r["quality"] for r in rows if r["key"] == c[0]),
            merit(c),
        ),
    )
    k, cache, budget, _, fp8, winning_parent = winner
    for slots in (8, 16):
        out = DIR / k / f"admit-{cache}-{budget}-{slots}-kv{8 if fp8 else 16}"
        if attempt(
            str(out.relative_to(WORK)),
            lambda: config(
                k,
                cache,
                budget,
                slots,
                fp8,
                "admit",
                read(winning_parent / "runtime.json")["flashinfer"],
            ),
        ):
            configs.append((k, cache, budget, slots, fp8, out))
    candidates = [best(k) for k in finalists if any(c[0] == k for c in configs)]
    save(
        WORK / "final-configs.json",
        [list(c[:-1]) + [str(c[-1].relative_to(WORK))] for c in candidates],
    )
    for k, cache, budget, slots, fp8, parent in candidates:

        def finish():
            stage(k)
            configure(
                k, budget, slots, fp8, read(parent / "runtime.json")["flashinfer"]
            )
            out = parent / "final"
            out.mkdir(exist_ok=True)
            with serving(cache, out):
                for n in (1, 5, 10, 20):
                    for rep in (1, 2, 3):
                        bench(out / f"n{n}-r{rep}", n)
                quality(out, "unloaded")
                loaded(out)

        attempt("final/" + k, finish)
    passing = []
    for c in candidates:
        f = c[-1] / "final/full-quality.json"
        if not f.exists():
            continue
        gate = compare(references(c[0]), f)
        if gate["accepted"] and compare(references("1.5b-bf16"), f)["accepted"]:
            speeds = [
                timing(read(c[-1] / f"final/n20-r{i}/summary.json")) for i in (1, 2, 3)
            ]
            passing.append((all(speeds), gate["mean"], c))
    if not passing:
        raise RuntimeError("No finalist with completed quality")
    _, _, winner = max(passing, key=lambda r: (r[0], r[1]))
    k, cache, budget, slots, fp8, parent = winner
    save(
        WORK / "extended-config.json",
        list(winner[:-1]) + [str(parent.relative_to(WORK))],
    )
    stage(k)
    configure(k, budget, slots, fp8, read(parent / "runtime.json")["flashinfer"])
    out = parent / "extensions"
    out.mkdir(exist_ok=True)
    with serving(cache, out):
        for cap in (400, 800):
            for schema in (False, True):
                attempt(
                    f"cap-{cap}-{schema}",
                    lambda: bench(out / f"cap-{cap}-{schema}", 20, cap, schema),
                )
        attempt("mixed-fcfs", lambda: bench(out / "mixed-fcfs", 20, mixed=True))
        attempt("context-by-turn", lambda: context_probe(out / "context"))
    os.environ["EVAL_SCHEDULING_POLICY"] = "priority"
    try:
        with serving(cache, out):
            attempt(
                "mixed-priority",
                lambda: bench(out / "mixed-priority", 20, mixed=True, priority=True),
            )
    finally:
        os.environ.pop("EVAL_SCHEDULING_POLICY", None)
    event(experiment="vllm matrix", status="complete")


if __name__ == "__main__":
    main()
