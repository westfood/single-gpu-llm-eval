"""Checks for the overnight vLLM comparison against the same six-step workload."""

import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import load
from overnight_checks import check_panel
from overnight_eval import check_nonstream, command, describe


class OvernightTests(unittest.TestCase):
    def test_detector_panel_requires_all_seeds_and_matches_saved_decisions(self):
        saved = {
            "records": [
                {
                    "id": "ifeval_3608",
                    "ok": True,
                    "detail": {"instr_total": 2, "instr_ok": 2},
                }
            ],
            "instr_total": 2,
            "instr_ok": 2,
            "ok": 1,
            "prompt_level": 100,
            "score": 100,
        }
        panel = [{"seed": i, "score": 100, "changed": []} for i in range(20)]
        panel[0].update(score=50, changed=["ifeval_3608"])
        check_panel(panel, saved)
        for change in ({"seed": 1}, {"score": 100}, {"changed": ["unexpected"]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_panel([{**panel[0], **change}, *panel[1:]], saved)

    def test_schema_only_constrains_final_turn_and_never_awards_wrong_digits(self):
        requests = []

        def fake(payload, sid, step):
            requests.append(payload.get("structured_outputs"))
            return (
                {
                    "session": sid,
                    "step": step,
                    "start": step,
                    "end": step + 1,
                    "duration": 1,
                    "ttft": 0.1,
                    "first_tokens": 1,
                    "output_tokens": 5,
                    "prompt_tokens": 17000,
                    "status": "stop",
                },
                {"role": "assistant", "content": "E-0000"},
            )

        bundle = Path(__file__).resolve().parents[1] / "test-suites/assignment/bundle"
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(load, "BUNDLE", bundle),
            patch.object(load, "sampler"),
            patch.object(load, "complete", fake),
            patch.dict(os.environ, {"EVAL_STREAM_GAPS": "0"}),
        ):
            for enabled in (False, True):
                requests.clear()
                path = Path(tmp) / str(enabled)
                load.run(
                    SimpleNamespace(
                        sessions=1,
                        profile="prefix",
                        chat=None,
                        tool_results=True,
                        final_code_schema=enabled,
                        until=None,
                        out=path,
                    )
                )
                self.assertEqual(
                    requests,
                    [None] * 5 + [{"regex": "E-[0-9]{4}"} if enabled else None],
                )
                self.assertEqual(
                    json.loads((path / "summary.json").read_text())["recall_pass"], 0
                )

    def test_nonstream_requires_visible_content(self):
        for content in [None, "", "  ", "5"]:
            body = json.dumps(
                {"choices": [{"message": {"content": content, "reasoning": "5"}}]}
            )
            with (
                self.subTest(content=content),
                patch("overnight_eval.OPENER.open", return_value=io.StringIO(body)),
            ):
                if content == "5":
                    check_nonstream()
                else:
                    with self.assertRaisesRegex(ValueError, "no visible text"):
                        check_nonstream()

    def test_compare_profiles(self):
        opts = SimpleNamespace(
            context=32768,
            batch=8192,
            memory=0.88,
            sequences=32,
            extra=[],
            nano_kv="fp8",
        )
        for model in ["granite", "nano", "q4"]:

            def launch(profile, model=model):
                return command(model, "vllm", "weights", profile, opts)

            base = launch("baseline")
            self.assertIn("127.0.0.1", base)
            disable = (
                "--disable-prefix-caching"
                if model == "q4"
                else "--no-enable-prefix-caching"
            )
            self.assertIn(disable, base)
            self.assertEqual(
                launch("prefix"),
                ["--enable-prefix-caching" if x == disable else x for x in base],
            )
            self.assertEqual(launch("slots8"), ["8" if x == "32" else x for x in base])
            self.assertEqual(
                launch("prefill2k"), ["2048" if x == "8192" else x for x in base]
            )

    def test_no_pass_for_caps_missing_tokens_or_insufficient_context(self):
        rows = [
            {
                "session": n,
                "step": step,
                "status": "stop",
                "duration": 2,
                "ttft": 1,
                "output_tokens": 21,
                "first_tokens": 1,
                "start": step * 2,
                "end": step * 2 + 2,
                "prompt_tokens": 3000 * step,
                "recall": step == 6,
            }
            for n in range(2)
            for step in range(1, 7)
        ]
        with patch("overnight_eval.lines", return_value=rows):
            self.assertTrue(describe(Path("."), 2)["passed"])
            for item in [
                {"status": "length"},
                {"first_tokens": None},
                {"recall": False},
                {"prompt_tokens": 15999},
                {"output_tokens": 1, "duration": 5},
            ]:
                old = rows[-1]
                rows[-1] = {**old, **item}
                with self.subTest(item=item):
                    self.assertFalse(describe(Path("."), 2)["passed"])
                rows[-1] = old
