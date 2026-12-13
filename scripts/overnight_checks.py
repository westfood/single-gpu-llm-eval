"""Recompute the hybrid comparison from raw responses, timings and CRA scores."""

import json
from hashlib import sha256
from statistics import mean

from capacity import decide
from comparison_weights import matches
from cra_checks import require, verify_load
from load import summarize
from overnight_weights import MODELS
from quality import scores
from replay import PASSES, validate_ifeval_summary
from results import PROFILES, lines, prepare, read
from tune_35b_report import check_burst, steady_state


def verify_schema(rows, enabled):
    for r in rows:
        last = r["step"] == 6
        require(
            r.get("output_regex") == ("E-[0-9]{4}" if last and enabled else None)
            and last == ("recall" in r)
            and r["requested_max_tokens"] == 400
            and r["tool_result_count"] == min(r["step"], 5),
            "Unexpected output constraint",
        )


def prefix_hit_pct(path):
    counters = read(path / "summary.json")["prefix_counter_delta"]
    hits = counters["prefix_cache_hits_total"]
    queries = counters["prefix_cache_queries_total"]
    require(0 <= hits <= queries and queries > 0, "Invalid cache counters")
    return 100 * hits / queries


def describe_load(rows, constrained, *, record_missing=False):
    verify_schema(rows, constrained)
    s = summarize(rows)
    n = s["sessions_attempted"]
    missing = [[r["session"], r["step"]] for r in rows if r["ttft"] is None]
    require(
        s["n"] == s["timed_turns"] + len(missing) == n * 6
        and (not missing or record_missing)
        and s["recall_attempted"] == n
        and min(p["input"] for p in s["peak_context_tokens_by_session"].values())
        >= 16000
        and len(s["session_decode_tps"]) == n,
        "Incomplete session timing or insufficient context",
    )
    if missing:
        # Preserve every failure in the denominator. No rate or TTFT for an incomplete run.
        return {
            "n": n,
            "recall": s["recall_pass"],
            "caps": s["statuses"].get("length", 0),
            "untimed": missing,
            "timed_turns": s["timed_turns"],
            "valid_timing": False,
            "p95": None,
            "minimum": None,
            "slow": None,
        }
    rates = s["session_decode_tps"].values()
    return {
        "n": n,
        "recall": s["recall_pass"],
        "caps": s["statuses"].get("length", 0),
        "p95": s["ttft_p95"],
        "minimum": min(rates),
        "slow": sum(rate < 15 for rate in rates),
    }


def steady(root, profile, config, *, record_missing=False):
    launch = read(root / f"{profile}-launch.json")
    require(config["launches"][profile] == launch, "Different steady-state launch")
    bursts = []
    for i in [1, 2, 3]:
        rows = lines(root / f"repeat-{i}/{profile}-agent-20/requests.jsonl")
        check_burst(rows, profile, 20)
        bursts.append(describe_load(rows, config["final_code_schema"]))
    path = root / "traffic20"
    events = lines(path / "sessions.jsonl")
    rows = lines(path / "requests.jsonl")
    window = read(path / "window.json")
    require(600 <= window["end"] - window["start"] < 601, "Unexpected duration")
    overlap = verify_load(
        {
            "profile": profile,
            "quality_start": window["start"],
            "quality_end": window["end"],
        },
        events,
        rows,
    )
    if record_missing:
        starts = {
            e["session"]
            for e in events
            if e["event"] == "start" and e["time"] >= window["start"]
        }
        ends = {
            e["session"]
            for e in events
            if e["event"] == "end" and e["time"] <= window["end"]
        }
        inside = starts & ends
        counts = describe_load(
            [r for r in rows if r["session"] in inside],
            config["final_code_schema"],
            record_missing=True,
        )
        if counts.get("untimed"):
            return {
                "bursts": bursts,
                "steady": None,
                "overlap": overlap,
                "window_counts": counts,
                "all_traffic": describe_load(
                    rows, config["final_code_schema"], record_missing=True
                ),
            }
    result = steady_state(events, rows, window)
    require(result and result["sessions"] > 0, "Empty steady window")
    return {
        "bursts": bursts,
        "steady": result,
        "overlap": overlap,
        "all_traffic": describe_load(rows, config["final_code_schema"]),
    }


def driver_version(path, config):
    for group in ("scorer", "driver"):
        items = read(path / f"{group}-packages.json")
        require(
            config[group + "_sha256"]
            == sha256(json.dumps(items, sort_keys=True).encode()).hexdigest(),
            "Changed runtime",
        )
        if group == "driver":
            return next(p["version"] for p in items if p["name"] == "vllm")


def check_panel(panel, saved, *, item_id="ifeval_3608"):
    validate_ifeval_summary(saved)
    require([r["seed"] for r in panel] == list(range(PASSES)), "Missing replay seeds")
    require(any(not r["changed"] for r in panel), "Persistent replay disagreement")
    for run in panel:
        require(run["changed"] in ([], [item_id]), "Unexpected replay divergence")
        correct = saved["instr_ok"]
        if run["changed"]:
            item = next(x for x in saved["records"] if x["id"] == item_id)
            correct += -1 if item["ok"] else 1
        require(
            run["score"] == round(100 * correct / saved["instr_total"], 2),
            "Inconsistent replay score",
        )


def full_comparison(root, reference, model, *, checkpoint=None, record_missing=False):
    path = root / f"{model}-full"
    config = read(path / "configuration.json")
    constrained = model == "granite"
    require(
        config["warmup"]
        and config["final_code_schema"] == constrained
        and (config["weights"]["model"], config["weights"]["revision"])
        == (checkpoint or MODELS[model]),
        "Wrong comparison model or method",
    )
    driver_version(path, config)
    for f in path.glob("quality/*.json"):
        test = read(f)
        require(
            all(test[key] == reference[key] for key in ["parametry", "integrita"])
            and not any(s["errors"] for s in test["sets"].values()),
            "Non-comparable quality scores",
        )
        scores(f)
    evidence = prepare(path)
    profile = evidence["overlap"]["profile"]
    require(
        read(path / "selection.json")["profile"] == profile,
        "Mismatched selected profile",
    )
    bursts = {}
    for p in PROFILES:
        smoke = read(path / f"{p}-smoke.json")
        require(
            read(path / f"{p}-launch.json") == config["launches"][p], "Launch changed"
        )
        if p == profile:
            require(smoke["tool_ok"] and smoke["final_ok"], "Tool validation failed")
        bursts[p] = {}
        for n in (1, 5, 10, 20):
            rows = lines(path / f"{p}-agent-{n}/requests.jsonl")
            check_burst(rows, p, n)
            bursts[p][n] = describe_load(rows, constrained)
    for name, total in (("single", 20), ("paired", 10), ("200", 10), ("prose", 5)):
        rows = lines(path / f"profile-a-{name}/requests.jsonl")
        require(
            len(rows) == total
            and all(
                r["session"] == 0
                and "output_regex" not in r
                and r["status"] in ("stop", "length")
                for r in rows
            ),
            "Profile A mismatch",
        )
    decision = decide(evidence)
    require(
        json.loads(json.dumps(decision)) == read(path / "capacity.json"),
        "Changed capacity",
    )
    return {
        "profile": profile,
        "burst_capacity": decision["highest_capacity"],
        "references": evidence["references"],
        "baseline": mean(mean(s.values()) for s in evidence["references"]),
        "gates": evidence["quality"],
        "bursts": bursts,
        "overlap": evidence["overlap"],
        "full": describe_load(
            lines(path / "full-load/requests.jsonl"),
            constrained,
            record_missing=record_missing,
        ),
        "confirmation": steady(
            root / f"{model}-steady", profile, config, record_missing=record_missing
        )
        if (root / f"{model}-steady").exists()
        else None,
    }


def submission_files():
    """Only measurements quoted in the defense or report. No server logs or weights."""
    yield "measured-source/load.py"
    for name in ("q4-full", "granite-full", "nano-b"):
        for filename in (
            "configuration.json",
            "model-config.json",
            "hardware.txt",
            "driver-packages.json",
            "scorer-packages.json",
            "prefix-launch.json",
            "prefix-smoke.json",
            "quality/prefix.json",
        ):
            yield f"{name}/{filename}"
        if name != "nano-b":
            yield f"{name}/baseline-launch.json"
            for i in (1, 2, 3):
                yield f"{name}/quality/baseline-{i}.json"
        for n in (1, 5, 10, 20):
            for f in (
                "requests.jsonl",
                "sessions.jsonl",
                "resources.jsonl",
                "summary.json",
            ):
                yield f"{name}/prefix-agent-{n}/{f}"
    yield "granite-steady/prefix-launch.json"
    for folder in ("traffic20", *(f"repeat-{i}/prefix-agent-20" for i in (1, 2, 3))):
        for f in (
            "requests.jsonl",
            "sessions.jsonl",
            "resources.jsonl",
            "summary.json",
        ):
            yield f"granite-steady/{folder}/{f}"
    yield "granite-steady/traffic20/window.json"
    yield "audit.json"
    yield "replay.log"
    yield "q4-freeze.txt"
    yield "compat-info"


def submission(root, reference):
    """Check comparable inputs, versions, burst timings and repeated recall."""
    audit = read(root / "audit.json")
    seen = set()
    result = {}
    for name, model in [
        ("q4-full", "q4"),
        ("granite-full", "granite"),
        ("nano-b", "nano"),
    ]:
        path = root / name
        config = read(path / "configuration.json")
        weights = config["weights"]
        require(
            (weights["model"], weights["revision"]) == MODELS[model]
            and config["warmup"]
            and config["final_code_schema"] == (model == "granite"),
            "Unexpected hybrid model or format",
        )
        engine = driver_version(path, config)
        architecture = path / "model-config.json"
        entry = next(f for f in weights["files"] if f["path"] == "config.json")
        require(matches(architecture, entry), "Changed model architecture")
        spec = read(architecture)
        spec = spec.get("text_config", spec)
        smoke = read(path / "prefix-smoke.json")
        require(smoke["tool_ok"] and smoke["final_ok"], "Ticket check failed")
        for profile in ["prefix"] if model == "nano" else ["baseline", "prefix"]:
            require(
                config["launches"][profile] == read(path / f"{profile}-launch.json"),
                "Different launch",
            )
        runs = {}
        for label in (
            ["prefix"]
            if model == "nano"
            else ["baseline-1", "baseline-2", "baseline-3", "prefix"]
        ):
            f = path / f"quality/{label}.json"
            test = read(f)
            require(
                all(test[key] == reference[key] for key in ["parametry", "integrita"])
                and all(
                    not s["errors"]
                    and any(
                        r.get("content") or r.get("tool_calls") for r in s["records"]
                    )
                    for s in test["sets"].values()
                ),
                "Non-comparable quality scores",
            )
            digest = sha256(f.read_bytes()).hexdigest()
            require(
                digest in audit and digest not in seen,
                "Missing or duplicate replay source",
            )
            seen.add(digest)
            check_panel(audit[digest], test["sets"]["ifeval"])
            runs[label] = scores(f)
        summary = {}
        for n in (1, 5, 10, 20):
            directory = path / f"prefix-agent-{n}"
            rows = lines(directory / "requests.jsonl")
            check_burst(rows, "prefix", n)
            summary[n] = describe_load(rows, config["final_code_schema"])
            summary[n]["prefix_hit_pct"] = prefix_hit_pct(directory)
        result[model] = {
            "engine": engine,
            "layers": spec.get("layer_types", spec.get("hybrid_override_pattern")),
            "scores": runs,
            "prefix": mean(runs["prefix"].values()),
            "baseline": None
            if model == "nano"
            else mean(mean(runs[f"baseline-{i}"].values()) for i in (1, 2, 3)),
            "bursts": summary,
        }
        if model == "granite":
            result["granite"]["confirmation"] = steady(
                root / "granite-steady", "prefix", config
            )
    require(seen == set(audit), "Unexpected replay sources")
    return result
