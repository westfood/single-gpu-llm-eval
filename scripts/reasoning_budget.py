"""Measure complementary thinking and answer budgets under an exclusive L40S lease."""

import concurrent.futures
import json
import os
import threading
import time
import uuid
from pathlib import Path

from experiment import save
from frontier_workload import session
from hybrid_bench import scenario
from load import BUNDLE, MODEL, OPENER, ROOT, URL, complete
from urllib.request import Request

OUT = ROOT / "reasoning-budget"
ARMS = {
    "off": (2048, False, None),
    "short": (2048, True, 256),
    "moderate": (2048, True, 1024),
    "capability": (8192, True, None),
}
PROBE_CASES = {"01", "04", "16", "19"}


def options(arm):
    _, thinking, limit = ARMS[arm]
    body = {
        "return_token_ids": True,
        "chat_template_kwargs": {"enable_thinking": thinking},
    }
    if limit is not None:
        body["thinking_token_budget"] = limit
    return body


def post(route, data):
    request = Request(
        URL + route, json.dumps(data).encode(), {"Content-Type": "application/json"}
    )
    with OPENER.open(request, timeout=300) as response:
        return json.load(response)


def verify():
    end_ids = post(
        "/tokenize", {"model": MODEL, "prompt": "</think>", "add_special_tokens": False}
    )["tokens"]
    if len(end_ids) != 1:
        raise ValueError("Expected one Qwen reasoning end token")
    os.environ["EVAL_THINKING_END_TOKEN_ID"] = str(end_ids[0])
    rows = []
    for limit in (16, 64):
        result = post(
            "/v1/chat/completions",
            {
                "model": MODEL,
                "messages": [
                    {
                        "role": "user",
                        "content": "V balíku je 17 kusů po 23 Kč. Kolik stojí celý balík? Uveď pouze výsledek.",
                    }
                ],
                "temperature": 0,
                "seed": 42,
                "max_tokens": 512,
                "return_token_ids": True,
                "chat_template_kwargs": {"enable_thinking": True},
                "thinking_token_budget": limit,
            },
        )
        choice = result["choices"][0]
        ids = choice.get("token_ids") or []
        close = ids.index(end_ids[0]) if end_ids[0] in ids else None
        row = dict(
            limit=limit,
            generated_tokens_before_end=close,
            finish=choice["finish_reason"],
            completion_tokens=result["usage"]["completion_tokens"],
            visible=bool((choice["message"].get("content") or "").strip()),
        )
        rows.append(row)
        save(OUT / "enforcement.json", rows)
        # The native template may already contain the opening token and a newline.
        if close is None or not 0 < close <= limit + 1 or not row["visible"]:
            raise ValueError(f"Budget enforcement or visible output missing: {row}")
    if rows[1]["generated_tokens_before_end"] <= rows[0]["generated_tokens_before_end"]:
        raise ValueError("No separation between the two calibration budgets")


def client(arm, case, directory):
    path = directory / (case["id"] + ".json")
    if path.exists():
        return
    cap = ARMS[arm][0]
    rec, reply = complete(
        dict(
            messages=[{"role": "user", "content": case["prompt"]}],
            temperature=0,
            seed=42,
            max_tokens=cap,
            cache_salt=uuid.uuid4().hex,
            **options(arm),
        ),
        0,
        case["id"],
    )
    if rec["status"] not in ("stop", "length"):
        raise ValueError(f"Customer case {case['id']}: {rec['status']}")
    save(path, {"id": case["id"], "reply": reply["content"], "timing": rec})


def clients(arm, cases, n):
    path = OUT / f"users-{n}" / arm / "customer"
    path.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(n) as pool:
        for i in range(0, len(cases), n):
            batch = cases[i : i + n]
            list(pool.map(lambda c: client(arm, c, path), batch))
    save(
        path.parent / "clients.json",
        [json.loads((path / (c["id"] + ".json")).read_text()) for c in cases],
    )


def agents(arm, n, histories, count):
    parent = OUT / f"users-{n}" / arm / "agents"
    parent.mkdir(parents=True, exist_ok=True)
    mod = scenario()
    ticket = json.loads((BUNDLE / "vzor_request.json").read_text())
    for i in range(0, count, n):
        path = parent / f"batch-{i}"
        if (path / "done").exists():
            continue
        if path.exists():
            path.rename(parent / f"partial-{i}-{time.time_ns()}")
        path.mkdir()
        barrier = threading.Barrier(n)
        salt = uuid.uuid4().hex

        def job(slot):
            case = mod.build_session(seed=slot + 1, target_tokens=1000)
            barrier.wait()
            return session(
                case,
                ticket,
                slot,
                ARMS[arm][0],
                False,
                salt,
                path,
                time.time(),
                histories[slot],
                request_options=options(arm),
            )

        with concurrent.futures.ThreadPoolExecutor(n) as pool:
            list(pool.map(job, range(i, i + n)))
        requests = [
            json.loads(line)
            for line in (path / "requests.jsonl").read_text().splitlines()
        ]
        if any(r["status"] not in ("stop", "length", "tool_calls") for r in requests):
            raise RuntimeError(f"Transport failure in {path}")
        (path / "done").touch()


def main():
    if os.environ.get("EVAL_PORT") != "8142":
        raise RuntimeError("Run under the exclusive GPU supervisor")
    verify()
    cases = [
        json.loads(line)
        for line in (ROOT / "czech-comparison/scenarios/czech-client.jsonl")
        .read_text()
        .splitlines()
    ]
    history_file = (
        ROOT / "reasoning-comparison/runs/35b-awq-thinking/t1536-n5-r1/inputs.json"
    )
    histories = json.loads(history_file.read_text())["histories"]
    if len(cases) != 20 or len(histories) != 5:
        raise ValueError("Incomplete matched inputs")
    save(
        OUT / "design.json",
        {
            "arms": ARMS,
            "probe_cases": sorted(PROBE_CASES),
            "sessions": [1, 5],
            "case_ids": [c["id"] for c in cases],
        },
    )
    for n in (1, 5):
        # Repeat all three practical arms so five-user selection can use blind grades.
        for arm in ARMS if n == 1 else ("moderate", "short", "off"):
            selected = [
                c for c in cases if arm != "capability" or c["id"] in PROBE_CASES
            ]
            print(n, arm, "customer", flush=True)
            clients(arm, selected, n)
            print(n, arm, "agents", flush=True)
            agents(arm, n, histories, 1 if arm == "capability" else 5)
    (OUT / "complete").touch()


if __name__ == "__main__":
    main()
