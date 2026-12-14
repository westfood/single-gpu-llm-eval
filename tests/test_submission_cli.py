"""Public verification entry points require no model download."""

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import check_submission
from cra_protocol import check_turns
from demo import demo
from validate_delivery import check_manifest


class SubmissionTests(unittest.TestCase):
    def test_synthetic_capacity(self):
        result = demo()
        self.assertEqual(result["highest_passing"], 10)
        self.assertFalse(result["levels"][20]["accepted"])

    def test_duplicate_turn_and_missing_tool_history_are_rejected(self):
        rows = [{"session": 0, "step": step, "tool_result_count": min(step, 5)}
                for step in range(1, 7)]
        check_turns(rows, 1)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            check_turns(rows[:-1] + [rows[0]], 1)
        rows[-1]["tool_result_count"] = 4
        with self.assertRaisesRegex(ValueError, "tool history"):
            check_turns(rows, 1)

    def test_extracted_manifest_covers_each_file_once(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root / "log").touch()
            entry = hashlib.sha256(b"").hexdigest() + "  log\n"
            manifest = root / "SHA256SUMS"
            manifest.write_text(entry)
            self.assertEqual(check_manifest(root), {"log"})
            for invalid in ("", entry * 2):
                manifest.write_text(invalid)
                with self.assertRaises(ValueError):
                    check_manifest(root)

    def test_missing_or_changed_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            with patch.object(check_submission, "PACKAGE", path):
                names = [check_submission.ARCHIVE, "review.md", "report.pdf"]
                for name in names:
                    (path / name).write_bytes(b"sample")
                expected = hashlib.sha256(b"sample").hexdigest()
                manifest = path / "SHA256SUMS"
                manifest.write_text("".join(f"{expected}  {name}\n" for name in names))
                check_submission.check_files()
                (path / "report.pdf").write_bytes(b"other")
                with self.assertRaises(ValueError):
                    check_submission.check_files()
                manifest.write_text("")
                with self.assertRaises(ValueError):
                    check_submission.check_files()
