"""Verify an extracted final hand-in against its manifest, measured runs and report."""

import argparse
import hashlib
import itertools
import json
import tempfile
from pathlib import Path

from capacity import decide
from profile_a import build
from results import prepare, render


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_gateway(measurements, profile, bundle):
    from cra_checks import gateway_metrics
    from results import lines, read
    ids = [r["id"] for r in lines(bundle / "data/cs_50.jsonl")]
    bonus = measurements / "bonus"
    result = gateway_metrics(read(bonus / "cpu.json"), read(bonus / "live/overhead.json"), profile, ids)
    print(f"Gateway: {result['pairs']} matched pairs and {result['waves']} isolation tests passed.")


def verify(root, bundle=None):
    manifest = (root / "SHA256SUMS").read_text().splitlines()
    covered = set()
    for line in manifest:
        expected, name = line.split("  ", 1)
        path = (root / name).resolve()
        require(
            path.is_relative_to(root) and name not in covered,
            f"Invalid manifest path {name}",
        )
        require(
            hashlib.sha256(path.read_bytes()).hexdigest() == expected,
            f"Checksum mismatch: {name}",
        )
        covered.add(name)
    actual = {
        str(p.relative_to(root))
        for p in root.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    require(
        actual == covered | {"SHA256SUMS"},
        "Extracted contents differ from the manifest",
    )

    measurements = root / "measurements"
    finalist = (root / "deployment.json").is_file()
    cra = False
    if finalist:
        config = json.loads((measurements / "configuration.json").read_text())
        for name, digest in config.get("source_sha256", {}).items():
            original = measurements / "measured-source"
            path = (original if original.is_dir() else root / "source/scripts") / name
            require(hashlib.sha256(path.read_bytes()).hexdigest() == digest,
                    f"Measurement source differs: {name}")
        if bundle is None and (root / "source/test-suites/assignment/bundle").is_dir():
            bundle = root / "source/test-suites/assignment/bundle"
    inputs = measurements / "profile-a-inputs"
    require(inputs.is_dir(), "Profile A inputs missing from the final hand-in")
    scenarios = root / "scenarios"
    checksums = {}
    for line in (scenarios / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        checksums[name] = digest
    for name in ("agent_scenar.py", "vzor_request.json"):
        require(
            hashlib.sha256((scenarios / name).read_bytes()).hexdigest()
            == checksums[name],
            f"Supplied fixture differs: {name}",
        )
    baseline = json.loads((measurements / "quality/baseline-1.json").read_text())
    fingerprints = baseline["integrita"]
    require(
        checksums["kvalita.py"] == fingerprints["kvalita.py"],
        "Scorer fingerprint differs",
    )
    for name, digest in fingerprints["data"].items():
        require(
            checksums["data/" + name] == digest, f"Dataset fingerprint differs: {name}"
        )
    if bundle is not None:
        require(
            (bundle / "SHA256SUMS").read_bytes()
            == (scenarios / "SHA256SUMS").read_bytes(),
            "Original bundle manifest differs",
        )
        for name, digest in checksums.items():
            require(
                hashlib.sha256((bundle / name).read_bytes()).hexdigest() == digest,
                f"Original bundle member differs: {name}",
            )
        with tempfile.TemporaryDirectory() as temp:
            expected = Path(temp) / "inputs"
            build(bundle / "data/cs_50.jsonl", expected)
            for path in expected.iterdir():
                require(
                    path.read_bytes() == (inputs / path.name).read_bytes(),
                    f"Profile A fixture differs from original inputs: {path.name}",
                )
    with tempfile.TemporaryDirectory() as output:
        names = ["recomputed.json", "report.html", "review.md"]
        if finalist:
            from finalist_delivery import render as render_finalist
            notes = json.loads((root / "report-notes.json").read_text())
            cra = notes.get("format") == "cra-35b"
            if cra:
                require(len(config["source_sha256"]) >= 8, "Missing measurement fingerprints")
                names.append("report-notes.json")
                if notes.get("include_hybrids"):
                    from overnight_checks import submission_files
                    require(all("measurements/hybrid/" + name in covered for name in submission_files()),
                            "Missing hybrid comparison evidence")
                    for model in ("granite-full", "q4-full", "nano-b"):
                        cfg = json.loads((measurements / "hybrid" / model / "configuration.json").read_text())
                        require(cfg["bundle_sha256"] == config["bundle_sha256"],
                                "Different CRA package in model comparison")
                        for name, digest in cfg["source_sha256"].items():
                            source = measurements / "hybrid/measured-source" / name
                            if not source.exists():
                                source = root / "source/scripts" / name
                            require(hashlib.sha256(source.read_bytes()).hexdigest() == digest,
                                    f"Changed comparison script: {name}")
                if notes.get("include_int4"):
                    import cra_int4
                    require(all("measurements/int4/" + f in covered for f in cra_int4.files()),
                            "Missing Qwen4 INT4 evidence")
                    for f in inputs.iterdir():
                        require(f.read_bytes() == (measurements / "int4/q4-full/profile-a-inputs" / f.name).read_bytes(),
                                "INT4 chat fixtures differ")
                    names.append("int4.json")
                if notes.get("include_evidence"):
                    import cra_evidence
                    require(all("measurements/" + f in covered for f in cra_evidence.files()),
                            "Missing exploratory or recall evidence")
                    totals = cra_evidence.verify(measurements, bundle, root / "source/scripts")
                    shipment = cra_evidence.extraction_metrics(measurements)
                    print(f"Shipment extraction: {shipment['plain']['total']}/24 to {shipment['framed']['total']}/24. "
                          f"Correct abstentions: {shipment['abstained']}/4.")
                    print("Independent exact recall at 1, 5, 10 and 20 sessions:", totals)
                if notes.get("include_tuning"):
                    from cra_tuning import files
                    require(all("measurements/tuning/" + name in covered for name in files()),
                            "Missing tuning evidence")
                    names.append("tuning.json")
                require(bundle and hashlib.sha256((bundle / "SHA256SUMS").read_bytes()).hexdigest()
                        == config["bundle_sha256"], "Unexpected frozen input manifest")
                check_gateway(measurements, notes["profile"], bundle)
            render_finalist(measurements, Path(output), notes=notes)
            names.append("deployment.json")
        else:
            render(measurements, Path(output))
        for name in names:
            require(
                (Path(output) / name).read_bytes() == (root / name).read_bytes(),
                f"Reproduction failed: {name}",
            )

    result = prepare(measurements)
    decision = decide(result)
    chosen = decision["profile"]
    smoke = json.loads((measurements / f"{chosen}-smoke.json").read_text())
    require(
        smoke["tool_ok"] and smoke["final_ok"],
        "Selected deployment failed the tool contract",
    )
    for profile in ("baseline", "prefix", "slots8", "prefill2k"):
        for n in (1, 5, 10, 20):
            row = result["performance"][f"{profile}-agent-{n}"]
            require(
                row["n"] == 6 * n and row["sessions_attempted"] == n,
                "Incomplete tuning sweep",
            )
            require(
                all(
                    row[k] is not None
                    for k in ("ttft_median", "ttft_p95", "peak_gpu_pct", "peak_kv")
                ),
                "Missing timing or GPU evidence",
            )
    print(
        f"{len(covered)} checksums verified. Report HTML, defense notes and summary reproduced."
    )
    print(f"Supplied generator: M = {decision['highest_passing']}.")
    profiles = ("baseline", "prefix", "slots8", "prefill2k") if cra else [chosen if finalist else "tool"]
    for profile, n in itertools.product(profiles, (1, 5, 10, 20)):
        task = f"{profile}-agent-{n}"
        data = (
            (measurements / task / "requests.jsonl")
            .read_text()
            .splitlines()
        )
        records = [json.loads(line) for line in data]
        if cra:
            require(all(r["profile"] == profile and r["concurrency"] == n for r in records),
                    "Incorrect load profile or concurrency")
        require(len(records) == 6 * n, f"Incomplete tool-role workload at {n}")
        for session in range(n):
            steps = sorted(
                (r for r in records if r["session"] == session), key=lambda r: r["step"]
            )
            require(
                [r["step"] for r in steps] == list(range(1, 7)),
                "Missing or duplicate step",
            )
            require(
                [r["tool_result_count"] for r in steps] == [1, 2, 3, 4, 5, 5],
                "Incorrect tool history",
            )
            require(steps[-1]["prompt_tokens"] >= 16000, "Short final history")
            require(
                all(r["requested_max_tokens"] == 400 for r in steps),
                "Incorrect output allowance",
            )
        row = result["performance"][task]
        if cra and profile != chosen:
            continue
        print(
            f"Tool-role replay, {n} agents: p95 {row['ttft_p95']:.3f} s, "
            f"slowest {min(row['session_decode_tps'].values()):.2f} tok/s, "
            f"recall {row['recall_pass']}/{n}, capped {row['statuses'].get('length', 0)}/{row['n']}."
        )
    provenance = json.loads((inputs / "source.json").read_text())
    require(
        provenance["sha256"] == fingerprints["data"]["cs_50.jsonl"],
        "Wrong source for Profile A",
    )
    for layout, n in (("prose", 5), ("single", 20), ("paired", 10), ("200", 10)):
        fixture = "paired" if layout == "200" else layout
        cases = [
            json.loads(line)
            for line in (inputs / f"{fixture}.jsonl").read_text().splitlines()
        ]
        rows = [
            json.loads(line)
            for line in (measurements / f"profile-a-{layout}/requests.jsonl")
            .read_text()
            .splitlines()
        ]
        require(len(rows) == len(cases) == n, "Incomplete chat run")
        require(
            [r["step"] for r in rows] == list(range(1, n + 1)),
            "Chat turn order differs",
        )
        require(
            all(
                (not cra or r["profile"] == chosen)
                and r["concurrency"] == 1
                and r["session"] == 0
                and r["status"] in ("stop", "length")
                for r in rows
            ),
            "Chat run failed or used concurrent requests",
        )
        require(
            all(a["end"] <= b["start"] for a, b in itertools.pairwise(rows)),
            "Overlapping chat requests",
        )
        if layout == "200":
            require(
                all(
                    r["output_tokens"] == r["requested_max_tokens"] == 200 for r in rows
                ),
                "Fixed chat length differs",
            )
        print(f"Profile A: {layout}, {n} sequential replies verified.")
    replay = (measurements / "validation/replay.log").read_text().splitlines()
    for score in sorted((measurements / "quality").glob("*.json")):
        require(
            f"{score.name}: all five suite scores, counts and fingerprints verified"
            in replay,
            f"Missing official scorer replay result: {score.name}",
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("extracted_archive", type=Path)
    cli.add_argument(
        "--bundle",
        type=Path,
        help="Verify original bundle and reconstruct Profile A prompts",
    )
    args = cli.parse_args()
    verify(args.extracted_archive.resolve(), args.bundle)
