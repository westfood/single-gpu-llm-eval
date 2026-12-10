"""Measure buffered completion latency directly and through the authenticated proxy."""
import argparse
from contextlib import contextmanager, nullcontext
import hashlib
import json
import math
import os
import statistics
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse


OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


@contextmanager
def private_key():
    base = os.environ["EVAL_GATEWAY_URL"].rstrip("/")
    if urlparse(base).hostname != "127.0.0.1":
        raise ValueError("Issue test keys only on the private loopback gateway")

    def administer(path, body):
        req = urllib.request.Request(base + path, json.dumps(body).encode(), {
            "Content-Type": "application/json", "Authorization": "Bearer " + os.environ["LITELLM_MASTER_KEY"]})
        with OPENER.open(req, timeout=30) as response:
            return json.load(response)

    key = administer("/key/generate", dict(models=["local-model"], max_parallel_requests=2,
                     rpm_limit=90, duration="30m", allowed_routes=["/v1/chat/completions"]))["key"]
    try:
        yield key
    finally:
        administer("/key/delete", {"keys": [key]})


def run(cases, user_key):
    endpoints = {}
    for route, base, key in (("direct", "EVAL_BACKEND_URL", os.environ["EVAL_BACKEND_KEY"]),
                              ("gateway", "EVAL_GATEWAY_URL", user_key)):
        url = os.environ[base]
        if urlparse(url).hostname != "127.0.0.1":
            raise ValueError(f"{base} must use a loopback address")
        endpoints[route] = (url.rstrip("/") + ("/chat/completions" if route == "direct" else "/v1/chat/completions"),
                            key)
    probe = dict(model="local-model", messages=[{"role": "user", "content": "Ahoj"}], max_tokens=1)
    for route, (url, _) in endpoints.items():
        req = urllib.request.Request(url, json.dumps(probe).encode(), {"Content-Type": "application/json"})
        try:
            with OPENER.open(req, timeout=15):
                pass
        except urllib.error.HTTPError as error:
            if error.code == 401:
                continue
            raise RuntimeError(f"{route} missing-credential test returned {error.code}") from error
        raise RuntimeError(f"{route} accepted an unauthenticated request")
    records = []
    # Warm both HTTP/provider paths with a separate prompt before timing the case pairs.
    warmup = {"id": None, "prompt": "Odpovězte jediným slovem: ano."}
    for i, case in enumerate([warmup, *cases], start=-1):
        # Balance second-call cache advantage across routes.
        order = ("direct", "gateway") if i % 2 == 0 else ("gateway", "direct")
        for route in order:
            url, key = endpoints[route]
            payload = dict(model="local-model", messages=[{"role": "user", "content": case["prompt"]}],
                           temperature=0, seed=42, max_tokens=400, stream=False)
            req = urllib.request.Request(url, json.dumps(payload).encode(),
                        {"Content-Type": "application/json", "Authorization": "Bearer " + key})
            start = time.monotonic()
            with OPENER.open(req, timeout=300) as response:
                body = json.load(response)
            seconds = time.monotonic() - start
            choice = body["choices"][0]
            text = choice["message"].get("content") or ""
            if i < 0:
                continue
            records.append(dict(case=case["id"], route=route, order=order.index(route), elapsed_s=seconds,
                                reply_sha256=hashlib.sha256(text.encode()).hexdigest(),
                                visible=bool(text), finish_reason=choice["finish_reason"], usage=body["usage"]))
    deltas = []
    for i in range(0, len(records), 2):
        pair = {r["route"]: r for r in records[i:i+2]}
        deltas.append(pair["gateway"]["elapsed_s"] - pair["direct"]["elapsed_s"])
    return dict(measurement="buffered completion at one active user", pairs=len(deltas),
                missing_credential_status={"direct": 401, "gateway": 401},
                identical_reply_pairs=sum(a["reply_sha256"] == b["reply_sha256"] for a, b in zip(records[::2], records[1::2])),
                median_paired_delta_s=statistics.median(deltas),
                p95_paired_delta_s=sorted(deltas)[math.ceil(.95 * len(deltas)) - 1], requests=records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=argparse.FileType("r"))
    parser.add_argument("--issue-key", action="store_true", help="Create and revoke one private virtual key")
    args = parser.parse_args()
    cases = [json.loads(line) for line in args.cases if line.strip()]
    if not cases:
        parser.error("Provide at least one matched Czech prompt")
    with private_key() if args.issue_key else nullcontext(os.environ["EVAL_USER_KEY"]) as key:
        print(json.dumps(run(cases, key), indent=2))
