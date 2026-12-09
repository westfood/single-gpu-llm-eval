"""Fetch the pinned comparison checkpoints and verify their published object hashes."""

import argparse
import fcntl
import hashlib
import http.client
import json
import subprocess
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CHECKPOINTS = {
    "qwen35-moe": ("cyankiwi/Qwen3.6-35B-A3B-AWQ-4bit", "f1e8415c4f29508fe281da4e256df26573213bfd"),
    "14b-awq": ("Qwen2.5-14B-Instruct-AWQ", "539535859b135b0244c91f3e59816150c8056698"),
    "14b-bf16": ("Qwen2.5-14B-Instruct", "cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8"),
    "1.5b-awq": (
        "Qwen2.5-1.5B-Instruct-AWQ",
        "3ecffa0ceb27851800f45519bab9c457a04405e1",
    ),
}


def matches(path, entry):
    if not path.is_file() or path.stat().st_size != entry["size"]:
        return False
    if "lfs" in entry:
        digest, expected = hashlib.sha256(), entry["lfs"]["oid"]
    else:
        digest = hashlib.sha1(f"blob {entry['size']}\0".encode())
        expected = entry["oid"]
    with path.open("rb") as stream:
        while chunk := stream.read(8 * 1024**2):
            digest.update(chunk)
    return digest.hexdigest() == expected


def download_shard(url, path, size):
    """Resume a valid prefix, bounding each transfer so a stalled connection can retry."""
    offset = path.stat().st_size if path.exists() else 0
    block_size = 64 * 1024**2
    starts = range(offset, size, block_size)

    def chunk(start):
        end = min(start + block_size, size) - 1
        segment = path.with_suffix(f".range-{start}-{end}")
        length = end - start + 1
        failures = 0
        while (received := segment.stat().st_size if segment.exists() else 0) < length:
            first = start + received
            request = urllib.request.Request(
                url, headers={"Range": f"bytes={first}-{end}"}
            )
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    if (
                        response.headers.get("Content-Range")
                        != f"bytes {first}-{end}/{size}"
                    ):
                        raise ValueError(f"Unexpected range response for {path.name}")
                    began = time.monotonic()
                    with segment.open("ab") as output:
                        while data := response.read(256 * 1024):
                            output.write(data)
                            if time.monotonic() - began > 60:
                                break
            except (OSError, http.client.HTTPException):
                pass
            current = segment.stat().st_size if segment.exists() else 0
            failures = failures + 1 if current == received else 0
            if failures >= 6 or current > length:
                raise OSError(f"Could not complete byte range in {path.name}")
            if failures:
                time.sleep(min(2**failures, 30))
        return segment

    with ThreadPoolExecutor(max_workers=4) as pool, path.open("ab") as output:
        for segment in pool.map(chunk, starts):
            with segment.open("rb") as source:
                while data := source.read(8 * 1024**2):
                    output.write(data)
            output.flush()
            segment.unlink()


def fetch(root, key, checkpoint=None):
    if checkpoint is None:
        model, rev = CHECKPOINTS[key]
        repo = model if "/" in model else "Qwen/" + model
    else:
        repo, rev = checkpoint
    dest = root / key
    dest.mkdir(parents=True, exist_ok=True)
    base = "https://huggingface.co"
    with urllib.request.urlopen(
        f"{base}/api/models/{repo}/tree/{rev}", timeout=60
    ) as response:
        entries = json.load(response)
    files = [
        entry
        for entry in entries
        if entry["type"] == "file"
        and Path(entry["path"]).name == entry["path"]
        and entry["path"] not in (".gitattributes", "README.md")
    ]

    def download(entry):
        path = dest / entry["path"]
        if matches(path, entry):
            return
        print("Fetching", key, path.name, flush=True)
        part = path.with_suffix(path.suffix + ".part")
        if part.exists() and part.stat().st_size >= entry["size"]:
            if matches(part, entry):
                part.replace(path)
                return
            part.unlink()
        url = f"{base}/{repo}/resolve/{rev}/{path.name}?download=true"
        cmd = [
            "curl",
            "-fsSL",
            "--retry",
            "4",
            "--speed-time",
            "90",
            "--speed-limit",
            "1024",
            "-o",
            str(part),
        ]
        if entry["size"] >= 256 * 1024**2:
            download_shard(url, part, entry["size"])
        else:
            proc = subprocess.run(cmd + ["-C", "-", url], check=False)
            if proc.returncode == 33:  # Server does not support a ranged retry.
                subprocess.run(cmd + [url], check=True)
            else:
                proc.check_returncode()
        if not matches(part, entry):
            raise ValueError(f"Object verification failed for {path.name}")
        part.replace(path)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(download, files))
    if not any(item["path"].endswith(".safetensors") for item in files):
        raise ValueError("Missing checkpoint tensors")
    pending = dest / "provenance.tmp"
    pending.write_text(
        json.dumps({"model": repo, "revision": rev, "files": files}, indent=2)
    )
    pending.replace(dest / "provenance.json")
    print("Verified", key, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("keys", nargs="+", choices=CHECKPOINTS)
    args = parser.parse_args()
    for key in args.keys:
        args.root.mkdir(parents=True, exist_ok=True)
        with (args.root / f".{key}.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            fetch(args.root, key)
