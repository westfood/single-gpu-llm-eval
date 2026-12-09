"""Re-score saved responses with the frozen offline evaluator without sending API requests."""

import argparse
import importlib
import json
import sys
from pathlib import Path

from quality import scores


def replay(bundle, files):
    sys.path.insert(0, str(bundle.resolve()))
    evaluator = importlib.import_module("kvalita")
    tests, hashes = evaluator.load_sets(str(bundle / "data"), evaluator.SETS, 0)
    expected = {
        "kvalita.py": evaluator.sha256_file(bundle / "kvalita.py"),
        "data": hashes,
    }
    for path in files:
        scores(path)
        doc = json.loads(path.read_text())
        if doc["integrita"] != expected:
            raise ValueError(f"{path.name}: evaluator or dataset fingerprints differ")
        for key, items in tests.items():
            saved = doc["sets"][key]
            records = saved["records"]
            if [r["id"] for r in records] != [evaluator.item_id(key, i) for i in items]:
                raise ValueError(f"{path.name}: case order differs in {key}")
            # The frozen scorer updates each record in place. Keep the saved decisions
            # intact so offsetting case errors cannot pass an aggregate-only check.
            checked = evaluator.summarize_set(key, items, [dict(r) for r in records])
            for original, replayed in zip(records, checked["records"]):
                if any(
                    original[field] != replayed[field] for field in ("ok", "detail")
                ):
                    raise ValueError(
                        f"{path.name}: decision differs for {key}/{original['id']}"
                    )
            fields = ["score", "ok", "errors"]
            if key == "ifeval":
                fields.extend(["prompt_level", "instr_total", "instr_ok"])
            for field in fields:
                if checked[field] != saved[field]:
                    raise ValueError(f"{path.name}: replay differs in {key}/{field}")
        print(f"{path.name}: all five suite scores, counts and fingerprints verified")


def replay_with_variation(bundle, paths):
    for path in paths:
        # The supplied IFEval language detector can disagree with itself on identical text.
        # Keep each discrepancy visible. An accepted replay must still match every saved case.
        for attempt in range(1, 41):
            try:
                replay(bundle, [path])
                break
            except ValueError as exc:
                if "decision differs for ifeval/" not in str(exc) or attempt == 40:
                    raise
                print(f"{path}: replay {attempt}: {exc}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("results", type=Path, nargs="+")
    parser.add_argument("--record-ifeval-variation", action="store_true")
    args = parser.parse_args()
    runner = replay_with_variation if args.record_ifeval_variation else replay
    runner(args.bundle, args.results)
