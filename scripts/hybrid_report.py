"""Recompute the L40S hybrid decision table from saved requests, tasks and scorer files."""

import argparse
import json
import re
import statistics
from pathlib import Path

from hybrid_bench import analyze, observed_start_tokens
from load import summarize
from quality import compare


def read(path):
    return json.loads(path.read_text())


def lines(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


def fmt(value):
    return "—" if value is None else f"{value:.2f}"


def build(root, references):
    table, quality, winners = [], [], []
    for arm in sorted((root / "runs").glob("*")):
        if not arm.is_dir():
            continue
        scores = {}
        for file in sorted(arm.glob("loaded-*/overlap.json")):
            overlap = read(file)
            tier = int(file.parent.name.split("-")[-1])
            actual_tier = observed_start_tokens(file.parent / overlap["traffic"])
            traffic = lines(file.parent / overlap["traffic"] / "sessions.jsonl")
            for slot in range(20):
                chain = [t for t in traffic if t["session"] % 20 == slot]
                if (
                    not chain
                    or min(t["start"] for t in chain) > overlap["start"]
                    or max(t["end"] for t in chain) < overlap["end"]
                ):
                    raise ValueError(
                        f"{file}: incomplete scorer overlap on slot {slot}"
                    )
            requests = [
                r
                for r in lines(file.parent / overlap["traffic"] / "requests.jsonl")
                if overlap["start"] <= r["start"] and r["end"] <= overlap["end"]
            ]
            loaded_phases = {}
            for name, cold in (("cold", True), ("followup", False)):
                subset = [
                    dict(r, session=r["session"] % 20)
                    for r in requests
                    if ((r["step"], r["phase"]) == (1, "call")) == cold
                ]
                if not subset:
                    continue
                stat = summarize(subset)
                rates = stat["session_decode_tps"]
                loaded_phases[name] = {
                    "p95": stat["ttft_p95"],
                    "slowest_tps": min(rates.values()) if len(rates) == 20 else None,
                    "requests": len(subset),
                }
            result = compare(references, file.parent / overlap["scorer"])
            if result != overlap["assignment"]:
                raise ValueError(f"{file}: assignment quality mismatch")
            if overlap["same_size"] is not None:
                same = compare(
                    [arm / "same-size-reference" / f"ref-{i}.json" for i in (1, 2, 3)],
                    file.parent / overlap["scorer"],
                )
                if same != overlap["same_size"]:
                    raise ValueError(f"{file}: same-size quality mismatch")
            accepted = (
                result["accepted"]
                and (overlap["same_size"] or {"accepted": True})["accepted"]
            )
            if actual_tier == tier and accepted:
                scores[tier] = result["mean"]
            quality.append(
                dict(
                    model=arm.name,
                    tier=actual_tier,
                    requested_tier=tier,
                    accepted=accepted,
                    **result["scores"],
                    mean=result["mean"],
                    measured_during_scorer=loaded_phases,
                    sustained_tasks=len(traffic),
                    sustained_correct=sum(t["correct"] for t in traffic),
                    sustained_uncapped=sum(t["uncapped"] for t in traffic),
                )
            )
        groups = {}
        for path in sorted(arm.glob("t*-n*-r*/summary.json")):
            if ".partial-" in path.parent.name:
                continue
            saved = read(path)
            d = path.parent
            raw = analyze(
                lines(d / "requests.jsonl"),
                lines(d / "sessions.jsonl"),
                saved["target"],
                saved["sessions"],
                lines(d / "resources.jsonl"),
            )
            if json.loads(json.dumps(raw)) != {
                k: v for k, v in saved.items() if k != "metrics"
            }:
                raise ValueError(f"Summary mismatch in {path}")
            groups.setdefault((saved["target"], saved["sessions"]), []).append(saved)
        for (tier, n), group in sorted(groups.items()):
            verified = len(group) == 3 and all(r["exact"] for r in group)

            def worst(phase, key, op, group=group):
                vals = [r["phases"][phase][key] for r in group]
                return op(vals) if all(v is not None for v in vals) else None

            item = {
                "model": arm.name,
                "tier": tier,
                "n": n,
                "repeats": len(group),
                "verified_repeats": verified,
                "cold_p95": worst("cold", "ttft_p95", max),
                "warm_p95": worst("followup", "ttft_p95", max),
                "cold_tps": worst("cold", "slowest_tps", min),
                "warm_tps": worst("followup", "slowest_tps", min),
                "correct": sum(r["correct"] for r in group),
                "uncapped": sum(r["uncapped"] for r in group),
                "tasks": n * len(group),
                "correct_per_min": statistics.mean(
                    r["correct_per_minute"] for r in group
                ),
                "timing": verified
                and all(r["cold_pass"] and r["warm_pass"] for r in group),
                "loaded_quality": scores.get(tier) if n == 20 else None,
            }
            peaks = [
                p["input"]
                for m in group
                for p in m["phases"]["all"]["peak_context_tokens_by_session"].values()
                if "input" in p
            ]
            item["smallest_session_peak_input"] = min(peaks, default=None)
            item["largest_session_peak_input"] = max(peaks, default=None)
            item["session_slowest_tps"] = worst("all", "slowest_tps", min)
            item["cold_timing"] = verified and all(r["cold_pass"] for r in group)
            item["warm_timing"] = verified and all(r["warm_pass"] for r in group)
            item["caps"] = sum(r["caps"] for r in group)
            item["errors"] = sum(r["failures"] for r in group)
            item["peak_vram_mib"] = max(
                (r["peak_vram_mib"] for r in group if r["peak_vram_mib"] is not None),
                default=None,
            )
            item["peak_kv_fraction"] = max(
                (r["peak_kv"] for r in group if r["peak_kv"] is not None), default=None
            )
            item["preemptions"] = [
                r["metrics"].get("num_preemptions_total") for r in group
            ]

            def counter_sum(key, group=group):
                values = [r["metrics"].get(key) for r in group]
                return sum(values) if all(v is not None for v in values) else None

            def ratio(top, bottom):
                return top / bottom if top is not None and bottom else None

            item["prefix_hit_fraction"] = ratio(
                counter_sum("prefix_cache_hits_total"),
                counter_sum("prefix_cache_queries_total"),
            )
            for metric in ("queue", "prefill"):
                k = f"request_{metric}_time_seconds"
                item[metric + "_mean_s"] = ratio(
                    counter_sum(k + "_sum"), counter_sum(k + "_count")
                )
            item["qualifies"] = item["timing"] and item["loaded_quality"] is not None
            table.append(item)
            if item["qualifies"]:
                winners.append(item)
    return table, quality, winners


def render(root, dest, refs):
    table, quality, winners = build(root, refs)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "comparison.json").write_text(
        json.dumps({"trials": table, "quality": quality}, indent=2)
    )
    report = ["# Context per agent on one L40S", ""]
    if winners:
        tier = max(r["tier"] for r in winners)
        names = ", ".join(sorted({r["model"] for r in winners if r["tier"] == tier}))
        report.append(
            f"Highest verified 20-agent starting context: **{tier:,} input tokens each** on {names}, with 400 output tokens reserved per request."
        )
    else:
        report.append(
            "No 20-agent starting context has qualified on both latency and loaded quality in the evidence collected so far."
        )
    for name, phase in (
        ("Cold start", "cold_timing"),
        ("Warm follow-up", "warm_timing"),
    ):
        eligible = [
            r
            for r in table
            if r["n"] == 20 and r[phase] and r["loaded_quality"] is not None
        ]
        if eligible:
            tier = max(r["tier"] for r in eligible)
            names = ", ".join(sorted({r["model"] for r in eligible if r["tier"] == tier}))
            report.extend(
                [
                    "",
                    f"{name}: {tier:,} starting input tokens per agent on {names} passed this phase and its concurrent quality gate.",
                ]
            )
    if winners:
        best = max(winners, key=lambda r: r["loaded_quality"])
        fastest = max(winners, key=lambda r: r["correct_per_min"])
        report.extend(
            [
                "",
                f"The highest qualifying loaded mean was {best['loaded_quality']:.2f}% on {best['model']} at {best['tier']:,} tokens. The fastest qualifying point delivered {fastest['correct_per_min']:.2f} correct tasks/minute on {fastest['model']} at {fastest['tier']:,}.",
            ]
        )
    reliable = [r for r in table if r["verified_repeats"] and r["uncapped"] == r["tasks"]]
    if reliable:
        r = max(reliable, key=lambda r: (r["n"], r["tier"]))
        report.extend(
            [
                "",
                f"The highest offered concurrency with every task correct and uncapped across three repeats was {r['n']} on {r['model']} at {r['tier']:,} starting tokens.",
            ]
        )
    report.extend(["", "## Decision by starting context", "",
                   "| Input per agent | Best loaded quality at 20 within both speed targets | Fastest at 20 passing loaded quality (correct jobs/min) | Highest tested load with every job correct and uncapped |",
                   "|---:|---|---|---|"])
    for tier in sorted({r["tier"] for r in table}):
        matched = [r for r in table if r["tier"] == tier and r["verified_repeats"]]
        scored = [r for r in matched if r["n"] == 20 and r["loaded_quality"] is not None]
        best = max((r for r in scored if r["timing"]), key=lambda r: r["loaded_quality"], default=None)
        fastest = max(scored, key=lambda r: r["correct_per_min"], default=None)
        complete = max((r for r in matched if r["uncapped"] == r["tasks"]), key=lambda r: r["n"], default=None)
        best_label = f"{best['model']} ({best['loaded_quality']:.2f}%)" if best else "No verified qualifier"
        speed_label = f"{fastest['model']} ({fastest['correct_per_min']:.2f})" if fastest else "No verified qualifier"
        capacity_label = f"{complete['n']} ({complete['model']})" if complete else "No verified qualifier"
        report.append(f"| {tier:,} | {best_label} | {speed_label} | {capacity_label} |")
    report += [
        "",
        "The first call submits an independently seeded Czech archive sized with the native chat template. Its API usage must equal the tier exactly. Five linked log lookups and a ticket lookup follow. History grows through the remaining eleven requests. Each repetition isolates the cold start using the engine’s cache reset or a fresh cache salt. All figures below are measured on the L40S.",
        "",
        "| Model and cache | Input per agent | Agents | Repeats | Cold p95 s | Follow-up p95 s | Cold slowest tok/s | Follow-up slowest tok/s | Correct / tasks | Correct uncapped | Correct/min |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in table:
        r = row
        report.append(
            f"| {r['model']} | {r['tier']:,} | {r['n']} | {r['repeats']} | {fmt(r['cold_p95'])} | {fmt(r['warm_p95'])} | {fmt(r['cold_tps'])} | {fmt(r['warm_tps'])} | {r['correct']}/{r['tasks']} | {r['uncapped']} | {r['correct_per_min']:.2f} |"
        )
    report += [
        "",
        "Timing takes the worst p95 and the lowest per-user rate across repeats. A dash means the stream did not expose a measurable decode interval for every user. Qualification requires three complete repeats, p95 ≤2.0 s and ≥15 tokens/s per user in both phases, and the concurrent quality gate at that tier.",
        "",
        "## Quality under 20-agent load",
        "",
        "Context is the opening token count from the traffic API records. Earlier runs requested at 1,536 and 16,000 tokens used 597-token openings; their scores cannot qualify the requested tiers.",
        "",
        "| Deployment | Context | Math | Instructions | Tools | Retrieval | Czech | Mean | Gate |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in quality:
        report.append(
            "| "
            + " | ".join(
                [
                    r["model"],
                    str(r["tier"]),
                    *[
                        fmt(r[k])
                        for k in ("gsm8k", "ifeval", "bfcl", "needle", "cs", "mean")
                    ],
                    "pass" if r["accepted"] else "fail",
                ]
            )
            + " |"
        )
    if not quality:
        report += ["", "Concurrent 320-case scorer evidence is pending."]
    for path in sorted((root / "runs").glob("*/loaded-*")):
        if (path / "overlap.json").exists():
            continue
        logs = sorted(path.glob("score-*.log"))
        if logs:
            names = re.findall(
                r"^\[(gsm8k|ifeval|bfcl|needle|cs)\]",
                logs[-1].read_text(errors="replace"),
                re.MULTILINE,
            )
            if names:
                report.extend(
                    [
                        "",
                        f"The latest {path.parent.name} scorer log at {path.name.split('-')[-1]} starting tokens has reached {names[-1]} ({len(set(names))} of five suites started).",
                    ]
                )
    report.extend(
        [
            "",
            "## Device allocation",
            "",
            "| Deployment | Loaded model GiB | Cache budget GiB | Attention block tokens | State page bytes | Recurrent SSM dtype |",
            "|---|---:|---:|---:|---:|---|",
        ]
    )
    fp8_fallback = False
    for arm in sorted((root / "runs").glob("*")):
        met = arm / "startup-metrics.prom"
        if not met.is_file():
            continue
        config = next(
            (
                line
                for line in met.read_text().splitlines()
                if line.startswith("vllm:cache_config_info{")
            ),
            "",
        )
        fields = dict(re.findall(r'(\w+)="([^"]*)"', config))
        log = "\n".join(f.read_text(errors="replace") for f in arm.glob("*-server.log"))
        model = re.findall(r"Model loading took ([0-9.]+) GiB", log)
        cache = re.findall(r"Available KV cache memory: ([0-9.]+) GiB", log)
        report.append(
            f"| {arm.name} | {model[-1] if model else '—'} | {cache[-1] if cache else '—'} | {fields.get('block_size', '—')} | {fields.get('mamba_page_size_padded', '—')} | {fields.get('mamba_ssm_cache_dtype', '—')} |"
        )
        if "Disabling calculate_kv_scales" in log:
            fp8_fallback = True
    report.extend(
        [
            "",
            "The checkpoint recipe applies symmetric four-bit AWQ to routed expert linear weights with groups of 32. It excludes the attention layers, shared experts, routing gates, embeddings and output head. Startup metrics record the recurrent state independently of the attention-cache precision. The checkpoint recipe does not identify a calibration dataset.",
        ]
    )
    report.extend(
        [
            "",
            "## Cache and queue at 20 agents",
            "",
            "| Deployment | Start tokens | Repeats | Prefix tokens reused | Mean queue s | Mean prefill s | Preemptions |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in table:
        if r["n"] != 20:
            continue
        hits = r["prefix_hit_fraction"]
        preempt = r["preemptions"]
        report.append(
            f"| {r['model']} | {r['tier']:,} | {r['repeats']} | {fmt(100 * hits) + '%' if hits is not None else '—'} | {fmt(r['queue_mean_s'])} | {fmt(r['prefill_mean_s'])} | {int(sum(preempt)) if all(x is not None for x in preempt) else '—'} |"
        )
    if fp8_fallback:
        report.extend(
            [
                "",
                "The FP8 launch requested calculated E4M3 scales. vLLM disabled runtime calibration for this recurrent architecture and used its default scale of 1.0. The FP8 quality rows correspond to that effective setting.",
            ]
        )
    if quality:
        report.extend(
            [
                "",
                "## Timing while the scorer shares the GPU",
                "",
                "These rows use agent requests submitted and finished inside the official scoring interval. The scorer adds one concurrent client to the 20 renewing agent slots.",
                "",
                "| Deployment | Start tokens | Cold p95 s | Follow-up p95 s | Follow-up slowest tok/s | Correct / tasks across offered load |",
                "|---|---:|---:|---:|---:|---:|",
            ]
        )
        for r in quality:
            phases = r["measured_during_scorer"]
            report.append(
                f"| {r['model']} | {r['tier'] if r['tier'] is not None else 'unverified'} | {fmt(phases.get('cold', {}).get('p95'))} | {fmt(phases.get('followup', {}).get('p95'))} | {fmt(phases.get('followup', {}).get('slowest_tps'))} | {r['sustained_correct']}/{r['sustained_tasks']} |"
            )
    report += [
        "",
        "The 35B same-size BF16 weight reference exceeds device memory. Its isolated four-bit quality loss remains unknown. Raw per-request replies, task checks, GPU samples, launch logs and scorer records are in the associated runs directory.",
    ]
    audit = dest.parent / "approach-audit/hybrid-bf16-1536-language-replay.json"
    if audit.is_file():
        counts = read(audit)["credited_instruction_counts"]
        report.extend(["", "## Offline scorer check", "",
                       f"One independent replay reproduced the saved BF16 result at 1,536 tokens. Another changed one of 145 IFEval instruction verdicts. "
                       f"In 100 checks of case 2908 on the same saved reply, the language-sensitive checker awarded both instructions {counts.get('2', 0)} times and one instruction {counts.get('1', 0)} times. "
                       "The original five-suite mean is 96.13%. Either verdict passes the assignment quality threshold."])
    (dest / "comparison.md").write_text("\n".join(report) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs", type=Path)
    p.add_argument("delivery", type=Path)
    p.add_argument("reference_directory", type=Path)
    a = p.parse_args()
    render(
        a.runs,
        a.delivery,
        [a.reference_directory / f"baseline-{i}.json" for i in (1, 2, 3)],
    )
