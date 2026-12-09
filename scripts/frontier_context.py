"""Measure server-counter deltas across synchronized cold and warm turns at actual context tiers."""

import concurrent.futures
import importlib.util
import json
import threading
import urllib.request
import uuid

from frontier_workload import counters, delta
from load import BUNDLE, MODEL, OPENER, URL, append, complete, summarize


def tokens(messages, tools):
    payload = dict(
        model=MODEL, messages=messages, tools=tools, add_generation_prompt=True
    )
    req = urllib.request.Request(
        URL + "/tokenize",
        json.dumps(payload).encode(),
        {"Content-Type": "application/json"},
    )
    with OPENER.open(req, timeout=60) as response:
        return json.load(response)["count"]


def measure(path):
    if (path / "done").exists():
        return
    path.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location(
        "scenario", BUNDLE / "agent_scenar.py"
    )
    scenario = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scenario)
    cases = [scenario.build_session(i + 1, target_tokens=22000) for i in range(20)]
    tools = cases[0]["tools"]
    for target in (1000, 8192, 16384, 26000):
        for n in (1, 20):
            rows_path = path / f"phase-{target}-{n}.jsonl"
            if rows_path.exists():
                existing = [
                    json.loads(line) for line in rows_path.read_text().splitlines()
                ]
                if len(existing) == 2:
                    continue
                rows_path.rename(rows_path.with_suffix(".partial"))

            def make(case):
                logs = []
                for raw in case["user_steps"]:
                    logs.extend(
                        raw.partition("\n")[2].rpartition("\n\n")[0].splitlines()
                    )
                found = next(s for s in logs if "code=" + case["expected"] in s)
                logs.remove(found)

                def build(k):
                    lines = logs[:k]
                    lines.insert(len(lines) // 2, found)
                    return [
                        {"role": "system", "content": case["system"]},
                        {
                            "role": "user",
                            "content": "Vrať pouze kód chyby z tohoto logu.\n"
                            + "\n".join(lines),
                        },
                    ]

                lo, hi = 0, len(logs)
                while lo < hi:
                    mid = (lo + hi + 1) // 2
                    if tokens(build(mid), tools) <= target:
                        lo = mid
                    else:
                        hi = mid - 1
                return build(lo)

            with concurrent.futures.ThreadPoolExecutor(4) as pool:
                histories = list(pool.map(make, cases[:n]))
            salt = uuid.uuid4().hex
            for phase in ("cold", "followup"):
                barrier = threading.Barrier(n)
                before = counters()

                def invoke(i):
                    barrier.wait()
                    rec, answer = complete(
                        dict(
                            messages=histories[i],
                            tools=tools,
                            tool_choice="none",
                            temperature=0,
                            seed=42,
                            max_tokens=400,
                            cache_salt=salt,
                        ),
                        i,
                        1 if phase == "cold" else 2,
                    )
                    rec["recall"] = answer["content"].strip() == cases[i]["expected"]
                    histories[i].extend(
                        [
                            answer,
                            {"role": "user", "content": "Zopakuj pouze kód chyby."},
                        ]
                    )
                    return rec

                with concurrent.futures.ThreadPoolExecutor(n) as pool:
                    rows = list(pool.map(invoke, range(n)))
                append(
                    rows_path,
                    dict(
                        phase=phase,
                        offered=n,
                        target=target,
                        metrics=delta(before, counters()),
                        requests=rows,
                        summary=summarize(rows),
                    ),
                )
    (path / "done").touch()
