"""Assemble the private hand-in from a source snapshot and a completed run."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import time

from results import prepare


def package(repo, run, bundle, report, dest):
    if dest.exists():
        raise FileExistsError(dest)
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
            }
            or path.name.endswith("-smoke.json")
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
    for name in ("SHA256SUMS", "agent_scenar.py", "vzor_request.json"):
        files.append((bundle / name, "scenarios/" + name))
    for name in ("report.pdf", "report.html", "review.md", "recomputed.json"):
        files.append((report / name, name))
    # Completion marker is required by the same recomputation code inside the archive.
    files.append((run / "full-load.done", "measurements/full-load.done"))
    pending = dest.with_name(dest.name + ".partial")
    hashes = []

    def add(archive, name, data, mode=0o644):
        info = tarfile.TarInfo(name)
        info.size, info.mode, info.mtime = len(data), mode, int(time.time())
        archive.addfile(info, io.BytesIO(data))
        hashes.append(hashlib.sha256(data).hexdigest() + "  " + name)

    try:
        with tarfile.open(pending, "w:gz") as archive:
            snapshot = subprocess.check_output(
                ["git", "-C", str(repo), "archive", "HEAD"]
            )
            with tarfile.open(fileobj=io.BytesIO(snapshot)) as src:
                for item in src:
                    if item.isfile():
                        add(
                            archive,
                            "source/" + item.name,
                            src.extractfile(item).read(),
                            item.mode,
                        )
            add(
                archive,
                "source-revision.txt",
                subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"]),
            )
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
    a = p.parse_args()
    package(a.repo, a.run, a.bundle, a.report, a.archive)
