"""Guard the exact-context and phase boundaries used to qualify the 20-agent offer."""

from pathlib import Path
import json
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from hybrid_bench import analyze, observed_start_tokens


class HybridTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            dict(
                session=i,
                step=k,
                phase=p,
                ttft=0.1,
                status="stop",
                decode=1,
                first_tokens=1,
                output_tokens=20,
                start=1,
                end=2,
                prompt_tokens=8192,
                requested_max_tokens=400,
            )
            for i in range(20)
            for k in range(1, 7)
            for p in ("call", "answer")
        ]
        self.tasks = [
            dict(session=i, correct=True, uncapped=True, scheduled=1, end=2)
            for i in range(20)
        ]

    def score(self):
        return analyze(self.rows, self.tasks, 8192, 20, [])

    def test_slow_cold_burst_cannot_be_hidden_by_warm_followups(self):
        for r in self.rows:
            if r["step"] == 1 and r["phase"] == "call":
                r["ttft"] = 3.0
        result = self.score()
        self.assertFalse(result["cold_pass"])
        self.assertTrue(result["warm_pass"])

    def test_exact_input_and_every_slot_are_required(self):
        self.assertTrue(self.score()["cold_pass"])
        self.rows[0]["output_tokens"] = 10
        self.assertFalse(self.score()["cold_pass"])
        self.rows[0]["prompt_tokens"] -= 1
        self.assertFalse(self.score()["exact"])

    def test_duplicate_slot_step_cannot_pass(self):
        self.rows[0] = self.rows[-1]
        with self.assertRaises(ValueError):
            self.score()

    def test_scorer_traffic_uses_actual_opening_sizes_for_all_sessions(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "sessions.jsonl").write_text("".join(json.dumps(t) + "\n" for t in self.tasks))
            log = path / "requests.jsonl"
            for expected, first_length in [(8192, 8192), (None, 597), (None, None)]:
                self.rows[0]["prompt_tokens"] = first_length
                log.write_text("".join(json.dumps(r) + "\n" for r in self.rows))
                self.assertEqual(observed_start_tokens(path), expected)
