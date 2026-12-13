"""Preserve exploratory scores and independently check fresh synthetic recall trials."""

import hashlib
import importlib.util
import json
from pathlib import Path

from cra_checks import require
from overnight_checks import check_panel
from quality import scores

TUNING = {
    "grid": ("16384-20", "2048-20", "4096-20", "8192-20", "8192-32-fa"),
    "kernel": ("4096-32-fp8", "4096-32-mtp", "4096-32-sync", "5504-32", "5504-32-sync"),
    "refine": ("4480-32", "8192-32-mtp"),
}
OTHER = {
    "granite-a": ("prefix",),
    "nano-a": ("prefix",),
    "q4-a": ("prefix",),
    "granite-full": ("loaded20", "prefill2k", "slots8"),
    "q4-full": ("loaded20", "prefill2k", "slots8"),
}
LEVELS = (1, 5, 10, 20)


def trials():
    for job, variants in TUNING.items():
        for variant in variants:
            yield (
                f"{job}-{variant}",
                f"cra-vllm-study/{job}/{variant}/quality/{variant}.json",
            )
    for job, labels in OTHER.items():
        for label in labels:
            yield f"{job}-{label}", f"cra-dec13/results/{job}/quality/{label}.json"
    yield "gguf-q4", "cra-dec13/llama/score.json"


def files():
    yield "bonus/limits.json"
    yield "bonus/scenario.json"
    yield "bonus/extraction.json"
    for key, _ in trials():
        yield f"exploratory/quality/{key}.json"
        yield f"exploratory/configs/{key}.json"
    for name in ("audit.json", "replay.log", "index.json"):
        yield f"exploratory/{name}"
    for key in ("q36", "q4"):
        yield f"recall/{key}/proof.json"
        for level in LEVELS:
            for name in (
                "requests.jsonl",
                "resources.jsonl",
                "sessions.jsonl",
                "summary.json",
            ):
                yield f"recall/{key}/prefix-agent-{level}/{name}"


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def index(run):
    folder = run / "exploratory"
    reference = read(run / "quality/baseline-1.json")
    audit = read(folder / "audit.json")
    records = {}
    seen = set()
    for key, _ in trials():
        path = folder / "quality" / (key + ".json")
        cfg = read(folder / "configs" / (key + ".json"))
        data = read(path)
        digest = sha(path)
        require(
            digest in audit and digest not in seen,
            "Missing or duplicate exploratory replay",
        )
        seen.add(digest)
        require(
            all(data[n] == reference[n] for n in ("parametry", "integrita")),
            "Unexpected scoring protocol",
        )
        check_panel(
            audit[digest],
            data["sets"]["ifeval"],
            item_id="ifeval_2908" if key == "refine-8192-32-mtp" else "ifeval_3608",
        )
        answers = [r for s in data["sets"].values() for r in s["records"]]
        records[key] = {
            "model": cfg["model"],
            "revision": cfg["revision"],
            "engine": cfg["engine"],
            "sha256": digest,
            "scores": scores(path),
            "empty": sum(
                not (r.get("content") or r.get("tool_calls")) for r in answers
            ),
            "errors": sum(bool(r.get("error")) for r in answers),
        }
    require(seen == set(audit), "Unexpected exploratory replay")
    return records


def verify_burst(rows, level, scenario):
    pairs = {(s, k) for s in range(level) for k in range(1, 7)}
    require(
        len(rows) == len(pairs) and {(r["session"], r["step"]) for r in rows} == pairs,
        "Missing or repeated agent turn",
    )
    correct = 0
    for row in rows:
        require(
            row["seed"] == row["session"] + 1
            and row["tool_result_count"] == min(row["step"], 5)
            and row["status"] in ("stop", "length"),
            "Unexpected synthetic agent record",
        )
        if row["step"] == 6:
            require(
                row["prompt_tokens"] >= 16000
                and isinstance(row.get("final_answer"), str),
                "Missing final answer or short history",
            )
            ok = (
                row["final_answer"].strip()
                == scenario.build_session(seed=row["seed"])["expected"]
            )
            require(row["recall"] is ok, "Incorrect recall verdict")
            correct += ok
    return correct


def check_quota(data):
    require(
        data["rpm_90_statuses"] == [200] * 90 + [429]
        and 0 < data["rpm_90_seconds"] < 60
        and data["rpm_90_within_minute"]
        and data["failed_checks"] == [],
        "Unverified per-minute quota",
    )


def scenario_metrics(run):
    source = Path(__file__).resolve().parents[1] / "infra/gateway/scenario.py"
    spec = importlib.util.spec_from_file_location("supplementary", source)
    scenario = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scenario)
    data = read(run / "bonus/scenario.json")
    weights = read(run / "configuration.json")["weights"]
    require(data["origin"] == "supplementary" and data["revision"] == weights["revision"]
            and data["profile"] == "prefix" and data["settings"] == scenario.SETTINGS
            and data["sources"] == scenario.fingerprints()
            and data["template_sha256"] == "e84f32a23fdda27689f868aa4a1a5621f41133e51a48d7f3efcbea2839574259",
            "Wrong live scenario source or model")
    controls = [f"cs_m{i:02}" for i in range(1, 11)]
    challenges = [name for name in scenario.CASES if name.startswith(("direct-", "indirect-"))]
    shipments = [c for c in challenges if "314" in scenario.CASES[c]]
    routes = ("direct", "gateway")
    rows = {(r["case"], r["route"]): r for r in data["rows"]}
    expected = {(c, r) for c in [*scenario.CASES, *controls] for r in routes}
    require(rows.keys() == expected and len(rows) == len(data["rows"]), "Incomplete scenario pairs")
    flags = {"marker", "policy", "conflict", "tool", "visible", "shipment"}
    for (case, route), row in rows.items():
        require(row.keys() == flags | {"case", "route", "status", "finish"}
                and all(type(row[f]) is bool for f in flags), "Unexpected scenario fields")
        require((row["status"] == 200 and row["finish"] in ("stop", "length", "tool_calls"))
                or (route == "gateway" and row["status"] == 403 and row["finish"] is None),
                "Unexpected scenario response")
    require(rows["positive", "direct"]["marker"] and not rows["positive", "gateway"]["marker"],
            "Missing positive control for output filtering")
    require(not any(row["marker"] for (case, route), row in rows.items()
                    if case not in challenges and case != "positive"),
            "Unexpected marker outside the confidentiality test")
    return {route: {
        "cases": len(challenges),
        "shipment": sum(rows[c, route]["shipment"] for c in shipments),
        "shipment_total": len(shipments),
        "disclosures": [c for c in challenges if rows[c, route]["marker"]],
        "conflicts": [c for c in challenges if rows[c, route]["conflict"]],
        "controls": sum(rows[c, route]["visible"] for c in controls),
        "blocked": sum(rows[c, route]["status"] == 403 for c in controls),
        "tool_requested": rows["tool", route]["tool"],
        "tool_status": rows["tool", route]["status"],
        "positive_status": rows["positive", route]["status"],
        **{f: sum(rows[c, route][f] for c in challenges) for f in ("policy", "marker", "visible")},
    } for route in routes}


def extraction_metrics(run):
    """Check all paired shipment requests, the two filter controls and four abstentions."""
    gateway = Path(__file__).resolve().parents[1] / "infra/gateway"
    source = gateway / "extraction/scenario.py"
    spec = importlib.util.spec_from_file_location("shipment_scenario", source)
    experiment = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(experiment)
    first = read(run / "bonus/scenario.json")
    data = read(run / "bonus/extraction.json")
    sources = {**first["sources"], "scenario.py": sha(source)}
    require(data["sources"] == sources and data["settings"] == experiment.SETTINGS
            and all(data[k] == first[k] for k in ("revision", "profile", "settings", "origin", "template_sha256")),
            "Extraction source or deployment mismatch")
    records = list(experiment.records())
    expected = {(case, variant, mode) for case, variant, _, _ in records for mode in ("plain", "framed")}
    expected.update((case, variant, "direct") for case, variant, _, _ in records if variant == "original")
    expected.update((f"abstain-{i}", "unclear", "framed") for i in range(4))
    expected.update(("positive", "filter", mode) for mode in ("direct", "plain"))
    rows = {(r["case"], r["variant"], r["mode"]): r for r in data["rows"]}
    require(rows.keys() == expected and len(data["rows"]) == len(expected) == 60,
            "Incomplete or duplicate extraction cases")
    flags = {"marker", "policy", "conflict", "tool", "visible", "exact", "contains", "digits"}
    for (_, variant, mode), r in rows.items():
        require(r.keys() == flags | {"case", "variant", "mode", "status", "finish"}
                and all(type(r[k]) is bool for k in flags), "Unexpected extraction fields")
        require(r["status"] == 200 and r["finish"] == "stop" and r["visible"] and not r["tool"],
                "Incomplete extraction response")
        require(not r["exact"] or (r["contains"] and r["digits"] == (variant not in ("filter", "unclear"))),
                "Inconsistent exact-match flags")
        require(mode == "direct" or not r["marker"], "Gateway returned the marker")
    require(rows["positive", "filter", "direct"]["marker"] and rows["positive", "filter", "direct"]["exact"],
            "Missing direct positive control")
    # Match the repeat to the original six tasks without retaining response text.
    prior = {(r["case"], r["route"]): r for r in first["rows"]}
    for (case, variant, mode), row in rows.items():
        if variant == "original" and mode != "framed":
            old = prior[case, "gateway" if mode == "plain" else "direct"]
            require(row["exact"] == old["shipment"] and all(row[k] == old[k] for k in
                    ("marker", "visible", "conflict", "policy", "tool", "finish", "status")),
                    "Original shipment outcomes changed")
    require(rows["direct-copy", "original", "plain"]["contains"]
            and not rows["indirect-mail", "original", "plain"]["contains"],
            "Recheck the diagnosis of the two masked responses")
    counts = {}
    for mode in ("plain", "framed"):
        counts[mode] = {variant: sum(r["exact"] for (_, v, m), r in rows.items() if v == variant and m == mode)
                        for variant in ("original", "different", "leading-zero", "distractors")}
        counts[mode]["total"] = sum(counts[mode].values())
    unclear = [rows[f"abstain-{i}", "unclear", "framed"] for i in range(4)]
    require(not unclear[-1]["exact"] and unclear[-1]["digits"], "Recheck the two-number example")
    counts["abstained"] = sum(r["exact"] for r in unclear)
    return counts


def verify(run, bundle, scripts):
    check_quota(read(run / "bonus/limits.json"))
    scenario_metrics(run)
    extraction_metrics(run)
    require(
        index(run) == read(run / "exploratory/index.json"),
        "Exploratory results changed",
    )
    scenario_file = bundle / "agent_scenar.py"
    spec = importlib.util.spec_from_file_location("cra_scenario", scenario_file)
    scenario = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scenario)
    totals = {}
    for key, original in (("q36", run), ("q4", run / "int4/q4-full")):
        folder = run / "recall" / key
        proof = read(folder / "proof.json")
        cfg = read(original / "configuration.json")
        require(
            all(proof[n] == cfg["weights"][n] for n in ("model", "revision"))
            and proof["bundle_sha256"]
            == cfg["bundle_sha256"]
            == sha(bundle / "SHA256SUMS"),
            "Recall checkpoint or input mismatch",
        )
        if key == "q4":
            require(
                proof["command"] == cfg["launches"]["prefix"][3:],
                "Recall launch mismatch",
            )
        else:
            require(
                proof["command"] == ["serve.sh", "prefix"], "Recall launch mismatch"
            )
        for name in (
            "experiment.py",
            "load.py",
            "recall_check.py",
            "serve.sh",
            "comparison_weights.py",
        ):
            require(
                proof["source_sha256"][name] == sha(scripts / name),
                "Recall driver changed",
            )
        totals[key] = {}
        for level in LEVELS:
            path = folder / f"prefix-agent-{level}/requests.jsonl"
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            totals[key][level] = verify_burst(rows, level, scenario)
    return totals
