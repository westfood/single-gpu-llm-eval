"""Recompute performance and quality from raw files and render a three-page report."""

import argparse
import json
import statistics
from html import escape
from pathlib import Path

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


def performance(out):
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

        def peak(key, samples=resources):
            return max((r[key] for r in samples if key in r), default=None)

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
    return evidence


def prepare(out):
    evidence = performance(out)
    qdir = out / "quality"
    refs = [qdir / f"baseline-{i}.json" for i in range(1, 4)]
    comparisons = {
        p: compare(refs, qdir / (p + ".json")) for p in (*PROFILES[1:], "loaded20")
    }
    ref_scores = [scores(p) for p in refs]
    if not (out / "full-load.done").exists():
        raise ValueError("Full-load run incomplete")
    return {
        "performance": evidence,
        "quality": comparisons,
        "references": ref_scores,
        "overlap": scoring_overlap(out),
    }


def scoring_overlap(out):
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
    return overlap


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
    page1 = "<h1>Assignment 1 · Model deployment</h1><p><strong>Úloha 1 · Provoz modelu</strong> • Single-GPU evaluation • NVIDIA L40S • Qwen2.5-1.5B-Instruct</p>"
    comparison_path = out / "validation/model-comparison.json"
    comparison = read(comparison_path) if comparison_path.is_file() else None
    page1 += "<p class='decision'><strong>Deployment acceptance.</strong> Demonstrate a responding OpenAI-compatible API and reconcile the VRAM calculation with a GPU measurement. Up to 20 agents is the design target for memory sizing. Assignment 2 measures achieved concurrency.</p>"
    tool_result = "passed" if smoke["tool_ok"] else "failed"
    json_result = "passed" if smoke["final_ok"] else "failed"
    page1 += mdsec(
        "Deployment",
        f"{inv['model']} in BF16, vLLM 0.10.2, driver {inv['driver']}. The 1.5B model leaves memory for long conversations and avoids weight quantization. The tool-call name and argument check {tool_result}. The initial unconstrained follow-up missed strict JSON. Requesting JSON-object mode for that turn {json_result} the final keys and status check.",
    )
    page1 += mdsec(
        "Reproduce the deployment",
        "Run <code>./eval prepare assignment</code> on the GPU host. From the repository root, run <code>EVAL_ROOT=&quot;$PWD/.eval-state/assignment&quot; bash scripts/serve.sh baseline</code> with the default state directory. vLLM serves <code>local-model</code> at <code>127.0.0.1:8141/v1</code>. The baseline sets a 32,768-token window, 32 sequence slots, an 8,192-token scheduling budget, chunked prefill and prefix caching disabled.",
    )
    page1 += mdsec(
        "VRAM budget",
        f"Weights occupy {w:.2f} GiB. Keys and values use 2 × 28 layers × 2 KV heads × 128 dimensions × 2 bytes = {inv['kv_bytes_per_token']:,} bytes/token. The design assumption of twenty independent 16,000-token histories gives a calculated KV requirement of {kv:.2f} GiB before output and block rounding. With 88% allocation, the runtime budget is {budget:.2f} GiB, leaving {inv['memory_total_mib'] / 1024 - budget:.2f} GiB outside it. Measured startup occupancy with nvidia-smi was {observed:.2f} GiB. The runtime exposes {allocated_kv:.2f} GiB of KV blocks, leaving about {observed - w - allocated_kv:.2f} GiB for graphs, activations and other runtime allocations. Cache occupancy under load is measured separately.",
    )
    reference_table = "<h2>Untuned baseline · reference workloads</h2>"

    def perfrow(label, r):
        rates = list(r["session_decode_tps"].values())
        peaks = [s["input"] for s in r["peak_context_tokens_by_session"].values()]
        peak_range = "—"
        if peaks:
            peak_range = (
                str(min(peaks))
                if min(peaks) == max(peaks)
                else f"{min(peaks)}–{max(peaks)}"
            )
        return [
            label,
            r["n"],
            fmt(r["ttft_median"]),
            fmt(r["ttft_p95"]),
            fmt(statistics.median(rates) if rates else None, 1),
            fmt(r["aggregate_output_tps"], 1),
            peak_range,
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
        "Peak input/user",
        "Recall",
    ]
    reference_table += table(
        header,
        [perfrow("Chat · original reference", perf["baseline-chat"])]
        + [
            perfrow(f"Agent × {n}", perf[f"baseline-agent-{n}"]) for n in (1, 5, 10, 20)
        ],
    )
    reference_table += (
        "<p class='note'>¹ Median across sessions of tokens after the first timed output divided by decode seconds. TTFT uses a monotonic clock. p95 is nearest rank. Throughput includes queue time. Original chat reference source: "
        + (
            "five longest prompts from the supplied Czech set. See page 2 for the full Profile A measurements"
            if "profile-a-200" in perf
            else escape(read(out / "method.json")["chat_source"])
        )
        + ".</p>"
    )
    if comparison:
        quality = comparison["quality"]
        small = quality["1.5b-bf16"]
        quant = quality["1.5b-awq"]
        page1 += "<h2>One-user Czech chat</h2>"
        chat_rows = []
        for model, label in (("1.5b-bf16", "1.5B BF16"), ("14b-awq", "14B AWQ")):
            chat = next(r for r in comparison["performance"] if r["model"] == model and r["task"] == "baseline-chat")
            scores = quality[model]
            chat_rows.append([label, chat["requests"], fmt(chat["ttft_p95"], 3),
                              fmt(chat["slowest_tps"], 1), fmt(statistics.mean(scores["suites"]["cs"]), 0),
                              fmt(scores["mean"])])
        page1 += table(["Model", "Chat prompts", "p95 first output (s)", "Decode tok/s",
                        "Czech (%)", "Five-suite mean (%)"], chat_rows)
        page1 += "<p class='note'>Timing uses the same five supplied Czech prompts, one user and prefix caching disabled. Quality comes from three separate unloaded scorer runs. The Czech score covers 50 tasks.</p>"
        page1 += mdsec(
            "Model choice and trade-off",
            "For one-user Czech chat, 14B AWQ is the stronger of these two measured choices. It substantially improves Czech accuracy while retaining interactive response times. "
            "The submission selected 1.5B to leave KV-cache headroom for the capacity study. That choice trades away answer quality. "
            f"The 14B four-bit weights occupy 9.29 GiB. Its calculated BF16 KV requirement for twenty independent 16k histories is 58.59 GiB, exceeding the card before runtime overhead. "
            f"At the baseline's KV and overhead the estimated weight allowance is {budget - kv - (observed - w - allocated_kv):.1f} GiB. A larger architecture needs its own KV budget.",
        )
        page1 += mdsec(
            "Cost of quantizing the small model",
            f"Four-bit AWQ changed the five-suite mean from {small['mean']:.2f}% to {quant['mean']:.2f}%, Czech from {statistics.mean(small['suites']['cs']):g}% to {statistics.mean(quant['suites']['cs']):g}%, and tool calls from {statistics.mean(small['suites']['bfcl']):g}% to {statistics.mean(quant['suites']['bfcl']):g}%. "
            f"The three fixed-seed baseline runs spanned {max(small['suites']['cs']) - min(small['suites']['cs']):g} points on Czech. The measured mean and Czech losses both exceed the allowed degradation. Retain BF16.",
        )
    page2 = "<h1>Assignment 2 · Capacity and trade-offs</h1><p>Each row changes one baseline setting. Same inputs, seeds, sampling and model revision throughout.</p>"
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
    page2 += "<h2>Offline quality</h2><p>The local scorer used all 320 supplied cases, identical prompt order, temperature 0 and seed 42. Each baseline repeat used one scorer worker. The Czech set covers arithmetic, instructions and factual knowledge.</p>"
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
    errors = sum(
        suite["errors"]
        for path in (out / "quality").glob("*.json")
        for suite in read(path)["sets"].values()
    )
    page2 += f"<p class='note'>¹ References show the unweighted mean in percent. Other rows show the change in percentage points against the three-run reference. Reject drops above 4 points overall or 10 in any suite. The seven official evaluations recorded {errors} API errors.</p>"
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
    if "profile-a-200" in perf:
        page2 += "<h2>Profile A · one unloaded Czech chat user</h2>"
        chat_rows = []
        for name, label in (
            ("prose", "Prose / list"),
            ("single", "Arithmetic"),
            ("paired", "Two questions"),
            ("200", "Same pairs · fixed 200"),
        ):
            key = "profile-a-" + name
            row = perf[key]
            requests = lines(out / key / "requests.jsonl")
            inputs = [r["prompt_tokens"] for r in requests]
            outputs = [r["output_tokens"] for r in requests]
            chat_rows.append(
                [
                    label,
                    row["n"],
                    f"{min(inputs)}–{max(inputs)}",
                    f"{min(outputs)}–{max(outputs)}",
                    fmt(statistics.median(outputs), 1),
                    fmt(1000 * row["ttft_median"], 1),
                    fmt(1000 * row["ttft_p95"], 1),
                    fmt(row["session_decode_tps"][0], 1),
                ]
            )
        page2 += table(
            [
                "Supplied inputs",
                "Turns",
                "Input tok.",
                "Reply tok.",
                "Median reply",
                "p50 ms",
                "p95 ms",
                "Decode tok/s",
            ],
            chat_rows,
        )
        page2 += "<p class='note'>Selected prefix configuration, one sequential user, fresh conversation per request. Five verbatim prose/list prompts and twenty verbatim arithmetic prompts came from the supplied Czech file. The ten pairs join consecutive arithmetic items. Normal generation allowed 400 tokens. Only the last row fixes generation at 200 tokens to measure a repeatable response length. The delivered ZIP lists no separate chat file.</p>"
    page3 = "<h1>Assignment 2 · Capacity decision</h1>" + reference_table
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
    first_miss = next(
        (
            step
            for step in base["by_step"].values()
            if step["ttft_p95"] is not None
            and step["ttft_p95"] > verdict["limit_ttft_seconds"]
        ),
        None,
    )
    boundary = ""
    if first_miss:
        lengths = [
            x["input"] for x in first_miss["peak_context_tokens_by_session"].values()
        ]
        boundary = (
            f"At 20 agents the untuned baseline first missed the target at {min(lengths):,}–{max(lengths):,} input tokens "
            f"({first_miss['ttft_p95']:.2f} s step p95). "
        )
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
            f"With both timing targets met, the highest tested level with all six replies uncapped, correct recall and eligible quality was {n} ({profile}). It reached {fmt(row['ttft_p95'])} s p95 and {fmt(min(row['session_decode_tps'].values()), 1)} tok/s for its slowest user. The 400-token cap remains a material limitation.",
        )
    else:
        page3 += mdsec(
            "If every reply must finish",
            "No tested level met the combined timing, quality, recall and uncapped-output criteria. Repeat with a revised serving or model choice before claiming this stricter operating point.",
        )
    page3 += mdsec(
        "Where time goes",
        boundary
        + f"With {chosen}, the first and last steps had p95 waits of {fmt(steps[1]['ttft_p95'])} s and {fmt(steps[max(steps)]['ttft_p95'])} s, with inputs reaching {r['max_input_tokens']:,} tokens. GPU use peaked at {fmt(r['peak_gpu_pct'], 0)}% and KV occupancy at {fmt(r['peak_kv'] * 100 if r['peak_kv'] is not None else None, 1)}%. {diagnosis}",
    )
    if "tool-agent-20" in perf:
        role_runs = [perf[f"tool-agent-{n}"] for n in (1, 5, 10, 20)]
        page3 += mdsec(
            "Profile B with explicit tool results",
            "The main sweep follows the supplied generator’s user-turn encoding of log observations. A second sweep replays those same logs as linked tool-role messages with scripted call envelopes. At 1, 5, 10 and 20 agents, first-output p95 was "
            + ", ".join(fmt(row["ttft_p95"]) for row in role_runs)
            + " s, respectively. "
            + f"At twenty, the slowest user received {min(role_runs[-1]['session_decode_tps'].values()):.1f} tok/s, recall passed in {role_runs[-1]['recall_pass']}/20 sessions and {role_runs[-1]['statuses'].get('length', 0)}/120 replies hit the cap. The concurrent quality run on page 2 used the supplied generator.",
        )
    page3 += mdsec(
        "Design for 100 users",
        "Start with multiple single-GPU replicas, route each session back to its prefix cache, and give interactive chat a bounded priority queue. Size the pool from the verified per-replica capacity and leave room for bursts. Use tensor parallelism if a larger model needs it. Consider separate prefill and decode workers if queue telemetry shows that long prompts stall generation. Measure interconnect and KV-transfer overhead before committing.",
    )
    page3 += mdsec(
        "Scope and follow-up",
        "Profile A uses documented selections from the supplied Czech data. Czech quality and capped responses are the main limitations. Validate them on representative tasks before rollout. The optional security exercise was omitted.",
    )
    style = """@page{size:A4;margin:14mm 16mm}*{box-sizing:border-box}body{font:11pt/1.33 Arial,sans-serif;color:#142a35;margin:0}section{break-after:page}section:last-child{break-after:auto}section:nth-of-type(3){font-size:10pt;line-height:1.2}section:nth-of-type(3) th,section:nth-of-type(3) td{padding:2px 4px}section:nth-of-type(3) h2{margin:7px 0 2px}section:nth-of-type(2){font-size:10.4pt;line-height:1.26}section:nth-of-type(2) th,section:nth-of-type(2) td{padding:3px 4px}h1{font-size:23pt;margin:0 0 7px;color:#11463e;letter-spacing:-.4pt}h2{font-size:13pt;margin:11px 0 4px;color:#16473e}p{margin:4px 0 7px}table{width:100%;border-collapse:collapse;font-size:8.8pt;font-variant-numeric:tabular-nums}th,td{text-align:right;padding:5px 4px;border-bottom:1px solid #ccd8d4}th:first-child,td:first-child{text-align:left}th{background:#e8f1ee}.decision{padding:9px 12px;border-left:3px solid #22725e;background:#eff6f3}.note{font-size:9pt;color:#41595e}"""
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
            f"{diagnosis} Explain how requiring uncapped replies affects the measured capacity, explain natural versus fixed-length chat measurements and outline scaling to 100 users.",
        ),
    ]
    text = "# Five-minute review opening\n\n" + "\n\n".join(
        f"**{section}**. {body}" for section, body in opening
    )
    text += f"""
## Panel discussion

- **Model, precision and double VRAM.** The 1.5B checkpoint uses {w:.2f} GiB. At 20 independent 16k histories the measured architecture's KV estimate is {kv:.2f} GiB. At twice the physical memory, the same 88% fraction gives {2 * budget:.2f} GiB. For 14B AWQ, 9.29 GiB of weights and 58.59 GiB of BF16 KV would leave {2 * budget - 9.29 - 58.59:.2f} GiB of that estimate for overhead and transient allocations. This is a fit estimate. Throughput needs a hardware measurement.
- **Bottleneck.** {diagnosis} Compare cache occupancy, step latency and queue samples before attributing a slowdown to memory.
- **Double context.** With an unchanged KV budget sized for twenty independent 16k histories, doubling to 32k leaves room for ten such histories. The selected engine actually exposes {allocated_kv:.2f} GiB of KV blocks, and twenty 32k histories on this architecture would use roughly {2 * kv:.2f} GiB before replies and block rounding. Memory alone therefore gives no reliable user-facing capacity prediction. Keep the 32,768 total-token cap and the reply reserve in the calculation. Measure service time under the doubled workload.
- **Untrusted inputs.** Prompt wording or keyword filters alone cannot establish trust. Keep credentials outside model context, authorize tool actions outside the model, scope access by user and log operational metadata with redaction. These are design considerations. No security bonus is claimed.
- **Continuous operation.** Set per-user quotas, bounded queues and admission control. Track time to first output, per-user generation speed, failures, caps and Czech quality. Provide health checks, isolation, credential rotation and a tested rollback. Add replicas with session affinity and test failover under representative load.
"""
    (dest / "review.md").write_text(text)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("run", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    render(a.run, a.output)
