"""Runtime checks must reject drift before uv modifies a prepared environment."""
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import runtime


class RuntimeTests(unittest.TestCase):
    def test_pins_come_from_checkout(self):
        result = subprocess.check_output(
            [sys.executable, runtime.__file__, "pins"], cwd=Path(runtime.__file__).parent, text=True
        )
        self.assertEqual(result.split(), [
            runtime.TOOLS["uv"], runtime.CONFIG["vars"]["uv_linux_x86_64_sha256"],
            runtime.TOOLS["python"],
        ])

    def test_wrong_uv_does_not_create_environment(self):
        with patch("runtime.subprocess.check_output", return_value="uv 0.0.1\n"), \
                patch("runtime.subprocess.run") as run:
            with self.assertRaisesRegex(SystemExit, "found 0.0.1"):
                runtime.sync("uv", Path("serving"), Path("serving.lock"))
            run.assert_not_called()

    def test_wrong_python_does_not_sync_packages(self):
        with patch("runtime.check_uv"), patch("runtime.Path.is_file", return_value=True), \
                patch("runtime.subprocess.check_output", return_value="3.10.0\n"), \
                patch("runtime.subprocess.run") as run:
            with self.assertRaisesRegex(SystemExit, "found 3.10.0"):
                runtime.sync("uv", Path("gateway"), Path("requirements.lock"))
            run.assert_not_called()

    def test_serving_and_scorer_have_separate_pins(self):
        root = Path("state")
        with patch("runtime.check_uv"), patch("runtime.check_python") as check:
            runtime.check_suite(root)
        self.assertEqual([call.args for call in check.call_args_list], [
            (root / "runtime/serving/bin/python", runtime.SERVING),
            (root / "private/bundle/.venv/bin/python", runtime.TOOLS["python"]),
        ])
