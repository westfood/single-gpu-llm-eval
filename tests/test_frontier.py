"""Regression checks for paired trials and strict task scoring."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import frontier_workload as fw
from frontier_matrix import timing


def call(name, args):
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {
                "id": "test-id",
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(args)},
            }
        ],
    }


class FrontierTests(unittest.TestCase):
    def test_six_step_outcome(self):
        ticket = {"tools": [], "messages": [{"role": "user", "content": "ticket"}]}
        case = {
            "tools": [],
            "system": "fixture",
            "user_steps": ["Log\nhost-03 info\n\nUveď nejvýše dvě věty."] * 5,
            "expected": "E-3201",
        }
        for fault in ("none", "wrong_args", "wrong_status", "cap", "transport"):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as temp:

                def complete(payload, slot, step):
                    choosing = payload["tool_choice"] == "auto"
                    if choosing:
                        name = "get_logs" if step < 6 else "get_ticket_status"
                        args = (
                            {"service": "*"} if step < 6 else {"ticket_id": "TEST-101"}
                        )
                        if step == 2 and fault == "wrong_args":
                            args = {"service": "invalid"}
                        msg = call(name, args)
                    else:
                        msg = {
                            "role": "assistant",
                            "content": "Na host-03 proběhla kontrola."
                            if step < 6
                            else json.dumps(
                                {
                                    "ticket": "TEST-101",
                                    "status": "closed"
                                    if fault == "wrong_status"
                                    else "In Review",
                                    "dalsi_krok": "Ověřit.",
                                    "kod": "E-3201",
                                }
                            ),
                        }
                    status = "tool_calls" if choosing else "stop"
                    if not choosing and step == 3 and fault in ("cap", "transport"):
                        status = "length" if fault == "cap" else "error"
                    return {"status": status}, msg

                with patch.object(fw, "complete", complete):
                    result = fw.session(case, ticket, 0, 400, False, "salt", Path(temp))
                self.assertEqual(len(result["checks"]), 6)
                self.assertEqual(result["correct"], fault in ("none", "cap"))
                self.assertEqual(result["uncapped"], fault == "none")

    def test_speed_requires_every_user(self):
        row = {
            "sessions": 2,
            "ttft_p95": 2,
            "statuses": {"stop": 2},
            "session_decode_tps": {0: 15},
        }
        self.assertFalse(timing(row))
        row["session_decode_tps"][1] = 15
        self.assertTrue(timing(row))
        row["statuses"]["rejected"] = 1
        self.assertFalse(timing(row))
