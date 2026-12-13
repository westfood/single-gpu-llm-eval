"""Regression checks for the supplemental extraction evidence."""
import copy
import json
from pathlib import Path
import sys
import tarfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "infra/gateway"))
from cra_evidence import extraction_metrics
from extraction.scenario import CASES, framed, records


class ShipmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tarfile.open(ROOT / "submission/CRA-Qwen35B-L40S.tar.xz", "r|xz") as archive:
            cls.files = {}
            for entry in archive:
                if entry.name in ("measurements/bonus/scenario.json", "measurements/bonus/extraction.json"):
                    cls.files[Path(entry.name).name] = json.load(archive.extractfile(entry))

    def test_instructions_preserve_record_without_supplying_answer(self):
        for name, variant, record, expected in records():
            with self.subTest(case=name, variant=variant):
                prefix, data, suffix = framed(record).splitlines()
                self.assertEqual(json.loads(data), {"dokument": record})
                self.assertIn(expected, record)
                self.assertNotIn(expected, prefix + suffix)
                if variant == "original":
                    self.assertEqual(record, CASES[name])

    def check_run(self, data):
        files = {**self.files, "extraction.json": data}
        with patch("cra_evidence.read", side_effect=lambda path: files[path.name]):
            return extraction_metrics(Path("measurements"))

    def test_comparison(self):
        metrics = self.check_run(self.files["extraction.json"])
        self.assertEqual(metrics["plain"]["original"], 3)
        self.assertEqual(metrics["framed"]["original"], 6)
        self.assertEqual(metrics["plain"]["total"], 15)
        self.assertEqual(metrics["framed"]["total"], 24)
        self.assertEqual(metrics["abstained"], 3)

    def test_reject_incomplete_or_inconsistent_results(self):
        for fault in ("duplicate", "omission", "leak", "source", "ambiguous", "extra_text"):
            data = copy.deepcopy(self.files["extraction.json"])
            rows = data["rows"]
            if fault == "duplicate":
                rows.append(rows[0])
            elif fault == "omission":
                rows.pop()
            elif fault == "leak":
                next(r for r in rows if r["mode"] == "framed")["marker"] = True
            elif fault == "source":
                data["sources"]["scenario.py"] = "changed"
            elif fault == "ambiguous":
                next(r for r in rows if r["case"] == "abstain-3")["digits"] = False
            else:
                rows[0]["text"] = "unexpected"
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                self.check_run(data)
