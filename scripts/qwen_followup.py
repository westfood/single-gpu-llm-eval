"""Measure the Qwen follow-up arms on the exclusively scheduled L40S."""
import argparse
import concurrent.futures
import json
import os
import shutil
import subprocess
import threading
import time
import urllib.request
from contextlib import contextmanager, ExitStack
from pathlib import Path

from assignment_backfill import configure, weights_for
from comparison_weights import matches
from experiment import quality, save, serving
from frontier_matrix import references
from hybrid_bench import histories, trial
from hybrid_compare import loaded_score, ticket_smoke
from hybrid_weights import BLOCK, get_range
from load import OPENER, ROOT, URL, complete
from quality import compare

WORK = ROOT / "qwen-followup"
BASE = ROOT / "hybrid/runs/35b-bf16kv"
GGUF_REPO = "unsloth/Qwen4-35B-A3B-GGUF"
GGUF_REV = "252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c"
CPP_REV = "aa16847d7c49c1094d076dc8e1cdd2413b485a98"
RELEASE_REV = "b40e0def70e260e59b1e065c9877db04197a2b08"
RELEASE_BIN = WORK / "prebuilt/llama-b13070/llama-server"
RELEASE_HASH = "49e8459bfad3d2d2632122599e12eb7b31a8f3eeb8004b1f0288661ad361840d"
def binary():
    return RELEASE_BIN if RELEASE_BIN.is_file() else WORK / "llama-build/bin/llama-server"



def post(path, payload):
    req = urllib.request.Request(URL + path, json.dumps(payload).encode(),
                                 {"Content-Type": "application/json"})
    with OPENER.open(req, timeout=90) as response:
        return json.load(response)


def cpp_tokens(messages, tools):
    prompt = post("/apply-template", {"messages": messages, "tools": tools})["prompt"]
    return len(post("/tokenize", {"content": prompt, "add_special": True,
                                  "parse_special": True})["tokens"])


def smoke_check(out, *, require_correct=True):
    result = ticket_smoke()
    save(out / "smoke.json", result)
    if result["first"]["status"] not in ("stop", "length", "tool_calls"):
        raise RuntimeError(f"Native ticket request failed: {result['first']}")
    if require_correct and not (result["tool_ok"] and result["final_ok"]):
        raise ValueError(f"Native ticket or final JSON smoke failed: {out}")


def clients(out):
    cases = ROOT / "czech-comparison/scenarios/czech-client.jsonl"
    replies = []
    for line in cases.read_text().splitlines():
        case = json.loads(line)
        stats, reply = complete({"messages": [{"role": "user", "content": case["prompt"]}],
                                 "max_tokens": 400, "temperature": 0, "seed": 42}, 0, case["id"])
        replies.append({"id": case["id"], "reply": reply["content"], "timing": stats})
    save(out / "clients.json", replies)


def host_state(pid):
    proc = Path("/proc") / str(pid)
    ram = dict(line.split(":", 1) for line in (proc / "status").read_text().splitlines())
    try:
        reads = int(dict(line.split(":") for line in (proc / "io").read_text().splitlines())["read_bytes"])
    except (PermissionError, FileNotFoundError, ProcessLookupError, KeyError):
        reads = None
    fields = (proc / "stat").read_text().rsplit(")", 1)[1].split()
    return dict(time=time.time(), rss_kib=int(ram["VmRSS"].split()[0]),
                process_read_bytes=reads, major_faults=int(fields[9]))


@contextmanager
def observe_host(pid, output):
    done = threading.Event()
    def sample():
        with output.open("a") as stream:
            while True:
                try:
                    record = host_state(pid)
                except (FileNotFoundError, ProcessLookupError, KeyError):
                    return
                print(json.dumps(record), file=stream, flush=True)
                if done.wait(1):
                    return
    with concurrent.futures.ThreadPoolExecutor(1) as pool:
        future = pool.submit(sample)
        try:
            yield
        finally:
            done.set()
            future.result()


def cache_reset(engine):
    if engine == "cpp":
        for slot in range(20):
            result = post(f"/slots/{slot}?action=erase", {})
            if result.get("id_slot") != slot:
                raise RuntimeError(f"Slot {slot} cache reset failed")
    elif engine == "sglang":
        req = urllib.request.Request(URL + "/flush_cache", method="GET")
        with OPENER.open(req, timeout=60) as response:
            if response.status != 200:
                raise RuntimeError("Failed to clear radix cache")


def series(out, engine, tier, inputs):
    results = []
    for rep in range(1, 4):
        dest = out / f"t{tier}-n20-r{rep}"
        if not (dest / "summary.json").exists():
            cache_reset(engine)
        result = trial(dest, tier, inputs)
        if not result["exact"]:
            raise ValueError(f"API usage did not match {tier} input tokens in {dest}")
        results.append(result)
    return {phase for phase in ("cold_pass", "warm_pass") if all(r[phase] for r in results)}


def score_boundaries(out, key, trials):
    # Score the joint boundary and phase-specific maxima. Keep a loaded quality
    # measurement at the lowest offered tier even if all timing targets are missed.
    tiers = set()
    for wanted in ({"cold_pass", "warm_pass"}, {"cold_pass"}, {"warm_pass"}):
        eligible = [tier for tier, (phases, _) in trials.items() if wanted <= phases]
        if eligible:
            tiers.add(max(eligible))
    for tier in sorted(tiers or {min(trials)}):
        loaded_score(out, key, tier, trials[tier][1])


def baseline_inputs(tier):
    return json.loads((BASE / f"histories-{tier}.json").read_text())


def batch(arm, out):
    budget = int(arm.split("-")[-1])
    with weights_for("35b-bf16kv") as path:
        env, profile = configure("35b-bf16kv", path)
        os.environ.update(env, EVAL_MAX_NUM_SEQS="32", EVAL_MAX_BATCHED_TOKENS=str(budget))
        with serving(profile, out):
            smoke_check(out)
            passed = series(out, "vllm", 2048, baseline_inputs(2048))
            if budget == 8192 and not (out / "clients.json").exists():
                clients(out)
            if passed == {"cold_pass", "warm_pass"}:
                loaded_score(out, "35b-bf16kv", 2048, baseline_inputs(2048))


@contextmanager
def gguf_files():
    api = f"https://huggingface.co/api/models/{GGUF_REPO}/tree/{GGUF_REV}/UD-Q4_K_XL"
    with urllib.request.urlopen(api, timeout=60) as response:
        entries = sorted(json.load(response), key=lambda e: e["path"])
    if len(entries) != 2 or any(not e["path"].endswith(".gguf") or "lfs" not in e for e in entries):
        raise RuntimeError("Unexpected Qwen4 checkpoint layout")
    from tempfile import TemporaryDirectory
    with ExitStack() as stack:
        dest = Path(stack.enter_context(TemporaryDirectory(prefix="qwen4-", dir=WORK)))
        paths, placement = [], []
        # Prefer persistent storage for the second shard (lookup table). On a full disk
        # report the RAM-backed variant explicitly without consuming unrelated files.
        disk_budget = max(0, shutil.disk_usage(WORK).free - 2 * 1024**3)
        disk_files = set()
        for e in reversed(entries):
            if e["size"] <= disk_budget:
                disk_files.add(e["path"])
                disk_budget -= e["size"]
        for e in entries:
            name = Path(e["path"]).name
            path = dest / name
            if e["path"] in disk_files:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
                storage = "filesystem"
            else:
                deadline = time.monotonic() + 1800
                while True:
                    available = int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                                         if line.startswith("MemAvailable:"))) * 1024
                    if available >= e["size"] + 7 * 1024**3:
                        break
                    if time.monotonic() >= deadline:
                        raise RuntimeError(f"Available RAM {available} cannot stage {name} with 7 GiB headroom")
                    time.sleep(3)
                fd = os.memfd_create(name)
                path.symlink_to(f"/proc/{os.getpid()}/fd/{fd}")
                storage = "host RAM"
            stack.callback(os.close, fd)
            print(f"Staging {name} ({e['size']:,} bytes) on {storage}", flush=True)
            os.ftruncate(fd, e["size"])
            url = f"https://huggingface.co/{GGUF_REPO}/resolve/{GGUF_REV}/{e['path']}"
            with concurrent.futures.ThreadPoolExecutor(6) as pool:
                list(pool.map(lambda start: get_range(url, fd, start,
                              min(start + BLOCK, e["size"]) - 1, e["size"]), range(0, e["size"], BLOCK)))
            if not matches(path, e):
                raise ValueError(f"SHA256 mismatch for {name}")
            print(f"Verified {name}", flush=True)
            paths.append(path)
            placement.append(dict(file=name, storage=storage, bytes=e["size"], sha256=e["lfs"]["oid"]))
        save(WORK / "gguf.json", dict(model=GGUF_REPO, revision=GGUF_REV, source=RELEASE_REV if binary() == RELEASE_BIN else CPP_REV, files=placement, release_sha256=RELEASE_HASH if binary() == RELEASE_BIN else None))
        yield paths[0]


def cpp_launch(model, out, effort):
    ctx = 24576
    slots = out / "slots"
    slots.mkdir(exist_ok=True)
    cmd = [binary(), "-m", model, "-ngl", "99", "-np", "20",
           "-c", str(ctx * 20), "-b", "2048", "-ub", "256", "--ctx-checkpoints", "0", "--jinja", "--metrics",
           "--slots", "--cache-ram", "0", "--slot-save-path", slots, "--alias", "local-model", "--host", "127.0.0.1",
           "--port", os.environ["EVAL_PORT"], "--load-mode", "mmap", "--lazy-mode", "on",
           "-ot", "per_layer_token_embd=CPU", "-fa", "on"]
    if effort == "off":
        cmd += ["--reasoning", "off"]
    else:
        cmd += ["--reasoning", "on", "--reasoning-effort", "low"]
    os.environ["EVAL_STREAM_BACKEND"] = "llamacpp"
    save(out / "launch.json", list(map(str, cmd)))
    return cmd


def cpp(arm, out, model):
    effort = arm.rsplit("-", 1)[1]
    build = WORK / "priority-build.exit"
    if (WORK / "priority-build.pid").exists() and not binary().is_file():
        print("Waiting for the Qwen4 CUDA build", flush=True)
        while not build.exists():
            pid = int((WORK / "priority-build.pid").read_text())
            if not Path(f"/proc/{pid}").exists():
                raise RuntimeError("CUDA builder exited without a result")
            time.sleep(3)
        if build.read_text().strip() != "0":
            raise RuntimeError("Qwen4 CUDA build failed. See priority-build.log")
    # The original 32K-per-slot server lost its process under host memory
    # pressure. Keep its official scores and raw streams as a separate arm.
    out = out / "bounded-memory"
    out.mkdir(exist_ok=True)
    cmd = cpp_launch(model, out, effort)
    with serving(arm, out, launch=cmd):
        # The listening process is the launched child of this script.
        children = Path(f"/proc/{os.getpid()}/task/{os.getpid()}/children").read_text().split()
        pid = next(int(p) for p in children if Path(f"/proc/{p}/exe").resolve() == Path(cmd[0]).resolve())
        with observe_host(pid, out / "host-resources.jsonl"):
            smoke_check(out, require_correct=False)
            trials = {}
            for tier in (1536, 2048, 4096, 16000):
                cache = out / f"inputs-{tier}.json"
                if not cache.exists():
                    save(cache, histories(tier, 20, 41000, count_tokens=cpp_tokens))
                initial = json.loads(cache.read_text())
                if effort == "low" and tier == 16000:
                    # Several cold streams exceeded the original 300-second socket timeout.
                    # Retain their raw observations and allow the retry to capture final usage.
                    os.environ["EVAL_STREAM_TIMEOUT_S"] = "900"
                    save(out / "long-input-timeout.json", {"tier": tier, "socket_timeout_seconds": 900})
                try:
                    trials[tier] = (series(out, "cpp", tier, initial), initial)
                finally:
                    if effort == "low" and tier == 16000:
                        os.environ.pop("EVAL_STREAM_TIMEOUT_S", None)
            score = quality(out, "score")
            save(out / "assignment-gate.json", compare(references("1.5b-bf16"), score))
            score_boundaries(out, "35b-qwen4", trials)


def sglang(arm, out):
    strategy = arm.removeprefix("sglang-")
    with weights_for("35b-bf16kv") as weights:
        template = out / "no-thinking.jinja"
        template.write_text("{% set enable_thinking = false %}" + (weights / "chat_template.jinja").read_text())
        cmd = ["/dev/shm/rudolf-qwen-setup/sglang/bin/python", "-m", "sglang.launch_server",
               "--model-path", weights, "--served-model-name", "local-model", "--host", "127.0.0.1",
               "--port", os.environ["EVAL_PORT"], "--context-length", "32768", "--mem-fraction-static", "0.88",
               "--chat-template", template, "--tool-call-parser", "qwen3_coder", "--reasoning-parser", "qwen3",
               "--chunked-prefill-size", "8192", "--max-running-requests", "32", "--enable-metrics",
               "--mamba-scheduler-strategy", strategy]
        if strategy == "extra_buffer":
            cmd += ["--page-size", "64"]
        save(out / "launch.json", list(map(str, cmd)))
        with serving(arm, out, launch=cmd):
            smoke_check(out)
            trials = {}
            for tier in (16000, 26000):
                initial = baseline_inputs(tier)
                trials[tier] = (series(out, "sglang", tier, initial), initial)
            score = quality(out, "score")
            save(out / "assignment-gate.json", compare(references("1.5b-bf16"), score))
            score_boundaries(out, "35b-sglang", trials)


def repeat_dense_after_staging(arm, out):
    from frontier_screen import bench, configure as configure_dense

    fp8 = arm.endswith("kv8")
    reference = ROOT / "frontier/runs/14b-awq" / ("kv-prefix-8192-32-kv8" if fp8 else "kv-prefix-8192-32-kv16")
    settings = json.loads((reference / "runtime.json").read_text())
    configure_dense("14b-awq", settings["budget"], settings["slots"], settings["fp8"], settings["flashinfer"])
    save(out / "runtime.json", settings)
    with serving(settings["cache"], out):
        # Preserve the workload order and cache history of the original launch.
        bench(out / "burst20", 20)
        for target in (10000, 16000):
            bench(out / f"target-{target}", 20, target=target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=["batch-4096", "batch-8192", "batch-16384", "qwen4",
                                        "sglang-no_buffer", "sglang-extra_buffer", "repeat-14b-kv8", "repeat-14b-kv16"])
    arm = parser.parse_args().arm
    arms = ["qwen4-off", "qwen4-low"] if arm == "qwen4" else [arm]
    with ExitStack() as stack:
        model = None
        for key in arms:
            out = WORK / "runs" / key
            out.mkdir(parents=True, exist_ok=True)
            if (out / "done").exists():
                continue
            if key.startswith("qwen4"):
                if model is None:
                    holder = WORK / "stage-live.json"
                    if os.environ.get("QWEN4_STAGED") == "1" or holder.is_file():
                        wait_until = time.monotonic() + 7200
                        while not holder.is_file():
                            if (WORK / "stage.exit").exists() or time.monotonic() > wait_until:
                                raise RuntimeError("Pinned GGUF staging did not finish. See stage.log")
                            time.sleep(2)
                        live = json.loads(holder.read_text())
                        model = Path(live["path"])
                        if live["revision"] != GGUF_REV or not model.is_file():
                            raise RuntimeError("Staged Qwen4 weights no longer available")
                    else:
                        model = stack.enter_context(gguf_files())
                try:
                    cpp(key, out, model)
                except (OSError, RuntimeError, ValueError, TimeoutError, subprocess.SubprocessError) as error:
                    print(f"{key} failed: {error}", flush=True)
                    save(out / "failure.json", {"time": time.time(), "error": str(error)})
                    continue
            elif key.startswith("repeat-14b-"):
                repeat_dense_after_staging(key, out)
            elif key.startswith("batch"):
                batch(key, out)
            else:
                sglang(key, out)
            (out / "failure.json").unlink(missing_ok=True)
            (out / "done").touch()
        if any(not (WORK / "runs" / key / "done").exists() for key in arms):
            raise SystemExit("One or more Qwen arms have incomplete evidence")


if __name__ == "__main__":
    main()
