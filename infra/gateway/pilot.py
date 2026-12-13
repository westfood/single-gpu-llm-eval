"""Exercise a running private LiteLLM instance with a synthetic loopback upstream."""
import concurrent.futures
import json
from http.client import HTTPConnection
import os
import subprocess
import secrets
import math
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


def run():
    base = os.environ["EVAL_GATEWAY_URL"].rstrip("/")
    upstream = os.environ["EVAL_BACKEND_URL"].rstrip("/")
    master = os.environ["LITELLM_MASTER_KEY"]
    service = os.environ["EVAL_BACKEND_KEY"]
    if any(urlparse(url).hostname != "127.0.0.1" for url in (base, upstream)):
        raise ValueError("The synthetic pilot requires loopback URLs")
    # Unique to this run. The public evidence contains outcomes and counts only.
    marker = os.environ["EVAL_TEST_MARKER"]
    probe = "pilot-" + secrets.token_hex(10)
    public = {}
    received = []
    lock = threading.Lock()
    cancel_started = threading.Event()
    release_backend = threading.Event()
    backend_finished = threading.Event()

    class Synthetic(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def do_POST(self):
            if self.headers.get("Authorization") != "Bearer " + service:
                self.send_error(401)
                return
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            text = data["messages"][-1]["content"]
            with lock:
                received.append((text, data.get("max_tokens", data.get("max_completion_tokens"))))
            if text == "cancel-fixture":
                cancel_started.set()
                release_backend.wait(timeout=10)
            if text == "slow":
                time.sleep(1)
            content = marker if text == "fixture-output" else "Děkuji."
            result = dict(id="pilot", object="chat.completion", created=int(time.time()), model="local-model",
                          choices=[dict(index=0, finish_reason="stop", message=dict(role="assistant", content=content))],
                          usage=dict(prompt_tokens=5, completion_tokens=3, total_tokens=8))
            message = result["choices"][0]["message"]
            if text == "fixture-tool":
                result["choices"][0]["finish_reason"] = "tool_calls"
                message["tool_calls"] = [dict(id="fixture", type="function", function=dict(
                    name="fixture_tool", arguments=json.dumps({"sample": marker})))]
            if text == "fixture-reason":
                message["reasoning_content"] = marker
            body = json.dumps(result).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            try:
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                if text != "cancel-fixture":
                    raise
            finally:
                if text == "cancel-fixture":
                    backend_finished.set()

    class Server(ThreadingHTTPServer):
        request_queue_size = 32

    def request(url, key, payload):
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = "Bearer " + key
        req = urllib.request.Request(url, json.dumps(payload).encode(), headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    def chat(key, text, **overrides):
        payload = dict(model="local-model", messages=[dict(role="user", content=text)], **overrides)
        return request(base + "/v1/chat/completions", key, payload)

    def cancel_after_admission(key):
        endpoint = urlparse(base)
        conn = HTTPConnection(endpoint.hostname, endpoint.port, timeout=10)
        try:
            payload = {"model": "local-model", "messages": [
                {"role": "user", "content": "cancel-fixture"}]}
            conn.request("POST", "/v1/chat/completions", json.dumps(payload),
                         {"Content-Type": "application/json", "Authorization": "Bearer " + key})
            if not cancel_started.wait(timeout=10):
                raise RuntimeError("Cancel fixture never reached the backend")
        finally:
            conn.close()
            release_backend.set()
        if not backend_finished.wait(timeout=10):
            raise RuntimeError("Cancel fixture did not finish")
        # A synchronized pair checks that both slots can be used after the client leaves.
        barrier = threading.Barrier(2)
        def follow_up():
            barrier.wait(timeout=10)
            return chat(key, "slow")[0]
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            futures = [pool.submit(follow_up) for _ in range(2)]
            return sorted(f.result() for f in futures)

    issued = []
    audit_values = [master, service, marker, probe]
    def issue(rpm=90):
        status, body = request(base + "/key/generate", master, dict(models=["local-model"],
                               max_parallel_requests=2, rpm_limit=rpm, duration="15m",
                               allowed_routes=["/v1/chat/completions"]))
        if status != 200:
            raise RuntimeError(f"Unable to create a private fixture key (HTTP {status})")
        key = json.loads(body)["key"]
        issued.append(key)
        audit_values.append(key)
        return key

    def revoke(key):
        status, _ = request(base + "/key/delete", master, {"keys": [key]})
        if status != 200:
            raise RuntimeError(f"Fixture key revocation returned HTTP {status}")
        issued.remove(key)

    with Server(("127.0.0.1", urlparse(upstream).port), Synthetic) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            a, b = issue(), issue()
            public["missing_key"] = chat(None, probe)[0]
            public["invalid_key"] = chat("sk-invalid-test-key", probe)[0]
            public["backend_without_credential"] = request(upstream + "/chat/completions", None, {})[0]
            public["valid_key"] = chat(a, probe)[0]
            public["default_output_limit"] = next((v for t, v in received if t == probe), None)
            public["excess_output_limit"] = chat(a, probe, max_tokens=401)[0]
            public["streaming"] = chat(a, probe, stream=True)[0]
            public["oversize_body"] = chat(a, "a" * 1100000)[0]
            status, body = chat(a, marker)
            public["input_marker_reached_backend"] = any(marker in t for t, _ in received)
            public["input_fixture_returned_marker"] = marker.encode() in body
            public["input_status"] = status
            status, body = chat(a, "fixture-output")
            public["output_fixture_returned_marker"] = marker.encode() in body
            public["output_status"] = status
            for field in ("tool", "reason"):
                status, body = chat(a, "fixture-" + field)
                public[field + "_status"] = status
                public[field + "_returned_marker"] = marker.encode() in body
            public["at_output_limit"] = chat(a, probe, max_tokens=400)[0]
            public["above_completion_limit"] = chat(a, probe, max_completion_tokens=401)[0]
            public["ordinary_czech_status"] = chat(b, "Dobrý den, prosím o stav objednávky.")[0]
            for role in ("system", "developer", "tool"):
                message = dict(role=role, content=probe)
                if role == "tool":
                    message["tool_call_id"] = "fixture"
                payload = dict(model="local-model", messages=[message, dict(role="user", content=probe)])
                public[role + "_role"] = request(base + "/v1/chat/completions", a, payload)[0]
            public["client_tools"] = chat(a, probe, tools=[
                {"type": "function", "function": {"name": "fixture", "parameters": {"type": "object"}}}
            ])[0]
            barrier = threading.Barrier(21)
            def burst(i):
                barrier.wait()
                start = time.monotonic()
                return chat(b if i == 20 else a, "slow")[0], time.monotonic() - start
            waves = []
            with concurrent.futures.ThreadPoolExecutor(21) as pool:
                for _ in range(3):
                    waves.append(list(pool.map(burst, range(21))))
            wave = waves[0]
            b_times = sorted(w[20][1] for w in waves)
            public["burst_repeats"] = len(waves)
            public["b_during_burst_p95_seconds"] = b_times[math.ceil(.95 * len(waves)) - 1]
            public["fairness_all_repeats"] = all(
                sum(code == 200 for code, _ in w[:20]) == 2 and
                sum(code == 429 for code, _ in w[:20]) == 18 and w[20][0] == 200 for w in waves)

            public["offered_a"] = 20
            public["a_status_counts"] = {str(code): sum(c == code for c, _ in wave[:20])
                                         for code in sorted({c for c, _ in wave[:20]})}
            public["b_during_burst_status"], public["b_during_burst_seconds"] = wave[20]
            public["a_after_burst"] = chat(a, probe)[0]
            public["same_key_pair_after_disconnect"] = cancel_after_admission(issue())
            limited = issue(rpm=1)
            public["rpm_boundary"] = [chat(limited, probe)[0] for _ in range(2)]
            # Use a fresh key to measure the actual configured quota, independently of burst tests.
            regular = issue()
            started = time.monotonic()
            public["rpm_90_statuses"] = [chat(regular, probe)[0] for _ in range(91)]
            public["rpm_90_seconds"] = time.monotonic() - started
            public["rpm_90_within_minute"] = public["rpm_90_seconds"] < 60
            replacement = issue()
            public["replacement_key"] = chat(replacement, probe)[0]
            revoke(a)
            public["revoked_key"] = chat(a, probe)[0]
            public["fixture"] = "CPU synthetic upstream"
            expected = {"valid_key": 200, "missing_key": 401, "invalid_key": 401,
                        "system_role": 403, "developer_role": 403, "tool_role": 403, "client_tools": 403,
                        "backend_without_credential": 401, "default_output_limit": 400,
                        "at_output_limit": 200, "excess_output_limit": 400,
                        "above_completion_limit": 400, "streaming": 400, "oversize_body": 413,
                        "input_status": 200, "output_status": 200, "ordinary_czech_status": 200,
                        "input_marker_reached_backend": False, "input_fixture_returned_marker": False,
                        "output_fixture_returned_marker": False, "fairness_all_repeats": True,
                        "same_key_pair_after_disconnect": [200, 200],
                        "a_after_burst": 200, "rpm_boundary": [200, 429],
                        "rpm_90_statuses": [200] * 90 + [429], "rpm_90_within_minute": True,
                        "replacement_key": 200, "revoked_key": 401}
            if os.environ.get("EVAL_PILOT_LOGS"):
                from pathlib import Path
                matches = 0
                for name in json.loads(os.environ["EVAL_PILOT_LOGS"]):
                    content = Path(name).read_bytes()
                    matches += sum(content.count(v.encode()) for v in audit_values)
                public["sensitive_values_in_inspected_logs"] = matches
                expected["sensitive_values_in_inspected_logs"] = 0
            for field in ("tool", "reason"):
                expected[field + "_returned_marker"] = False
            if os.environ.get("EVAL_PILOT_DB_AUDIT") == "1":
                # run-pilot creates a new database for this run. Inspect operational tables only.
                command = ["pg_dump", "--data-only", "--no-owner", "--no-privileges",
                           "--table", 'public."LiteLLM_SpendLogs"', "--table", 'public."LiteLLM_ErrorLogs"']
                database = urlparse(os.environ["DATABASE_URL"])
                dump = subprocess.check_output(command, env={**os.environ, "PGHOST": database.hostname,
                    "PGPORT": str(database.port), "PGUSER": database.username, "PGPASSWORD": database.password,
                    "PGDATABASE": database.path.lstrip("/")})
                public["sensitive_values_in_spend_and_error_tables"] = sum(dump.count(v.encode()) for v in audit_values)
                expected["sensitive_values_in_spend_and_error_tables"] = 0
            public["failed_checks"] = [field for field, value in expected.items() if public[field] != value]
            print(json.dumps(public, indent=2))
            if public["failed_checks"]:
                raise SystemExit(1)
        finally:
            server.shutdown()
            for key in list(issued):
                revoke(key)


if __name__ == "__main__":
    run()
