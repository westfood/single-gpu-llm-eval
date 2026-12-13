"""Measure loopback chat completions. No model output or prompt text in timing files."""

import argparse
import concurrent.futures
import importlib.util
import json
import math
import os
import re
import statistics
import subprocess
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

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
    if os.environ.get("EVAL_STREAM_BACKEND") == "llamacpp":
        body.pop("cache_salt", None)
        body["timings_per_token"] = True
        body["stream_options"] = {"include_usage": True}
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
        requested_max_tokens=payload.get("max_tokens"),
        prompt_tokens=None,
        output_tokens=None,
        first_tokens=None,
    )
    measure_reasoning = payload.get("return_token_ids") and "EVAL_THINKING_END_TOKEN_ID" in os.environ
    if measure_reasoning:
        end_id = int(os.environ["EVAL_THINKING_END_TOKEN_ID"])
        in_reasoning = payload["chat_template_kwargs"]["enable_thinking"]
        reasoning_count = generated_ids = 0
    parts, calls = [], {}
    first = last = None
    first_reasoning = None
    gaps = [] if os.environ.get("EVAL_STREAM_GAPS") == "1" else None
    finished = None
    done = False
    try:
        with OPENER.open(req, timeout=int(os.environ.get("EVAL_STREAM_TIMEOUT_S", "300"))) as response:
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
                    if measure_reasoning:
                        ids = choice.get("token_ids") or []
                        generated_ids += len(ids)
                        if in_reasoning:
                            if end_id in ids:
                                reasoning_count += ids.index(end_id)
                                in_reasoning = False
                            else:
                                reasoning_count += len(ids)
                    delta = choice.get("delta") or {}
                    if first_reasoning is None and (delta.get("reasoning") or delta.get("reasoning_content")):
                        first_reasoning = time.monotonic() - start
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
                        now = time.monotonic()
                        if gaps is not None and last is not None:
                            gaps.append(now - last)
                        last = now
                        if first is None:
                            first = last
                            record.update(
                                first_kind=kind,
                                first_tokens=usage.get("completion_tokens", (chunk.get("timings") or {}).get("predicted_n")),
                            )
                    finished = choice.get("finish_reason") or finished
        record["status"] = finished if done and finished else "incomplete"
    except urllib.error.HTTPError as error:
        record.update(status="rejected", http=error.code)
    except (OSError, ValueError, KeyError) as error:
        record.update(status="error", error=type(error).__name__)
    if measure_reasoning:
        record.update(reasoning_tokens=reasoning_count if generated_ids else None,
                      streamed_token_ids=generated_ids, reasoning_block_open_at_finish=in_reasoning)
    elapsed = time.monotonic() - start
    if gaps is not None:
        record["output_event_gaps_s"] = gaps
    record.update(
        duration=elapsed,
        end=record["start"] + elapsed,
        first_reasoning_s=first_reasoning,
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
                    r"^vllm:" + field + r"(?:\{[^\n]*?\})? ([\d.eE+-]+)$",
                    metrics,
                    re.MULTILINE,
                )
                if match:
                    row[field] = float(match[1])
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            row["sample_error"] = type(error).__name__
        append(path, row)
        stop.wait(1)


def percentile(values, fraction):
    return sorted(values)[math.ceil(len(values) * fraction) - 1] if values else None


def prefix_counters():
    with OPENER.open(URL + "/metrics", timeout=5) as response:
        metrics = response.read().decode()
    result = {}
    for field in ("prefix_cache_queries_total", "prefix_cache_hits_total"):
        samples = re.findall(
            r"^vllm:" + field + r"(?:\{[^\n]*?\})? ([\d.eE+-]+)$", metrics, re.MULTILINE
        )
        if samples:
            result[field] = sum(map(float, samples))
    return result


def summarize(rows):
    if not rows:
        raise ValueError("empty workload")
    complete_rows = [r for r in rows if r["status"] in ("stop", "tool_calls", "length")]
    ttft = [r["ttft"] for r in complete_rows if r["ttft"] is not None]
    span = max(r["end"] for r in rows) - min(r["start"] for r in rows)
    # API usage includes any termination token. Time through stream completion
    # so the numerator and denominator cover the same interval. A content
    # event may carry multiple tokens. Never substitute event counts for usage.
    per_session = {}
    timed_turns = 0
    for r in complete_rows:
        if (r["ttft"] is None or r["first_tokens"] is None
                or r["output_tokens"] is None):
            continue
        # Legacy events may record only the decode interval.
        elapsed = r["duration"] - r["ttft"] if "duration" in r else r["decode"]
        if elapsed is None or elapsed <= 0 or not math.isfinite(elapsed):
            continue
        tokens = r["output_tokens"] - r["first_tokens"]
        if tokens < 0:
            raise ValueError("Completion usage decreased during streaming")
        v = per_session.setdefault(r["session"], [0, 0])
        v[0] += tokens
        v[1] += elapsed
        timed_turns += 1
    context_by_session = {}
    for row in complete_rows:
        prompt_tokens = row.get("prompt_tokens")
        if prompt_tokens is None:
            continue
        peak = context_by_session.setdefault(row["session"], {})
        peak["input"] = max(peak.get("input", 0), prompt_tokens)
        for field, key in (
            ("output_tokens", "input_plus_generated"),
            ("requested_max_tokens", "input_plus_requested_reply"),
        ):
            if row.get(field) is not None:
                peak[key] = max(peak.get(key, 0), prompt_tokens + row[field])
    rates = {k: n / t for k, (n, t) in per_session.items()}
    final = [r for r in rows if "recall" in r]
    return dict(
        n=len(rows),
        statuses={
            s: sum(r["status"] == s for r in rows)
            for s in sorted({r["status"] for r in rows})
        },
        timed_turns=timed_turns,
        ttft_median=statistics.median(ttft) if ttft else None,
        ttft_p95=percentile(ttft, 0.95),
        session_decode_tps=rates,
        peak_context_tokens_by_session=context_by_session,
        duration_s=span,
        aggregate_output_tps=sum(r["output_tokens"] or 0 for r in rows) / span
        if span
        else None,
        max_input_tokens=max((r["prompt_tokens"] or 0 for r in rows), default=0),
        sessions_attempted=len({r["session"] for r in rows}),
        recall_pass=sum(r["recall"] for r in final),
        recall_attempted=len(final),
    )


def tool_observation(prompt, step):
    """Represent the supplied log observation as a linked tool result."""
    heading, separator, body = prompt.partition("\n")
    log, instruction_separator, instruction = body.rpartition("\n\n")
    if not (separator and instruction_separator and log and instruction):
        raise ValueError("Unexpected log fixture format")
    call_id = f"log_{step}"
    return [
        {"role": "user", "content": heading},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": call_id,
                    "type": "function",
                    "function": {"name": "get_logs", "arguments": '{"service":"*"}'},
                }
            ],
        },
        {"role": "tool", "tool_call_id": call_id, "content": log},
        {"role": "user", "content": instruction},
    ]


def run(args):
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location(
        "agent_scenario", BUNDLE / "agent_scenar.py"
    )
    scenario = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scenario)
    chat_tokens = getattr(args, "fixed_chat_tokens", None)
    if chat_tokens is not None and (not args.chat or not 1 <= chat_tokens <= 400):
        raise ValueError("Fixed chat output requires a chat fixture and 1–400 tokens")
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
    spacing = float(os.environ.get("EVAL_ARRIVAL_SPACING_S", "0"))
    if not math.isfinite(spacing) or spacing < 0:
        raise ValueError("arrival spacing must be finite and nonnegative")
    epoch = []
    barrier = threading.Barrier(
        args.sessions, action=lambda: epoch.append(time.monotonic())
    )

    def worker(slot):
        iteration = 0
        barrier.wait()
        if spacing:
            time.sleep(max(0, epoch[0] + slot * spacing - time.monotonic()))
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
                use_tool_result = (
                    not chats and args.tool_results and step < len(prompts)
                )
                if use_tool_result:
                    messages.extend(tool_observation(prompt, step))
                else:
                    messages.append({"role": "user", "content": prompt})
                payload = {
                    "messages": messages,
                    "temperature": 0,
                    "seed": 42,
                    "max_tokens": 400,
                    "cache_salt": cache_salt,
                }
                if chat_tokens is not None:
                    payload.update(min_tokens=chat_tokens, max_tokens=chat_tokens)
                if not chats:
                    payload.update(tools=case["tools"], tool_choice="none")
                    if step == len(prompts) and getattr(args, "final_code_schema", False):
                        # Only enforce the syntax requested in the last question.
                        # The model still has to retrieve all four digits from the log.
                        payload["structured_outputs"] = {"regex": "E-[0-9]{4}"}
                rec, answer = complete(payload, session, step)
                if "structured_outputs" in payload:
                    rec["output_regex"] = payload["structured_outputs"]["regex"]
                rec.update(
                    slot=slot,
                    seed=session + 1,
                    profile=args.profile,
                    concurrency=args.sessions,
                )
                if args.tool_results and not chats:
                    rec["tool_result_count"] = sum(
                        m["role"] == "tool" for m in messages
                    )
                if not chats and step == len(prompts):
                    # Save the synthetic final answer only. Regenerate the target from the seed.
                    rec["final_answer"] = answer["content"]
                    rec["recall"] = rec["final_answer"].strip() == case["expected"]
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
    observe_cache = os.environ.get("EVAL_STREAM_GAPS") == "1"
    if observe_cache:
        before = prefix_counters()
    sampler_thread.start()
    try:
        with concurrent.futures.ThreadPoolExecutor(args.sessions) as pool:
            list(pool.map(worker, range(args.sessions)))
    finally:
        stop.set()
        sampler_thread.join()
    rows = [json.loads(x) for x in (out / "requests.jsonl").read_text().splitlines()]
    summary = summarize(rows)
    if observe_cache:
        after = prefix_counters()
        summary["prefix_counter_delta"] = {
            k: after[k] - before[k] for k in before.keys() & after.keys()
        }
    (out / "summary.json").write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--profile", default="baseline")
    parser.add_argument("--sessions", type=int, choices=[1, 5, 10, 20], default=1)
    parser.add_argument("--chat", type=Path)
    parser.add_argument(
        "--fixed-chat-tokens",
        type=int,
        help="Set equal minimum and maximum reply lengths for a controlled chat timing run",
    )
    parser.add_argument(
        "--tool-results",
        action="store_true",
        help="Replay the supplied logs as linked tool-role messages",
    )
    parser.add_argument("--until", type=Path)
    parser.add_argument("--final-code-schema", action="store_true",
                        help="Constrain only the last agent reply to the requested E-xxxx syntax")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if args.smoke:
        data = smoke()
        args.out.write_text(json.dumps(data, indent=2))
        print(data["tool_ok"], data["final_ok"])
    else:
        run(args)
