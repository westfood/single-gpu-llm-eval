"""Generate shareable hardware, software and model provenance on the serving host."""

import json
import os
import re
import struct
import subprocess
import sys
import urllib.request
from importlib import metadata
from pathlib import Path

root = Path(os.environ.get("EVAL_ROOT", Path.home() / "llm-eval"))
weights = Path(os.environ.get("EVAL_WEIGHTS", root / "runtime/weights"))


def tensor_bytes():
    index = weights / "model.safetensors.index.json"
    files = (
        sorted(set(json.loads(index.read_text())["weight_map"].values()))
        if index.exists()
        else ["model.safetensors"]
    )
    size = 0
    for name in files:
        with (weights / name).open("rb") as f:
            header = json.loads(f.read(struct.unpack("<Q", f.read(8))[0]))
        size += sum(
            t["data_offsets"][1] - t["data_offsets"][0]
            for k, t in header.items()
            if k != "__metadata__"
        )
    return size


def packages():
    rows = []
    for dist in metadata.distributions():
        m = dist.metadata
        license_name = m.get("License-Expression") or m.get("License")
        if (license_name or "").strip().upper() == "UNKNOWN":
            license_name = None
        if not license_name:
            license_name = ", ".join(
                x.split(" :: ")[-1]
                for x in m.get_all("Classifier", [])
                if x.startswith("License ::")
            )
        if not license_name:
            declared = set(m.get_all("License-File", []))
            texts = [
                dist.locate_file(f).read_text(errors="replace")
                for f in dist.files or []
                if ".dist-info/" in str(f)
                and (
                    f.name in declared
                    or f.name.upper() in {"LICENSE", "LICENSE.TXT", "COPYING"}
                )
            ]
            license_name = "\n".join(texts)
        rows.append(
            dict(
                name=m["Name"],
                version=m["Version"],
                license=license_name or "Undeclared by distribution",
            )
        )
    return sorted(rows, key=lambda x: x["name"].lower())


if __name__ == "__main__":
    if "--packages" in sys.argv:
        print(json.dumps(packages(), indent=2))
    else:
        cfg = json.loads((weights / "config.json").read_text())
        kv_bytes = (
            2
            * cfg["num_hidden_layers"]
            * cfg["num_key_value_heads"]
            * (cfg["hidden_size"] // cfg["num_attention_heads"])
            * 2
        )
        gpu = (
            subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=name,driver_version,memory.total,memory.used",
                    "--format=csv,noheader,nounits",
                ],
                text=True,
            )
            .strip()
            .split(", ")
        )
        metrics_url = (
            "http://127.0.0.1:" + os.environ.get("EVAL_PORT", "8141") + "/metrics"
        )
        with urllib.request.urlopen(metrics_url, timeout=5) as response:
            metrics = response.read().decode()
        info = next(
            line
            for line in metrics.splitlines()
            if line.startswith("vllm:cache_config_info{")
        )
        cache = dict(re.findall(r'(\w+)="([^"]*)"', info))
        print(
            json.dumps(
                dict(
                    cache_block_tokens=int(cache["block_size"]),
                    cache_gpu_blocks=int(cache["num_gpu_blocks"]),
                    model=os.environ.get("EVAL_MODEL_ID", "Qwen/Qwen2.5-1.5B-Instruct"),
                    revision=os.environ.get(
                        "EVAL_REVISION", "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
                    ),
                    license="Apache-2.0",
                    model_config=cfg,
                    weight_bytes=tensor_bytes(),
                    kv_bytes_per_token=kv_bytes,
                    gpu=gpu[0],
                    driver=gpu[1],
                    memory_total_mib=int(gpu[2]),
                    observed_used_mib=int(gpu[3]),
                    python=sys.version.split()[0],
                    serving_packages=packages(),
                ),
                indent=2,
            )
        )
