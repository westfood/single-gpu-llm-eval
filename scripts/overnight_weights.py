"""Stage pinned MoE checkpoints with bounded disk use and verified hashes."""

import argparse
import json
import shutil
import subprocess
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from comparison_weights import matches

MODELS = {
    "q4": ("Qwen/Qwen4-35B-A3B-FP8", "96ea0a8503cae69ab63ba4710bce595e50d2998e"),
    "granite": (
        "ibm-granite/granite-4.0-h-tiny",
        "791e0d3d28c86e106c9b6e0b4cecdee0375b6124",
    ),
    "nano": (
        "nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-FP8",
        "9bee19446c0dfd01f356e10979d225b2a6621944",
    ),
}


def stage(key, root, spill=None):
    repo, rev = MODELS[key]
    base = "https://huggingface.co"
    dest = root / key
    dest.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(
        f"{base}/api/models/{repo}/tree/{rev}", timeout=60
    ) as response:
        files = [
            e
            for e in json.load(response)
            if e["type"] == "file"
            and Path(e["path"]).name == e["path"]
            and not e["path"].startswith(".")
        ]
    if not any(e["path"].endswith(".safetensors") for e in files):
        raise ValueError("Missing safetensors")
    offload = set()
    if spill:
        spill.mkdir(parents=True, exist_ok=True, mode=0o700)
        offload = set(
            sorted(e["path"] for e in files if e["path"].endswith(".safetensors"))[:5]
        )
    paths = {
        e["path"]: (spill if e["path"] in offload else dest) / e["path"] for e in files
    }
    for directory in {p.parent for p in paths.values()}:
        need = sum(
            e["size"]
            for e in files
            if paths[e["path"]].parent == directory and not paths[e["path"]].exists()
        )
        if shutil.disk_usage(directory).free < need + 3 * 2**30:
            raise OSError(f"Insufficient space on {directory}")

    def download(e):
        path = paths[e["path"]]
        if not matches(path, e):
            part = path.with_suffix(path.suffix + ".part")
            url = f"{base}/{repo}/resolve/{rev}/{path.name}?download=true"
            print("Fetching", path.name, flush=True)
            if (
                part.exists()
                and part.stat().st_size >= e["size"]
                and not matches(part, e)
            ):
                part.unlink()
            if not matches(part, e):
                subprocess.run(
                    [
                        "curl",
                        "-fsSL",
                        "--retry",
                        "5",
                        "--retry-all-errors",
                        "--speed-time",
                        "50",
                        "--speed-limit",
                        "1024",
                        "--connect-timeout",
                        "15",
                        "-C",
                        "-",
                        "-o",
                        str(part),
                        url,
                    ],
                    check=True,
                )
            if not matches(part, e):
                raise ValueError(f"Bad digest {path.name}")
            part.replace(path)
        if path.name in offload and not (dest / path.name).exists():
            (dest / path.name).symlink_to(path.resolve())
        print("Verified", path.name, flush=True)

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(download, files))
    (dest / "provenance.json").write_text(
        json.dumps({"model": repo, "revision": rev, "files": files}, indent=2)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("key", choices=MODELS)
    parser.add_argument("--root", type=Path, default=Path("models"))
    parser.add_argument("--spill", type=Path)
    args = parser.parse_args()
    stage(args.key, args.root, args.spill)
