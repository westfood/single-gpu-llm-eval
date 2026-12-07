import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from context_capacity import report, verdict
from load import summarize


class ContextCapacityTests(unittest.TestCase):
    def setUp(self):
        self.cfg = {
            "deployment": "test",
            "model_window": 4096,
            "tiers": [1024, 2048, 4096],
            "users": [2],
            "repetitions": 2,
            "reply_reserve": 400,
            "max_ttft_s": 2,
            "min_user_tps": 15,
        }

    def rows(self, tier):
        return [
            {
                "session": i,
                "start": 0,
                "end": 3,
                "status": "stop",
                "prompt_tokens": tier - 400,
                "output_tokens": 16,
                "first_tokens": 1,
                "ttft": 2,
                "decode": 1,
                "expected": "REF-12345678",
                "retrieved": ["REF-12345678"],
            }
            for i in range(2)
        ]

    def test_session_peaks_use_successful_requests_and_preserve_unknown_reserves(self):
        rows = self.rows(1024)
        rows[0]["requested_max_tokens"] = 400
        rows.append(dict(rows[0], prompt_tokens=9000, status="rejected"))
        peaks = summarize(rows)["peak_context_tokens_by_session"]
        self.assertEqual(
            peaks[0],
            {
                "input": 624,
                "input_plus_generated": 640,
                "input_plus_requested_reply": 1024,
            },
        )
        self.assertNotIn("input_plus_requested_reply", peaks[1])

    def test_exact_input_and_per_user_rate(self):
        rows = self.rows(1024)
        self.assertTrue(verdict(rows, 2, 1024, self.cfg)["passed"])
        rows[0]["decode"] = 1.01
        self.assertFalse(verdict(rows, 2, 1024, self.cfg)["checks"]["decode"])
        rows[1]["prompt_tokens"] -= 1
        self.assertFalse(verdict(rows, 2, 1024, self.cfg)["checks"]["token_counts"])

    def test_recall_gap_and_partial_tier(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / "config.json").write_text(json.dumps(self.cfg))
            for tier, repeats in ((1024, 2), (2048, 2), (4096, 1)):
                for rep in range(1, repeats + 1):
                    rows = self.rows(tier)
                    if tier == 1024 and rep == 2:
                        rows[1]["retrieved"] = ["REF-00000000"]
                    (out / f"u2-t{tier}-r{rep}.json").write_text(json.dumps(rows))
            level = report(out)["levels"][2]
            self.assertIsNone(level["tested_window"])
            self.assertEqual(level["highest_individually_verified_window"], 2048)
            self.assertEqual(level["timing_window"], 2048)
            self.assertEqual(level["tiers"][4096]["status"], "incomplete")
            self.assertTrue((out / "context-capacity.md").exists())
