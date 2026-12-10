"""Stage pinned public tensors in RAM on a disk-constrained Linux evaluation host."""

import argparse
import concurrent.futures
import fcntl
import json
import os
import signal
import time
import urllib.request
from pathlib import Path

from comparison_weights import matches

REPO = "cyankiwi/Qwen3.6-35B-A3B-AWQ-4bit"
REV = "f1e8415c4f29508fe281da4e256df26573213bfd"
BLOCK = 32 * 1024**2


def get_range(url, fd, start, end, size):
    for attempt in range(6):
        try:
            request = urllib.request.Request(
                url + f"?download=true&range={start}-{end}",
                headers={"Range": f"bytes={start}-{end}"},
            )
            with urllib.request.urlopen(request, timeout=60) as response:
                if (
                    response.headers.get("Content-Range")
                    != f"bytes {start}-{end}/{size}"
                ):
                    raise ValueError("Unexpected checkpoint range")
                offset = start
                while data := response.read(1024**2):
                    if offset + len(data) > end + 1 or os.pwrite(
                        fd, data, offset
                    ) != len(data):
                        raise OSError("Invalid checkpoint write")
                    offset += len(data)
                if offset != end + 1:
                    raise OSError("Truncated checkpoint range")
            return
        except Exception:
            if attempt == 5:
                raise
            time.sleep(2**attempt)


def stage(dest):
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = (dest / ".stage.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    manifest = dest / "provenance.json"
    manifest.unlink(missing_ok=True)
    base = f"https://huggingface.co/{REPO}/resolve/{REV}/"
    with urllib.request.urlopen(
        f"https://huggingface.co/api/models/{REPO}/tree/{REV}"
    ) as res:
        files = [
            e
            for e in json.load(res)
            if e["type"] == "file" and Path(e["path"]).name == e["path"]
        ]
    available = (
        int(
            next(
                line.split()[1]
                for line in Path("/proc/meminfo").read_text().splitlines()
                if line.startswith("MemAvailable:")
            )
        )
        * 1024
    )
    if available < sum(e["size"] for e in files) + 12 * 1024**3:
        raise RuntimeError("Insufficient available host RAM to stage the checkpoint")
    for e in files:
        name = e["path"]
        path = dest / name
        if not name.endswith(".safetensors"):
            if not matches(path, e):
                with urllib.request.urlopen(base + name, timeout=90) as res:
                    path.write_bytes(res.read())
            if not matches(path, e):
                raise ValueError(f"Metadata hash mismatch for {name}")
            continue
        print("Staging", name, flush=True)
        fd = os.memfd_create(name, os.MFD_ALLOW_SEALING)
        size = e["size"]
        os.ftruncate(fd, size)
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            list(
                pool.map(
                    lambda s, name=name, fd=fd, size=size: get_range(
                        base + name, fd, s, min(s + BLOCK, size) - 1, size
                    ),
                    range(0, size, BLOCK),
                )
            )
        fcntl.fcntl(
            fd,
            fcntl.F_ADD_SEALS,
            fcntl.F_SEAL_WRITE
            | fcntl.F_SEAL_SHRINK
            | fcntl.F_SEAL_GROW
            | fcntl.F_SEAL_SEAL,
        )
        link = Path(f"/proc/{os.getpid()}/fd/{fd}")
        if not matches(link, e):
            raise ValueError(f"SHA256 mismatch for {name}")
        path.unlink(missing_ok=True)
        path.symlink_to(link)
    pending = manifest.with_suffix(".pending")
    pending.write_text(
        json.dumps({"model": REPO, "revision": REV, "files": files}, indent=2)
    )
    pending.replace(manifest)
    print("All checkpoint objects verified", flush=True)
    signal.pause()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    stage(parser.parse_args().dest)
