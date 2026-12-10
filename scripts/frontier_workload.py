"""Measure six end-to-end Czech agent steps, using the supplied logs and ticket fixture."""

import argparse
import concurrent.futures
import importlib.util
import json
import re
import threading
import time
import uuid
from pathlib import Path

from load import BUNDLE, OPENER, URL, append, complete, percentile, sampler, summarize

FINAL = {
    "type": "object",
    "properties": {
        k: {"type": "string"} for k in ("ticket", "status", "dalsi_krok", "kod")
    },
    "required": ["ticket", "status", "dalsi_krok", "kod"],
    "additionalProperties": False,
}


def counters():
    with OPENER.open(URL + "/metrics", timeout=10) as response:
        metrics = response.read().decode()
    names = (
        "prefix_cache_hits_total",
        "prefix_cache_queries_total",
        "num_preemptions_total",
        "request_queue_time_seconds_sum",
        "request_prefill_time_seconds_sum",
        "request_queue_time_seconds_count",
        "request_prefill_time_seconds_count",
    )
    result = {}
    for key in names:
        values = re.findall(
            r"^vllm:" + key + r"(?:\{[^\n]*?\})? ([\d.eE+-]+)$", metrics, re.M
        )
        if values:
            result[key] = sum(map(float, values))
    aborted = re.findall(
        r'^vllm:request_success_total\{[^\n]*?finished_reason="abort"[^\n]*?\} ([\d.eE+-]+)$',
        metrics,
        re.M,
    )
    if aborted:
        result["server_aborts_total"] = sum(map(float, aborted))
    return result


def delta(before, after):
    return {key: value - before[key] for key, value in after.items() if key in before}


def check_call(msg, name, args):
    calls = msg.get("tool_calls", [])
    if len(calls) != 1:
        return False
    call = calls[0]
    try:
        return (
            bool(call.get("id"))
            and call["function"]["name"] == name
            and json.loads(call["function"]["arguments"]) == args
        )
    except (ValueError, KeyError, TypeError):
        return False


LOG_QUESTION = 'Získej další úsek provozních logů pro všechny služby. Zavolej get_logs s jediným argumentem service="*".'


def session(case, ticket, slot, cap, schema, salt, directory, scheduled=None, initial=None, *, request_options=None):
    history = list(initial) if initial else [{"role": "system", "content": case["system"]}]
    tools = case["tools"] + ticket["tools"]
    answers = []
    requests = []
    started = time.time()

    def ask(step, phase, **extra):
        payload = dict(
            messages=history,
            tools=tools,
            temperature=0,
            seed=42,
            max_tokens=cap,
            cache_salt=salt,
            **(request_options or {}),
            **extra,
        )
        rec, msg = complete(payload, slot, step)
        rec.update(phase=phase, reply=msg)
        append(directory / "requests.jsonl", rec)
        requests.append(rec)
        return msg

    for step in range(1, 7):
        if step < 6:
            _, _, remainder = case["user_steps"][step - 1].partition("\n")
            body, _, original = remainder.rpartition("\n\n")
            host = re.search(r"\bhost-\d+\b", body).group()
            name, args = "get_logs", {"service": "*"}
            question = LOG_QUESTION
            instruction = (
                original
                + " Ve svém pozorování uveď označení hostitele na prvním řádku tohoto úseku."
            )
        else:
            name, args = "get_ticket_status", {"ticket_id": "TEST-101"}
            question = ticket["messages"][-1]["content"]
            body = json.dumps(
                {
                    "ticket_id": "TEST-101",
                    "status": "In Review",
                    "assignee": "nepřiřazeno",
                },
                ensure_ascii=False,
            )
            instruction = (
                "Vrať pouze JSON s klíči ticket, status, dalsi_krok a kod. Uveď identifikátor ticketu, "
                "přesný stav z výsledku nástroje, neprázdný další krok a kód chyby z logu ve druhém kroku."
            )
        history.append({"role": "user", "content": question})
        call = ask(step, "call", tool_choice="auto")
        ok = check_call(call, name, args)
        if not ok:
            # Preserve the offered history and work for other sessions. This session
            # permanently fails the end-to-end metric even if later steps succeed.
            call = {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": f"repair{step:03d}",
                        "type": "function",
                        "function": {"name": name, "arguments": json.dumps(args)},
                    }
                ],
            }
        history.extend(
            [
                call,
                {
                    "role": "tool",
                    "tool_call_id": call["tool_calls"][0]["id"],
                    "content": body,
                },
                {"role": "user", "content": instruction},
            ]
        )
        extra = (
            {
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": "ticket_result", "schema": FINAL},
                }
            }
            if schema and step == 6
            else {}
        )
        msg = ask(step, "answer", tool_choice="none", **extra)
        reply = msg.get("content") or ""
        history.append({"role": "assistant", "content": reply})
        checks = {"tool": ok}
        if step < 6:
            checks.update(
                first_host=bool(re.search(r"(?<![\w-])" + host + r"(?![\w-])", reply)),
                brief=0
                < len([x for x in re.split(r"(?<=[.!?])\s+", reply.strip()) if x])
                <= 2,
            )
        else:
            try:
                obj = json.loads(reply)
            except ValueError:
                obj = None
            obj = obj if isinstance(obj, dict) else {}
            checks.update(
                final_json=set(obj) == set(FINAL["required"]),
                ticket=obj.get("ticket") == "TEST-101",
                status=obj.get("status") == "In Review",
                recall=obj.get("kod") == case["expected"],
                next_step=isinstance(obj.get("dalsi_krok"), str)
                and bool(obj["dalsi_krok"].strip()),
            )
        answers.append(checks)
    passed = all(all(c.values()) for c in answers) and all(
        r["status"] in ("stop", "length", "tool_calls") for r in requests
    )
    record = dict(
        session=slot,
        start=started,
        scheduled=scheduled,
        end=time.time(),
        checks=answers,
        correct=passed,
        uncapped=passed and all(r["status"] != "length" for r in requests),
        expected=case["expected"],
    )
    append(directory / "sessions.jsonl", record)
    return record


def run(out, n, cap, schema, target, waves=1, until=None, mixed=False, priority=False, initial=None):
    out.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location(
        "scenario", BUNDLE / "agent_scenar.py"
    )
    scenario = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scenario)
    ticket = json.loads((BUNDLE / "vzor_request.json").read_text())
    chats = [
        json.loads(line)["prompt"]
        for line in (BUNDLE / "data/cs_50.jsonl").read_text().splitlines()
        if json.loads(line)["id"] in {"cs_i07", "cs_i09", "cs_i11", "cs_i18", "cs_i19"}
    ]
    salt = uuid.uuid4().hex
    before = counters()
    stopped = threading.Event()
    sampler_thread = threading.Thread(
        target=sampler, args=(out / "resources.jsonl", stopped)
    )
    sampler_thread.start()
    epoch = []
    start = threading.Barrier(
        n + int(mixed), action=lambda: epoch.append(time.time() + 0.1)
    )
    chat_stop = threading.Event()

    def worker(slot):
        case = scenario.build_session(seed=slot + 1, target_tokens=target)
        start.wait()
        time.sleep(max(0, epoch[0] - time.time()))
        wave = 0
        while True:
            i = slot + wave * n
            if wave:
                case = scenario.build_session(seed=i + 1, target_tokens=target)
            session(
                case, ticket, i, cap, schema, salt, out, epoch[0] if not wave else None,
                initial=initial[slot] if initial is not None else None,
            )
            wave += 1
            if (until and until.exists()) or (until is None and wave >= waves):
                return

    def chat_worker():
        start.wait()
        time.sleep(max(0, epoch[0] - time.time()))
        i = 0
        while not chat_stop.is_set():
            payload = dict(
                messages=[{"role": "user", "content": chats[i % len(chats)]}],
                max_tokens=400,
                temperature=0,
                seed=42,
                cache_salt=salt,
            )
            if priority:
                payload["priority"] = -1
            rec, _ = complete(payload, -1, i)
            append(out / "chat.jsonl", rec)
            i += 1

    try:
        with concurrent.futures.ThreadPoolExecutor(n + int(mixed)) as pool:
            chat = pool.submit(chat_worker) if mixed else None
            try:
                list(pool.map(worker, range(n)))
            finally:
                chat_stop.set()
            if chat:
                chat.result()
    finally:
        stopped.set()
        sampler_thread.join()
    read = lambda p: [json.loads(s) for s in (out / p).read_text().splitlines()]
    rows = read("requests.jsonl")
    tasks = read("sessions.jsonl")
    metrics = delta(before, counters())
    stats = summarize(rows)
    resources = read("resources.jsonl")
    stats.update(
        cap=cap,
        schema=schema,
        offered=n,
        p95_task_s=percentile([s["end"] - s["start"] for s in tasks], 0.95),
        correct=sum(s["correct"] for s in tasks),
        uncapped=sum(s["uncapped"] for s in tasks),
        sessions=len(tasks),
        metrics=metrics,
        peak_vram_mib=max(
            (s["used_mib"] for s in resources if "used_mib" in s), default=None
        ),
        peak_kv=max(
            (s["kv_cache_usage_perc"] for s in resources if "kv_cache_usage_perc" in s),
            default=None,
        ),
        case_seed_start=1,
        target_tokens_generator=target,
    )
    elapsed = max(s["end"] for s in tasks) - min(s["start"] for s in tasks)
    stats["correct_per_minute"] = 60 * stats["correct"] / elapsed
    stats["sessions_per_minute"] = 60 * len(tasks) / elapsed
    if mixed:
        chat_rows = read("chat.jsonl")
        stats["chat"] = summarize(chat_rows)
    (out / "summary.json").write_text(json.dumps(stats, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--sessions", type=int, default=1)
    p.add_argument("--cap", type=int, default=400)
    p.add_argument("--schema", action="store_true")
    p.add_argument("--target", type=int, default=16000)
    p.add_argument("--until", type=Path)
    p.add_argument("--mixed", action="store_true")
    p.add_argument("--priority", action="store_true")
    a = p.parse_args()
    run(
        a.out,
        a.sessions,
        a.cap,
        a.schema,
        a.target,
        until=a.until,
        mixed=a.mixed,
        priority=a.priority,
    )
