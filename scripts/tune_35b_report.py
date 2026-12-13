"""Rebuild the vLLM trial table from a study directory, including failed speed tests."""

import argparse
import csv
import json
from pathlib import Path
from statistics import median

from cra_checks import require, verify_load
from load import percentile, summarize
from quality import compare
from results import lines, read, scoring_overlap
from tune_35b import describe, digest


def check_burst(rows, profile, n):
    pairs = {(s, step) for s in range(n) for step in range(1, 7)}
    require(
        len(rows) == len(pairs) and {(r["session"], r["step"]) for r in rows} == pairs,
        f"{profile}: incomplete or duplicate turns",
    )
    for r in rows:
        require(
            r["profile"] == profile
            and r["concurrency"] == n
            and r["session"] == r["slot"] == r["seed"] - 1
            and r["requested_max_tokens"] == 400
            and r["tool_result_count"] == min(r["step"], 5)
            and (r["step"] == 6) == ("recall" in r),
            f"{profile}: unexpected agent workload",
        )


def timing(path, profile, n, mode):
    rows = lines(path / "requests.jsonl")
    if mode != "sustained":
        check_burst(rows, profile, n)
    stats = summarize(rows)
    if profile != "prefix":  # Original capture predates the through-DONE rate fix.
        saved = read(path / "summary.json")
        for key, value in json.loads(json.dumps(stats)).items():
            require(value == saved[key], f"{path}: inconsistent {key}")
    sessions = stats["sessions_attempted"]
    result = describe(stats, sessions)
    rates = stats["session_decode_tps"].values()
    starts = [r for r in rows if r["step"] == 1]
    zero = min(r["start"] for r in starts)
    # A gateway delaying an already-arrived burst must count that wait on step one.
    adjusted = [
        r["ttft"] + (r["start"] - zero if r["step"] == 1 else 0)
        for r in rows
        if r["ttft"] is not None
    ]
    resources = lines(path / "resources.jsonl")

    def peak(key):
        return max((r[key] for r in resources if key in r), default=None)

    return {
        "mode": mode,
        "offered": n,
        "sessions": sessions,
        "turns": len(rows),
        "p95_s": result["p95"],
        "min_tps": result["slowest"],
        "max_tps": max(rates, default=None),
        "users_ge_15": sum(v >= 15 for v in rates),
        "recall": result["recall"],
        "stops": stats["statuses"].get("stop", 0),
        "capped": stats["statuses"].get("length", 0),
        "burst_pass": result["speed_and_recall"] if mode == "burst" else None,
        "first_turn_within_2s": sum(r["ttft"] is not None and r["ttft"] <= 2 for r in starts),
        "later_over_2s": sum(r["step"] > 1 and (r["ttft"] or 0) > 2 for r in rows),
        "start_spread_s": max(r["start"] for r in starts) - zero if mode != "sustained" else None,
        "queued_p95_s": percentile(adjusted, 0.95) if mode == "paced" else None,
        "aggregate_tps": result["aggregate"],
        "duration_s": stats["duration_s"],
        "peak_input": result["tokens"],
        "peak_running": peak("num_requests_running"),
        "peak_waiting": peak("num_requests_waiting"),
        "peak_kv": peak("kv_cache_usage_perc"),
        "peak_gpu_pct": peak("gpu_pct"),
        "peak_mib": peak("used_mib"),
    }


def checked_quality(score, refs, audit):
    panel = audit[digest(score)]
    require(
        [r["seed"] for r in panel] == list(range(20)) and any(not r["changed"] for r in panel),
        f"{score}: missing replay",
    )
    errors = sum(s["errors"] for s in read(score)["sets"].values())
    in_scope = all(set(r["changed"]) <= {"ifeval_3608"} for r in panel)
    return compare(refs, score), errors, in_scope


def steady_state(events, rows, window):
    """Include whole sessions inside the timed interval, excluding startup and drain."""
    starts = {
        e["session"] for e in events if e["event"] == "start" and e["time"] >= window["start"]
    }
    ends = {e["session"] for e in events if e["event"] == "end" and e["time"] <= window["end"]}
    inside = starts & ends
    if not inside:
        return None
    stats = summarize([r for r in rows if r["session"] in inside])
    rates = stats["session_decode_tps"].values()
    require(
        len(rates) == len(inside) and stats["timed_turns"] == 6 * len(inside),
        "Incomplete steady-state timing",
    )
    return {
        "seconds": window["end"] - window["start"],
        "sessions": len(inside),
        "turns": stats["n"],
        "statuses": stats["statuses"],
        "recall": stats["recall_pass"],
        "p95_s": stats["ttft_p95"],
        "min_tps": min(rates),
        "median_tps": median(rates),
        "max_tps": max(rates),
        "users_ge_15": sum(rate >= 15 for rate in rates),
    }


def trial(root, job, d, refs, *, verify_steady=False):
    profile = d.name
    audit = read(root / f"{job}-audit.json")
    mode = "burst"
    if job == "reference":
        profile = "prefix"
        repeats = [d]
    else:
        cfg = read(d / "config.json")
        ref = read(root / "reference.json")
        require(
            cfg["inputs"] == ref["bundle_sha256"]
            and cfg["weights"] == ref["weights"]["revision"]
            and cfg["refs"] == [digest(p) for p in refs],
            f"{d}: reference mismatch",
        )
        for name, sha in cfg["files"].items():
            require(digest(root / f"{job}-source" / name) == sha, f"{d}: {name} changed")
        ticket = read(d / "ticket.json")
        require(ticket["tool_ok"] and ticket["final_ok"], f"{d}: ticket smoke failed")
        if float(cfg["env"]["EVAL_ARRIVAL_SPACING_S"]):
            mode = "paced"
        repeats = sorted(d.glob("r[0-9]*"))
        require(repeats and (d / "complete").exists(), f"{d}: unfinished run")
        require(
            {r.name for r in repeats} == {f"r{i + 1}" for i in range(cfg.get("repeats", 1))},
            f"{d}: repeat count mismatch",
        )
        require(
            bool(cfg.get("loaded")) == (d / "full-load").is_dir()
            and bool(cfg.get("sustain_seconds")) == (d / "traffic20").is_dir(),
            f"{d}: unexpected load evidence",
        )
    gate, errors, replay_ok = checked_quality(d / f"quality/{profile}.json", refs, audit)
    if job != "reference":
        require(gate == read(d / "gate.json"), f"{d}: quality mismatch")
    base = dict(
        job=job,
        config=profile,
        quality_pct=gate["mean"],
        quality_ok=gate["accepted"],
        strict_replay=replay_ok,
        errors=errors,
        **gate["scores"],
        coverage_pct=None,
        inflight_pct=None,
    )
    for rep in repeats:
        for n in (1, 5, 10, 20):
            yield dict(
                base, repeat=rep.name, **timing(rep / f"{profile}-agent-{n}", profile, n, mode)
            )
    if (d / "traffic20").is_dir():
        path = d / "traffic20"
        window = read(path / "window.json")
        span = window["end"] - window["start"]
        require(span >= cfg["sustain_seconds"], f"{path}: incomplete interval")
        events = lines(path / "sessions.jsonl")
        rows = lines(path / "requests.jsonl")
        overlap = verify_load(
            {"profile": profile, "quality_start": window["start"], "quality_end": window["end"]},
            events,
            rows,
        )
        steady = steady_state(events, rows, window)
        if verify_steady:
            require(steady == read(d / "steady.json"), f"{d}: steady-state results differ")
        else:
            (d / "steady.json").write_text(json.dumps(steady, indent=2) + "\n")
        # This interval has no concurrent scorer. Leave the score cells empty.
        yield dict(
            job=job,
            config=profile,
            repeat="traffic",
            coverage_pct=100 * overlap["seconds_by_active_sessions"][20] / span,
            inflight_pct=100 * overlap["seconds_by_active_requests"][20] / span,
            **timing(path, profile, 20, "sustained"),
        )
    if (d / "full-load").exists():
        overlap = scoring_overlap(d)
        gate, errors, replay_ok = checked_quality(d / "quality/loaded20.json", refs, audit)
        require(gate == read(d / "loaded-gate.json"), f"{d}: loaded quality mismatch")
        span = overlap["quality_end"] - overlap["quality_start"]
        yield dict(
            base,
            repeat="loaded",
            quality_pct=gate["mean"],
            quality_ok=gate["accepted"],
            strict_replay=replay_ok,
            errors=errors,
            **gate["scores"],
            coverage_pct=100 * overlap["seconds_by_active_sessions"][20] / span,
            inflight_pct=100 * overlap["seconds_by_active_requests"][20] / span,
            **timing(d / "full-load", profile, 20, "sustained"),
        )


def collect(root):
    refs = [root / f"reference/quality/baseline-{i}.json" for i in range(1, 4)]
    yield from trial(root, "reference", root / "reference", refs)
    for source in sorted(root.glob("*-source")):
        job = source.name.removesuffix("-source")
        for cfg in sorted((root / job).glob("*/config.json")):
            if (cfg.parent / "failure.txt").exists():
                require(not (cfg.parent / "complete").exists(), f"{cfg}: conflicting status")
                print(job, cfg.parent.name, (cfg.parent / "failure.txt").read_text().strip())
                continue
            yield from trial(root, job, cfg.parent, refs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    args = parser.parse_args()
    rows = list(collect(args.study))
    with (args.study / "trials.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Checked {len(rows)} workloads")
