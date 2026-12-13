"""Replay frozen CRA responses. A fixed diagnostic panel never replaces official scores."""
import argparse
import hashlib
import importlib
import json
import sys
from pathlib import Path

from quality import scores

PASSES = 20


def validate_ifeval_summary(saved):
    records = saved["records"]
    total = sum(r["detail"].get("instr_total", 0) for r in records)
    correct = sum(r["detail"].get("instr_ok", 0) for r in records)
    passed = sum(r["ok"] for r in records)
    expected = dict(instr_total=total, instr_ok=correct, ok=passed,
                    prompt_level=round(100 * passed / len(records), 2),
                    score=round(100 * correct / total, 2))
    if any(saved[k] != v for k, v in expected.items()):
        raise ValueError("Saved IFEval summary differs from case decisions")


def diagnostic(evaluator, items, saved, *, exploratory=False):
    # Only the external language detector is seeded for diagnostic replay.
    # No injection into the original inference/scoring process or dataset.
    from langdetect import DetectorFactory
    validate_ifeval_summary(saved)
    records = saved["records"]
    runs = []
    previous = DetectorFactory.seed
    try:
        for seed in range(PASSES):
            DetectorFactory.seed = seed
            checked = evaluator.summarize_set("ifeval", items, [dict(r) for r in records])
            changes = []
            for item, a, b in zip(items, records, checked["records"]):
                if (a["ok"], a["detail"]) == (b["ok"], b["detail"]):
                    continue
                possible = {"ifeval_3608": ["keywords:letter_frequency", "change_case:english_lowercase"]}
                if exploratory:
                    possible["ifeval_2908"] = ["detectable_content:postscript", "change_case:english_capital"]
                if (item["instruction_id_list"] != possible.get(a["id"])
                        or a.get("error") or a["detail"]["instr_total"] != 2
                        or abs(a["detail"]["instr_ok"] - b["detail"]["instr_ok"]) != 1):
                    raise ValueError(f"Unexpected IFEval difference: {a['id']}")
                changes.append(a["id"])
            if saved["errors"] != checked["errors"] or saved["instr_total"] != checked["instr_total"]:
                raise ValueError("Changed IFEval errors or instruction count")
            runs.append(dict(seed=seed, score=checked["score"], changed=changes))
    finally:
        DetectorFactory.seed = previous
    if all(r["changed"] for r in runs):
        raise ValueError("Persistent disagreement with saved IFEval decisions")
    return runs


def replay(bundle, files, *, variation=False, exploratory=False):
    sys.path.insert(0, str(bundle.resolve()))
    evaluator = importlib.import_module("kvalita")
    tests, hashes = evaluator.load_sets(str(bundle / "data"), evaluator.SETS, 0)
    expected = {"kvalita.py": evaluator.sha256_file(bundle / "kvalita.py"), "data": hashes}
    audit = {}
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
            if key == "ifeval" and variation:
                panel = diagnostic(evaluator, items, saved, exploratory=exploratory)
                changed = sum(bool(r["changed"]) for r in panel)
                print(f"{path.parent.name}/{path.name} IFEval: {changed}/{PASSES} differing replays, "
                      f"range {min(r['score'] for r in panel)}–{max(r['score'] for r in panel)}")
                audit[hashlib.sha256(path.read_bytes()).hexdigest()] = panel
                continue
            checked = evaluator.summarize_set(key, items, [dict(r) for r in records])
            for original, replayed in zip(records, checked["records"]):
                if any(original[field] != replayed[field] for field in ("ok", "detail")):
                    raise ValueError(f"{path.name}: decision differs for {key}/{original['id']}")
            fields = ["score", "ok", "errors"]
            if key == "ifeval":
                fields.extend(["prompt_level", "instr_total", "instr_ok"])
            for field in fields:
                if checked[field] != saved[field]:
                    raise ValueError(f"{path.name}: replay differs in {key}/{field}")
        print(f"{path.name}: all five suite scores, counts and fingerprints verified")
    return audit


def replay_with_variation(bundle, paths):
    return replay(bundle, paths, variation=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("results", type=Path, nargs="+")
    parser.add_argument("--record-ifeval-variation", action="store_true")
    parser.add_argument("--exploratory", action="store_true", help="Also diagnose language detection on ifeval_2908")
    parser.add_argument("--audit", type=Path, help="Write all diagnostic decisions keyed by result SHA-256")
    args = parser.parse_args()
    audit = replay(args.bundle, args.results, variation=args.record_ifeval_variation or bool(args.audit),
                   exploratory=args.exploratory)
    if args.audit:
        args.audit.write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n")
