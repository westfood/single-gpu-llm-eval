"""Diagnose 27B final-answer formatting on the three matched five-user 16K bursts."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path


def check_final(text, expected):
    try:
        obj = json.loads(text)
    except ValueError:
        obj = None
    obj = obj if isinstance(obj, dict) else {}
    return {
        "final_json": set(obj) == {"ticket", "status", "dalsi_krok", "kod"},
        "ticket": obj.get("ticket") == "TEST-101",
        "status": obj.get("status") == "In Review",
        "recall": obj.get("kod") == expected,
        "next_step": isinstance(obj.get("dalsi_krok"), str) and bool(obj["dalsi_krok"].strip()),
    }


def replay(root):
    counts = Counter(jobs=0, correct_as_served=0, fenced=0, empty=0, tool_pass=0,
                     field_pass_after_unwrap=0, whole_pass_after_unwrap=0)
    for rep in (1, 2, 3):
        path = root / f"t16000-n5-r{rep}"
        tasks = [json.loads(line) for line in (path / "sessions.jsonl").read_text().splitlines()]
        requests = [json.loads(line) for line in (path / "requests.jsonl").read_text().splitlines()]
        if {t["session"] for t in tasks} != set(range(5)) or len(tasks) != 5:
            raise ValueError(f"Incomplete burst: {path.name}")
        for task in tasks:
            req = [r for r in requests if r["session"] == task["session"]]
            if len(req) != 12 or len(task["checks"]) != 6:
                raise ValueError(f"Incomplete job: {path.name}, session {task['session']}")
            final, = [r for r in req if r["step"] == 6 and r["phase"] == "answer"]
            text = (final["reply"].get("content") or "").strip()
            original = task["checks"][-1]
            strict = check_final(text, task["expected"])
            if any(original[k] != v for k, v in strict.items()):
                raise ValueError("Final checks differ from the saved evidence")
            earlier = all(all(step.values()) for step in task["checks"][:-1])
            transport = all(r["status"] in ("stop", "length", "tool_calls") for r in req)
            other_checks = earlier and original["tool"] and transport
            if (other_checks and all(strict.values())) != task["correct"]:
                raise ValueError("Whole-job replay differs from saved evidence")
            match = re.fullmatch(r"```json[ \t]*\r?\n(.*?)\r?\n```", text, flags=re.DOTALL)
            fields = check_final(match[1], task["expected"]) if match else strict
            counts.update(jobs=1, correct_as_served=int(task["correct"]), fenced=int(bool(match)),
                          empty=int(not text), tool_pass=sum(step["tool"] for step in task["checks"]),
                          field_pass_after_unwrap=int(all(fields.values())),
                          whole_pass_after_unwrap=int(other_checks and all(fields.values())))
    return dict(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("int4_run", type=Path)
    parser.add_argument("fp8_run", type=Path)
    args = parser.parse_args()
    print(json.dumps({"int4": replay(args.int4_run), "fp8": replay(args.fp8_run)}, indent=2))
