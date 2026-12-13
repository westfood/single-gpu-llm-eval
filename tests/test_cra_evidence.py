"""Regression tests for independent recall checks and the exploratory inventory."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from cra_evidence import check_quota, files, trials, verify_burst
from finalist_delivery import memory_budget


class EvidenceTests(unittest.TestCase):
    def test_exact_answer(self):
        scenario = SimpleNamespace(
            build_session=lambda seed: {"expected": f"E-{seed:04d}"}
        )
        rows = [
            {
                "session": 0,
                "step": k,
                "seed": 1,
                "status": "stop",
                "tool_result_count": min(k, 5),
            }
            for k in range(1, 7)
        ]
        rows[-1].update(prompt_tokens=16000, recall=True, final_answer=" E-0001\n")
        self.assertEqual(verify_burst(rows, 1, scenario), 1)
        with self.assertRaises(ValueError):
            verify_burst(rows[:-1], 1, scenario)
        rows[-1]["final_answer"] = "E-0002"
        with self.assertRaises(ValueError):
            verify_burst(rows, 1, scenario)
        rows[-1]["recall"] = False
        self.assertEqual(verify_burst(rows, 1, scenario), 0)
        del rows[-1]["final_answer"]
        with self.assertRaises(ValueError):
            verify_burst(rows, 1, scenario)

    def test_inventory(self):
        self.assertEqual(len(set(trials())), 22)
        self.assertEqual(len(set(files())), len(list(files())))
        self.assertFalse(
            any(f.endswith(".log") and not f.endswith("replay.log") for f in files())
        )

    def test_quota(self):
        fixture = {
            "rpm_90_statuses": [200] * 90 + [429],
            "rpm_90_seconds": 3,
            "rpm_90_within_minute": True,
            "failed_checks": [],
        }
        check_quota(fixture)
        with self.assertRaises(ValueError):
            check_quota({**fixture, "rpm_90_seconds": 61})
        with self.assertRaises(ValueError):
            check_quota({**fixture, "rpm_90_statuses": [200] * 91})

    def test_peak_includes_sustained_run(self):
        import tempfile

        with tempfile.TemporaryDirectory() as temp:
            values = {
                "prefix-agent-5": {"peak_used_mib": 2048},
                "full-load": {"peak_used_mib": 3072},
            }
            m = memory_budget(Path(temp), "prefix", values)
            self.assertEqual(
                (m["sweep_peak_gib"], m["full_load_peak_gib"], m["peak_gib"]), (2, 3, 3)
            )
