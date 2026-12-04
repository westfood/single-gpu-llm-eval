"""Measure loopback chat completions. No model output or prompt text in timing files."""

import argparse
import concurrent.futures
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import statistics
import subprocess
import threading
import time
import urllib.error
import urllib.request
import uuid

URL = "http://127.0.0.1:" + os.environ.get("EVAL_PORT", "8141")
MODEL = "local-model"
ROOT = Path(os.environ.get("EVAL_ROOT", Path.home() / "llm-eval"))
BUNDLE = ROOT / "private/bundle"
LOCK = threading.Lock()
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def append(path, record):
    with LOCK, path.open("a") as out:
        print(json.dumps(record, ensure_ascii=False, allow_nan=False), file=out)


def complete(payload, session, step):
    body = dict(
        payload,
        model=MODEL,
        stream=True,
        stream_options={"include_usage": True, "continuous_usage_stats": True},
    )
    req = urllib.request.Request(
        URL + "/v1/chat/completions",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    start = time.monotonic()
    record = dict(
        session=session,
        step=step,
        start=time.time(),
        status="incomplete",
        prompt_tokens=None,
        output_tokens=None,
        first_tokens=None,
    )
    parts, calls = [], {}
    first = last = None
    finished = None
    done = False
    try:
        with OPENER.open(req, timeout=300) as response:
            for line in response:
                if not line.startswith(b"data:"):
                    continue
                data = line[5:].strip()
                if data == b"[DONE]":
                    done = True
                    break
                chunk = json.loads(data)
                usage = chunk.get("usage") or {}
                for key, field in [
                    ("prompt_tokens", "prompt_tokens"),
                    ("completion_tokens", "output_tokens"),
                ]:
                    if key in usage:
                        record[field] = usage[key]
                for choice in chunk.get("choices", []):
                    delta = choice.get("delta") or {}
                    content = delta.get("content") or ""
                    parts.append(content)
                    kind = "content" if content else None
                    for tool in delta.get("tool_calls") or []:
                        call = calls.setdefault(
                            tool["index"],
                            {
                                "id": "",
                                "type": "function",
                                "function": {"name": "", "arguments": ""},
                            },
                        )
                        if tool.get("id"):
                            call["id"] = tool["id"]
                        for field in ("name", "arguments"):
                            call["function"][field] += (tool.get("function") or {}).get(
                                field
                            ) or ""
                        if (tool.get("function") or {}).get("arguments"):
                            kind = "tool_arguments"
                    if kind:
                        last = time.monotonic()
                        if first is None:
                            first = last
                            record.update(
                                first_kind=kind,
                                first_tokens=usage.get("completion_tokens"),
                            )
                    finished = choice.get("finish_reason") or finished
        record["status"] = finished if done and finished else "incomplete"
    except urllib.error.HTTPError as error:
        record.update(status="rejected", http=error.code)
    except (OSError, ValueError, KeyError) as error:
        record.update(status="error", error=type(error).__name__)
    elapsed = time.monotonic() - start
    record.update(
        duration=elapsed,
        end=record["start"] + elapsed,
        ttft=None if first is None else first - start,
        decode=None if first is None else last - first,
    )
    msg = {"role": "assistant", "content": "".join(parts)}
    if calls:
        msg["tool_calls"] = [calls[i] for i in sorted(calls)]
    return record, msg


def smoke():
    sample = json.loads((BUNDLE / "vzor_request.json").read_text())
    payload = {k: v for k, v in sample.items() if not k.startswith("_")}
    first, msg = complete(payload, 0, 1)
    calls = msg.get("tool_calls", [])
    tool_ok = len(calls) == 1 and calls[0]["function"]["name"] == "get_ticket_status"
    if tool_ok:
        try:
            tool_ok = json.loads(calls[0]["function"]["arguments"]) == {
                "ticket_id": "TEST-101"
            }
        except ValueError:
            tool_ok = False
    result = {"tool_ok": tool_ok, "final_ok": False, "first": first}
    if tool_ok:
        ticket = {
            "ticket_id": "TEST-101",
            "status": "In Review",
            "assignee": "nepřiřazeno",
        }
        payload["messages"].extend(
            [
                msg,
                {
                    "role": "tool",
                    "tool_call_id": calls[0]["id"],
                    "content": json.dumps(ticket, ensure_ascii=False),
                },
            ]
        )
        # The follow-up requests machine-readable JSON. Leave all values to the model.
        payload["response_format"] = {"type": "json_object"}
        second, answer = complete(payload, 0, 2)
        result["second"] = second
        try:
            obj = json.loads(answer["content"])
            result["final_ok"] = (
                isinstance(obj, dict)
                and set(obj) == {"ticket", "status", "dalsi_krok"}
                and obj["status"] == ticket["status"]
            )
        except ValueError:
            pass
    return result


def sampler(path, stop):
    while not stop.is_set():
        row = {"time": time.time()}
        try:
            gpu = subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=utilization.gpu,memory.used,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                text=True,
                timeout=5,
            )
            row["gpu_pct"], row["used_mib"], row["total_mib"] = map(
                int, gpu.strip().split(",")
            )
            with OPENER.open(URL + "/metrics", timeout=5) as response:
                metrics = response.read().decode()
            for field in (
                "kv_cache_usage_perc",
                "gpu_cache_usage_perc",
                "num_preemptions_total",
                "num_requests_running",
                "num_requests_waiting",
            ):
                match = re.search(
                    r"^vllm:" + field + r"(?:\{[^\n]*?\})? ([\d.eE+-]+)$", metrics, re.M
                )
                if match:
                    row[field] = float(match[1])
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            row["sample_error"] = type(error).__name__
        append(path, row)
        stop.wait(1)


def percentile(values, fraction):
    return sorted(values)[math.ceil(len(values) * fraction) - 1] if values else None


def summarize(rows):
    if not rows:
        raise ValueError("empty workload")
    complete_rows = [r for r in rows if r["status"] in ("stop", "tool_calls", "length")]
    ttft = [r["ttft"] for r in complete_rows if r["ttft"] is not None]
    span = max(r["end"] for r in rows) - min(r["start"] for r in rows)
    per_session = {}
    for r in complete_rows:
        if (
            r["decode"]
            and r["first_tokens"] is not None
            and r["output_tokens"] is not None
        ):
            v = per_session.setdefault(r["session"], [0, 0])
            v[0] += r["output_tokens"] - r["first_tokens"]
            v[1] += r["decode"]
    rates = {k: n / t for k, (n, t) in per_session.items()}
    final = [r for r in rows if "recall" in r]
    return dict(
        n=len(rows),
        statuses={
            s: sum(r["status"] == s for r in rows)
            for s in sorted({r["status"] for r in rows})
        },
        ttft_median=statistics.median(ttft) if ttft else None,
        ttft_p95=percentile(ttft, 0.95),
        session_decode_tps=rates,
        duration_s=span,
        aggregate_output_tps=sum(r["output_tokens"] or 0 for r in rows) / span
        if span
        else None,
        max_input_tokens=max((r["prompt_tokens"] or 0 for r in rows), default=0),
        sessions_attempted=len({r["session"] for r in rows}),
        recall_pass=sum(r["recall"] for r in final),
        recall_attempted=len(final),
    )


def run(args):
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location(
        "agent_scenario", BUNDLE / "agent_scenar.py"
    )
    scenario = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scenario)
    chats = []
    if args.chat:
        chats = [
            json.loads(line)["prompt"]
            for line in args.chat.read_text().splitlines()
            if line.strip()
        ]
        if not chats or args.sessions != 1:
            raise ValueError("chat requires prompts and one session")
    # Share cached prefixes within this workload, never with an earlier measurement.
    cache_salt = uuid.uuid4().hex
    barrier = threading.Barrier(args.sessions)

    def worker(slot):
        iteration = 0
        barrier.wait()
        while True:
            session = iteration * args.sessions + slot
            case = scenario.build_session(seed=session + 1)
            append(
                out / "sessions.jsonl",
                dict(time=time.time(), session=session, slot=slot, event="start"),
            )
            messages = [{"role": "system", "content": case["system"]}]
            prompts = chats or [*case["user_steps"], case["final_question"]]
            for step, prompt in enumerate(prompts, 1):
                if chats:
                    messages = []
                messages.append({"role": "user", "content": prompt})
                payload = {
                    "messages": messages,
                    "temperature": 0,
                    "seed": 42,
                    "max_tokens": 400,
                    "cache_salt": cache_salt,
                }
                if not chats:
                    payload.update(tools=case["tools"], tool_choice="none")
                rec, answer = complete(payload, session, step)
                rec.update(
                    slot=slot,
                    seed=session + 1,
                    profile=args.profile,
                    concurrency=args.sessions,
                )
                if not chats and step == len(prompts):
                    rec["recall"] = answer["content"].strip() == case["expected"]
                append(out / "requests.jsonl", rec)
                if rec["status"] not in ("stop", "length"):
                    if chats:
                        continue
                    break
                messages.append(answer)
            append(
                out / "sessions.jsonl",
                dict(
                    time=time.time(),
                    session=session,
                    slot=slot,
                    event="end",
                    last_step=step,
                    status=rec["status"],
                ),
            )
            iteration += 1
            if args.until is None or args.until.exists():
                break

    stop = threading.Event()
    sampler_thread = threading.Thread(
        target=sampler, args=(out / "resources.jsonl", stop)
    )
    sampler_thread.start()
    try:
        with concurrent.futures.ThreadPoolExecutor(args.sessions) as pool:
            list(pool.map(worker, range(args.sessions)))
    finally:
        stop.set()
        sampler_thread.join()
    rows = [json.loads(x) for x in (out / "requests.jsonl").read_text().splitlines()]
    (out / "summary.json").write_text(json.dumps(summarize(rows), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--profile", default="baseline")
    parser.add_argument("--sessions", type=int, choices=[1, 5, 10, 20], default=1)
    parser.add_argument("--chat", type=Path)
    parser.add_argument("--until", type=Path)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if args.smoke:
        data = smoke()
        args.out.write_text(json.dumps(data, indent=2))
        print(data["tool_ok"], data["final_ok"])
    else:
        run(args)
