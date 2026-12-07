"""Recompute context-length distributions and single-user probe results from evidence."""

import argparse
import csv
import json
import math
import statistics
from pathlib import Path

from long_context import PROFILES


def quantiles(values):
    ordered = sorted(values)
    return {
        label: ordered[math.ceil(fraction * len(ordered)) - 1]
        for label, fraction in (
            ("p50", 0.5),
            ("p90", 0.9),
            ("p95", 0.95),
            ("p99", 0.99),
        )
    }


def distributions(reference):
    result = {}
    for path in sorted(reference.iterdir()):
        if path.suffix == ".csv":
            with path.open() as stream:
                values = [int(row["ContextTokens"]) for row in csv.DictReader(stream)]
        elif path.suffix == ".jsonl":
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            values = [row["prompt_tokens"] for row in rows]
        else:
            continue
        result[path.stem] = {
            "requests": len(values),
            "min": min(values),
            **quantiles(values),
            "max": max(values),
            "requests_at_or_below_input_tier": {
                size: sum(value <= size for value in values)
                for size in PROFILES["native"]
            },
        }
        if path.suffix == ".jsonl":
            result[path.stem]["ttft_seconds"] = quantiles([row["ttft"] for row in rows])
    return result


def summarize(root):
    results = {}
    for profile, sizes in PROFILES.items():
        tiers = []
        for size in sizes:
            rows = [
                json.loads((root / profile / f"rep{rep}" / f"{size}.json").read_text())
                for rep in range(1, 4)
            ]
            if any(
                row["input_tokens"] != size or row["output_allowance"] != 400
                for row in rows
            ):
                raise ValueError(f"Unexpected token budget for {profile} at {size}")
            if len({r["input_ids_sha256"] for r in rows}) != len(rows):
                raise ValueError(f"Duplicate input for {profile} at {size}")
            accepted = [r for r in rows if r["exact_input_verified"]]
            times = [r["ttft_s"] for r in accepted]
            tiers.append(
                {
                    "input_tokens": size,
                    "attempts": len(rows),
                    "exact_inputs": len(accepted),
                    "ordered_recall_passes": sum(
                        r["ordered_recall"] is True for r in accepted
                    ),
                    "median_ttft_s": statistics.median(times) if times else None,
                    "min_ttft_s": min(times, default=None),
                    "max_ttft_s": max(times, default=None),
                    "median_elapsed_s": statistics.median(
                        r["elapsed_s"] for r in accepted
                    )
                    if accepted
                    else None,
                }
            )
        results[profile] = tiers
    return {
        "reference_distributions": distributions(root / "reference"),
        "single_user": results,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("evidence", type=Path)
    print(json.dumps(summarize(cli.parse_args().evidence), indent=2))
