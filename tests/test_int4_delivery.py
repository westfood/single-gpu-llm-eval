"""Regression cases for incomplete visible streams and the email archive."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from overnight_checks import describe_load
from package import request_records


def session():
    rows = [
        {
            "session": 7,
            "step": i,
            "start": i,
            "end": i + 1,
            "duration": 1,
            "ttft": 0.1,
            "first_tokens": 1,
            "output_tokens": 20,
            "prompt_tokens": i * 4000,
            "status": "stop",
            "requested_max_tokens": 400,
            "tool_result_count": min(i, 5),
        }
        for i in range(1, 7)
    ]
    rows[-1]["recall"] = False
    return rows


class TestInt4Delivery(unittest.TestCase):
    def test_untimed_turn_keeps_recall_and_invalidates_run_timing(self):
        for step in (2, 6):
            rows = session()
            rows[step - 1].update(ttft=None, first_tokens=None)
            rows[-1]["recall"] = step != 6
            with self.assertRaises(ValueError):
                describe_load(rows, False)
            report = describe_load(rows, False, record_missing=True)
            self.assertEqual(report["n"], 1)
            self.assertEqual(report["untimed"], [[7, step]])
            self.assertEqual(report["recall"], int(step != 6))
            self.assertFalse(report["valid_timing"])
            self.assertIsNone(report["minimum"])
            self.assertIsNone(report["p95"])

    def test_short_session_still_fails_with_missing_timing_enabled(self):
        with self.assertRaises(ValueError):
            describe_load(session()[1:], False, record_missing=True)

    def test_archive_omits_only_optional_chunk_traces(self):
        rows = session()
        rows[-1].update(ttft=None, first_tokens=None)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "requests.jsonl"
            path.write_text(
                "".join(
                    json.dumps(dict(r, output_event_gaps_s=[0.1])) + "\n" for r in rows
                )
            )
            self.assertEqual(
                [json.loads(line) for line in request_records(path).splitlines()], rows
            )
            self.assertIn("output_event_gaps_s", path.read_text())
