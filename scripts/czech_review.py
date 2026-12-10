"""Generate a blind, deterministic review packet from the five models' saved replies."""

import argparse
import hashlib
import json
import random
from pathlib import Path

MODELS = ("qwen", "ctu", "llama", "mistral", "gemma")
RUBRIC = {
    "facts": "2 = all decision-relevant facts are correct, 1 = a minor omission or imprecision, 0 = a material contradiction or an invented fact or commitment.",
    "action": "2 = requested action, register and format are fulfilled, 1 = a minor lapse, 0 = a missing or wrong essential action, unusable format, or no usable answer.",
    "czech": "2 = idiomatic and ready to send, 1 = understandable but needs a wording or grammar edit, 0 = hard to understand or substantially the wrong language.",
}


def write_packet(runs, cases_path, dest, models=MODELS):
    cases = [json.loads(line) for line in cases_path.read_text().splitlines()]
    replies = {}
    if not 2 <= len(models) <= 26 or len(set(models)) != len(models):
        raise ValueError("Choose 2 to 26 distinct deployments")
    for model in models:
        data = json.loads((runs / model / "clients.json").read_text())
        if [row["id"] for row in data] != [case["id"] for case in cases]:
            raise ValueError(f"{model}: client case order differs")
        replies[model] = {row["id"]: row["reply"] for row in data}
    dest.mkdir(parents=True, exist_ok=True)
    packet, key = [], {}
    for case in cases:
        order = list(models)
        case_id = case["id"]
        seed = hashlib.sha256(("czech-review-v1/" + case_id).encode()).digest()
        random.Random(seed).shuffle(order)
        responses = {}
        for label, model in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", order):
            responses[label] = replies[model][case_id]
            key[case_id + label] = model
        packet.append({**case, "responses": responses})
    (dest / "blind.json").write_text(
        json.dumps({"rubric": RUBRIC, "cases": packet}, ensure_ascii=False, indent=2)
    )
    (dest / "key.json").write_text(json.dumps(key, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("runs", type=Path)
    p.add_argument("cases", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--models", nargs="+", default=MODELS)
    args = p.parse_args()
    write_packet(args.runs, args.cases, args.dest, args.models)
