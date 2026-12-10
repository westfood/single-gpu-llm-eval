"""Start the pinned 35B service for the supplemental token-budget experiment."""

import os
import subprocess
import sys
from pathlib import Path

from experiment import serving
from load import ROOT
from qwen_reasoning_comparison import configuration

if __name__ == "__main__":
    if os.environ.get("EVAL_PORT") != "8142":
        raise SystemExit("Run under frontier_service.sh")
    out = ROOT / "reasoning-budget"
    os.environ["EVAL_THINKING_BUDGET_CONTROL"] = "1"
    with configuration("35b-awq-thinking", out) as launch:
        launch[1] = str(Path(__file__).with_name("serve.sh"))
        with serving("budget", out, launch=launch):
            subprocess.run(
                [
                    sys.executable,
                    "-u",
                    str(Path(__file__).with_name("reasoning_budget.py")),
                ],
                check=True,
            )
