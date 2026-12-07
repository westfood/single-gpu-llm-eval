"""Build reproducible one-user chat workloads from the supplied Czech questions."""

import argparse
import hashlib
import json
from pathlib import Path


def build(source, output):
    rows = [
        json.loads(line) for line in source.read_text().splitlines() if line.strip()
    ]
    by_id = {row["id"]: row["prompt"] for row in rows}
    # Arithmetic items allow an explanation, whereas many other supplied items
    # explicitly require a number, one word or one short sentence.
    ids = [f"cs_m{i:02}" for i in range(1, 21)]
    plans = {
        "single": [[key] for key in ids],
        "prose": [[key] for key in ("cs_i07", "cs_i09", "cs_i11", "cs_i18", "cs_i19")],
        "paired": [ids[i : i + 2] for i in range(0, len(ids), 2)],
    }
    output.mkdir(parents=True, exist_ok=False)
    for name, groups in plans.items():
        with (output / f"{name}.jsonl").open("w") as stream:
            for keys in groups:
                prompt = "\n\n".join(by_id[key] for key in keys)
                print(
                    json.dumps({"ids": keys, "prompt": prompt}, ensure_ascii=False),
                    file=stream,
                )
    (output / "source.json").write_text(
        json.dumps(
            {
                "source": source.name,
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "max_tokens": 400,
                "temperature": 0,
                "seed": 42,
                "concurrency": 1,
                "selection": "All 20 Czech arithmetic items in ID order, singly and in adjacent pairs, plus five supplied multi-sentence or list prompts. Text is unchanged. The separate paired timing control sets min_tokens=max_tokens=200.",
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    build(args.source, args.output)
