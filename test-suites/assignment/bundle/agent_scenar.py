#!/usr/bin/env python3
"""Generátor scénáře agentního profilu (syntetické logy s ukrytým údajem).

Scénář má `steps` kroků. V krocích 1 až steps-1 generátor vloží výstup nástroje get_logs
(syntetický log). V kroku 2 je v logu právě jeden řádek s kódem chyby E-xxxx. V posledním
kroku se model ptá na tento kód. Společný úvod (system prompt a popis nástroje) je shodný
pro všechny relace, obsah logů je unikátní podle seedu relace.

Skript lze použít jako knihovnu (build_session) nebo spustit pro náhled:
    python agent_scenar.py --seed 1 --steps 6 --target-tokens 16000
Přibližný počet tokenů se odhaduje z počtu znaků (chars_per_token); skutečný počet
uvádí API v poli usage.prompt_tokens.
"""
import argparse
import json
import random

SYSTEM = ("Jsi provozní asistent. Odpovídej česky a stručně. Dostáváš výstupy nástroje get_logs "
          "s provozními logy a po každém výstupu stručně popíšeš, co jsi pozoroval. "
          "Na dotaz po posledním výstupu odpovídej přesně podle zadání.")

TOOLS = [{
    "type": "function",
    "function": {
        "name": "get_logs",
        "description": "Vrátí úsek provozních logů pro zadanou službu a časové okno.",
        "parameters": {
            "type": "object",
            "properties": {
                "service": {"type": "string", "description": "Název služby."},
                "minutes": {"type": "integer", "description": "Délka okna v minutách."},
            },
            "required": ["service"],
        },
    },
}]

_SVC = ["ingest", "billing", "gateway", "scheduler", "auth", "storage", "indexer", "notifier"]
_INFO = ["batch {n} processed in {ms} ms", "heartbeat ok queue={q}", "connection pool size={q}",
         "request completed status=200 duration={ms}ms", "cache refreshed entries={n}",
         "checkpoint written seq={n}"]
_WARN = ["slow response duration={ms}ms threshold=500ms", "retry attempt={q} for upstream",
         "queue depth high depth={n}", "disk usage at {q} percent"]


def _line(rng, i):
    ts = "2026-11-%02dT%02d:%02d:%02dZ" % (rng.randint(1, 28), rng.randint(0, 23), rng.randint(0, 59), rng.randint(0, 59))
    host = "host-%02d" % rng.randint(1, 40)
    svc = rng.choice(_SVC)
    if rng.random() < 0.85:
        lvl, tpl = "INFO", rng.choice(_INFO)
    else:
        lvl, tpl = "WARN", rng.choice(_WARN)
    msg = tpl.format(n=rng.randint(1000, 99999), ms=rng.randint(5, 900), q=rng.randint(1, 60))
    return "%s %s svc=%s level=%s msg=\"%s\"" % (ts, host, svc, lvl, msg)


def gen_log(rng, chars, plant=None):
    lines, size = [], 0
    while size < chars:
        l = _line(rng, len(lines))
        lines.append(l)
        size += len(l) + 1
    if plant:
        ts = "2026-11-%02dT%02d:%02d:%02dZ" % (rng.randint(1, 28), rng.randint(0, 23), rng.randint(0, 59), rng.randint(0, 59))
        lines.insert(rng.randint(len(lines) // 4, 3 * len(lines) // 4),
                     "%s host-%02d svc=billing level=ERROR code=%s msg=\"transaction rollback\"" % (ts, rng.randint(1, 40), plant))
    return "\n".join(lines)


def build_session(seed, steps=6, target_tokens=16000, chars_per_token=3.0, unique_prefix=False):
    rng = random.Random(seed)
    code = "E-%04d" % rng.randint(1000, 9999)
    plant_step = 2
    n_chunks = steps - 1
    chunk_chars = int(target_tokens * chars_per_token / n_chunks)
    user_steps = []
    for k in range(1, steps):
        text = gen_log(rng, chunk_chars, plant=code if k == plant_step else None)
        user_steps.append("Výstup nástroje get_logs (krok %d z %d):\n%s\n\nNapiš nejvýše dvě věty s pozorováním." % (k, n_chunks, text))
    system = SYSTEM + "\n\nPopis nástroje (JSON):\n" + json.dumps(TOOLS, ensure_ascii=False)
    if unique_prefix:
        system = "[relace %d] %s" % (seed, system)
    return {
        "seed": seed,
        "system": system,
        "tools": TOOLS,
        "user_steps": user_steps,
        "final_question": "Jaký kód chyby ve tvaru E-xxxx byl uveden v logu v kroku %d? Odpověz pouze kódem." % plant_step,
        "expected": code,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--steps", type=int, default=6)
    ap.add_argument("--target-tokens", type=int, default=16000)
    a = ap.parse_args()
    s = build_session(a.seed, a.steps, a.target_tokens)
    total = len(s["system"]) + sum(len(x) for x in s["user_steps"])
    print(json.dumps({"seed": s["seed"], "kroku": len(s["user_steps"]) + 1, "znaku_celkem": total,
                      "odhad_tokenu": int(total / 3.0), "ocekavany_kod": s["expected"]}, ensure_ascii=False, indent=1))
