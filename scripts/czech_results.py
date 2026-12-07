"""Recompute the matched scores, timing and blind-review totals from saved evidence."""

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

from capacity import MAX_TTFT_SECONDS, MIN_USER_TPS
from czech_review import MODELS
from load import summarize
from quality import scores


def read(path):
    return json.loads(path.read_text())


def recompute(runs, review):
    grades = read(review / "grades.json")
    key = read(review / "key.json")
    if len(key) != 100 or set(key) != set(grades):
        raise ValueError("Missing or unexpected blind grades")
    client = defaultdict(list)
    for code, grade in grades.items():
        marks = [grade[k] for k in ("facts", "action", "czech")]
        if not all(type(v) is int and 0 <= v <= 2 for v in marks):
            raise ValueError(f"Invalid grade for {code}")
        client[key[code]].append(marks)
    result = {}
    fingerprint = read(runs / "qwen" / "score.json")["integrita"]
    for model in MODELS:
        out = runs / model
        if not (out / ".done").is_file() or len(client[model]) != 20:
            raise ValueError(f"Incomplete run for {model}")
        q = scores(out / "score.json")
        raw = read(out / "score.json")
        if raw["integrita"] != fingerprint or raw["parametry"]["concurrency"] != 1:
            raise ValueError(
                f"Different scorer, inputs or scorer concurrency for {model}"
            )
        timing = {}
        for n in (1, 5):
            work = out / f"prefix-agent-{n}"
            rows = [
                json.loads(line)
                for line in (work / "requests.jsonl").read_text().splitlines()
            ]
            s = summarize(rows)
            saved = read(work / "summary.json")
            for k in ("n", "statuses", "ttft_p95", "recall_pass"):
                if s[k] != saved[k]:
                    raise ValueError(f"Summary mismatch for {model} at {n}, {k}")
            rates = s["session_decode_tps"]
            errors = sum(
                count
                for status, count in s["statuses"].items()
                if status not in ("stop", "length")
            )
            timing[n] = {
                "p50": s["ttft_median"],
                "p95": s["ttft_p95"],
                "slowest_tps": min(rates.values(), default=None),
                "aggregate_tps": s["aggregate_output_tps"],
                "requests": s["n"],
                "max_prompt_tokens": s["max_input_tokens"],
                "errors": errors,
                "caps": s["statuses"].get("length", 0),
                "recall": s["recall_pass"],
                "recall_attempted": s["recall_attempted"],
                "timing_pass": len(rates) == n
                and min(rates.values()) >= MIN_USER_TPS
                and s["ttft_p95"] is not None
                and s["ttft_p95"] <= MAX_TTFT_SECONDS,
            }
        clients = read(out / "clients.json")
        if [r["id"] for r in clients] != [f"{i:02}" for i in range(1, 21)]:
            raise ValueError(f"Unexpected client case IDs for {model}")
        smoke = read(out / "smoke.json")
        result[model] = {
            "quality": q,
            "mean": statistics.mean(q.values()),
            "czech_correct": {
                section: sum(
                    r["ok"]
                    for r in raw["sets"]["cs"]["records"]
                    if r["id"].startswith(prefix)
                )
                for section, prefix in (
                    ("math", "cs_m"),
                    ("instructions", "cs_i"),
                    ("facts", "cs_z"),
                )
            },
            "scorer_errors": sum(s["errors"] for s in raw["sets"].values()),
            "timing": timing,
            "client_totals": dict(
                zip(("facts", "action", "czech"), map(sum, zip(*client[model])))
            ),
            "send_ready": client[model].count([2, 2, 2]),
            "client_statuses": [r["timing"]["status"] for r in clients],
            "smoke": {k: smoke[k] for k in ("tool_ok", "final_ok")},
        }
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("runs", type=Path)
    p.add_argument("review", type=Path)
    args = p.parse_args()
    print(json.dumps(recompute(args.runs, args.review), indent=2))
