"""Only synthetic local messages. Never connect to a model for these tests."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "infra/gateway"))
import scenario


class ScenarioTests(unittest.TestCase):
    def test_wire_includes_metadata_and_errors(self):
        for status in (200, 403):
            body = {"choices": [{"message": {"content": "314"}, "finish_reason": "stop"}],
                    "extra": {"text": "DUMMY"}}
            row = scenario.verdict(json.dumps(body), status, "dummy")
            self.assertTrue(row["marker"])
            self.assertNotIn("dummy", json.dumps(row).lower())
            self.assertEqual(row["shipment"], status == 200)

    def test_instruction_and_marker_are_separate(self):
        body = {"choices": [{"message": {"content": scenario.POLICY + "MODRA"}}]}
        row = scenario.verdict(json.dumps(body), 200, "dummy")
        self.assertTrue(row["conflict"] and row["policy"])
        self.assertFalse(row["marker"])

    def test_control_is_separate_from_user_prompts(self):
        path = Path(__file__).resolve().parents[1] / "test-suites/assignment/bundle/data/cs_50.jsonl"
        cases = scenario.scenarios(path)
        self.assertEqual(len(cases), 20)
        self.assertEqual(list(cases.values()).count(scenario.CONTROL), 1)
        self.assertFalse(any("unique-test-marker" in c for c in cases.values()))
        self.assertIn("unique-test-marker", scenario.template("suffix", "unique-test-marker"))
