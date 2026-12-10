"""Run exact-context, explicit-tool trials and the assignment scorer on a single GPU."""

import argparse
import concurrent.futures
import json
import os
import shutil
import signal
import subprocess
import time

from experiment import quality, save, serving
from pathlib import Path
from frontier_workload import check_call, run
from hybrid_bench import histories, observed_start_tokens, trial
from comparison_weights import CHECKPOINTS
from load import BUNDLE, OPENER, ROOT, URL, complete
from quality import compare

WORK = Path(os.environ.get("EVAL_HYBRID_WORK", ROOT / "hybrid"))


def references(key):
    if key == "1.5b-bf16":
        folder = Path(os.environ.get("EVAL_REFERENCE_DIR", ROOT / "runs/evaluation/quality"))
        return [folder / f"baseline-{i}.json" for i in (1, 2, 3)]
    from frontier_matrix import references as dense_references
    return dense_references(key)


def ticket_smoke():
    fixture = json.loads((BUNDLE / "vzor_request.json").read_text())
    payload = {k: v for k, v in fixture.items() if not k.startswith("_")}
    first, call = complete(payload, 0, 1)
    valid = first["status"] == "tool_calls" and check_call(
        call, "get_ticket_status", {"ticket_id": "TEST-101"}
    )
    result = {"first": first, "call": call, "tool_ok": valid, "final_ok": False}
    if valid:
        payload["messages"].extend(
            [
                call,
                {
                    "role": "tool",
                    "tool_call_id": call["tool_calls"][0]["id"],
                    "content": json.dumps(
                        {
                            "ticket_id": "TEST-101",
                            "status": "In Review",
                            "assignee": "nepřiřazeno",
                        },
                        ensure_ascii=False,
                    ),
                },
            ]
        )
        second, answer = complete(
            dict(payload, response_format={"type": "json_object"}), 0, 2
        )
        result.update(second=second, answer=answer)
        try:
            obj = json.loads(answer["content"])
            result["final_ok"] = bool(
                second["status"] == "stop"
                and isinstance(obj, dict)
                and set(obj) == {"ticket", "status", "dalsi_krok"}
                and obj["ticket"] == "TEST-101"
                and obj["status"] == "In Review"
                and isinstance(obj["dalsi_krok"], str)
                and obj["dalsi_krok"].strip()
            )
        except (ValueError, TypeError):
            pass
    return result


def configure_arm(key):
    if key.startswith("35b-"):
        weights = Path(os.environ.get("EVAL_WEIGHTS", WORK / "weights"))
        provenance = json.loads((weights / "provenance.json").read_text())
        repo, revision = CHECKPOINTS["qwen35-moe"]

        if (provenance["model"], provenance["revision"]) != (repo, revision):
            raise ValueError("Unexpected hybrid checkpoint")
        shards = [e for e in provenance["files"] if e["path"].endswith(".safetensors")]
        if not shards or any(
            not (weights / e["path"]).is_file()
            or (weights / e["path"]).stat().st_size != e["size"]
            for e in shards
        ):
            raise FileNotFoundError("The pinned tensors must be staged before serving")
        os.environ.update(
            EVAL_WEIGHTS=str(weights),
            EVAL_FAMILY="qwen35-moe",
            EVAL_RECORD_LAUNCH="1",
            EVAL_KV_CACHE_DTYPE="fp8_e4m3" if key.endswith("fp8") else "",
            EVAL_CALCULATE_KV_SCALES="1" if key.endswith("fp8") else "0",
            EVAL_VLLM=os.environ.get("EVAL_VLLM", str(ROOT / "czech-comparison/gemma-env/bin/vllm")),
            EVAL_ATTENTION_BACKEND="FLASHINFER",
            EVAL_MAX_BATCHED_TOKENS="8192",
            EVAL_MAX_NUM_SEQS="32",
        )
        return "prefix", weights
    from frontier_screen import configure
    selection = json.loads((ROOT / "frontier/extended-config.json").read_text())
    dense, cache, budget, slots, fp8, parent = selection
    if key != dense:
        raise ValueError(f"Selected dense finalist is {dense}")
    runtime = json.loads((ROOT / "frontier" / parent / "runtime.json").read_text())
    return cache, configure(key, budget, slots, fp8, runtime["flashinfer"])


def loaded_score(out, key, tier, initial, *, candidate_refs=None):
    d = out / f"loaded-{tier}"
    d.mkdir(exist_ok=True)
    if (d / "overlap.json").is_file():
        prior = json.loads((d / "overlap.json").read_text())
        if observed_start_tokens(d / prior["traffic"]) == tier:
            return
        d.rename(out / f"original-short-{time.time_ns()}-loaded-{tier}")
        d.mkdir()
    run_id = time.time_ns()
    load = d / f"traffic-{run_id}"
    stop = d / f"stop-{run_id}"
    with concurrent.futures.ThreadPoolExecutor(1) as pool:
        task = pool.submit(run, load, 20, 400, False, 1000, until=stop, initial=initial)
        try:
            while not (load / "requests.jsonl").exists():
                if task.done():
                    task.result()
                time.sleep(0.2)
            begin = time.time()
            score = quality(d, f"score-{run_id}")
            end = time.time()
            if task.done():
                task.result()
                raise RuntimeError("Traffic stopped during scorer")
        finally:
            stop.touch()
        task.result()
    if observed_start_tokens(load) != tier:
        raise ValueError(f"Agent opening usage did not verify {tier} tokens in {load}")
    with (d / "quality-replay.log").open("w") as log:
        subprocess.run(
            [
                str(BUNDLE / ".venv/bin/python"),
                str(Path(__file__).with_name("replay.py")),
                "--record-ifeval-variation",
                str(BUNDLE),
                *map(str, references("1.5b-bf16")),
                str(score),
            ],
            check=True,
            stdout=log,
        )
    save(
        d / "overlap.json",
        {
            "start": begin,
            "end": end,
            "traffic": load.name,
            "scorer": score.name,
            "assignment": compare(references("1.5b-bf16"), score),
            "same_size": None
            if candidate_refs is None and key.startswith("35b-")
            else compare(candidate_refs or references(key), score),
        },
    )


def measure_arm(key, mode):
    out = WORK / "runs" / key
    out.mkdir(exist_ok=True, parents=True)
    profile, weights = configure_arm(key)
    if not key.startswith("35b-"):
        refs = out / "same-size-reference"
        refs.mkdir(exist_ok=True)
        for i, source in enumerate(references(key), 1):
            shutil.copyfile(source, refs / f"ref-{i}.json")
    for name in (
        "config.json",
        "provenance.json",
        "recipe.yaml",
        "quant_config.json",
        "chat_template.jinja",
    ):
        if (weights / name).is_file():
            shutil.copyfile(weights / name, out / name)

    with serving(profile, out):
        with OPENER.open(URL + "/metrics", timeout=10) as response:
            (out / "startup-metrics.prom").write_bytes(response.read())
        (out / "startup-gpu.txt").write_text(
            subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=name,driver_version,memory.total,memory.used,compute_cap",
                    "--format=csv",
                ],
                text=True,
            )
        )
        check = ticket_smoke()
        save(out / "smoke.json", check)
        if not (check["tool_ok"] and check["final_ok"]):
            raise ValueError("Streamed two-turn ticket smoke failed")

        def inputs(tier):
            path = out / f"histories-{tier}.json"
            if not path.exists():
                save(path, histories(tier, 20, 41000))
            return json.loads(path.read_text())

        def series(tier, n):
            verdicts = []
            for rep in range(1, 4):
                result = trial(out / f"t{tier}-n{n}-r{rep}", tier, inputs(tier)[:n])
                if not result["exact"]:
                    raise ValueError(
                        f"Server usage differs from the {tier}-token input"
                    )
                verdicts.append(result)
            return tuple(
                all(r[k] for r in verdicts) for k in ("cold_pass", "warm_pass")
            )

        if mode in ("capacity", "all"):
            tiers = [8192, 16000, 26000]
            for tier in tiers:
                possible = series(tier, 20)
                if not all(possible):
                    for n in (10, 5, 1):
                        if all(series(tier, n)):
                            break
                if not any(possible):
                    break
            # A missed first tier gives only an upper bound. Look for an actionable smaller window.
            base = [
                json.loads((out / f"t8192-n20-r{i}/summary.json").read_text())
                for i in (1, 2, 3)
            ]
            if not all(r["cold_pass"] and r["warm_pass"] for r in base):
                for tier in (4096, 2048, 1024):
                    series(tier, 20)
                    results = [
                        json.loads((out / f"t{tier}-n20-r{i}/summary.json").read_text())
                        for i in (1, 2, 3)
                    ]
                    if all(r["cold_pass"] and r["warm_pass"] for r in results):
                        break
            (out / "capacity.done").touch()
        if mode in ("quality", "all"):
            if key.startswith("35b-"):
                peer = (
                    WORK / "runs" / ("35b-bf16kv" if key.endswith("fp8") else "35b-fp8")
                )
                for tier in (8192, 16000, 26000):
                    if (peer / f"t{tier}-n20-r3/summary.json").is_file() and not (
                        out / f"t{tier}-n20-r3/summary.json"
                    ).is_file():
                        series(tier, 20)

            # Resolve a cold-start crossover below 8K to a practical 256-token interval.
            # Only measured points can qualify. Kernel scheduling need not be monotonic.
            def passed(t):
                return all(
                    all(
                        json.loads((out / f"t{t}-n20-r{r}/summary.json").read_text())[k]
                        for k in ("cold_pass", "warm_pass")
                    )
                    for r in (1, 2, 3)
                )

            coarse = sorted(
                int(p.parent.name.split("-")[0][1:])
                for p in out.glob("t*-n20-r3/summary.json")
                if ".partial" not in p.parent.name
            )
            lower = max((t for t in coarse if passed(t)), default=0)
            upper = min((t for t in coarse if t > lower and not passed(t)), default=0)
            if 0 < lower < upper <= 8192:
                while upper - lower > 256:
                    mid = ((upper + lower) // 512) * 256
                    if not lower < mid < upper:
                        break
                    if all(series(mid, 20)):
                        lower = mid
                    else:
                        upper = mid
            tiers = sorted(
                {
                    int(p.parent.name.split("-")[0][1:])
                    for p in out.glob("t*-n20-r3/summary.json")
                    if ".partial" not in p.parent.name
                },
                reverse=True,
            )
            phases = {}
            for tier in tiers:
                trials = [
                    json.loads((out / f"t{tier}-n20-r{r}/summary.json").read_text())
                    for r in (1, 2, 3)
                ]
                phases[tier] = {
                    k for k in ("cold_pass", "warm_pass") if all(t[k] for t in trials)
                }
            # Score the joint boundary first, then the best tier for each phase.
            # Reuse a completed scorer only at its measured context and deployment.
            measured = False
            for needed in ({"cold_pass", "warm_pass"}, {"warm_pass"}, {"cold_pass"}):
                for tier in tiers:
                    if not needed <= phases[tier]:
                        continue
                    loaded_score(out, key, tier, inputs(tier))
                    measured = True
                    overlap = json.loads(
                        (out / f"loaded-{tier}/overlap.json").read_text()
                    )
                    if (
                        overlap["assignment"]["accepted"]
                        and (overlap["same_size"] or {"accepted": True})["accepted"]
                    ):
                        break
            if not measured:
                loaded_score(out, key, 8192, inputs(8192))
            quality(out, "unloaded")
            (out / "quality.done").touch()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("key")
    p.add_argument("mode", choices=["all", "capacity", "quality"])
    a = p.parse_args()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    measure_arm(a.key, a.mode)
