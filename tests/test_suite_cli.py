"""Exercise the public entry point with a small independent suite and nested outputs."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]


class SuiteCliTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        suite = self.root / "test-suites/example"
        bundle = suite / "bundle"
        bundle.mkdir(parents=True)
        self.fixture = bundle / "case.txt"
        self.fixture.write_bytes(b"case")
        checksum = hashlib.sha256(self.fixture.read_bytes()).hexdigest()
        (bundle / "SHA256SUMS").write_text(f"{checksum}  case.txt\n")
        shutil.copy2(REPO / "eval", self.root)
        shutil.copy2(REPO / "mise.toml", self.root)
        (self.root / "scripts").mkdir()
        (self.root / "scripts/runtime.py").write_text(
            "def check_suite(root):\n"
            "    if (root / 'drift').exists(): raise SystemExit('runtime drift')\n"
        )
        (suite / "lock").touch()
        (suite / "suite.json").write_text(json.dumps({
            "title": "Example", "model": "fixture", "revision": "1", "bundle": "example/bundle",
            "serving_lock": "test-suites/example/lock", "weight_directory": "weights",
            "weight_check": "tensor",
        }))
        (suite / "suite.sh").write_text("""set -eu
case "$1" in
 prepare)
  mkdir -p "$EVAL_ROOT"/{runtime/{weights,serving/bin},private/bundle/.venv/bin}
  touch "$EVAL_ROOT"/runtime/weights/{config.json,tensor} "$EVAL_ROOT/runtime/serving/bin/vllm" "$EVAL_ROOT/private/bundle/.venv/bin/python" ;;
 run) mkdir -p "$EVAL_RUN/measurements"; cp "$EVAL_ROOT/private/bundle/case.txt" "$EVAL_RUN/measurements/result" ;;
 report) mkdir -p "$EVAL_RUN/report"; cp "$EVAL_RUN/measurements/result" "$EVAL_RUN/report/result" ;;
esac
""")
        fake_gpu = self.root / "nvidia-smi"
        fake_gpu.write_text("#!/bin/sh\nexit 0\n")
        fake_gpu.chmod(0o755)
        self.env = dict(os.environ, HOME=str(self.root), PATH=str(self.root) + ":" + os.environ["PATH"],
                        EVAL_STATE=str(self.root / "state"), EVAL_OUTPUTS=str(self.root / "outputs"))
        self.git("init", "-q")
        self.git("add", "eval", "test-suites", "mise.toml", "scripts")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org",
                 "commit", "-qm", "example")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, env=self.env, check=True)

    def cli(self, *args, check=True):
        return subprocess.run([self.root / "eval", *args], env=self.env, cwd=self.root,
                              check=check, text=True, capture_output=True)

    def test_extracted_source_works_without_git(self):
        (self.root / ".git").rename(self.root / "hidden-git")
        self.cli("prepare", "example")
        self.cli("run", "example", "trial")
        record = json.loads((self.root / "outputs/example/trial/run.json").read_text())
        self.assertIsNone(record["git_commit"])
        self.assertIn("test-suites/example/suite.sh", record["source_sha256"])

    def test_prepare_run_resume_and_offline_report(self):
        self.assertIn("example", self.cli("list").stdout)
        self.cli("verify", "example")
        self.cli("prepare", "example")
        self.assertIn("Already prepared", self.cli("prepare", "example").stdout)
        self.cli("run", "example", "trial")
        self.cli("run", "example", "trial")
        run = self.root / "outputs/example/trial"
        self.assertEqual(json.loads((run / "run.json").read_text())["model"], "fixture")
        shutil.rmtree(self.root / "state")
        self.cli("report", "example", "trial")
        self.assertEqual((run / "report/result").read_bytes(), b"case")

    def test_prepare_repairs_missing_checkpoint_shard(self):
        suite = self.root / "test-suites/example"
        spec = json.loads((suite / "suite.json").read_text())
        spec["weight_check"] = "provenance.json"
        (suite / "suite.json").write_text(json.dumps(spec))
        script = suite / "suite.sh"
        data = {"model": "fixture", "revision": "1", "files": [{"path": "part.safetensors", "size": 7}]}
        (suite / "provenance.json").write_text(json.dumps(data))
        script.write_text(script.read_text() + """
if [[ $1 == prepare ]]; then
  echo weight > "$EVAL_ROOT/runtime/weights/part.safetensors"
  cp test-suites/example/provenance.json "$EVAL_ROOT/runtime/weights/"
fi
""")
        self.cli("prepare", "example")
        self.assertIn("Already prepared", self.cli("prepare", "example").stdout)
        shard = self.root / "state/example/runtime/weights/part.safetensors"
        shard.unlink()
        self.assertIn("Prepared ", self.cli("prepare", "example").stdout)
        self.assertEqual(shard.read_bytes(), b"weight\n")

    def test_integrity_and_run_id(self):
        self.assertNotEqual(self.cli("report", "example", "../escape", check=False).returncode, 0)
        self.fixture.write_bytes(b"changed")
        self.assertIn("Checksum mismatch", self.cli("verify", "example", check=False).stderr)

    def test_prepare_and_run_recheck_cached_environments(self):
        self.cli("prepare", "example")
        (self.root / "state/example/drift").touch()
        for args in [("prepare", "example"), ("run", "example", "trial")]:
            self.assertIn("runtime drift", self.cli(*args, check=False).stderr)

    def test_only_tracked_scripts_invalidate_preparation(self):
        self.cli("prepare", "example")
        helper = self.root / "scripts/helper.py"
        helper.touch()
        self.assertIn("Already prepared", self.cli("prepare", "example").stdout)
        self.git("add", "scripts/helper.py")
        self.assertIn("Prepare this revision", self.cli("run", "example", "trial", check=False).stderr)

    def test_runtime_config_is_part_of_provenance(self):
        self.cli("prepare", "example")
        with (self.root / "mise.toml").open("a") as out:
            out.write("\n# changed runtime configuration\n")
        self.assertIn("Prepare this revision", self.cli("run", "example", "trial", check=False).stderr)
