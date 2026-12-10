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

from results import prepare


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
            }
            or path.name.endswith(("-smoke.json", "-launch.json"))
        ):
            files.append((path, "measurements/" + path.name))
        if (
            path.is_dir()
            and "partial" not in path.name
            and (path / "summary.json").exists()
        ):
            for name in (
                "summary.json",
                "requests.jsonl",
                "sessions.jsonl",
                "resources.jsonl",
            ):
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
        if not all(notes.get(k) for k in ("model_choice", "vram", "bottleneck", "scale")):
            raise ValueError("Complete the finalist review before packaging")
        files.append((report / "report-notes.json", "report-notes.json"))
        files.append((report / "deployment.json", "deployment.json"))
        if (report / "memory-log.json").is_file():
            files.append((report / "memory-log.json", "measurements/memory-log.json"))
    # Completion marker is required by the same recomputation code inside the archive.
    files.append((run / "full-load.done", "measurements/full-load.done"))
    validation = run / "validation"
    if validation.is_dir():
        for path in sorted(validation.iterdir()):
            if path.name in {
                "LICENSE.xformers",
                "host.json",
                "model-comparison.json",
                "replay.log",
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
        with tarfile.open(pending, "w:gz") as archive:
            revision = (
                subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"])
                .decode()
                .strip()
            )
            if working_tree:
                # Include source only. Raw measurements and private inputs have separate allowlists.
                allowed = [
                    "README.md",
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
                add(archive, name, path.read_bytes())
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
