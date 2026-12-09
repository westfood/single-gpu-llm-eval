"""Screen one pinned checkpoint on the L40S and retain full scorer outputs and launch logs."""

import argparse
import getpass
import json
import os
import shutil
from pathlib import Path

from comparison_weights import fetch
from experiment import quality, save, serving
from frontier_workload import run
from load import ROOT, smoke

WORK = ROOT / "frontier"
STAGE = Path("/dev/shm") / f"{getpass.getuser()}-frontier"
REVS = {
    "3b-bf16": "aa8e72537993ba99e69dfaafa59ed015b17504d1",
    "3b-awq": "3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd",
    "3b-int8": "1fed15cb34975bc0bd699e62b95a539bb06eed42",
    "3b-int4": "68c4276063d1496cdf13d0b8e8221f899bfa77f7",
    "7b-bf16": "a09a35458c702b33eeacc393d103063234e8bc28",
    "7b-awq": "b25037543e9394b818fdfca67ab2a00ecc7dd641",
    "7b-int8": "6711f2b6fc95545efe6018c469eca6832e28cefd",
    "7b-int4": "e9c932ac1893a49ae0fc497ad6e1e86e2e39af20",
}


def weights(key):
    if key == "1.5b-bf16":
        return ROOT / "runtime/weights"
    if key == "14b-awq":
        return ROOT / "comparison/models/14b-awq"
    if key == "ctu":
        return ROOT / "czech-comparison/models/ctu"
    size, precision = key.split("-")
    repo = (
        "Qwen/Qwen2.5-"
        + size.upper()
        + "-Instruct"
        + {"bf16": "", "awq": "-AWQ", "int8": "-GPTQ-Int8", "int4": "-GPTQ-Int4"}[
            precision
        ]
    )
    dest = STAGE / key
    if not (dest / "provenance.json").is_file():
        fetch(STAGE, key, (repo, REVS[key]))
    return dest


def configure(key, budget=8192, slots=32, fp8=False, flashinfer=False):
    path = weights(key)
    os.environ.update(
        EVAL_RECORD_LAUNCH="1",
        EVAL_VLLM=str(ROOT / "czech-comparison/gemma-env/bin/vllm")
        if flashinfer
        else "",
        EVAL_ATTENTION_BACKEND="FLASHINFER" if flashinfer else "",
        EVAL_WEIGHTS=str(path),
        EVAL_MAX_BATCHED_TOKENS=str(budget),
        EVAL_MAX_NUM_SEQS=str(slots),
        EVAL_KV_CACHE_DTYPE="fp8_e4m3" if fp8 else "",
        EVAL_CALCULATE_KV_SCALES="1" if fp8 else "0",
        EVAL_QUANTIZATION="awq_marlin"
        if key.endswith("awq")
        else "gptq_marlin"
        if key.endswith(("int8", "int4"))
        else "",
        EVAL_FAMILY="qwen" if key != "ctu" else "llama",
    )
    if key == "ctu":
        # The checkpoint's native tokenizer template includes its tools definition.
        template = WORK / "native-ctu.jinja"
        template.write_text(
            json.loads((path / "tokenizer_config.json").read_text())["chat_template"]
        )
        os.environ["EVAL_LLAMA_TEMPLATE"] = str(template)
    return path


def bench(path, n, cap=400, schema=False, target=16000, mixed=False, priority=False):
    if (path / "summary.json").exists():
        return
    if path.exists():
        path.rename(
            path.with_name(path.name + ".partial-" + str(__import__("time").time_ns()))
        )
    run(path, n, cap, schema, target, mixed=mixed, priority=priority)


def screen(key):
    path = configure(key)
    out = WORK / "runs" / key
    out.mkdir(exist_ok=True, parents=True)
    for name in ("provenance.json", "config.json"):
        if (path / name).is_file():
            shutil.copyfile(path / name, out / name)
    if (out / "screen.done").exists():
        return
    if key == "ctu" or (key in REVS and key.endswith("bf16")):
        with serving("baseline", out):
            for rep in (1, 2, 3):
                quality(out, f"ref-{rep}")
    with serving("prefix", out):
        save(out / "smoke.json", smoke())
        if key in REVS or key == "ctu":
            quality(out, "score")
        for n in (1, 5, 20):
            bench(out / f"screen-{n}", n)
    (out / "screen.done").touch()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key")
    screen(parser.parse_args().key)
