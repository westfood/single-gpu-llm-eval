import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from load import complete
from reasoning_budget import ARMS, options
from reasoning_budget_report import blind


class ReasoningBudgetTest(unittest.TestCase):
    def test_request_limits_are_independent(self):
        for arm in ("off", "short", "moderate"):
            self.assertEqual(ARMS[arm][0], 2048)
        self.assertNotIn("thinking_token_budget", options("capability"))
        self.assertEqual(options("short")["thinking_token_budget"], 256)
        self.assertEqual(options("moderate")["thinking_token_budget"], 1024)
        self.assertFalse(options("off")["chat_template_kwargs"]["enable_thinking"])

    def test_blind_packet_grades_identical_replies_once(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cases = root / "cases.jsonl"
            cases.write_text('{"id":"01","prompt":"Ahoj"}')
            for name in ("off", "short"):
                src = root / "users-1" / name
                src.mkdir(parents=True)
                (src / "clients.json").write_text('[{"id":"01","reply":"Ahoj!"}]')
            packet = root / "packet.json"
            blind(root, cases, packet)
            replies = json.loads(packet.read_text())["cases"][0]["replies"]
            self.assertEqual(len(replies), 1)
            self.assertEqual(set(replies[0]), {"id","reply"})

    def test_visible_token_in_same_chunk_as_reasoning_end(self):
        def event(ids, delta, finish=None):
            data = {"choices": [{"token_ids": ids, "delta": delta, "finish_reason": finish}]}
            return b"data: " + json.dumps(data).encode() + b"\n"
        stream = (event([21, 22], {"reasoning": "fixture"}) +
                  event([23, 99, 24], {"content": "OK"}, "stop") + b"data: [DONE]\n")
        with patch.dict(os.environ, {"EVAL_THINKING_END_TOKEN_ID": "99"}), \
                patch("load.OPENER.open", return_value=io.BytesIO(stream)):
            stats, reply = complete(options("short"), 0, 1)
        self.assertEqual(reply["content"], "OK")
        self.assertEqual(stats["reasoning_tokens"], 3)
        self.assertEqual(stats["streamed_token_ids"], 5)
        self.assertFalse(stats["reasoning_block_open_at_finish"])
