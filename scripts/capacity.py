"""Apply explicitly supplied service targets to the completed run evidence."""

import argparse
import json
from pathlib import Path
from results import prepare


def decide(evidence, target, min_rate, percentile, profile=None):
    if target <= 0 or min_rate <= 0:
        raise ValueError("Targets must be positive")
    loaded = evidence["overlap"]["profile"]
    name = profile or loaded
    quality = name == "baseline" or evidence["quality"][name]["accepted"]
    decisions = {}
    for n in (1, 5, 10, 20):
        row = evidence["performance"][f"{name}-agent-{n}"]
        delays = row["ttft_p95" if percentile == "p95" else "ttft_median"]
        rates = list(row["session_decode_tps"].values())
        # Preserve evidence of generation caps separately from transport/retrieval failures.
        checks = dict(
            quality=quality,
            full_load_quality_verified=n < 20
            or (name == loaded and evidence["quality"]["loaded20"]["accepted"]),
            recalled_all=row["recall_pass"] == n,
            six_steps_each=row["n"] == 6 * n,
            complete_outputs=row["statuses"].get("stop", 0) == 6 * n,
            ttft=delays is not None and delays <= target,
            rate=len(rates) == n and min(rates) >= min_rate,
        )
        decisions[n] = {
            "checks": checks,
            "accepted": all(checks.values()),
            "slowest_session_tps": min(rates) if rates else None,
        }
    return dict(
        profile=name,
        limit_ttft_seconds=target,
        percentile=percentile,
        min_per_user_tps=min_rate,
        levels=decisions,
        highest_passing=max(
            (n for n, d in decisions.items() if d["accepted"]), default=None
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("run", type=Path)
    p.add_argument("--max-ttft-seconds", type=float, required=True)
    p.add_argument("--ttft-stat", choices=["p95", "median"], required=True)
    p.add_argument("--min-user-tps", type=float, required=True)
    p.add_argument("--profile", choices=["baseline", "prefix", "slots8", "prefill2k"])
    args = p.parse_args()
    print(
        json.dumps(
            decide(
                prepare(args.run),
                args.max_ttft_seconds,
                args.min_user_tps,
                args.ttft_stat,
                args.profile,
            ),
            indent=2,
        )
    )
