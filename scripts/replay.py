"""Re-score saved responses with the frozen offline evaluator without sending API requests."""

import argparse
import importlib
import json
from pathlib import Path
import sys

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
            checked = evaluator.summarize_set(key, items, records)
            for field in ("score", "ok", "errors"):
                if checked[field] != saved[field]:
                    raise ValueError(f"{path.name}: replay differs in {key}/{field}")
        print(f"{path.name}: all five suite scores, counts and fingerprints verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("results", type=Path, nargs="+")
    args = parser.parse_args()
    replay(args.bundle, args.results)
