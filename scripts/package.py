"""Assemble the private hand-in from a source snapshot and a completed run."""

import argparse
import hashlib
import io
import json
import os
import subprocess
import tarfile
import time
from pathlib import Path

from cra_protocol import RUN_FILES
from results import prepare


def cra_sources(repo, bundle):
    """Include just the runnable deployment, frozen inputs and replay tools."""
    scripts = (
        "assignment_35b.py", "qwen_finalist.py", "qwen_reasoning_comparison.py",
        "assignment_backfill.py", "czech_models.py", "comparison_weights.py",
        "hybrid_compare.py", "hybrid_bench.py", "frontier_context.py", "frontier_workload.py",
        "experiment.py", "load.py", "serve.sh", "setup.sh", "runtime.py", "quality.py", "profile_a.py",
        "inventory.py", "replay.py", "capacity.py", "results.py", "finalist_delivery.py",
        "cra_report.py", "cra_checks.py", "cra_protocol.py", "cra_review.py", "cra_tuning.py",
        "tune_35b.py", "tune_35b_report.py", "print-report.sh", "validate_delivery.py", "package.py",
        "overnight_eval.py", "overnight_checks.py", "overnight_weights.py", "overnight_steady.py",
        "overnight_q4.sh", "cra_int4.py", "cra_evidence.py", "recall_check.py",
    )
    yield from (repo / "scripts" / name for name in scripts)
    yield repo / "eval"
    yield repo / "mise.toml"
    yield repo / "test-suites/czech-agents/serving.lock"
    for folder in ("test-suites/assignment-35b", "infra/gateway", "infra/gateway/extraction"):
        yield from sorted(path for path in (repo / folder).iterdir()
                          if path.is_file() and path.suffix in {".json", ".sh", ".py", ".yaml", ".lock", ".in"})
    yield bundle / "SHA256SUMS"
    for line in (bundle / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        path = bundle / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Invalid offline bundle member: {name}")
        yield path


def request_records(path):
    """Keep the per-request observations, omitting only optional inter-event traces."""
    data = io.BytesIO()
    with path.open() as stream:
        for line in stream:
            row = json.loads(line)
            row.pop("output_event_gaps_s", None)
            data.write((json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n").encode())
    return data.getvalue()


def package(repo, run, bundle, report, dest, working_tree=False, supplements=False):
    if dest.exists():
        raise FileExistsError(dest)
    if not working_tree:
        subprocess.run(
            ["git", "-C", str(repo), "diff", "--quiet", "HEAD", "--"], check=True
        )
    truth = prepare(run)
    if json.loads((report / "recomputed.json").read_text()) != json.loads(
        json.dumps(truth)
    ):
        raise ValueError("Report data differs from recomputed results")
    if not (report / "report.pdf").read_bytes().startswith(b"%PDF-"):
        raise ValueError("Expected PDF report")
    files = []
    cra = False
    for path in sorted(run.iterdir()):
        if path.is_file() and (
            path.name
            in {
                "inventory.json",
                "scorer-packages.json",
                "method.json",
                "overlap.json",
                "chat-inputs.jsonl",
                "checkpoint.json", "model-config.json", "configuration.json",
                "selection.json", "loaded-gate.json", "driver-packages.json",
                "LICENSE.model", "hardware.txt",
            }
            or path.name.endswith(("-smoke.json", "-launch.json", "-cache.json"))
        ):
            files.append((path, "measurements/" + path.name))
        if (
            path.is_dir()
            and "partial" not in path.name
            and (path / "summary.json").exists()
        ):
            for name in RUN_FILES:
                files.append((path / name, f"measurements/{path.name}/{name}"))
    for name in (
        "baseline-1",
        "baseline-2",
        "baseline-3",
        "prefix",
        "slots8",
        "prefill2k",
        "loaded20",
    ):
        files.append(
            (run / "quality" / (name + ".json"), f"measurements/quality/{name}.json")
        )
    chat_inputs = run / "profile-a-inputs"
    if chat_inputs.is_dir():
        for name in ("single.jsonl", "paired.jsonl", "prose.jsonl", "source.json"):
            files.append((chat_inputs / name, "measurements/profile-a-inputs/" + name))
    for name in ("SHA256SUMS", "agent_scenar.py", "vzor_request.json"):
        files.append((bundle / name, "scenarios/" + name))
    for name in ("report.pdf", "report.html", "review.md", "recomputed.json"):
        files.append((report / name, name))
    if (report / "deployment.json").is_file():
        metadata = json.loads((report / "deployment.json").read_text())
        if metadata["reference"]:
            raise ValueError("A partial reference cannot be packaged as a finalist hand-in")
        from finalist_delivery import build
        _, replayed = build(run, reference=False)
        if metadata != json.loads(json.dumps(replayed)):
            raise ValueError("Deployment report differs from the measured configuration")
        notes = json.loads((report / "report-notes.json").read_text())
        cra = notes.get("format") == "cra-35b"
        if cra:
            if not working_tree or supplements:
                raise ValueError("Use --working-tree alone for the curated CRA snapshot")
            files.append((repo / "test-suites/assignment-35b/README.md", "README.md"))
            if notes.get("include_hybrids"):
                from overnight_checks import submission_files
                for name in submission_files():
                    files.append((run / "hybrid" / name, "measurements/hybrid/" + name))
            if notes.get("include_int4"):
                import cra_int4
                if json.loads(json.dumps(cra_int4.build(run))) != json.loads((report / "int4.json").read_text()):
                    raise ValueError("INT4 comparison differs from the measured data")
                files.append((report / "int4.json", "int4.json"))
                for name in cra_int4.files():
                    files.append((run / "int4" / name, "measurements/int4/" + name))
            if notes.get("include_evidence"):
                import cra_evidence
                cra_evidence.verify(run, bundle, repo / "scripts")
                for name in cra_evidence.files():
                    files.append((run / name, "measurements/" + name))
            if notes.get("include_tuning"):
                import cra_tuning
                if cra_tuning.build(run) != json.loads((report / "tuning.json").read_text()):
                    raise ValueError("Tuning results differ from the raw records")
                files.append((report / "tuning.json", "tuning.json"))
                for name in cra_tuning.files():
                    files.append((run / "tuning" / name, "measurements/tuning/" + name))
            config = json.loads((run / "configuration.json").read_text())
            for name, digest in config["source_sha256"].items():
                original = run / "measured-source" / name
                if not original.is_file():
                    original = repo / "scripts" / name
                if hashlib.sha256(original.read_bytes()).hexdigest() != digest:
                    raise ValueError(f"Original measurement code unavailable: {name}")
                files.append((original, "measurements/measured-source/" + name))
            for name in ("cpu.json", "gateway-packages.json", "postgres.txt", "live/overhead.json"):
                files.append((run / "bonus" / name, "measurements/bonus/" + name))
            for variant in ("14b-awq", "bf16", "awq"):
                for name in ("inventory.json", "score-1.json", "score-2.json", "score-3.json"):
                    rel = f"alternative/{variant}/{name}"
                    files.append((run / rel, "measurements/" + rel))
            files.append((run / "alternative/14b-awq/launch.json", "measurements/alternative/14b-awq/launch.json"))
            files.append((run / "alternative/LICENSE.xformers", "measurements/alternative/LICENSE.xformers"))
        if not all(notes.get(k) for k in ("model_choice", "vram", "bottleneck", "scale")):
            raise ValueError("Complete the finalist review before packaging")
        files.append((report / "report-notes.json", "report-notes.json"))
        files.append((report / "deployment.json", "deployment.json"))
        # Fresh reports extract this log. An unpacked submission already stores it with the run.
        for directory in (report, run):
            log = directory / "memory-log.json"
            if log.is_file():
                files.append((log, "measurements/memory-log.json"))
                break
    # Completion marker is required by the same recomputation code inside the archive.
    files.append((run / "full-load.done", "measurements/full-load.done"))
    validation = run / "validation"
    if validation.is_dir():
        for path in sorted(validation.iterdir()):
            if path.name in {
                "LICENSE.xformers",
                "host.json",
                "model-comparison.json",
                "replay.log", "replay.json",
                "smoke.json",
            }:
                files.append((path, "measurements/validation/" + path.name))
    for path in sorted((bundle / "LICENSES").glob("*")):
        if path.is_file():
            files.append((path, "scenarios/LICENSES/" + path.name))
    if (report / "assignment-validation.md").is_file():
        files.append((report / "assignment-validation.md", "assignment-validation.md"))
    # This comparison answers the reviewer using the original scenarios and scorer.
    if (validation / "model-comparison.json").is_file() or supplements:
        for name in (
            "model-comparison.md",
            "model-comparison.json",
            "checkpoint-comparison.tar.gz",
        ):
            files.append((report / name, "supplements/" + name))
    if supplements:
        for stem in (
            "context-capacity",
            "long-context",
            "common-context",
            "inference-tuning",
            "nvidia-awq",
            "precision-followup",
        ):
            for name in (f"{stem}.md", f"{stem}.json", f"{stem}-evidence.tar.gz"):
                files.append((report / name, "supplements/" + name))
        files.append(
            (
                report / "czech-comparison-evidence.tar.gz",
                "supplements/czech-comparison-evidence.tar.gz",
            )
        )
        for path in sorted((report / "czech-comparison").iterdir()):
            if path.suffix in {".json", ".md"}:
                files.append((path, "supplements/czech-comparison/" + path.name))
    pending = dest.with_name(dest.name + ".partial")
    hashes = []

    def add(archive, name, data, mode=0o644):
        info = tarfile.TarInfo(name)
        info.size, info.mode, info.mtime = len(data), mode, int(time.time())
        archive.addfile(info, io.BytesIO(data))
        hashes.append(hashlib.sha256(data).hexdigest() + "  " + name)

    try:
        with tarfile.open(pending, "w:xz" if dest.suffix == ".xz" else "w:gz") as archive:
            revision = (
                subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"])
                .decode()
                .strip()
            )
            if cra:
                for path in cra_sources(repo, bundle):
                    name = path.resolve().relative_to(repo.resolve()).as_posix()
                    add(archive, "source/" + name, path.read_bytes(), path.stat().st_mode & 0o777)
                revision = "Working-tree snapshot based on " + revision + ". Exact file hashes in SHA256SUMS."
            elif working_tree:
                # Include source only. Raw measurements and private inputs have separate allowlists.
                allowed = [
                    "README.md",
                    "mise.toml",
                    ".gitignore",
                    "scripts",
                    "tests",
                    "openspec",
                ]
                if supplements:
                    allowed.append("scenarios")
                names = subprocess.check_output(
                    [
                        "git",
                        "-C",
                        str(repo),
                        "ls-files",
                        "-z",
                        "--cached",
                        "--others",
                        "--exclude-standard",
                        "--",
                        *allowed,
                    ]
                )
                for name in sorted(os.fsdecode(n) for n in names.split(b"\0") if n):
                    path = repo / name
                    if path.is_file() and not path.is_symlink():
                        add(
                            archive,
                            "source/" + name,
                            path.read_bytes(),
                            path.stat().st_mode & 0o777,
                        )
                revision = (
                    "Working-tree snapshot based on "
                    + revision
                    + ". Exact file hashes in SHA256SUMS."
                )
            else:
                snapshot = subprocess.check_output(
                    ["git", "-C", str(repo), "archive", "HEAD"]
                )
                with tarfile.open(fileobj=io.BytesIO(snapshot)) as src:
                    for item in src:
                        if item.isfile() and (
                            supplements or not item.name.startswith("scenarios/")
                        ):
                            add(
                                archive,
                                "source/" + item.name,
                                src.extractfile(item).read(),
                                item.mode,
                            )
            add(archive, "source-revision.txt", (revision + "\n").encode())
            for path, name in files:
                compact = cra and notes.get("include_int4") and name.endswith("/full-load/requests.jsonl")
                add(archive, name, request_records(path) if compact else path.read_bytes())
            add(archive, "SHA256SUMS", ("\n".join(hashes) + "\n").encode())
        pending.replace(dest)
    except BaseException:
        pending.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("repo", "run", "bundle", "report", "archive"):
        p.add_argument(arg, type=Path)
    p.add_argument(
        "--working-tree",
        action="store_true",
        help="Package current source and record its base commit and individual hashes",
    )
    p.add_argument(
        "--supplements",
        action="store_true",
        help="Also include exploratory project workloads in a separate research archive",
    )
    a = p.parse_args()
    package(a.repo, a.run, a.bundle, a.report, a.archive, a.working_tree, a.supplements)
