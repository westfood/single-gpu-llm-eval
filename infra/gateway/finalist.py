"""Measure the selected Qwen service through the protected local proxy inside its GPU lease."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
from contextlib import nullcontext

from experiment import save
from load import ROOT, URL
from qwen_finalist import launcher, open_service
from qwen_reasoning_comparison import WORK


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path, nargs="?")
    parser.add_argument("--assignment-dir", type=Path, help="Reuse a completed CRA 35B run and its supplied Czech prompts")
    args = parser.parse_args()
    if bool(args.cases) == bool(args.assignment_dir):
        parser.error("Provide either a cases file or --assignment-dir")
    if os.environ.get("EVAL_PORT") != "8142":
        parser.error("Use the existing exclusive GPU supervisor")
    model = "35b-awq-off"
    run = args.assignment_dir or WORK / "assignment" / model
    if not (run / "full-load.done").is_file():
        parser.error("Complete the selected assignment run first")
    profile = json.loads((run / "selection.json").read_text())["profile"]
    if args.assignment_dir:
        cfg = json.loads((run / "configuration.json").read_text())
        from comparison_weights import CHECKPOINTS
        if (cfg["weights"]["model"], cfg["weights"]["revision"]) != CHECKPOINTS["qwen35-moe"]:
            parser.error("Expected the selected AWQ checkpoint")
        os.environ.update(EVAL_FAMILY="qwen35-moe", EVAL_ENABLE_THINKING="0",
                          EVAL_ATTENTION_BACKEND="FLASHINFER", EVAL_CRA_FAIRNESS="1",
                          EVAL_WEIGHTS=str(ROOT / "runtime/qwen35-moe"),
                          EVAL_VLLM=str(ROOT / "runtime/serving/bin/vllm"))
        args.cases = ROOT / "private/bundle/data/cs_50.jsonl"
        script = Path(__file__).resolve().parents[2] / "scripts/serve.sh"
        service = nullcontext(lambda selected: ["bash", str(script), selected])
        out = run.parent / "bonus/live"
    else:
        out = ROOT / "gateway" / "results"
        service = launcher(model, out, False)
    cases = [json.loads(line) for line in args.cases.read_text().splitlines() if line.strip()]
    expected = 50 if args.assignment_dir else 20
    if len(cases) != expected or len({c["id"] for c in cases}) != expected:
        parser.error(f"Expected {expected} unique cases")
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Private logs and launch metadata survive failures for diagnosis. Publish the redacted summary only.
    with tempfile.NamedTemporaryFile(dir=out, suffix=".json", mode="w+") as output:
        os.environ["EVAL_BACKEND_KEY"] = os.environ["VLLM_API_KEY"] = secrets.token_urlsafe(32)
        os.environ["EVAL_BACKEND_URL"] = URL + "/v1"
        with service as launch, open_service(out, profile, launch):
            subprocess.run(["bash", str(Path(__file__).with_name("run-pilot.sh")), "--measure",
                            str(args.cases.resolve())], stdout=output, check=True)
        output.seek(0)
        data = json.load(output)
        if data["pairs"] != len(cases) or len(data["requests"]) != 2 * len(cases):
            raise ValueError("Incomplete paired measurement")
        if args.assignment_dir:
            from cra_checks import check_contention
            check_contention(data["contention"]["waves"])
        save(out / "overhead.json", dict(model=model, profile=profile, **data))


if __name__ == "__main__":
    main()
