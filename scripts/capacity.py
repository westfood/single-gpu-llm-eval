"""Apply explicitly supplied service targets to the completed run evidence."""

import argparse
import json
from pathlib import Path

MAX_TTFT_SECONDS = 2.0
MIN_USER_TPS = 15.0


def decide(
    evidence,
    target=MAX_TTFT_SECONDS,
    min_rate=MIN_USER_TPS,
    percentile="p95",
    profile=None,
):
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
            all_turns_timed=row.get("timed_turns", row["n"]) == 6 * n,
            requests_returned=sum(
                row["statuses"].get(status, 0) for status in ("stop", "length")
            )
            == 6 * n,
            ttft=delays is not None and delays <= target,
            rate=len(rates) == n and min(rates) >= min_rate,
        )
        checks["complete_outputs"] = row["statuses"].get("stop", 0) == 6 * n
        decisions[n] = {
            "checks": checks,
            "timing_pass": checks["ttft"] and checks["rate"],
            "capacity_pass": all(checks.values()),
            "accepted": all(checks.values()),
            "slowest_session_tps": min(rates) if rates else None,
        }
    return dict(
        profile=name,
        limit_ttft_seconds=target,
        percentile=percentile,
        min_per_user_tps=min_rate,
        levels=decisions,
        highest_capacity=max(
            (n for n, d in decisions.items() if d["capacity_pass"]), default=None
        ),
        highest_passing=max(
            (n for n, d in decisions.items() if d["accepted"]), default=None
        ),
    )


if __name__ == "__main__":
    from results import prepare

    p = argparse.ArgumentParser()
    p.add_argument("run", type=Path)
    p.add_argument("--max-ttft-seconds", type=float, default=MAX_TTFT_SECONDS)
    p.add_argument("--ttft-stat", choices=["p95", "median"], default="p95")
    p.add_argument("--min-user-tps", type=float, default=MIN_USER_TPS)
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
