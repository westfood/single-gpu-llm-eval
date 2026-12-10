"""Recompute the L40S supplemental budget report from request rows and blind grades."""

import argparse
import hashlib
import json
import random
import statistics
from pathlib import Path

from czech_review import RUBRIC
from load import percentile


def read(path):
    return json.loads(path.read_text())


def digest(case_id, reply):
    return hashlib.sha256((case_id + "\n" + reply).encode()).hexdigest()


def blind(run, cases_path, dest):
    cases = [json.loads(line) for line in cases_path.read_text().splitlines()]
    alternatives = {c["id"]: {} for c in cases}
    for path in sorted(run.glob("users-*/*/clients.json")):
        for response in read(path):
            case = response["id"]
            reply = response["reply"]
            alternatives[case][digest(case, reply)] = reply
    result = []
    for case in cases:
        choices = sorted(alternatives[case["id"]].items())
        random.Random("budget-v1/" + case["id"]).shuffle(choices)
        result.append(
            dict(
                **case, replies=[{"id": key, "reply": reply} for key, reply in choices]
            )
        )
    dest.write_text(
        json.dumps({"rubric": RUBRIC, "cases": result}, ensure_ascii=False, indent=2)
    )


def summarize(run, grades):
    out = []
    for path in sorted(run.glob("users-*/*/clients.json")):
        clients = read(path)
        case_scores = [grades.get(digest(c["id"], c["reply"])) for c in clients]
        ranked = all(g is not None for g in case_scores)
        batches = sorted((path.parent / "agents").glob("batch-*/done"))
        jobs, requests = [], []
        for done in batches:
            for name, acc in (("sessions", jobs), ("requests", requests)):
                acc.extend(
                    json.loads(line)
                    for line in (done.parent / (name + ".jsonl"))
                    .read_text()
                    .splitlines()
                )
        timings = [c["timing"] for c in clients]
        first = [r["ttft"] for r in timings if r["ttft"] is not None]
        reasons = [
            r["reasoning_tokens"]
            for r in timings
            if r.get("reasoning_tokens") is not None
        ]
        out.append(
            dict(
                users=int(path.parent.parent.name.split("-")[-1]),
                arm=path.parent.name,
                customers=len(clients),
                visible=sum(bool(c["reply"].strip()) for c in clients),
                send_ready=sum(g == [2, 2, 2] for g in case_scores) if ranked else None,
                customer_caps=sum(r["status"] == "length" for r in timings),
                median_reasoning_tokens=statistics.median(reasons) if reasons else None,
                customer_first_p95_s=percentile(first, 0.95),
                customer_wall_p95_s=percentile([r["duration"] for r in timings], 0.95),
                correct_jobs=sum(j["correct"] for j in jobs),
                uncapped_correct_jobs=sum(j["uncapped"] for j in jobs),
                jobs=len(jobs),
                job_wall_p95_s=percentile(
                    [j["end"] - j["scheduled"] for j in jobs], 0.95
                ),
                agent_caps=sum(r["status"] == "length" for r in requests),
                agent_requests=len(requests),
            )
        )
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", type=Path)
    p.add_argument("--blind-packet", type=Path)
    p.add_argument("--cases", type=Path)
    p.add_argument("--grades", type=Path)
    args = p.parse_args()
    if args.blind_packet:
        if not args.cases:
            p.error("--blind-packet requires --cases")
        blind(args.run, args.cases, args.blind_packet)
    else:
        print(
            json.dumps(
                summarize(args.run, read(args.grades) if args.grades else {}), indent=2
            )
        )
