"""Measure the selected Qwen service through the protected local proxy inside its GPU lease."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile

from experiment import save
from load import ROOT, URL
from qwen_finalist import launcher, open_service
from qwen_reasoning_comparison import WORK


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    args = parser.parse_args()
    if os.environ.get("EVAL_PORT") != "8142":
        parser.error("Use the existing exclusive GPU supervisor")
    model = "35b-awq-off"
    run = WORK / "assignment" / model
    if not (run / "full-load.done").is_file():
        parser.error("Complete the selected assignment run first")
    profile = json.loads((run / "selection.json").read_text())["profile"]
    cases = [json.loads(line) for line in args.cases.read_text().splitlines() if line.strip()]
    if len(cases) != 20 or len({c["id"] for c in cases}) != 20:
        parser.error("Expected the 20 matched customer cases")
    out = ROOT / "gateway" / "results"
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Private logs and launch metadata survive failures for diagnosis. Publish the redacted summary only.
    with tempfile.NamedTemporaryFile(dir=out, suffix=".json", mode="w+") as output:
        os.environ["EVAL_BACKEND_KEY"] = os.environ["VLLM_API_KEY"] = secrets.token_urlsafe(32)
        os.environ["EVAL_BACKEND_URL"] = URL + "/v1"
        with launcher(model, out, False) as launch, open_service(out, profile, launch):
            subprocess.run(["bash", str(Path(__file__).with_name("run-pilot.sh")), "--measure",
                            str(args.cases.resolve())], stdout=output, check=True)
        output.seek(0)
        data = json.load(output)
        if data["pairs"] != len(cases) or len(data["requests"]) != 2 * len(cases):
            raise ValueError("Incomplete paired measurement")
        save(out / "overhead.json", dict(model=model, profile=profile, **data))


if __name__ == "__main__":
    main()
