"""Recompute the selected deployment's assignment tables or an explicitly partial reference."""

import argparse
import json
import re
import statistics
from html import escape
from pathlib import Path

from cra_protocol import LEVELS
from capacity import MAX_TTFT_SECONDS, MIN_USER_TPS, decide
from quality import SIZES, scores
from results import PROFILES, fmt, performance, prepare, read, scoring_overlap, table


def optional(path):
    return read(path) if path.is_file() else {}


def memory_budget(run, profile, perf):
    log = run / f"{profile}-server.log"
    text = log.read_text(errors="replace") if log.exists() else ""
    if not text:
        text = "\n".join(optional(run / "memory-log.json").get("lines", []))

    def last(pattern):
        values = re.findall(pattern, text)
        return float(values[-1].replace(",", "")) if values else None

    samples = [v for k, v in perf.items() if k.startswith(profile + "-agent-")]
    sweep_peak = max((v["peak_used_mib"] for v in samples if v["peak_used_mib"] is not None), default=None)
    sustained = perf.get("full-load")
    if sustained:
        samples.append(sustained)
    peak = max(
        (v["peak_used_mib"] for v in samples if v["peak_used_mib"] is not None),
        default=None,
    )
    totals = set()
    for path in run.glob(f"{profile}-agent-*/resources.jsonl"):
        if ".partial" not in path.parent.name:
            for line in path.read_text().splitlines():
                total = json.loads(line).get("total_mib")
                if total is not None:
                    totals.add(total)
    total = totals.pop() if len(totals) == 1 else None
    weights = last(r"Model loading took ([\d.]+) GiB")
    kv = last(r"Available KV cache memory: ([\d.]+) GiB")
    if weights is None:
        buffer_mib = last(r"CUDA0\s+model buffer size\s*=\s*([\d.]+) MiB")
        weights = buffer_mib / 1024 if buffer_mib is not None else None
    if kv is None:
        buffer_mib = last(r"CUDA0\s+KV buffer size\s*=\s*([\d.]+) MiB")
        kv = buffer_mib / 1024 if buffer_mib is not None else None
    cache_tokens = last(r"GPU KV cache size: ([\d,]+) tokens")
    budget = dict(
        total_gib=total / 1024 if total is not None else None,
        peak_gib=peak / 1024 if peak is not None else None,
        sweep_peak_gib=sweep_peak / 1024 if sweep_peak is not None else None,
        full_load_peak_gib=sustained["peak_used_mib"] / 1024 if sustained and sustained.get("peak_used_mib") is not None else None,
        weights_gib=weights,
        cache_gib=kv,
        engine_cache_tokens=cache_tokens,
    )
    if total is not None and peak is not None:
        budget["free_at_peak_gib"] = (total - peak) / 1024
    if weights is not None and kv is not None and peak is not None:
        budget["residual_at_peak_gib"] = peak / 1024 - weights - kv
    cfg = optional(run / "model-config.json")
    cfg = cfg.get("text_config", cfg)
    if "num_key_value_heads" in cfg:
        layers = cfg.get("layer_types")
        full_layers = None
        if layers:
            full_layers = layers.count("full_attention")
        elif cfg.get("full_attention_interval"):
            full_layers = cfg["num_hidden_layers"] // cfg["full_attention_interval"]
        elif cfg.get("model_type") in {"qwen2", "qwen3", "qwen3_moe"} and not cfg.get(
            "use_sliding_window"
        ):
            full_layers = cfg.get("num_hidden_layers")
        dim = cfg.get("head_dim") or cfg["hidden_size"] // cfg["num_attention_heads"]
        env = optional(run / "configuration.json")
        env = env.get("environment", env.get("env", {}))
        precision = env.get("EVAL_KV_CACHE_DTYPE") or "auto"
        if full_layers and (
            precision.startswith("fp8") or precision in ("auto", "bfloat16")
        ):
            # All vLLM launches in this comparison use --dtype bfloat16.
            byte_count = 1 if precision.startswith("fp8") else 2
            per_token = 2 * full_layers * cfg["num_key_value_heads"] * dim * byte_count
            budget["attention_bytes_per_token"] = per_token
            budget["attention_gib_at_16400"] = {
                str(n): per_token * 16400 * n / 1024**3 for n in LEVELS
            }
    return budget


def build(run, reference):
    cfg = optional(run / "configuration.json")
    weights = optional(run / "checkpoint.json") or cfg.get("weights", {})
    if not weights.get("model") or not weights.get("revision"):
        raise ValueError("Missing checkpoint identity or immutable revision")
    if reference:
        profile = cfg["profile"]
        evidence = {"performance": performance(run)}
        if (run / "complete").is_file() and (run / "quality/loaded20.json").is_file():
            overlap = scoring_overlap(run)
            if overlap["profile"] != profile:
                raise ValueError("Reference score lacks matching 20-session overlap")
            evidence["overlap"] = overlap
            evidence["loaded_scores"] = scores(run / "quality/loaded20.json")
    else:
        evidence = prepare(run)
        profile = read(run / "selection.json")["profile"]
        if profile != evidence["overlap"]["profile"]:
            raise ValueError("Selected launch and loaded scorer use different profiles")
        if read(run / "loaded-gate.json") != evidence["quality"]["loaded20"]:
            raise ValueError("Saved quality gate differs from replay")
        if any(
            f"profile-a-{k}" not in evidence["performance"]
            for k in ("single", "paired", "200", "prose")
        ):
            raise ValueError("Incomplete Profile A evidence")
    smoke_file = run / f"{profile}-smoke.json"
    smoke = read(smoke_file if smoke_file.exists() else run / "smoke.json")
    env = cfg.get("environment", cfg.get("env", {}))
    summary = dict(
        model=weights["model"],
        revision=weights["revision"],
        deployment=optional(run / "method.json").get(
            "deployment", cfg.get("arm", run.name)
        ),
        profile=profile,
        reference=reference,
        weight_format=env.get("EVAL_QUANTIZATION") or weights["model"],
        tool_ok=smoke["tool_ok"],
        final_ok=smoke["final_ok"],
        memory=memory_budget(run, profile, evidence["performance"]),
    )
    if not reference:
        summary["capacity"] = decide(evidence)
    return evidence, summary


def report_pages(evidence, info, notes):
    perf = evidence["performance"]
    profile = info["profile"]
    title = (
        "14B reference measurement"
        if info["reference"] and info["deployment"] == "qwen-fp8"
        else "Deployment measurements"
    )

    def para(text):
        return "<p>" + escape(text) + "</p>"

    checked = "passed" if info["tool_ok"] else "failed"
    returned = "passed" if info["final_ok"] else "failed"
    mem = info["memory"]
    page1 = (
        f"<h1>{title}</h1>"
        + para(info["model"] + " · " + info["deployment"] + " · " + profile)
        + "<h2>Assignment 1 · Model operation</h2>"
        + para(
            f"Streamed ticket call with the expected arguments: {checked}. Linked tool result and final JSON check: {returned}."
        )
        + para("Checkpoint revision " + info["revision"])
        + table(
            ["L40S memory", "GiB"],
            [
                (name, fmt(mem.get(k)))
                for name, k in [
                    ("Total on card", "total_gib"),
                    ("Model loading, engine log", "weights_gib"),
                    ("Available KV allocation, engine log", "cache_gib"),
                    ("Peak sampled in agent tests", "peak_gib"),
                    (
                        "Residual at peak (runtime and other allocations)",
                        "residual_at_peak_gib",
                    ),
                    ("Free at peak", "free_at_peak_gib"),
                ]
            ],
        )
    )
    if mem["engine_cache_tokens"] is not None:
        page1 += para(
            f"The engine reported {int(mem['engine_cache_tokens']):,} cache tokens across active requests."
        )
    if "attention_gib_at_16400" in mem:
        kv = mem["attention_gib_at_16400"]
        page1 += para(
            f"At 16,000 input tokens plus 400 reserved for output, full-attention KV requires {kv['1']:.2f} GiB for one independent history, {kv['5']:.2f} GiB for five and {kv['20']:.2f} GiB for twenty. This estimate excludes recurrent state and assumes distinct histories."
        )
    page1 += para(
        notes.get(
            "model_choice",
            "This reference uses the pinned BF16 checkpoint with FP8 weight quantization at load time."
            if info["deployment"] == "qwen-fp8"
            else "Model-choice interpretation awaits review.",
        )
    ) + para(notes.get("vram", ""))
    page2 = "<h1>Assignment 2 · Chat and agent capacity</h1><h2>Profile A · One Czech chat user</h2>"

    def perfrow(label, row, n=None):
        rates = row["session_decode_tps"]
        slow = min(rates.values()) if len(rates) == (n or 1) else None
        return [
            label,
            row["n"],
            fmt(row["ttft_median"], 3),
            fmt(row["ttft_p95"], 3),
            fmt(slow),
            row["statuses"].get("length", 0),
        ]

    ch = ["Workload", "Requests", "Median s", "p95 s", "Slowest tok/s", "Capped"]
    page2 += table(
        ch,
        [
            perfrow(name, perf["profile-a-" + k])
            for k, name in [
                ("prose", "Natural prose"),
                ("single", "Single arithmetic"),
                ("paired", "Paired prompts"),
                ("200", "Fixed 200-token control"),
            ]
            if "profile-a-" + k in perf
        ],
    )
    page2 += "<h2>Profile B · Six-step agent sessions</h2>"
    rows = []
    for n in LEVELS:
        row = perf.get(f"{profile}-agent-{n}")
        if row:
            rows.append(
                perfrow(str(n), row, n)
                + [f"{row['recall_pass']}/{n}", fmt(row["aggregate_output_tps"])]
            )
    page2 += table(["Agents", *ch[1:], "Recall", "Total tok/s"], rows)
    page2 += para(
        f"Targets are p95 first meaningful output ≤{MAX_TTFT_SECONDS:g} s and ≥{MIN_USER_TPS:g} output tokens/s for every user. Caps are counted separately from final recall. The latency column pools turns within the measured workload."
    )
    if info["reference"]:
        page2 += para(notes.get("bottleneck", ""))
        if "loaded_scores" in evidence:
            results = evidence["loaded_scores"]
            hist = evidence["overlap"]["seconds_by_active_sessions"]
            page2 += "<h2>Official quality during 20-agent load</h2>"
            page2 += table(["Math", "Instructions", "Tools", "Retrieval", "Czech", "Mean"],
                           [[*[fmt(results[k]) for k in SIZES], fmt(statistics.mean(results.values()))]])
            page2 += para(f"All 320 cases were scored. Twenty sessions were active for {100 * hist[20] / sum(hist.values()):.2f}% of the scoring window. Use the standalone timing rows above to assess responsiveness.")
        else:
            page2 += para("Reference snapshot. The concurrent quality score is pending.")
        return [page1, page2]
    capacity = info["capacity"]
    maximum = capacity["highest_passing"] or "no qualifying"
    page2 += para(
        f"Highest qualifying offered load: {maximum} sessions. See the saved per-load verdicts for recall, throughput, quality and uncapped output."
    )
    page3 = "<h1>Quality and tuning costs</h1>"
    refs = evidence["references"]
    means = [statistics.mean(r.values()) for r in refs]
    page3 += para(
        "Three unloaded baseline means: " + ", ".join(f"{n:.2f}%" for n in means) + "."
    )
    rows = []
    for p in PROFILES:
        s = perf[f"{p}-agent-20"]
        candidate = evidence["quality"].get(p)
        values = (
            candidate["scores"]
            if candidate
            else {k: statistics.mean(r[k] for r in refs) for k in SIZES}
        )
        rows.append(
            [
                p,
                fmt(s["ttft_p95"]),
                *[fmt(values[k], 1) for k in SIZES],
                "Baseline"
                if not candidate
                else ("Pass" if candidate["accepted"] else "Fail"),
            ]
        )
    loaded = evidence["quality"]["loaded20"]
    rows.append(
        [
            "Loaded 20",
            "—",
            *[fmt(loaded["scores"][k], 1) for k in SIZES],
            "Pass" if loaded["accepted"] else "Fail",
        ]
    )
    page3 += table(
        [
            "Setting",
            "20-agent p95 s",
            "Math",
            "Instructions",
            "Tools",
            "Retrieval",
            "Czech",
            "Quality",
        ],
        rows,
    )
    hist = evidence["overlap"]["seconds_by_active_sessions"]
    page3 += para(
        f"The scorer overlapped 20 active sessions for {100 * hist.get(20, 0) / sum(hist.values()):.1f}% of its window. Reject when the mean drops by more than four points or any suite drops by more than ten."
    )
    page3 += para(
        notes.get("bottleneck", "Bottleneck interpretation awaits review.")
    ) + para(notes.get("scale", "Scaling interpretation awaits review."))
    return [page1, page2, page3]


def render(run, dest, reference=False, notes=None):
    evidence, info = build(run, reference)
    dest.mkdir(parents=True, exist_ok=True)
    cra = notes and notes.get("format") == "cra-35b"
    css = """@page{size:A4;margin:16mm}body{font:11pt/1.45 Arial,sans-serif;color:#142e38}
    section{break-after:page}section:last-child{break-after:auto}h1{font-size:21pt;color:#154557}h2{font-size:15pt;margin:6mm 0 2mm}
    table{width:100%;border-collapse:collapse;font-size:9pt}td,th{padding:1.6mm;text-align:left;border-bottom:1px solid #d5dee0}
    th{background:#e5efee}p{margin:3mm 0;overflow-wrap:anywhere}"""
    if cra:
        from cra_report import report
        from cra_review import review
        tuning = None
        if notes.get("include_tuning"):
            from cra_tuning import build as build_tuning, summary
            data = build_tuning(run)
            (dest / "tuning.json").write_text(json.dumps(data, indent=2) + "\n")
            tuning = summary(data)
        hybrids = None
        if notes.get("include_hybrids"):
            from overnight_checks import submission
            hybrids = submission(run / "hybrid", read(run / "quality/baseline-1.json"))
        if notes.get("include_int4"):
            from cra_int4 import build as build_int4
            if not hybrids or not tuning:
                raise ValueError("INT4 comparison requires the FP8 and Qwen3.6 tuning evidence")
            hybrids["int4"] = build_int4(run)
            (dest / "int4.json").write_text(json.dumps(hybrids["int4"], indent=2, allow_nan=False) + "\n")
        notes = {**notes, **review(run, evidence, info, tuning, hybrids)}
        pages, css = report(run, evidence, info, notes)
    else:
        pages = report_pages(evidence, info, notes or {})
    title = "Kapacita Qwen3.6 na jedné L40S" if cra else "Single-GPU deployment measurements"
    (dest / "report.html").write_text(
        f"<!doctype html><meta charset=utf-8><title>{title}</title><style>"
        + css
        + "</style>"
        + "".join("<section>" + p + "</section>" for p in pages)
    )
    for filename, data in [("recomputed.json", evidence), ("deployment.json", info)]:
        (dest / filename).write_text(json.dumps(data, indent=2) + "\n")
    log = run / f"{info['profile']}-server.log"
    if log.exists():
        patterns = (
            "Model loading took",
            "Available KV cache memory",
            "GPU KV cache size",
            "vLLM API server version",
            "model buffer size",
            "KV buffer size",
        )
        excerpts = [
            re.sub(r"\x1b\[[0-9;]*m", "", line)
            for line in log.read_text(errors="replace").splitlines()
            if any(term in line for term in patterns)
        ]
        (dest / "memory-log.json").write_text(
            json.dumps({"lines": excerpts}, indent=2) + "\n"
        )
    if notes:
        (dest / "report-notes.json").write_text(json.dumps(notes, indent=2) + "\n")
        (dest / "review.md").write_text(notes.get("defense") or (
            "# Deployment review\n\n"
            + "\n\n".join(
                notes[k]
                for k in ("model_choice", "vram", "bottleneck", "scale")
                if notes.get(k)
            )
            + "\n"
        ))
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--reference",
        action="store_true",
        help="Render completed standalone measurements without a capacity verdict",
    )
    parser.add_argument(
        "--notes",
        type=Path,
        help="Reviewed model_choice, vram, bottleneck and scale paragraphs",
    )
    args = parser.parse_args()
    render(
        args.run, args.output, args.reference, read(args.notes) if args.notes else None
    )
