"""Integrity checks for the assignment's live gateway and sustained load."""
from collections import Counter, defaultdict
from datetime import datetime
from math import isclose, isfinite
from statistics import median

# A local evidence threshold, not a CRA performance target. Allow short handoffs.
MIN_COVERAGE = 0.99
SLOTS = 20


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_contention(waves):
    require(len(waves) == 3, "Expected three independent bursts")
    for i, wave in enumerate(waves, 1):
        a, b = wave["a"], wave["b"]
        require(Counter(r["status"] for r in a) == {200: 2, 429: 18}
                and b["status"] == 200, f"Isolation failed in burst {i}")
        for response in [*a, b]:
            require(isfinite(response["seconds"]) and response["seconds"] > 0
                    and (0 < response["tokens"] <= 400 if response["status"] == 200
                         else response["tokens"] == 0), "Invalid contention response")


def gateway_metrics(cpu, live, profile, ids):
    required = dict(failed_checks=[], missing_key=401, invalid_key=401, valid_key=200,
                    backend_without_credential=401, replacement_key=200, revoked_key=401,
                    oversize_body=413, excess_output_limit=400, above_completion_limit=400,
                    default_output_limit=400, at_output_limit=200, streaming=400,
                    system_role=403, developer_role=403, tool_role=403, client_tools=403,
                    rpm_boundary=[200, 429], fairness_all_repeats=True,
                    input_marker_reached_backend=False, input_fixture_returned_marker=False,
                    output_fixture_returned_marker=False, tool_returned_marker=False,
                    reason_returned_marker=False, sensitive_values_in_inspected_logs=0,
                    sensitive_values_in_spend_and_error_tables=0)
    for k, expected in required.items():
        require(cpu.get(k) == expected, f"Gateway pilot failed: {k}")
    require(live["profile"] == profile and live["model"] == "35b-awq-off",
            "Gateway used a different deployment")
    require(live["missing_credential_status"] == {"direct": 401, "gateway": 401},
            "Missing credential was accepted")
    rows = live["requests"]
    require(live["pairs"] == len(ids) == len(set(ids)) == 50 and len(rows) == 100,
            "Missing gateway cases")
    deltas, identical = [], []
    for i, case in enumerate(ids):
        pair = {r["route"]: r for r in rows[2*i:2*i+2] if r["case"] == case}
        require(set(pair) == {"direct", "gateway"}, "Mismatched paired requests")
        require(all(r["visible"] and 0 < r["elapsed_s"] < float("inf") for r in pair.values()),
                "Empty or invalid gateway response")
        deltas.append(pair["gateway"]["elapsed_s"] - pair["direct"]["elapsed_s"])
        if pair["gateway"]["reply_sha256"] == pair["direct"]["reply_sha256"]:
            identical.append(deltas[-1])
    require(len(identical) == live["identical_reply_pairs"]
            and isclose(median(deltas), live["median_paired_delta_s"])
            and isclose(sorted(deltas)[47], live["p95_paired_delta_s"]),
            "Gateway paired comparison differs from raw times")
    waves = live["contention"]["waves"]
    require(live["contention"]["case"] == ids[0], "Unknown contention case")
    check_contention(waves)
    return dict(pairs=len(deltas), same=len(identical), median_ms=1000 * median(deltas),
                p95_ms=1000 * sorted(deltas)[47], waves=len(waves),
                b_times=[w["b"]["seconds"] for w in waves])


def coverage(intervals, begin, end):
    """Count half-open intervals clipped to the scoring window."""
    events = Counter({begin: 0, end: 0})
    for start, finish in intervals:
        require(isfinite(start) and isfinite(finish) and start < finish, "Invalid interval")
        if finish > begin and start < end:
            events[max(begin, start)] += 1
            events[min(end, finish)] -= 1
    active, previous = 0, begin
    histogram = defaultdict(float)
    for stamp in sorted(events):
        if stamp > previous:
            histogram[active] += stamp - previous
        active += events[stamp]
        previous = stamp
    require(histogram[SLOTS] / (end - begin) >= MIN_COVERAGE,
            "Insufficient 20-way coverage during scoring")
    return dict(histogram)


def verify_window(window, score):
    # CRA records UTC timestamps rounded down to seconds. The driver also
    # includes evaluator startup, input verification and writing the result.
    start = datetime.fromisoformat(score["started"]).timestamp()
    finish = datetime.fromisoformat(score["finished"]).timestamp()
    begin, end = window["quality_start"], window["quality_end"]
    require(start < finish and begin <= start + 1 and end >= finish,
            "Load window does not cover the evaluator timestamps")
    return dict(window, quality_start=start, quality_end=finish)



def verify_load(window, events, rows):
    begin, end = window["quality_start"], window["quality_end"]
    require(isfinite(begin) and isfinite(end) and begin < end, "Invalid scoring window")
    active, sessions, requests = {}, {}, defaultdict(list)
    for e in sorted(events, key=lambda e: e["time"]):
        sid, slot = e["session"], e["slot"]
        require(0 <= slot < SLOTS and sid % SLOTS == slot, "Invalid session slot")
        if e["event"] == "start":
            require(slot not in active and sid not in sessions, "Overlapping or repeated session")
            active[slot] = e["time"]
            sessions[sid] = (slot, e["time"], None)
        else:
            require(e["event"] == "end" and slot in active
                    and sessions.get(sid) == (slot, active[slot], None)
                    and e["last_step"] == 6 and e["status"] in ("stop", "length"), "Unmatched or incomplete session")
            sessions[sid] = (slot, active.pop(slot), e["time"])
    require(not active, "Unclosed session")
    for r in rows:
        requests[r["session"]].append(r)
    require(requests.keys() == sessions.keys(), "Requests do not cover the recorded sessions")
    for sid, (slot, start, finish) in sessions.items():
        steps = requests[sid]
        require([r["step"] for r in steps] == list(range(1, 7)), "Missing or duplicate turn")
        for r in steps:
            require(r["slot"] == slot and r["concurrency"] == SLOTS
                    and r["profile"] == window["profile"] and r["status"] in ("stop", "length")
                    and start <= r["start"] < r["end"] <= finish,
                    f"Invalid or overlapping request for session {sid}")
            start = r["end"]
    return dict(window,
                seconds_by_active_sessions=coverage(((s, e) for _, s, e in sessions.values()), begin, end),
                seconds_by_active_requests=coverage(((r["start"], r["end"]) for r in rows), begin, end))


def full_attention_kv_bytes(config):
    """BF16 key and value storage per token, with full attention in every layer."""
    require(not config.get("use_sliding_window") and config["model_type"] == "qwen2",
            "Recheck the attention architecture before estimating cache size")
    head_dim, remainder = divmod(config["hidden_size"], config["num_attention_heads"])
    require(not remainder, "Non-integral attention head dimension")
    return config["num_hidden_layers"] * 2 * config["num_key_value_heads"] * head_dim * 2


def replay_ranges(run, evidence):
    """Check the seven formal runs and the three repeated model comparisons."""
    import hashlib
    import json
    from statistics import mean
    from replay import PASSES, validate_ifeval_summary

    panels = json.loads((run / "validation/replay.json").read_text())
    ranges, changes = {}, {}
    paths = sorted((run / "quality").glob("*.json")) + sorted((run / "alternative").glob("*/score-*.json"))
    expected = {run / "alternative" / variant / f"score-{i}.json"
                for variant in ("14b-awq", "bf16", "awq") for i in range(1, 4)}
    require(len(paths) == 7 + len(expected) and expected.issubset(paths),
            "Expected seven formal runs and three scores per alternative")
    seen = set()
    for path in paths:
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        require(digest in panels and digest not in seen, "Missing or duplicate replay source")
        seen.add(digest)
        saved = json.loads(raw)["sets"]["ifeval"]
        validate_ifeval_summary(saved)
        panel = panels[digest]
        require([r["seed"] for r in panel] == list(range(PASSES)), "Incomplete detector panel")
        item = next(x for x in saved["records"] if x["id"] == "ifeval_3608")
        for r in panel:
            require(r["changed"] in ([], ["ifeval_3608"]), "Unexpected replay divergence")
            delta = (-1 if item["ok"] else 1) if r["changed"] else 0
            require(r["score"] == round(100 * (saved["instr_ok"] + delta) / saved["instr_total"], 2),
                    "Inconsistent diagnostic score")
        values = [r["score"] for r in panel]
        require(saved["score"] in values, "Persistent replay disagreement")
        if path.parent.name == "quality":
            ranges[path.stem] = min(values), max(values)
            if min(values) != max(values):
                changes[path.stem] = sum(bool(r["changed"]) for r in panel)
    require(set(panels) == seen, "Unexpected replay source")
    high = mean(ranges[f"baseline-{i}"][1] for i in range(1, 4))
    worst = {}
    for key, result in evidence["quality"].items():
        delta = dict(result["delta"], ifeval=ranges[key][0] - high)
        worst[key] = {"mean": mean(delta.values()), "suite": min(delta.values())}
    return dict(passes=PASSES, changes=changes, ranges=ranges, worst=worst,
                spread=max(hi - lo for lo, hi in ranges.values()))
