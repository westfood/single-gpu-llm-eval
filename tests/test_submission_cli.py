"""Public verification entry points require no model download."""

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import check_submission
from demo import demo


class SubmissionTests(unittest.TestCase):
    def test_synthetic_capacity(self):
        result = demo()
        self.assertEqual(result["highest_passing"], 10)
        self.assertFalse(result["levels"][20]["accepted"])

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
