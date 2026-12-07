"""Measure per-user context tiers with cold, independent, synchronized requests."""

import argparse
import fcntl
import hashlib
import json
import random
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from capacity import MAX_TTFT_SECONDS, MIN_USER_TPS
from load import complete, summarize

TIERS = (1024, 2048, 4096, 8192, 16384, 24576, 32768)
SITES = ("Brno", "Praha", "Olomouc", "Tábor", "Zlín", "Plzeň")
EVENTS = ("kontrola linky", "výměna zdroje", "test spojení", "kontrola chlazení")


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(path)


def prompt(tokenizer, budget, nonce, depth):
    rng = random.Random(nonce)
    key = f"REF-{rng.randrange(10**8):08d}"
    prefix = f"Spis {nonce}. Projděte následující servisní deník.\n"
    marker = f"\nSCHVÁLENÍ: jediný platný schvalovací kód je {key}.\n"
    end = (
        "\nUveďte schvalovací kód z deníku. Poté popište v šesti celých větách, "
        "jak ověřit stabilitu připojení po opravě."
    )

    def messages(content):
        return [{"role": "user", "content": content}]

    def count(content):
        return len(
            tokenizer.apply_chat_template(
                messages(content), tokenize=True, add_generation_prompt=True
            )
        )

    # Tokenize varied distractors in bulk. Recount the final rendered chat to handle
    # subword boundaries and any system text inserted by the tokenizer template.
    lines = [
        f"{i}. {rng.choice(SITES)}, uzel {rng.randrange(800)}: {rng.choice(EVENTS)}.\n"
        for i in range(budget // 8)
    ]
    ids = tokenizer.encode("".join(lines), add_special_tokens=False)
    take = budget - count(prefix + marker + end) - 8
    for _ in range(10):
        split = int(take * depth)
        content = (
            prefix
            + tokenizer.decode(ids[:split])
            + marker
            + tokenizer.decode(ids[split:take])
        )
        gap = budget - count(content + end)
        if 0 <= gap <= 32:
            for padding in (gap, gap + 1, max(0, gap - 1), gap + 2):
                full = content + " x" * padding + end
                if count(full) == budget:
                    return messages(full), key
        take += gap - 4
    raise ValueError(f"Could not construct an exact {budget}-token prompt")


def measure(tokenizer, tier, users, rep, reserve):
    batch = []
    barrier = Barrier(users)
    for slot in range(users):
        nonce = uuid.uuid4().hex
        depth = (0.15, 0.50, 0.85)[(slot + rep - 1) % 3]
        messages, key = prompt(tokenizer, tier - reserve, nonce, depth)
        batch.append((slot, nonce, depth, messages, key))

    def request(item):
        slot, nonce, depth, messages, key = item
        payload = {
            "messages": messages,
            "temperature": 0,
            "seed": 42,
            "max_tokens": reserve,
        }
        barrier.wait()
        row, answer = complete(payload, slot, 1)
        matches = re.findall(
            r"(?<![A-Za-z0-9])REF-[0-9]{8}(?![0-9])", answer["content"]
        )
        row.update(
            nonce=nonce,
            marker_depth=depth,
            expected=key,
            retrieved=matches,
            recall=bool(matches) and set(matches) == {key},
        )
        return row

    with ThreadPoolExecutor(max_workers=users) as pool:
        return list(pool.map(request, batch))


def verdict(rows, users, tier, cfg):
    rows = [
        dict(r, recall=bool(r["retrieved"]) and set(r["retrieved"]) == {r["expected"]})
        for r in rows
    ]
    summary = summarize(rows)
    rates = summary["session_decode_tps"]
    prompt_budget = tier - cfg["reply_reserve"]
    complete_batch = len(rows) == users and {r["session"] for r in rows} == set(
        range(users)
    )
    counts_ok = all(
        r["prompt_tokens"] == prompt_budget
        and r["output_tokens"] is not None
        and 0 < r["output_tokens"] <= cfg["reply_reserve"]
        for r in rows
    )
    checks = {
        "complete_batch": complete_batch,
        "token_counts": counts_ok,
        "completed": all(r["status"] in ("stop", "length") for r in rows),
        "recall": all(r["recall"] for r in rows),
        "ttft": summary["ttft_p95"] is not None
        and summary["ttft_p95"] <= cfg["max_ttft_s"],
        "decode": len(rates) == users and min(rates.values()) >= cfg["min_user_tps"],
    }
    service_pass = all(ok for check, ok in checks.items() if check != "recall")
    return {
        "passed": all(checks.values()),
        "service_pass": service_pass,
        "arrival_span_s": max(r["start"] for r in rows) - min(r["start"] for r in rows),
        "checks": checks,
        "ttft_p95": summary["ttft_p95"],
        "slowest_tps": min(rates.values(), default=None),
        "recalled": summary["recall_pass"],
        "capped": summary["statuses"].get("length", 0),
        "actual_reply_tokens": [r["output_tokens"] for r in rows],
    }


def report(out):
    cfg = json.loads((out / "config.json").read_text())
    levels = {}
    for users in cfg["users"]:
        contiguous = True
        highest = None
        highest_verified = None
        service_window = None
        service_contiguous = True
        tiers = {}
        for tier in cfg["tiers"]:
            reps = []
            for n in range(1, cfg["repetitions"] + 1):
                file = out / f"u{users}-t{tier}-r{n}.json"
                if file.exists():
                    reps.append(verdict(json.loads(file.read_text()), users, tier, cfg))
            status = "untested"
            if reps:
                if len(reps) == cfg["repetitions"]:
                    status = "pass" if all(r["passed"] for r in reps) else "fail"
                else:
                    status = "incomplete"
            contiguous = contiguous and status == "pass"
            if contiguous:
                highest = tier
            if status == "pass":
                highest_verified = tier
            timed = len(reps) == cfg["repetitions"] and all(
                r["service_pass"] for r in reps
            )
            service_contiguous = service_contiguous and timed
            if service_contiguous:
                service_window = tier
            tiers[tier] = {"status": status, "repetitions": reps}
        levels[users] = {
            "tested_window": highest,
            "highest_individually_verified_window": highest_verified,
            "timing_window": service_window,
            "usable_input_tokens": highest - cfg["reply_reserve"] if highest else None,
            "reply_reserve": cfg["reply_reserve"],
            "tiers": tiers,
        }
    result = {"configuration": cfg, "levels": levels}
    write(out / "context-capacity.json", result)
    markdown(out, result)
    return result


def markdown(out, result):
    cfg = result["configuration"]
    reserve = cfg["reply_reserve"]
    lines = [
        f"# Context capacity for {cfg['deployment']}",
        "",
        (
            f"Configured window {cfg['model_window']:,} tokens. Each request reserves {reserve:,} tokens for its reply. "
            "Input includes the chat template, system text and history."
        ),
        "",
        "| Simultaneous users | Input through consecutive passing tiers | Reply allowance | Highest individually passing input budget | Input through timing-passing tiers |",
        "| ---: | ---: | ---: | ---: | ---: |",
    ]

    def fmt(x):
        return f"{x:,}" if x is not None else "—"

    for users, level in result["levels"].items():
        timing = level["timing_window"]
        individual = level["highest_individually_verified_window"]
        lines.append(
            f"| {users} | {fmt(level['usable_input_tokens'])} | {reserve:,} | "
            f"{fmt(individual - reserve if individual else None)} | {fmt(timing - reserve if timing else None)} |"
        )
    lines += [
        "",
        (
            "A dash means no qualifying tested tier. The conservative input budget requires every tested tier "
            "from the smallest through the reported window to pass. Timing-only figures omit the retrieval check."
        ),
        "",
        "| Users | Window | Input budget | Repetitions | Worst run p95 (s) | Slowest user (tok/s) | Correct recalls | Outputs at cap | Result | Failed checks |",
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for users, level in result["levels"].items():
        for tier, item in level["tiers"].items():
            reps = item["repetitions"]
            if not reps:
                lines.append(
                    f"| {users} | {tier:,} | {tier - reserve:,} | 0/{cfg['repetitions']} | — | — | — | — | untested | — |"
                )
                continue
            delays = [r["ttft_p95"] for r in reps if r["ttft_p95"] is not None]
            rates = [r["slowest_tps"] for r in reps if r["slowest_tps"] is not None]
            failures = sorted(
                {k for r in reps for k, ok in r["checks"].items() if not ok}
            )
            latency = f"{max(delays):.3f}" if delays else "—"
            speed = f"{min(rates):.2f}" if rates else "—"
            lines.append(
                f"| {users} | {tier:,} | {tier - reserve:,} | {len(reps)}/{cfg['repetitions']} | "
                f"{latency} | {speed} | {sum(r['recalled'] for r in reps)}/{users * len(reps)} | "
                f"{sum(r['capped'] for r in reps)} | {item['status']} | {', '.join(failures) or 'none'} |"
            )
    lines += [
        "",
        (
            "Each repetition sends one fresh independent prompt per user in a synchronized burst. "
            "The p95 is calculated within each repetition. Rates exclude the first output event. "
            "After the first tier with a timing, transfer or token-count failure, higher tiers are untested. "
            "Retrieval failures remain visible even when timing passes. The reply allowance is a maximum. "
            "Raw records include the actual generated token count for each user."
        ),
        "",
    ]
    path = out / "context-capacity.md"
    tmp = path.with_suffix(".md.tmp")
    tmp.write_text("\n".join(lines))
    tmp.replace(path)


def run(args):
    from load import MODEL, OPENER, URL
    from transformers import AutoTokenizer

    if (
        args.repetitions < 1
        or any(n < 1 for n in args.users)
        or args.reply_reserve < 1
        or sorted(set(args.tiers)) != args.tiers
        or min(args.tiers) - args.reply_reserve < 128
        or max(args.tiers) > args.model_window
        or len(set(args.users)) != len(args.users)
    ):
        raise ValueError(
            "Check repetitions, concurrency, ordered tiers and the reply reserve"
        )
    tokenizer = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
    with OPENER.open(URL + "/v1/models", timeout=10) as response:
        model = next(m for m in json.load(response)["data"] if m["id"] == MODEL)
    if (
        model.get("max_model_len") is not None
        and model["max_model_len"] != args.model_window
    ):
        raise ValueError("Supplied window differs from the serving endpoint")
    cfg = {
        "deployment": args.deployment,
        "model_window": args.model_window,
        "tiers": args.tiers,
        "users": args.users,
        "reply_reserve": args.reply_reserve,
        "repetitions": args.repetitions,
        "max_ttft_s": MAX_TTFT_SECONDS,
        "min_user_tps": MIN_USER_TPS,
        "tokenizer_sha256": hashlib.sha256(
            (args.tokenizer / "tokenizer.json").read_bytes()
        ).hexdigest(),
        "template_sha256": hashlib.sha256(tokenizer.chat_template.encode()).hexdigest(),
        "workload": "independent cold Czech service logs, simultaneous arrivals, retrieval and explanation",
    }
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    path = out / "config.json"
    if path.exists() and json.loads(path.read_text()) != cfg:
        raise ValueError("Choose a fresh output directory for changed settings")
    write(path, cfg)
    warm, _ = complete(
        {
            "messages": [{"role": "user", "content": "Odpověz ano."}],
            "temperature": 0,
            "max_tokens": 12,
        },
        0,
        0,
    )
    warm_tokens = len(
        tokenizer.apply_chat_template(
            [{"role": "user", "content": "Odpověz ano."}],
            tokenize=True,
            add_generation_prompt=True,
        )
    )
    if warm["prompt_tokens"] != warm_tokens:
        raise RuntimeError(
            f"Chat tokenizer expected {warm_tokens} warm-up input tokens, endpoint reported {warm['prompt_tokens']}"
        )
    if not warm["output_tokens"]:
        raise RuntimeError(f"Streaming warm-up failed: {warm['status']}")
    for users in args.users:
        for tier in args.tiers:
            service_passed = True
            for n in range(1, args.repetitions + 1):
                file = out / f"u{users}-t{tier}-r{n}.json"
                if not file.exists():
                    rows = measure(tokenizer, tier, users, n, args.reply_reserve)
                    write(file, rows)
                result = verdict(json.loads(file.read_text()), users, tier, cfg)
                service_passed = service_passed and result["service_pass"]
                print(users, tier, n, result["checks"], flush=True)
            report(out)
            if not service_passed:
                break


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    subs = cli.add_subparsers(dest="action", required=True)
    probe = subs.add_parser("run")
    probe.add_argument("--out", type=Path, required=True)
    probe.add_argument("--deployment", required=True)
    probe.add_argument("--tokenizer", type=Path, required=True)
    probe.add_argument("--model-window", type=int, required=True)
    probe.add_argument("--reply-reserve", type=int, default=400)
    probe.add_argument("--repetitions", type=int, default=3)
    probe.add_argument("--tiers", nargs="+", type=int, default=list(TIERS))
    probe.add_argument("--users", nargs="+", type=int, default=[1, 5, 10, 20])
    replay = subs.add_parser("report")
    replay.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.action == "run":
        args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / ".context-capacity.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "run":
            run(args)
        else:
            report(args.out)
            print(args.out / "context-capacity.md")
