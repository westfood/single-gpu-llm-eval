"""Measure buffered completion latency directly and through the authenticated proxy."""
import argparse
import hashlib
import json
import math
import os
import statistics
import time
import urllib.request
from urllib.parse import urlparse


def run(cases):
    endpoints = {}
    for route, base, key in (("direct", "EVAL_BACKEND_URL", "EVAL_BACKEND_KEY"),
                              ("gateway", "EVAL_GATEWAY_URL", "EVAL_USER_KEY")):
        url = os.environ[base]
        if urlparse(url).hostname != "127.0.0.1":
            raise ValueError(f"{base} must use a loopback address")
        endpoints[route] = (url.rstrip("/") + ("/chat/completions" if route == "direct" else "/v1/chat/completions"),
                            os.environ[key])
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    records = []
    for i, case in enumerate(cases):
        # Balance second-call cache advantage across routes.
        order = ("direct", "gateway") if i % 2 == 0 else ("gateway", "direct")
        for route in order:
            url, key = endpoints[route]
            payload = dict(model="local-model", messages=[{"role": "user", "content": case["prompt"]}],
                           temperature=0, seed=42, max_tokens=400, stream=False)
            req = urllib.request.Request(url, json.dumps(payload).encode(),
                        {"Content-Type": "application/json", "Authorization": "Bearer " + key})
            start = time.monotonic()
            with opener.open(req, timeout=300) as response:
                body = json.load(response)
            seconds = time.monotonic() - start
            choice = body["choices"][0]
            text = choice["message"].get("content") or ""
            records.append(dict(case=case["id"], route=route, order=order.index(route), elapsed_s=seconds,
                                reply_sha256=hashlib.sha256(text.encode()).hexdigest(),
                                visible=bool(text), finish_reason=choice["finish_reason"], usage=body["usage"]))
    deltas = []
    for i in range(0, len(records), 2):
        pair = {r["route"]: r for r in records[i:i+2]}
        deltas.append(pair["gateway"]["elapsed_s"] - pair["direct"]["elapsed_s"])
    return dict(measurement="buffered completion at one active user", pairs=len(deltas),
                median_paired_delta_s=statistics.median(deltas),
                p95_paired_delta_s=sorted(deltas)[math.ceil(.95 * len(deltas)) - 1], requests=records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=argparse.FileType("r"))
    args = parser.parse_args()
    cases = [json.loads(line) for line in args.cases if line.strip()]
    if not cases:
        parser.error("Provide at least one matched Czech prompt")
    print(json.dumps(run(cases), indent=2))
