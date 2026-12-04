"""Validate complete scorer files and compute the specified quality gate."""

import json
from pathlib import Path
import statistics

SIZES = {"gsm8k": 100, "ifeval": 100, "bfcl": 50, "needle": 20, "cs": 50}


def scores(path):
    data = json.loads(Path(path).read_text())
    params = data["parametry"]
    if (params["temperature"], params["seed"], params["limit"]) != (0, 42, 0):
        raise ValueError(f"Unexpected scorer settings in {path}")
    if set(data["sets"]) != set(SIZES):
        raise ValueError(f"Missing or unexpected suites in {path}")
    for name, count in SIZES.items():
        suite = data["sets"][name]
        if suite["n"] != count or len(suite["records"]) != count:
            raise ValueError(f"Incomplete {name} in {path}")
    return {name: data["sets"][name]["score"] for name in SIZES}


def compare(references, candidate):
    original = [json.loads(Path(p).read_text()) for p in [*references, candidate]]
    reference = original[0]
    for run in original:
        if (
            run["integrita"] != reference["integrita"]
            or run["model"] != reference["model"]
            or run["parametry"]["concurrency"] != 1
        ):
            raise ValueError(
                "Runs use different inputs, scorer, model or evaluator concurrency"
            )
    baseline = [scores(p) for p in references]
    if len(baseline) != 3:
        raise ValueError("Three single-user references required")
    current = scores(candidate)
    deltas = {
        key: round(current[key] - statistics.mean(r[key] for r in baseline), 6)
        for key in SIZES
    }
    mean_delta = round(statistics.mean(deltas.values()), 6)
    return dict(
        scores=current,
        mean=statistics.mean(current.values()),
        delta=deltas,
        mean_delta=mean_delta,
        accepted=mean_delta >= -4 and min(deltas.values()) >= -10,
    )
