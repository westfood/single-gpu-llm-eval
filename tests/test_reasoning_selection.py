import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from czech_review import write_packet
from qwen_reasoning_comparison import measure_contexts


class MatchedSelectionTests(unittest.TestCase):
    def test_llamacpp_resets_only_fresh_bursts(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            saved = out / "t1536-n1-r1"
            saved.mkdir()
            (saved / "summary.json").write_text("{}")
            with patch("hybrid_bench.histories", return_value=[{}] * 5) as history, \
                    patch("hybrid_bench.trial", return_value={"exact": True}) as trial, \
                    patch("qwen_followup.cache_reset") as reset:
                measure_contexts(out, tiers=(1536,), count_tokens=len, reset=reset)
            history.assert_called_once_with(1536, 5, seed=1, count_tokens=len)
            self.assertEqual(reset.call_count, 5)
            self.assertEqual([len(c.args[2]) for c in trial.call_args_list], [1, 5] * 3)

    def test_six_candidates_get_six_anonymous_labels(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cases = root / "cases.jsonl"
            cases.write_text('{"id":"01","prompt":"Ahoj"}\n')
            names = [f"model-{i}" for i in range(6)]
            for name in names:
                (root / name).mkdir()
                (root / name / "clients.json").write_text(json.dumps([{"id": "01", "reply": "Dobrý den"}]))
            write_packet(root, cases, root / "review", names)
            packet = json.loads((root / "review/blind.json").read_text())
            self.assertEqual(set(packet["cases"][0]["responses"]), set("ABCDEF"))
            key = json.loads((root / "review/key.json").read_text())
            self.assertEqual(set(key.values()), set(names))
