"""Recompute performance and quality from raw files and render a three-page report."""

import argparse
from html import escape
import json
from pathlib import Path
import statistics

from capacity import decide
from load import summarize
from quality import SIZES, compare, scores

PROFILES = ("baseline", "prefix", "slots8", "prefill2k")


def read(path):
    return json.loads(path.read_text())


def lines(path):
    return [json.loads(x) for x in path.read_text().splitlines()]


def fmt(n, digits=2):
    return "n/a" if n is None else f"{n:.{digits}f}"


def prepare(out):
    evidence = {}
    for path in sorted(out.iterdir()):
        if (
            not path.is_dir()
            or not (path / "summary.json").exists()
            or ".partial" in path.name
        ):
            continue
        requests = lines(path / "requests.jsonl")
        perf = summarize(requests)
        resources = lines(path / "resources.jsonl")

        def peak(key):
            return max((r[key] for r in resources if key in r), default=None)

        perf.update(
            peak_gpu_pct=peak("gpu_pct"),
            peak_used_mib=peak("used_mib"),
            peak_kv=peak("kv_cache_usage_perc"),
            peak_waiting=peak("num_requests_waiting"),
            peak_running=peak("num_requests_running"),
        )
        perf["by_step"] = {
            s: summarize([r for r in requests if r["step"] == s])
            for s in sorted({r["step"] for r in requests})
        }
        bins = {}
        for record in requests:
            tokens = record["prompt_tokens"]
            lower = "unknown" if tokens is None else str(tokens // 4000 * 4000)
            bins.setdefault(lower, []).append(record)
        perf["by_input_tokens_bin_start"] = {
            lower: summarize(group) for lower, group in bins.items()
        }
        evidence[path.name] = perf
    qdir = out / "quality"
    refs = [qdir / f"baseline-{i}.json" for i in range(1, 4)]
    comparisons = {
        p: compare(refs, qdir / (p + ".json")) for p in (*PROFILES[1:], "loaded20")
    }
    ref_scores = [scores(p) for p in refs]
    if not (out / "full-load.done").exists():
        raise ValueError("Full-load run incomplete")
    overlap = read(out / "overlap.json")
    events = lines(out / "full-load/sessions.jsonl")
    active = set()
    begin, end = overlap["quality_start"], overlap["quality_end"]
    times = sorted(events, key=lambda e: e["time"])
    prev = begin
    histogram = {}
    for event in times:
        timestamp = event["time"]
        if timestamp > end:
            break
        if timestamp > begin:
            histogram[len(active)] = histogram.get(len(active), 0) + timestamp - prev
            prev = timestamp
        if event["event"] == "start":
            active.add(event["session"])
        else:
            active.discard(event["session"])
    histogram[len(active)] = histogram.get(len(active), 0) + end - prev
    overlap["seconds_by_active_sessions"] = histogram
    return dict(
        performance=evidence,
        quality=comparisons,
        references=ref_scores,
        overlap=overlap,
    )


def table(headers, rows):
    return (
        "<table><thead><tr>"
        + "".join("<th>" + escape(str(h)) + "</th>" for h in headers)
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>"
            + "".join("<td>" + escape(str(cell)) + "</td>" for cell in row)
            + "</tr>"
            for row in rows
        )
        + "</tbody></table>"
    )


def render(out, dest):
    result = prepare(out)
    perf = result["performance"]
    smoke = read(out / "baseline-smoke.json")
    inv = read(out / "inventory.json")
    overlap = result["overlap"]
    q = result["quality"]
    refs = result["references"]
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "recomputed.json").write_text(json.dumps(result, indent=2))

    def mdsec(title, text):
        return f"<h2>{title}</h2><p>{text}</p>"

    w = inv["weight_bytes"] / 2**30
    kv = inv["kv_bytes_per_token"] * 16000 * 20 / 2**30
    observed = inv["observed_used_mib"] / 1024
    budget = inv["memory_total_mib"] / 1024 * 0.88
    allocated_kv = (
        inv["cache_block_tokens"]
        * inv["cache_gpu_blocks"]
        * inv["kv_bytes_per_token"]
        / 2**30
    )
    page1 = "<h1>One GPU, twenty agent sessions</h1><p>Capacity and quality of a local language model on a single NVIDIA L40S.</p>"
    tool_result = "passed" if smoke["tool_ok"] else "failed"
    json_result = "passed" if smoke["final_ok"] else "failed"
    page1 += mdsec(
        "Deployment",
        f"{inv['model']} in BF16, vLLM 0.10.2, driver {inv['driver']}. The 1.5B model leaves memory for long conversations and avoids weight quantization. Across three reference runs, mean BFCL was {statistics.mean(v['bfcl'] for v in refs):g}% and mean Czech was {statistics.mean(v['cs'] for v in refs):g}%. These are the reference scores for the planned precision comparison. The tool-call name and argument check {tool_result}. The initial unconstrained follow-up missed strict JSON. Requesting JSON-object mode for that turn {json_result} the final keys and status check.",
    )
    page1 += mdsec(
        "VRAM budget",
        f"Weights occupy {w:.2f} GiB. Keys and values use 2 × 28 layers × 2 KV heads × 128 dimensions × 2 bytes = {inv['kv_bytes_per_token']:,} bytes/token. Twenty independent 16,000-token histories require {kv:.2f} GiB before output and block rounding. With 88% allocation, the runtime budget is {budget:.2f} GiB, leaving {inv['memory_total_mib'] / 1024 - budget:.2f} GiB outside it. Startup occupancy was {observed:.2f} GiB. The runtime exposes {allocated_kv:.2f} GiB of KV blocks, leaving about {observed - w - allocated_kv:.2f} GiB for graphs, activations and other runtime allocations. Cache occupancy under load is measured separately.",
    )
    page1 += "<h2>Reference workloads</h2>"

    def perfrow(label, r):
        rates = list(r["session_decode_tps"].values())
        return [
            label,
            r["n"],
            fmt(r["ttft_median"]),
            fmt(r["ttft_p95"]),
            fmt(statistics.median(rates) if rates else None, 1),
            fmt(r["aggregate_output_tps"], 1),
            r["max_input_tokens"],
            str(r["recall_pass"]) + "/" + str(r["sessions_attempted"])
            if "chat" not in label.lower()
            else "—",
        ]

    header = [
        "Workload",
        "Req.",
        "TTFT p50 s",
        "p95 s",
        "User tok/s¹",
        "Total tok/s",
        "Max input",
        "Recall",
    ]
    page1 += table(
        header,
        [perfrow("Chat", perf["baseline-chat"])]
        + [
            perfrow(f"Agent × {n}", perf[f"baseline-agent-{n}"]) for n in (1, 5, 10, 20)
        ],
    )
    page1 += (
        "<p class='note'>¹ Median across sessions of tokens after the first timed output divided by decode seconds. TTFT uses a monotonic clock. p95 is nearest rank. Throughput includes queue time. Chat input source: "
        + escape(read(out / "method.json")["chat_source"])
        + ".</p>"
    )
    page2 = "<h1>Serving trade-offs</h1><p>Each row changes one baseline setting. Same inputs, seeds, sampling and model revision throughout.</p>"
    page2 += table(
        [
            "20 agents",
            "p95 TTFT s",
            "Total tok/s",
            "GPU peak %",
            "KV peak %",
            "Max queued",
            "Early / failed",
        ],
        [
            [
                p,
                fmt((r := perf[p + "-agent-20"])["ttft_p95"]),
                fmt(r["aggregate_output_tps"], 1),
                r["peak_gpu_pct"],
                fmt(100 * r["peak_kv"] if r["peak_kv"] is not None else None, 1),
                r["peak_waiting"],
                sum(
                    v
                    for k, v in r["statuses"].items()
                    if k not in ("stop", "tool_calls")
                ),
            ]
            for p in PROFILES
        ],
    )
    base = perf["baseline-agent-20"]
    gains = []
    for p in PROFILES[1:]:
        r = perf[p + "-agent-20"]
        gains.append(
            f"{p} {100 * (r['aggregate_output_tps'] / base['aggregate_output_tps'] - 1):+.1f}%"
        )
    page2 += (
        "<p class='note'>Throughput change at 20 sessions: "
        + ", ".join(gains)
        + ".</p>"
    )
    page2 += mdsec(
        "What changed",
        "Baseline admits 32 sequences, schedules up to 8,192 tokens per batch and disables prefix caching. Prefix enables reuse within the measured workload. Cache salts isolate separate performance runs. Slots8 limits simultaneous sequences to eight. Prefill2k lowers the scheduling budget to 2,048 tokens. In every case the model context limit stays at 32,768.",
    )
    page2 += "<h2>Offline quality</h2>"
    labels = list(SIZES)
    rows = [
        [
            f"Reference {i + 1}",
            *[fmt(v[k], 1) for k in labels],
            fmt(statistics.mean(v.values()), 1),
            "ref",
        ]
        for i, v in enumerate(refs)
    ]
    rows += [
        [
            p,
            *[fmt(v["scores"][k], 1) for k in labels],
            fmt(v["mean_delta"], 2),
            "pass" if v["accepted"] else "reject",
        ]
        for p, v in q.items()
    ]
    page2 += table(
        ["Run", "Math", "Instr.", "Tools", "Recall", "Czech", "Mean / Δ¹", "Gate"], rows
    )
    page2 += "<p class='note'>¹ References show the unweighted mean in percent. Other rows show the change in percentage points against the three-run reference. Reject drops above 4 points overall or 10 in any suite. API errors remain in the original scorer records.</p>"
    chosen = overlap["profile"]
    hist = overlap["seconds_by_active_sessions"]
    page2 += mdsec(
        "Quality under load",
        f"The full scorer ran alongside the {chosen} profile with 20 offered sessions. It scored {q['loaded20']['mean']:.2f}%. All 20 sessions were active for {100 * hist.get(20, 0) / sum(hist.values()):.1f}% of the scoring window. Session events, request outcomes and GPU samples are in the archive.",
    )
    r = perf[chosen + "-agent-20"]
    slowest = min(r["session_decode_tps"].values(), default=None)
    caps = r["statuses"].get("length", 0)
    failures = sum(
        v for k, v in r["statuses"].items() if k not in ("stop", "length", "tool_calls")
    )
    load_gate = "passed" if q["loaded20"]["accepted"] else "failed"
    verdicts = {profile: decide(result, profile=profile) for profile in PROFILES}
    verdict = verdicts[chosen]
    capacity = verdict["highest_capacity"] or "none"
    page3 = "<h1>Capacity decision</h1>"
    page3 += mdsec(
        f"Profile B capacity: M = {capacity} ({chosen})",
        f"The targets are p95 first-token latency ≤ {verdict['limit_ttft_seconds']:g} s and ≥ {verdict['min_per_user_tps']:g} output tok/s for every user. The untuned baseline qualified at {verdicts['baseline']['highest_capacity'] or 'no tested level'} sessions. At 20 sessions the {chosen} profile measured {fmt(r['ttft_p95'])} s p95 first-token latency and {fmt(slowest, 1)} tok/s for its slowest session. It retrieved the target in {r['recall_pass']}/{r['sessions_attempted']} sessions, capped {caps} responses and recorded {failures} request failures. Loaded quality {load_gate} the gate.",
    )
    capacity_rows = []
    for n, level in verdict["levels"].items():
        row = perf[f"{chosen}-agent-{n}"]
        capacity_rows.append(
            [
                n,
                fmt(row["ttft_p95"]),
                fmt(level["slowest_session_tps"], 1),
                "pass" if level["timing_pass"] else "fail",
                f"{row['statuses'].get('length', 0)} / {row['n']}",
            ]
        )
    page3 += table(
        [
            "Sessions",
            "p95 TTFT (s)",
            "Slowest user (tok/s)",
            "Timing",
            "Capped / replies",
        ],
        capacity_rows,
    )
    r = perf[chosen + "-agent-20"]
    steps = r["by_step"]
    if (
        r["peak_kv"] is not None
        and r["peak_kv"] < 0.8
        and r["peak_waiting"]
        and r["peak_gpu_pct"] >= 90
    ):
        diagnosis = "The engine queued requests while GPU utilization peaked near saturation and the cache retained headroom. The evidence points to prefill and scheduling pressure before KV exhaustion."
    else:
        diagnosis = "Peak counters alone do not isolate one limiting resource. Use the matched changes in scheduling budget, slots and prefix reuse to narrow the cause."
    clean = []
    for profile in PROFILES:
        for n, level in verdicts[profile]["levels"].items():
            if level["accepted"]:
                row = perf[f"{profile}-agent-{n}"]
                clean.append((n, profile, row))
    if clean:
        n, profile, row = max(clean, key=lambda item: (item[0], -item[2]["ttft_p95"]))
        page3 += mdsec(
            "If every reply must finish",
            f"With both timing targets met, the highest tested level with all six replies uncapped, correct recall and eligible quality was {n} ({profile}). Its p95 first-token time was {fmt(row['ttft_p95'])} s and its slowest session generated {fmt(min(row['session_decode_tps'].values()), 1)} tok/s. To reach 20 uncapped, test the larger model on the same 400-token allowance and inspect which steps exhaust it.",
        )
    else:
        page3 += mdsec(
            "If every reply must finish",
            "No tested level met the combined timing, quality, recall and uncapped-output criteria. Repeat with a revised serving or model choice before claiming this stricter operating point.",
        )
    page3 += mdsec(
        "Where time goes",
        f"At 20 offered sessions, {chosen} reached {fmt(r['peak_gpu_pct'], 0)}% GPU use and {fmt(r['peak_kv'] * 100 if r['peak_kv'] is not None else None, 1)}% peak KV occupancy. First-step p95 TTFT was {fmt(steps[1]['ttft_p95'])} s. Last-step p95 was {fmt(steps[max(steps)]['ttft_p95'])} s with up to {r['max_input_tokens']:,} input tokens. {diagnosis}",
    )
    page3 += mdsec(
        "Next experiment on the L40S",
        "Compare Qwen2.5-14B-Instruct-AWQ (4-bit) with the 1.5B BF16 service at the same loads. Its checkpoint holds 9.29 GiB of weights. At 16,000 tokens each, 20 independent histories need 58.59 GiB of 16-bit KV cache before prefix sharing. Measure cache pressure, queueing and capped replies. Use 14B BF16 as the matched quality control.",
    )
    page3 += mdsec(
        "Design for 100 users",
        "Start with multiple single-GPU replicas, route each session back to its prefix cache, and give interactive chat a bounded priority queue. Size the pool from the verified per-replica capacity and leave room for bursts. Use tensor parallelism if a larger model needs it. Consider separate prefill and decode workers if queue telemetry shows that long prompts stall generation. Measure interconnect and KV-transfer overhead before committing.",
    )
    page3 += mdsec(
        "Scope and follow-up",
        "Confirm the official chat prompts. Repeat representative workloads to estimate timing variation. The optional gateway and security fixtures were outside this run. Discuss model size, longer histories and the one-GPU operating point during review.",
    )
    style = """@page{size:A4;margin:16mm}body{font:11pt/1.35 Arial,sans-serif;color:#142a35;margin:0}section{break-after:page}section:last-child{break-after:auto}h1{font-size:23pt;margin:0 0 12px;color:#11463e}h2{font-size:14pt;margin:17px 0 5px}p{margin:5px 0 10px}table{width:100%;border-collapse:collapse;font-size:9pt;font-variant-numeric:tabular-nums}th,td{text-align:right;padding:5px 4px;border-bottom:1px solid #ccd8d4}th:first-child,td:first-child{text-align:left}th{background:#e8f1ee}.note{font-size:9pt;color:#41595e}"""
    (dest / "report.html").write_text(
        "<!doctype html><meta charset=utf-8><title>Single-GPU evaluation</title><style>"
        + style
        + "</style>"
        + "".join("<section>" + p + "</section>" for p in [page1, page2, page3])
    )

    opening = [
        (
            "0:00–0:45 · Question",
            "Can one GPU serve an interactive user and twenty long, stateful conversations? Separate the capacity of an individual request from aggregate throughput and from answer correctness.",
        ),
        (
            "0:45–1:40 · Deployment",
            f"Explain the choice of a small BF16 model and a full-precision KV cache. The weights occupy {w:.2f} GiB and each active token costs {inv['kv_bytes_per_token']:,} bytes of cache. Show the difference between reserved memory and live occupancy.",
        ),
        (
            "1:40–2:50 · Capacity",
            f"Show M = {capacity} under the 2 s p95 and 15 tok/s per-user targets. At twenty, {chosen} returned {fmt(r['aggregate_output_tps'], 1)} aggregate tokens/s with p95 TTFT {fmt(r['ttft_p95'])} s. Recall passed in {r['recall_pass']} of {r['sessions_attempted']} sessions. Count capped outputs separately.",
        ),
        (
            "2:50–4:05 · Trade-offs",
            f"Compare prefix reuse, the eight-sequence limit and the smaller prefill budget against the same seed histories. The full-load quality change was {q['loaded20']['mean_delta']:+.2f} percentage points. Show the weakest individual suite as well as the mean.",
        ),
        (
            "4:05–5:00 · Decision",
            f"{diagnosis} Explain how requiring uncapped replies affects the measured capacity, identify the provisional chat input and outline scaling to 100 users.",
        ),
    ]
    text = "# Five-minute review opening\n\n" + "\n\n".join(
        f"**{section}**. {body}" for section, body in opening
    )
    text += "\n\nFor the discussion, doubling context doubles unshared KV bytes per session at fixed concurrency. Extra VRAM can buy cache capacity or a larger model. Re-measure queue delay and prefill time before predicting a new session count.\n"
    (dest / "review.md").write_text(text)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("run", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    render(a.run, a.output)
