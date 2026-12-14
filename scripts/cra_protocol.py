"""Common checks for the six-turn CRA workload and its measured variants."""
from capacity import MAX_TTFT_SECONDS, MIN_USER_TPS
from cra_checks import require

LEVELS = (1, 5, 10, 20)
RUN_FILES = ("requests.jsonl", "resources.jsonl", "sessions.jsonl", "summary.json")


def check_turns(rows, sessions):
    expected = {(session, step) for session in range(sessions) for step in range(1, 7)}
    actual = {(row["session"], row["step"]) for row in rows}
    require(len(rows) == len(expected) and actual == expected, "Missing or duplicate agent turn")
    require(all(row["tool_result_count"] == min(row["step"], 5) for row in rows),
            "Incorrect tool history")


def slowest(stats, sessions):
    rates = stats["session_decode_tps"].values()
    return min(rates) if len(rates) == sessions else None


def passes_burst(stats, sessions):
    """Screen a burst before scoring quality and the separate sustained workload."""
    rate = slowest(stats, sessions)
    latency = stats["ttft_p95"]
    return (
        stats["n"] == stats.get("timed_turns") == 6 * sessions
        and stats["statuses"] == {"stop": 6 * sessions}
        and stats["recall_pass"] == sessions
        and rate is not None and rate >= MIN_USER_TPS
        and latency is not None and latency <= MAX_TTFT_SECONDS
    )
