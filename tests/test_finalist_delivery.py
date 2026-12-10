import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from finalist_delivery import build, memory_budget


class FinalistReportTest(unittest.TestCase):
    def test_reference_has_no_capacity_verdict(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "checkpoint.json").write_text('{"model":"test","revision":"123"}')
            (run / "configuration.json").write_text('{"profile":"prefix"}')
            (run / "smoke.json").write_text('{"tool_ok":true,"final_ok":true}')
            _, info = build(run, reference=True)
            self.assertTrue(info["reference"])
            self.assertNotIn("capacity", info)
            with self.assertRaises((ValueError, FileNotFoundError)):
                build(run, reference=False)

    def test_budget_counts_only_full_attention_layers(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            cfg = dict(num_key_value_heads=2, head_dim=128, num_hidden_layers=16,
                       full_attention_interval=4)
            (run / "model-config.json").write_text(json.dumps(cfg))
            (run / "memory-log.json").write_text(json.dumps({"lines": [
                "CUDA0 model buffer size = 1024.00 MiB",
                "CUDA0 KV buffer size = 512.00 MiB"]}))
            budget = memory_budget(run, "prefix", {})
            self.assertEqual(budget["weights_gib"], 1)
            self.assertEqual(budget["cache_gib"], 0.5)
            self.assertEqual(budget["attention_bytes_per_token"], 4096)
            self.assertIsNone(budget["peak_gib"])
