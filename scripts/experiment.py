"""Run and resume the experiment on the GPU host, under one user's account."""

import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import tempfile
import urllib.request

from load import BUNDLE, ROOT, URL, OPENER, MODEL, smoke
from quality import compare, scores
from profile_a import build as build_chat_inputs

SCRIPTS = Path(__file__).resolve().parent
PROFILES = ("baseline", "prefix", "slots8", "prefill2k")
START_TIMEOUT = 1200


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(path)


def ready():
    try:
        req = urllib.request.Request(URL + "/v1/models")
        if key := os.environ.get("VLLM_API_KEY"):
            req.add_header("Authorization", "Bearer " + key)
        with OPENER.open(req, timeout=3) as response:
            return MODEL in [m["id"] for m in json.load(response)["data"]]
    except OSError:
        return False


@contextmanager
def serving(profile, out, *, launch=None):
    if ready():
        raise RuntimeError(
            "Port is occupied. Stop the previous evaluation service first."
        )
    with (out / (profile + "-server.log")).open("a") as log:
        proc = subprocess.Popen(
            launch if launch is not None else [str(SCRIPTS / "serve.sh"), profile],
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    pid = proc.pid
    try:
        end = time.monotonic() + START_TIMEOUT
        while not ready():
            if proc.poll() is not None:
                raise RuntimeError(f"{profile} service exited; inspect server log")
            if time.monotonic() > end:
                raise TimeoutError("Service startup timeout")
            time.sleep(2)
        yield
    finally:
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            os.killpg(pid, signal.SIGKILL)
            proc.wait()
        until = time.monotonic() + 90
        while time.monotonic() < until:
            processes = subprocess.check_output(
                ["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"],
                text=True,
            ).strip()
            if not processes and not ready():
                break
            time.sleep(2)


def quality(out, label):
    path = out / (label + ".json")
    if path.exists():
        scores(path)
        return path
    pending = out / (label + ".pending")
    cmd = [
        str(BUNDLE / ".venv/bin/python"),
        "-u",
        str(BUNDLE / "kvalita.py"),
        "--url",
        URL + "/v1",
        "--model",
        MODEL,
        "--concurrency",
        "1",
        "--label",
        label,
        "--out",
        str(pending),
    ]
    print("Quality:", label, flush=True)
    with (out / (label + ".log")).open("a") as log:
        subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT)
    scores(pending)
    pending.replace(path)
    return path


def load_cmd(path, profile, n):
    cmd = [
        sys.executable,
        str(SCRIPTS / "load.py"),
        "--sessions",
        str(n),
        "--profile",
        profile,
        "--out",
        str(path),
    ]
    if os.environ.get("EVAL_LINKED_TOOL_RESULTS") == "1":
        cmd.append("--tool-results")
    if os.environ.get("EVAL_FINAL_CODE_SCHEMA") == "1":
        cmd.append("--final-code-schema")
    return cmd


def fresh_dir(path):
    if path.exists():
        path.rename(path.with_name(path.name + ".partial-" + str(time.time_ns())))


def measure(out, profile, n, chat=None):
    path = out / (profile + ("-chat" if chat else f"-agent-{n}"))
    if (path / "summary.json").exists():
        return
    fresh_dir(path)
    cmd = load_cmd(path, profile, n)
    if chat:
        cmd.extend(["--chat", str(chat)])
    print("Workload:", path.name, flush=True)
    subprocess.run(cmd, check=True)


def measure_profile_a(out, profile="prefix"):
    inputs = out / "profile-a-inputs"
    if inputs.exists():
        with tempfile.TemporaryDirectory() as temp:
            expected = Path(temp) / "inputs"
            build_chat_inputs(BUNDLE / "data/cs_50.jsonl", expected)
            if any(
                path.read_bytes() != (inputs / path.name).read_bytes()
                for path in expected.iterdir()
            ):
                raise ValueError("Profile A source changed. Use a fresh run directory.")
    else:
        build_chat_inputs(BUNDLE / "data/cs_50.jsonl", inputs)
    for name in ("single", "paired", "200", "prose"):
        path = out / f"profile-a-{name}"
        if (path / "summary.json").exists():
            continue
        fresh_dir(path)
        fixture = "paired" if name == "200" else name
        cmd = load_cmd(path, profile, 1) + ["--chat", str(inputs / f"{fixture}.jsonl")]
        if name == "200":
            cmd.extend(["--fixed-chat-tokens", "200"])
        subprocess.run(cmd, check=True)


def loaded_quality(out, profile):
    path = out / "full-load"
    score = out / "quality" / "loaded20.json"
    if (
        (path / "summary.json").exists()
        and score.exists()
        and (out / "overlap.json").exists()
    ):
        scores(score)
        return
    fresh_dir(path)
    if score.exists():
        score.rename(score.with_suffix(f".partial-{time.time_ns()}"))
    stop = out / "finish-load"
    stop.unlink(missing_ok=True)
    proc = subprocess.Popen(load_cmd(path, profile, 20) + ["--until", str(stop)])
    try:
        deadline = time.monotonic() + 300
        while not (path / "requests.jsonl").exists():
            if proc.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError("Load failed to start")
            time.sleep(0.5)
        begin = time.time()
        quality(out / "quality", "loaded20")
        if proc.poll() is not None:
            raise RuntimeError("Generator stopped before scorer")
        save(
            out / "overlap.json",
            {"profile": profile, "quality_start": begin, "quality_end": time.time()},
        )
    finally:
        stop.touch()
        code = proc.wait()
        if code:
            raise RuntimeError(f"Load generator exited {code}")


def main(args):
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    lock = (out / ".lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    qdir = out / "quality"
    qdir.mkdir(exist_ok=True)
    refs = [qdir / f"baseline-{i}.json" for i in range(1, 4)]
    chat = out / "chat-inputs.jsonl"
    if args.chat:
        selected = args.chat.read_text()
        chat_source = "supplied chat file"
    else:
        rows = [
            json.loads(r)
            for r in (BUNDLE / "data/cs_50.jsonl").read_text().splitlines()
        ]
        chosen = sorted(rows, key=lambda x: -len(x["prompt"]))[:5]
        selected = "".join(
            json.dumps({k: x[k] for k in ("id", "prompt")}, ensure_ascii=False) + "\n"
            for x in chosen
        )
        chat_source = "provisional: five longest prompts by character count from supplied Czech set"
    if chat.exists() and chat.read_text() != selected:
        raise ValueError("Chat inputs changed. Use a fresh run directory.")
    chat.write_text(selected)
    save(
        out / "method.json",
        {
            "chat_source": chat_source,
            "levels": [1, 5, 10, 20],
            "model": MODEL,
            "warmup": "tool-call smoke before performance runs",
        },
    )
    for profile in PROFILES:
        if (out / (profile + ".done")).exists():
            continue
        with serving(profile, out):
            check = smoke()
            save(out / (profile + "-smoke.json"), check)
            if profile == "baseline":
                for filename, executable, flags in [
                    ("inventory.json", ROOT / "runtime/serving/bin/python", []),
                    (
                        "scorer-packages.json",
                        BUNDLE / ".venv/bin/python",
                        ["--packages"],
                    ),
                ]:
                    result = subprocess.check_output(
                        [str(executable), str(SCRIPTS / "inventory.py"), *flags]
                    )
                    save(out / filename, json.loads(result))
            if not (check["tool_ok"] and check["final_ok"]):
                print("Sample contract failed. Inspect smoke evidence.", flush=True)
            # Get all capacity levels before the longer quality tests.
            measure(out, profile, 1, chat)
            if profile == "prefix" and not args.chat:
                measure_profile_a(out)
            for n in (1, 5, 10, 20):
                measure(out, profile, n)
            for label in [p.stem for p in refs] if profile == "baseline" else [profile]:
                quality(qdir, label)
        (out / (profile + ".done")).touch()
    candidates = [
        p
        for p in PROFILES
        if p == "baseline" or compare(refs, qdir / (p + ".json"))["accepted"]
    ]

    def rank(profile):
        s = json.loads((out / (profile + "-agent-20") / "summary.json").read_text())
        return (
            s["recall_pass"],
            s["n"]
            - sum(s["statuses"].get(k, 0) for k in ("error", "rejected", "incomplete")),
            -(s["ttft_p95"] if s["ttft_p95"] is not None else float("inf")),
        )

    chosen = max(candidates, key=rank)
    if not (out / "full-load.done").exists():
        with serving(chosen, out):
            loaded_quality(out, chosen)
        (out / "full-load.done").touch()
    print("Finished.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--chat", type=Path)
    main(parser.parse_args())
