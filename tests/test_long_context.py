import io
import json
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from long_context import build_prompt, probe


class SimpleTokenizer:
    def apply_chat_template(self, messages, **kwargs):
        return "USER\n" + messages[0]["content"] + "\nASSISTANT\n"

    def encode(self, text, **kwargs):
        return list(text.encode())


class LongContextTests(unittest.TestCase):
    def test_exact_input_and_buried_codes(self):
        ids, codes, offsets = build_prompt(SimpleTokenizer(), 8000, 3)
        self.assertEqual(len(ids), 8000)
        self.assertEqual(offsets, [800, 4000, 7200])
        for offset, code in zip(offsets, codes):
            self.assertIn(code.encode(), bytes(ids[offset : offset + 64]))
            self.assertEqual(bytes(ids).count(code.encode()), 1)
        self.assertEqual(
            (ids, codes, offsets), build_prompt(SimpleTokenizer(), 8000, 3)
        )

    def test_rejection_has_no_latency_or_recall_measurement(self):
        message = b'{"error":{"message":"input exceeds model window"}}'
        rejection = urllib.error.HTTPError(
            "http://localhost", 400, "Bad Request", {}, io.BytesIO(message)
        )
        with patch("long_context.urllib.request.urlopen", side_effect=rejection):
            row = probe("http://localhost/v1", "model", [1] * 1000, [], 400, 10)
        self.assertEqual((row["status"], row["http"]), ("rejected", 400))
        self.assertIsNone(row["ttft_s"])
        self.assertIsNone(row["ordered_recall"])
        self.assertFalse(row["exact_input_verified"])

    def test_accepted_prompt_needs_full_usage_and_ordered_recall(self):
        codes = ["REF-1234567", "REF-2345678", "REF-3456789"]
        for count, reply, verified, recalled in (
            (4000, codes, True, True),
            (4000, codes[::-1], True, False),
            (3000, codes, False, None),
        ):
            chunks = [
                {"choices": [{"text": "\n".join(reply), "finish_reason": "stop"}]},
                {"usage": {"prompt_tokens": count, "completion_tokens": 15}},
            ]
            raw = b"".join(b"data: " + json.dumps(c).encode() + b"\n" for c in chunks)
            with patch(
                "long_context.urllib.request.urlopen",
                return_value=io.BytesIO(raw + b"data: [DONE]\n"),
            ):
                row = probe("http://localhost/v1", "model", [1] * 4000, codes, 400, 10)
            self.assertEqual(row["exact_input_verified"], verified)
            self.assertEqual(row["ordered_recall"], recalled)
