import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import load
from capacity import decide
from quality import SIZES, compare


class EvaluationTests(unittest.TestCase):
    def test_tool_observation_preserves_fixture_content(self):
        messages = load.tool_observation("Log 2:\nline one\nline two\n\nSummarize.", 2)
        self.assertEqual(
            [m["role"] for m in messages], ["user", "assistant", "tool", "user"]
        )
        call = messages[1]["tool_calls"][0]
        self.assertEqual(call["id"], messages[2]["tool_call_id"])
        self.assertEqual(call["function"]["name"], "get_logs")
        self.assertEqual(messages[2]["content"], "line one\nline two")
        self.assertEqual(messages[3]["content"], "Summarize.")

    def test_stream_counts_first_visible_output_and_rejects_missing_done(self):
        chunks = [
            {"choices": [{"delta": {"role": "assistant"}}]},
            {
                "choices": [{"delta": {"content": "hi"}}],
                "usage": {"completion_tokens": 2},
            },
            {"choices": [{"delta": {"content": "!"}, "finish_reason": "stop"}]},
            {"choices": [], "usage": {"prompt_tokens": 12, "completion_tokens": 4}},
        ]
        data = b"".join(b"data: " + json.dumps(x).encode() + b"\n\n" for x in chunks)
        for ending, status in [(b"data: [DONE]\n", "stop"), (b"", "incomplete")]:
            with patch.object(
                load.OPENER, "open", return_value=io.BytesIO(data + ending)
            ):
                row, msg = load.complete({"messages": []}, 0, 1)
            self.assertEqual(
                (
                    row["status"],
                    row["first_kind"],
                    row["first_tokens"],
                    row["output_tokens"],
                ),
                (status, "content", 2, 4),
            )
            self.assertEqual(msg["content"], "hi!")

    def test_thresholds_use_percentage_points_and_require_full_suites(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)

            def make(name, values):
                data = dict(
                    model="fixed",
                    integrita={"data": "same"},
                    parametry=dict(temperature=0, seed=42, limit=0, concurrency=1),
                    sets={
                        key: dict(n=n, score=v, records=[{}] * n)
                        for (key, n), v in zip(SIZES.items(), values)
                    },
                )
                path = root / name
                path.write_text(json.dumps(data))
                return path

            refs = [make(str(i), [80] * 5) for i in range(3)]
            self.assertTrue(compare(refs, make("at", [70, 70, 80, 80, 80]))["accepted"])
            self.assertFalse(
                compare(refs, make("over", [69.99, 90, 90, 90, 90]))["accepted"]
            )
            self.assertFalse(compare(refs, make("mean", [75] * 5))["accepted"])
            with self.assertRaises(ValueError):
                compare(refs, make("partial", [80] * 4))

    def test_capacity_checks_every_user_and_output_cap(self):
        performance = {}
        for n in (1, 5, 10, 20):
            performance[f"baseline-agent-{n}"] = dict(
                n=6 * n,
                recall_pass=n,
                ttft_p95=0.5,
                session_decode_tps={i: 40 for i in range(n)},
                statuses={"stop": 6 * n},
            )
        performance["baseline-agent-20"]["session_decode_tps"][0] = 9
        performance["baseline-agent-10"]["statuses"] = {"stop": 59, "length": 1}
        evidence = dict(
            performance=performance,
            quality={"loaded20": {"accepted": True}},
            overlap={"profile": "baseline"},
        )
        performance["baseline-agent-10"]["ttft_p95"] = 2.0
        performance["baseline-agent-10"]["session_decode_tps"][0] = 15.0
        official = decide(evidence)
        self.assertEqual(official["highest_capacity"], 10)
        self.assertEqual(official["highest_passing"], 5)
        self.assertTrue(official["levels"][10]["timing_pass"])
        performance["baseline-agent-10"]["ttft_p95"] = 0.5
        verdict = decide(evidence, 1, 10, "p95")
        self.assertEqual(verdict["highest_passing"], 5)
        self.assertFalse(verdict["levels"][20]["checks"]["rate"])


if __name__ == "__main__":
    unittest.main()
