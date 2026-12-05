"""Recompute the L40S checkpoint comparison from its raw timing and scorer evidence."""

import argparse
import json
import statistics
from collections import Counter
from pathlib import Path

from capacity import MAX_TTFT_SECONDS, MIN_USER_TPS
from load import summarize
from quality import SIZES, compare


def read(path):
    return json.loads(path.read_text())


def records(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def matrix(runs):
    rows = []
    for path in sorted(runs.glob("*/*/*/summary.json")):
        model, run, task = path.relative_to(runs).parts[:3]
        if "-agent-" not in task and not task.endswith("-chat"):
            continue
        r = summarize(records(path.with_name("requests.jsonl")))
        samples = records(path.with_name("resources.jsonl"))
        rates = r["session_decode_tps"].values()
        chat = task.endswith("-chat")
        n = 1 if chat else int(task.split("-")[-1])
        rate = min(rates, default=None)
        timing = (
            len(rates) == n
            and rate is not None
            and rate >= MIN_USER_TPS
            and r["ttft_p95"] is not None
            and r["ttft_p95"] <= MAX_TTFT_SECONDS
        )
        statuses = r["statuses"]
        errors = sum(v for s, v in statuses.items() if s not in ("stop", "length"))
        covered = n == r["sessions_attempted"] and (
            r["n"] == 5
            if chat
            else r["n"] == 6 * n and r["recall_attempted"] == r["recall_pass"] == n
        )
        peaks = {
            key: max((s[key] for s in samples if key in s), default=None)
            for key in (
                "gpu_pct",
                "kv_cache_usage_perc",
                "num_requests_waiting",
                "num_preemptions_total",
            )
        }
        preemptions = [
            sample["num_preemptions_total"]
            for sample in samples
            if "num_preemptions_total" in sample
        ]
        rows.append(
            {
                "model": model,
                "run": run,
                "task": task,
                "sessions": n,
                "chat": chat,
                "requests": r["n"],
                "ttft_p50": r["ttft_median"],
                "ttft_p95": r["ttft_p95"],
                "slowest_tps": rate,
                "total_tps": r["aggregate_output_tps"],
                "caps": statuses.get("length", 0),
                "errors": errors,
                "recall": r["recall_pass"],
                "timing_pass": timing,
                "workload_pass": covered and not errors,
                "peaks": peaks,
                "sampled_preemptions": preemptions[-1] - preemptions[0]
                if preemptions
                else None,
            }
        )
    return rows


def quality_results(runs, reference):
    refs = [reference / "quality" / f"baseline-{i}.json" for i in range(1, 4)]
    arms = {"1.5b-bf16": refs}
    for model in ["14b-awq", "14b-bf16", "1.5b-awq"]:
        arms[model] = sorted((runs / model / "precision").glob("score-*.json"))
    for name in ["unloaded", "loaded20"]:
        path = runs / "14b-awq" / "operating-quality" / "quality" / (name + ".json")
        arms["14b-awq-prefix-" + name] = [path] if path.exists() else []
    groups = {}
    for model, paths in arms.items():
        group = [compare(refs, p) for p in paths]
        if group:
            groups[model] = {
                "runs": group,
                "mean": statistics.mean(r["mean"] for r in group),
                "suites": {k: [r["scores"][k] for r in group] for k in SIZES},
                "errors": [
                    sum(s["errors"] for s in read(p)["sets"].values()) for p in paths
                ],
            }
    pairs = {}
    for ref, test in [
        ("1.5b-bf16", "14b-awq"),
        ("14b-bf16", "14b-awq"),
        ("1.5b-bf16", "1.5b-awq"),
    ]:
        if not (arms[ref] and arms[test]):
            continue
        pairs[f"{ref} to {test}"] = []
        for left, right in zip(arms[ref], arms[test]):
            a, b = read(left)["sets"], read(right)["sets"]
            delta = {}
            for suite in ("bfcl", "cs"):
                x, y = a[suite]["records"], b[suite]["records"]
                if [r["id"] for r in x] != [r["id"] for r in y]:
                    raise ValueError(f"{suite} case IDs differ")
                counts = Counter((bool(i["ok"]), bool(j["ok"])) for i, j in zip(x, y))
                delta[suite] = {
                    "gained": counts[False, True],
                    "lost": counts[True, False],
                }
            pairs[f"{ref} to {test}"].append(delta)
    return groups, pairs


def overlap(runs):
    out = runs / "14b-awq" / "operating-quality"
    if not (out / "overlap.json").exists():
        return None
    window = read(out / "overlap.json")
    start, end = window["quality_start"], window["quality_end"]
    events = sorted(records(out / "full-load/sessions.jsonl"), key=lambda e: e["time"])
    prev, active, seconds = start, set(), Counter()
    for e in events:
        t = e["time"]
        if t > end:
            break
        if t > start:
            seconds[len(active)] += t - prev
            prev = t
        if e["event"] == "start":
            active.add(e["session"])
        else:
            active.discard(e["session"])
    seconds[len(active)] += end - prev
    return {
        "duration_seconds": end - start,
        "seconds_by_active": dict(seconds),
        "fraction_20": seconds[20] / (end - start),
    }


def presentation(result, finished):
    rows = result["performance"]
    parts = [
        "# Model comparison on one NVIDIA L40S",
        "",
        "Complete run."
        if finished
        else "Interim results. Only completed workloads and scorer runs appear below.",
        "",
        "## Measured capacity",
        "",
        "Targets are p95 first-token latency ≤ 2 seconds and ≥ 15 output tokens/s for the slowest user. Each timing row uses the six-step agent workload. Recall is measured on its final step. A capped response remains visible even when the session retrieved the expected value.",
        "",
        "| Checkpoint | Serving profile | Sessions | p95 (s) | Slowest (tok/s) | Total (tok/s) | Capped / requests | Errors | Recall | Timing |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in sorted(rows, key=lambda r: (r["model"], r["run"], r["sessions"])):
        if row["chat"] or row["run"] not in ("prefix-1", "baseline-1", "precision"):
            continue
        parts.append(
            f"| {row['model']} | {row['task'].split('-agent-')[0]} | {row['sessions']} | {number_for_report(row['ttft_p95'])} | {number_for_report(row['slowest_tps'])} | {number_for_report(row['total_tps'])} | {row['caps']} / {row['requests']} | {row['errors']} | {row['recall']} / {row['sessions']} | {'pass' if row['timing_pass'] else 'fail'} |"
        )
    parts += [
        "",
        "## Resource pressure at twenty sessions",
        "",
        "Each row summarizes one-second samples. Preemptions are the change in the engine counter from first to last sample.",
        "",
        "| Checkpoint | Serving profile | Peak GPU (%) | Peak KV (%) | Max queued | Preemptions |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        if row["sessions"] == 20 and row["run"] in ("prefix-1", "baseline-1"):
            peak = row["peaks"]
            kv = peak["kv_cache_usage_perc"]
            parts.append(
                f"| {row['model']} | {row['run'][:-2]} | {number_for_report(peak['gpu_pct'])} | {number_for_report(100 * kv if kv is not None else None)} | {number_for_report(peak['num_requests_waiting'])} | {number_for_report(row['sampled_preemptions'])} |"
            )
    parts += [
        "",
        "## Boundary repetitions with prefix caching",
        "",
        "| Checkpoint | Sessions | Run | p95 (s) | Slowest (tok/s) | Capped / requests | Timing and workload |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    repeated = {
        (r["model"], r["sessions"])
        for r in rows
        if r["run"] in ("prefix-2", "prefix-3")
    }
    for row in sorted(rows, key=lambda r: (r["model"], r["sessions"], r["run"])):
        if not (
            row["run"].startswith("prefix-")
            and not row["chat"]
            and (row["model"], row["sessions"]) in repeated
        ):
            continue
        parts.append(
            f"| {row['model']} | {row['sessions']} | {row['run'][-1]} | {number_for_report(row['ttft_p95'])} | {number_for_report(row['slowest_tps'])} | {row['caps']} / {row['requests']} | {'pass' if row['timing_pass'] and row['workload_pass'] else 'fail'} |"
        )
    parts += [
        "",
        "## Quality on the supplied offline suites",
        "",
        "Each entry reports mean scores in percent. Precision-control runs use one scorer worker and disabled prefix caching. The 1.5B BF16 reference uses the original three saved runs. Quality passes when the five-suite mean drops by at most 4 percentage points and each suite drops by at most 10 points relative to that reference.",
        "",
        "| Checkpoint / load | Runs | Math | Instructions | Tool calls | Recall | Czech | Mean | Quality passes | API errors |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for model, group in result["quality"].items():
        fields = [f"{statistics.mean(group['suites'][key]):.2f}" for key in SIZES]
        passes = sum(run["accepted"] for run in group["runs"])
        parts.append(
            "| "
            + " | ".join(
                [
                    model,
                    str(len(group["runs"])),
                    *fields,
                    f"{group['mean']:.2f}",
                    f"{passes}/{len(group['runs'])}",
                    str(sum(group["errors"])),
                ]
            )
            + " |"
        )
    for pair, reps in result["paired_items"].items():
        parts += [
            "",
            f"**{pair}.** "
            + " / ".join(
                f"{suite}: "
                + ", ".join(
                    f"+{rep[suite]['gained']} and −{rep[suite]['lost']}" for rep in reps
                )
                for suite in ("bfcl", "cs")
            )
            + " matched items by repeat.",
        ]
    groups = result["quality"]
    for size in ("1.5b", "14b"):
        bf16, awq = groups.get(size + "-bf16"), groups.get(size + "-awq")
        if not bf16 or not awq:
            continue
        parts += [
            "",
            f"### Effect of 4-bit quantization at {size.upper()}",
            "",
            "Each difference is AWQ minus BF16 in percentage points. The ranges show the minimum and maximum across the available repeats using fixed inputs and seed.",
            "",
            "| Suite | BF16 range (%) | AWQ range (%) | Mean change (pp) |",
            "| --- | ---: | ---: | ---: |",
        ]
        for key in SIZES:
            a, b = bf16["suites"][key], awq["suites"][key]
            delta = statistics.mean(b) - statistics.mean(a)
            parts.append(
                f"| {key} | {min(a):.2f}–{max(a):.2f} | {min(b):.2f}–{max(b):.2f} | {delta:+.2f} |"
            )
        parts += [
            "",
            f"The five-suite mean changed by {awq['mean'] - bf16['mean']:+.2f} percentage points.",
        ]
    overlap_result = result["overlap"]
    if overlap_result:
        parts += [
            "",
            f"All 20 agent sessions were active for {100 * overlap_result['fraction_20']:.3f}% of the {overlap_result['duration_seconds'] / 60:.1f}-minute loaded scorer window.",
        ]
    return "\n".join(parts) + "\n"


def number_for_report(value):
    return "n/a" if value is None else f"{value:.2f}"


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("runs", type=Path)
    p.add_argument("reference", type=Path)
    p.add_argument("--report", type=Path)
    args = p.parse_args()
    groups, paired = quality_results(args.runs, args.reference)
    result = {
        "performance": matrix(args.runs),
        "quality": groups,
        "paired_items": paired,
        "overlap": overlap(args.runs),
    }
    if args.report:
        args.report.write_text(
            presentation(result, (args.runs / "comparison.done").exists())
        )
    print(json.dumps(result, indent=2))
