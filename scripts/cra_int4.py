"""Check the Qwen4 INT4 alternative independently of the Qwen3.6 capacity decision."""

import re
from hashlib import sha256
from pathlib import Path

from comparison_weights import matches
from cra_checks import require
from overnight_checks import check_panel, full_comparison, prefix_hit_pct, steady
from results import PROFILES, lines, read

CHECKPOINT = (
    "Avesed/Qwen4-35B-A3B-INT4-W4A16",
    "884221765326a0002c6137dab4b945c0fe9fc539",
)
LEVELS = (1, 5, 10, 20)
LABELS = ("baseline-1", "baseline-2", "baseline-3", *PROFILES[1:], "loaded20")


def files():
    """Only reproducible inputs and results. Exclude host logs and weight shards."""
    yield from ("audit.json", "replay.log", "overnight_weights.py", "memory.txt")
    base = "q4-full"
    for name in (
        "configuration.json",
        "model-config.json",
        "hardware.txt",
        "driver-packages.json",
        "scorer-packages.json",
        "capacity.json",
        "full-load.done",
        "selection.json",
        "overlap.json",
    ):
        yield f"{base}/{name}"
    for label in LABELS:
        yield f"{base}/quality/{label}.json"
    for name in ("source.json", "single.jsonl", "paired.jsonl", "prose.jsonl"):
        yield f"{base}/profile-a-inputs/{name}"
    groups = [f"{base}/full-load"]
    groups.extend(
        f"{base}/profile-a-{key}" for key in ("single", "paired", "200", "prose")
    )
    for profile in PROFILES:
        yield f"{base}/{profile}-launch.json"
        yield f"{base}/{profile}-smoke.json"
        groups.extend(f"{base}/{profile}-agent-{n}" for n in LEVELS)
    for job in ("q4-steady", "q4-confirm"):
        yield f"{job}/prefix-launch.json"
        yield f"{job}/traffic20/window.json"
        groups.append(f"{job}/traffic20")
        groups.extend(f"{job}/repeat-{i}/prefix-agent-20" for i in range(1, 4))
    yield "q4-confirm/steady.json"
    for group in groups:
        for name in (
            "requests.jsonl",
            "resources.jsonl",
            "sessions.jsonl",
            "summary.json",
        ):
            yield f"{group}/{name}"


def build(run):
    root = run / "int4"
    path = root / "q4-full"
    fp8 = run / "hybrid/q4-full"
    config = read(path / "configuration.json")
    original = read(fp8 / "configuration.json")
    for key in (
        "bundle_sha256",
        "scorer_sha256",
        "driver_sha256",
        "warmup",
        "final_code_schema",
    ):
        require(config[key] == original[key], f"Unmatched Qwen4 setup: {key}")
    require(
        (path / "hardware.txt").read_bytes() == (fp8 / "hardware.txt").read_bytes(),
        "Different Qwen4 hardware",
    )
    require(
        config["source_sha256"].keys() == original["source_sha256"].keys(),
        "Different drivers",
    )
    for name, digest in config["source_sha256"].items():
        if name == "overnight_weights.py":
            source = root / name
        else:
            require(
                digest == original["source_sha256"][name],
                "Different Qwen4 measurement code",
            )
            source = run / "hybrid/measured-source" / name
            if not source.exists():
                source = Path(__file__).parent / name
        require(
            sha256(source.read_bytes()).hexdigest() == digest,
            f"Changed measurement script: {name}",
        )
    for profile in PROFILES:
        require(
            config["launches"][profile][3:] == original["launches"][profile][3:],
            "Different Qwen4 launch options",
        )
    for n in LEVELS:

        def opening(folder, level=n):
            rows = lines(folder / f"prefix-agent-{level}/requests.jsonl")
            return sorted(
                (r["seed"], r["prompt_tokens"]) for r in rows if r["step"] == 1
            )

        require(opening(path) == opening(fp8), "Unmatched Qwen4 inputs")
    entry = next(e for e in config["weights"]["files"] if e["path"] == "config.json")
    require(matches(path / "model-config.json", entry), "Changed INT4 model config")
    memory = (root / "memory.txt").read_text()
    require("MarlinExperts [w=int4" in memory, "INT4 experts not verified")
    audit = read(root / "audit.json")
    seen = set()
    for label in LABELS:
        score = path / f"quality/{label}.json"
        digest = sha256(score.read_bytes()).hexdigest()
        require(digest in audit and digest not in seen, "Missing or duplicate replay")
        seen.add(digest)
        check_panel(audit[digest], read(score)["sets"]["ifeval"])
    require(seen == set(audit), "Unexpected replay")
    result = full_comparison(
        root,
        read(run / "quality/baseline-1.json"),
        "q4",
        checkpoint=CHECKPOINT,
        record_missing=True,
    )
    require(
        result["profile"] == "prefix"
        and all(g["accepted"] for g in result["gates"].values()),
        "Review INT4 profile and quality",
    )
    repeat = steady(root / "q4-confirm", "prefix", config)
    require(
        repeat["steady"] == read(root / "q4-confirm/steady.json")["steady"],
        "Changed confirmation",
    )
    for key, pattern in (
        ("weights_gib", r"Model loading took ([0-9.]+) GiB"),
        ("cache_gib", r"Available KV cache memory: ([0-9.]+) GiB"),
    ):
        (value,) = re.findall(pattern, memory)
        result[key] = float(value)
    result["repeat"] = repeat
    result["prefix_hit_pct"] = prefix_hit_pct(path / "prefix-agent-20")
    return result
