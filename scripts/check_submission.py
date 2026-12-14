"""Verify the submitted evidence and optionally rescore every saved answer offline."""

import argparse
import hashlib
import json
import os
import platform
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PACKAGE = REPO / "submission"
ARCHIVE = "CRA-Qwen35B-L40S.tar.xz"
BUNDLE = Path("test-suites/assignment/bundle")


def check_files():
    expected = {}
    for line in (PACKAGE / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        expected[name] = digest
    if set(expected) != {ARCHIVE, "report.pdf", "review.md"}:
        raise ValueError("Unexpected submission manifest")
    for name, digest in expected.items():
        if hashlib.sha256((PACKAGE / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"{name} differs from submission/SHA256SUMS")


def replay(root, work, python):
    groups = [
        ("validation/replay.json", ["quality/*.json", "alternative/*/score-*.json"]),
        *(
            (f"tuning/{k}-audit.json", [f"tuning/{k}/*/quality/*.json"])
            for k in ("grid", "refine", "confirm")
        ),
        ("hybrid/audit.json", ["hybrid/*/quality/*.json"]),
        ("int4/audit.json", ["int4/*/quality/*.json"]),
        ("exploratory/audit.json", ["exploratory/quality/*.json"]),
    ]
    data = root / "measurements"
    all_scores = set()
    for path, patterns in groups:
        files = [p for pattern in patterns for p in sorted(data.glob(pattern))]
        audit = work / "audit.json"
        extra = ["--exploratory"] if path.startswith("exploratory/") else []
        subprocess.run(
            [
                python,
                "-B",
                root / "source/scripts/replay.py",
                *extra,
                "--audit",
                audit,
                root / "source" / BUNDLE,
                *files,
            ],
            check=True,
        )
        if audit.read_bytes() != (data / path).read_bytes():
            raise ValueError(f"Replay differs from {path}")
        keys = set(json.loads(audit.read_text()))
        if len(keys) != len(files) or all_scores.intersection(keys):
            raise ValueError(f"Duplicate or missing score in {path}")
        all_scores.update(keys)
    if len(all_scores) != 58:
        raise ValueError(f"Expected 58 distinct results, got {len(all_scores)}")
    print("All 58 results and 1,160 detector passes verified.")


def install_scorer(root, work):
    executable = shutil.which("python3.13")
    if not executable:
        raise ValueError("Offline installation needs Python 3.13 on Linux x86-64.")
    target = work / "scorer"
    shutil.copytree(root / "source" / BUNDLE, target)
    commands = work / "bin"
    commands.mkdir()
    # Python's venv resolves its base installation from the interpreter directory.
    # A symlink in an empty bin directory can break ensurepip on relocatable CPython.
    wrapper = commands / "python3"
    wrapper.write_text(f'#!/bin/sh\nexec {shlex.quote(executable)} "$@"\n')
    wrapper.chmod(0o700)
    env = dict(
        os.environ,
        PATH=str(commands) + os.pathsep + os.environ["PATH"],
        PIP_NO_INDEX="1",
        PIP_DISABLE_PIP_VERSION_CHECK="1",
    )
    subprocess.run(["bash", target / "instalace_offline.sh"], env=env, check=True)
    return target / ".venv/bin/python"


def verify(root):
    check_files()
    with tarfile.open(PACKAGE / ARCHIVE, "r:xz") as archive:
        archive.extractall(root, filter="data")
    for name in ("report.pdf", "review.md"):
        if (root / name).read_bytes() != (PACKAGE / name).read_bytes():
            raise ValueError(f"Published {name} differs from the archive")
    for path in (root / "source" / BUNDLE).rglob("*"):
        if path.is_file():
            local = REPO / path.relative_to(root / "source")
            if local.read_bytes() != path.read_bytes():
                raise ValueError(f"Scorer differs from the submission: {local}")
    subprocess.run(
        [sys.executable, "-B", root / "source/scripts/validate_delivery.py", root],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--replay",
        action="store_true",
        help="Install the frozen scorer in a temporary environment and replay",
    )
    mode.add_argument(
        "--scorer-python",
        type=Path,
        help="Reuse an existing offline scorer environment",
    )
    args = parser.parse_args()
    if args.replay and (sys.platform, platform.machine()) != ("linux", "x86_64"):
        parser.error("The bundled wheels require Linux x86-64. Use mise run verify for the portable check.")
    with tempfile.TemporaryDirectory(prefix="llm-eval-") as temp:
        work = Path(temp)
        root = work / "unpacked"
        verify(root)
        if args.replay or args.scorer_python:
            replay(root, work, args.scorer_python or install_scorer(root, work))


if __name__ == "__main__":
    main()
