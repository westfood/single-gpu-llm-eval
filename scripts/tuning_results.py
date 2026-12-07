"""Recompute the L40S tuning evidence from completed request streams and blind grades."""

import json
from pathlib import Path
from statistics import median

from load import percentile, summarize
from quality import scores


def read(path):
    return json.loads(path.read_text())


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def load_result(path):
    rows = lines(path / "requests.jsonl")
    stats = summarize(rows)
    recorded = read(path / "summary.json")
    if (
        recorded["statuses"] != stats["statuses"]
        or recorded["ttft_p95"] != stats["ttft_p95"]
    ):
        raise ValueError(f"Summary mismatch: {path}")
    ok = [r for r in rows if r["status"] in ("stop", "length", "tool_calls")]
    gaps = [g for r in ok for g in r["output_event_gaps_s"]]
    starts = [r for r in rows if r["step"] == 1]
    resources = lines(path / "resources.jsonl")
    counters = recorded.get("prefix_counter_delta", {})
    q = counters.get("prefix_cache_queries_total", 0)
    h = counters.get("prefix_cache_hits_total")
    planned = starts[0]["concurrency"] * 6
    minrate = min(stats["session_decode_tps"].values(), default=None)
    good = (
        len(ok) == planned
        and stats["recall_pass"] == len(starts)
        and len(stats["session_decode_tps"]) == len(starts)
    )
    return {
        "attempted": len(rows),
        "successful": len(ok),
        "planned": planned,
        "recall": stats["recall_pass"],
        "agents": len(starts),
        "statuses": stats["statuses"],
        "duration_s": stats["duration_s"],
        "ttft_p95_s": stats["ttft_p95"],
        "slowest_tps": minrate,
        "gate": bool(
            good and minrate is not None and minrate >= 15 and stats["ttft_p95"] <= 2
        ),
        "visible_gaps": len(gaps),
        "gap_p95_s": percentile(gaps, 0.95),
        "gap_max_s": max(gaps, default=None),
        "above_1s_gaps": sum(g > 1 for g in gaps),
        "opening_ttft_median_s": median(
            r["ttft"] for r in starts if r["ttft"] is not None
        )
        if any(r["ttft"] is not None for r in starts)
        else None,
        "opening_start_spread_s": max(r["start"] for r in starts)
        - min(r["start"] for r in starts),
        "errors": [
            {
                "session": r["session"],
                "step": r["step"],
                "status": r["status"],
                "seconds": r["duration"],
            }
            for r in rows
            if r not in ok
        ],
        "queue_only_samples": sum(
            r.get("num_requests_waiting", 0) > 0 and r.get("num_requests_running") == 0
            for r in resources
        ),
        "samples": len(resources),
        "peak_waiting": max(
            (r.get("num_requests_waiting", 0) for r in resources), default=0
        ),
        "peak_running": max(
            (r.get("num_requests_running", 0) for r in resources), default=0
        ),
        "peak_kv_fraction": max(
            (r["kv_cache_usage_perc"] for r in resources if "kv_cache_usage_perc" in r),
            default=None,
        ),
        "preemptions_delta": (
            max(totals) - min(totals)
            if (
                totals := [
                    r["num_preemptions_total"]
                    for r in resources
                    if "num_preemptions_total" in r
                ]
            )
            else None
        ),
        "prefix_counters": counters,
        "prefix_hit_pct": 100 * h / q if q and h is not None else None,
    }


def client_rates(prior, review):
    grades, keys = (read(review / f"{name}.json") for name in ("grades", "key"))
    results = {}
    for model in sorted(set(keys.values())):
        clients = read(prior / model / "clients.json")
        labels = [label for label, name in keys.items() if name == model]
        assert len(labels) == len(clients) == 20
        assert {k[:-1] for k in labels} == {r["id"] for r in clients}
        ready = sum(
            all(grades[k][d] == 2 for d in ("facts", "action", "czech")) for k in labels
        )
        timed = [r["timing"] for r in clients]
        window = max(r["end"] for r in timed) - min(r["start"] for r in timed)
        results[model] = {
            "ready": ready,
            "attempts": len(timed),
            "window_s": window,
            "ready_per_gpu_hour": 3600 * ready / window,
        }
    return results


def collect(root):
    runs = root / "runs/inference-tuning"
    prior = root / "runs/czech-comparison"
    review = root / "delivery/czech-comparison"
    work = {
        str(p.parent.relative_to(runs)): load_result(p.parent)
        for p in sorted(runs.rglob("summary.json"))
    }
    candidate = runs / "gemma/fp8-slots32/score.json"
    baseline = prior / "gemma/score.json"
    quality = {"bf16": scores(baseline)}
    if candidate.exists():
        if read(candidate)["integrita"] != read(baseline)["integrita"]:
            raise ValueError("Scorer or dataset fingerprint changed")
        quality["fp8"] = scores(candidate)
        quality["delta_pp"] = {
            k: v - quality["bf16"][k] for k, v in quality["fp8"].items()
        }
    return {
        "workloads": work,
        "sequential_client_replies": client_rates(prior, review),
        "gemma_quality": quality,
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    result = collect(root)
    (root / "delivery/inference-tuning.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )
