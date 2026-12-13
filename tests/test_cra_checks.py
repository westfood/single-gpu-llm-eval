"""Regression cases for evidence that could previously produce a false pass."""
import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cra_checks import check_contention, full_attention_kv_bytes, verify_load, verify_window
from load import summarize
from replay import diagnostic, PASSES


class CacheTests(unittest.TestCase):
    config = dict(model_type="qwen2", hidden_size=5120, num_attention_heads=40,
                  num_hidden_layers=48, num_key_value_heads=8, use_sliding_window=False)

    def test_dense_kv_bf16(self):
        size = full_attention_kv_bytes(self.config)
        self.assertEqual(size, 196608)
        self.assertAlmostEqual(size * 16400 * 20 / 2**30, 60.06, places=2)

    def test_dense_estimate_requires_full_attention_and_integral_head_size(self):
        for change in (dict(model_type="qwen3_5_moe"), dict(use_sliding_window=True),
                       dict(hidden_size=5121)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                full_attention_kv_bytes({**self.config, **change})


class GatewayTests(unittest.TestCase):
    def setUp(self):
        ok = dict(status=200, seconds=0.2, tokens=10)
        denied = dict(status=429, seconds=0.1, tokens=0)
        self.waves = [dict(a=[ok.copy() for _ in range(2)] + [denied.copy() for _ in range(18)],
                           b=ok.copy()) for _ in range(3)]

    def test_isolation_requires_both_users_in_each_wave(self):
        check_contention(self.waves)
        for key in ("accepted_all", "denied_b", "unexpected_status", "zero_tokens"):
            with self.subTest(key=key):
                waves = copy.deepcopy(self.waves)
                w = waves[1]
                if key == "accepted_all":
                    w["a"] = [w["b"]] * 20
                elif key == "denied_b":
                    w["b"] = w["a"][-1]
                elif key == "unexpected_status":
                    w["a"][-1]["status"] = 500
                else:
                    w["a"][0]["tokens"] = 0
                with self.assertRaises(ValueError):
                    check_contention(waves)


class TimingTests(unittest.TestCase):
    def test_termination_included_in_elapsed_time(self):
        row = dict(status="stop", session=0, start=0, end=3, duration=3,
                   ttft=1, first_tokens=2, output_tokens=32, decode=1.5,
                   output_event_gaps_s=[0.5, 1.0], prompt_tokens=5000)
        self.assertEqual(summarize([row])["session_decode_tps"][0], 15)
        self.assertEqual(summarize([dict(row, ttft=None)])["timed_turns"], 0)

    def setUp(self):
        self.window = dict(quality_start=0, quality_end=60, profile="prefix")
        self.events, self.rows = [], []
        for slot in range(20):
            identity = dict(session=slot, slot=slot)
            self.events.extend([dict(identity, time=0, event="start"),
                                dict(identity, time=60, event="end", last_step=6, status="stop")])
            for i in range(6):
                self.rows.append(dict(identity, profile="prefix", concurrency=20,
                                      start=i*10, end=(i+1)*10, status="stop", step=i+1))

    def test_request_and_session_coverage(self):
        verified = verify_load(self.window, self.events, self.rows)
        self.assertEqual(verified["seconds_by_active_requests"][20], 60)
        self.rows[0]["start"] = 0.1
        verify_load(self.window, self.events, self.rows)
        self.rows[0]["start"] = 2
        with self.assertRaisesRegex(ValueError, "coverage"):
            verify_load(self.window, self.events, self.rows)

    def test_duplicate_session_or_missing_turn(self):
        with self.assertRaises(ValueError):
            verify_load(self.window, self.events + self.events[:1], self.rows)
        with self.assertRaises(ValueError):
            verify_load(self.window, self.events, self.rows[:-1])
        with self.assertRaises(ValueError):
            verify_load(self.window, self.events[:-1], self.rows)
        self.rows[0]["end"] = 11
        with self.assertRaises(ValueError):
            verify_load(self.window, self.events, self.rows)

    def test_short_overlap_and_wrong_scorer_window(self):
        with self.assertRaises(ValueError):
            verify_load(dict(self.window, quality_end=600), self.events, self.rows)
        score = dict(started="1970-01-01T00:00:00+0000", finished="1970-01-01T00:01:00+0000")
        verify_window(self.window, score)
        with self.assertRaises(ValueError):
            verify_window(dict(self.window, quality_end=1), score)


class DiagnosticTests(unittest.TestCase):
    def test_fixed_panel_records_every_disagreement_and_restores_detector(self):
        from types import SimpleNamespace
        factory = SimpleNamespace(seed=None)
        item = dict(instruction_id_list=["keywords:letter_frequency", "change_case:english_lowercase"])
        rec = dict(id="ifeval_3608", ok=True, detail=dict(instr_total=2, instr_ok=2))
        saved = dict(records=[rec], errors=0, instr_total=2, instr_ok=2, ok=1,
                     prompt_level=100, score=100)

        def score(key, items, records):
            if factory.seed % 2:
                return dict(saved, score=50, records=[dict(rec, ok=False, detail=dict(instr_total=2, instr_ok=1))])
            return saved

        with patch.dict(sys.modules, langdetect=SimpleNamespace(DetectorFactory=factory)):
            panel = diagnostic(SimpleNamespace(summarize_set=score), [item], saved)
            self.assertEqual(len(panel), PASSES)
            self.assertEqual(sum(bool(p["changed"]) for p in panel), PASSES // 2)
            self.assertIsNone(factory.seed)
            rec["id"] = "other"
            with self.assertRaises(ValueError):
                diagnostic(SimpleNamespace(summarize_set=score), [item], saved)
            self.assertIsNone(factory.seed)


if __name__ == "__main__":
    unittest.main()
