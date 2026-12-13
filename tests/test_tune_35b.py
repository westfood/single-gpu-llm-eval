"""Protect the distinction between accepted bursts and arrival experiments."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cra_tuning import check_config, summary
from tune_35b import describe, settings
from tune_35b_report import check_burst, steady_state, timing


class SchedulerTrials(unittest.TestCase):
    def test_delivery_distinguishes_paced_and_simultaneous_starts(self):
        command, env = settings("4096-32-pace")
        cfg = {"command": command, "env": env}
        check_config("refine", "4096-32-pace", cfg)
        with self.assertRaises(ValueError):
            check_config("grid", "4096-32", cfg)

    def test_confirmation_medians_exclude_continuous_traffic(self):
        rows = [
            {
                "job": "confirm",
                "mode": "burst",
                "offered": 20,
                "p95_s": p95,
                "min_tps": rate,
                "quality_pct": 96,
            }
            for p95, rate in ((4.1, 10), (4.2, 8), (4.0, 9))
        ]
        rows.extend(
            {"job": job, "mode": mode, "offered": n, "p95_s": 1.5, "queued_p95_s": 5, "max_tps": 12}
            for job, mode, n in (
                ("confirm", "sustained", 20),
                ("refine", "paced", 20),
                ("refine", "paced", 10),
                ("refine", "burst", 20),
                ("grid", "burst", 20),
            )
        )
        data = {"runs": rows, "steady": {}}
        self.assertEqual(summary(data)["medians"], {"p95_s": 4.1, "min_tps": 9, "quality_pct": 96})
        rows.pop(0)
        with self.assertRaises(ValueError):
            summary(data)

    def test_launch_arguments_are_preserved(self):
        command, env = settings("4096-32-sync-mtp")
        # Render the shell's actual argv with a stand-in for the inference process.
        env["EVAL_VLLM"] = sys.executable
        with tempfile.TemporaryDirectory() as work:
            Path(work, "serve").write_text("import json,sys; print(json.dumps(sys.argv))")
            run = subprocess.run(
                command,
                env=dict(os.environ, **env),
                cwd=work,
                capture_output=True,
                check=True,
                text=True,
            )
        argv = json.loads(run.stdout)
        self.assertIn("--no-async-scheduling", argv)
        self.assertIn("--enable-prefix-caching", argv)
        self.assertEqual(argv[argv.index("--max-num-batched-tokens") + 1], "4096")
        self.assertEqual(json.loads(argv[-1]), {"method": "mtp", "num_speculative_tokens": 1})
        self.assertEqual(env["EVAL_ARRIVAL_SPACING_S"], "0")

    def test_exclude_conflicting_or_paced_settings(self):
        for variant in ("4096-32-mtp-ngram", "4096-32-awq-wna", "4096-32-pace", "4096-32-other"):
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                settings(variant, loaded=True)

    def test_thresholds_apply_to_every_session_and_turn(self):
        row = {
            "n": 12,
            "timed_turns": 12,
            "statuses": {"stop": 12},
            "recall_pass": 2,
            "ttft_p95": 2.0,
            "session_decode_tps": {0: 80, 1: 15},
            "aggregate_output_tps": 80,
            "max_input_tokens": 25111,
        }
        self.assertTrue(describe(row, 2)["speed_and_recall"])
        for change in (
            {"timed_turns": 11},
            {"statuses": {"stop": 11, "length": 1}},
            {"recall_pass": 1},
            {"ttft_p95": 2.001},
            {"session_decode_tps": {0: 80, 1: 14.99}},
        ):
            self.assertFalse(describe(dict(row, **change), 2)["speed_and_recall"])

    def test_paced_delays_count_only_on_first_turn(self):
        rows = []
        for slot in range(2):
            for step in range(1, 7):
                start = slot * 3 + step * 2
                row = {
                    "session": slot,
                    "step": step,
                    "slot": slot,
                    "seed": slot + 1,
                    "concurrency": 2,
                    "profile": "prefix",
                    "requested_max_tokens": 400,
                    "tool_result_count": min(step, 5),
                    "prompt_tokens": 5000 * step,
                    "first_tokens": 1,
                    "output_tokens": 20,
                    "status": "stop",
                    "duration": 1,
                    "ttft": 0.5,
                    "start": start,
                    "end": start + 1,
                }
                if step == 6:
                    row["recall"] = True
                rows.append(row)
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)
            (path / "requests.jsonl").write_text("\n".join(map(json.dumps, rows)))
            (path / "resources.jsonl").touch()
            result = timing(path, "prefix", 2, "paced")
        self.assertIsNone(result["burst_pass"])
        self.assertEqual(result["p95_s"], 0.5)
        self.assertEqual(result["queued_p95_s"], 3.5)
        with self.assertRaises(ValueError):
            check_burst(rows[:-1] + [rows[0]], "prefix", 2)
        events = [
            {"event": event, "session": slot, "time": t + slot * 3}
            for slot in range(2)
            for event, t in (("start", 2), ("end", 13))
        ]
        steady = steady_state(events, rows, {"start": 2, "end": 14})
        self.assertEqual(steady["sessions"], 1)
        self.assertEqual(steady["turns"], 6)
        self.assertIsNone(steady_state(events, rows, {"start": 3, "end": 14}))
