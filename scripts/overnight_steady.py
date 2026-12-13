"""Repeat the selected configuration and measure ten minutes without a competing scorer."""

import argparse
import os
from pathlib import Path

from cra_checks import require, verify_load
from experiment import measure, save, serving
from overnight_eval import check_nonstream, describe, warmup_session
from results import lines, read
from tune_35b import sustain
from tune_35b_report import steady_state


def verify_traffic(path, profile):
    events = lines(path / "sessions.jsonl")
    rows = lines(path / "requests.jsonl")
    window = read(path / "window.json")
    require(600 <= window["end"] - window["start"] < 601, "Wrong duration")
    overlap = verify_load(
        {
            "profile": profile,
            "quality_start": window["start"],
            "quality_end": window["end"],
        },
        events,
        rows,
    )
    return {"steady": steady_state(events, rows, window), "overlap": overlap}


def run(source, out):
    profile = read(source / "selection.json")["profile"]
    cfg = read(source / "configuration.json")
    launch = cfg["launches"][profile]
    require(
        launch == read(source / f"{profile}-launch.json")
        and launch[0] == os.environ["EVAL_VLLM"]
        and os.environ["EVAL_PORT"] == "8142",
        "Mismatched launch",
    )
    os.environ.update(
        EVAL_LINKED_TOOL_RESULTS="1",
        EVAL_STREAM_GAPS="1",
        EVAL_ARRIVAL_SPACING_S="0",
        EVAL_FINAL_CODE_SCHEMA="1" if cfg["final_code_schema"] else "0",
    )
    out.mkdir(parents=True, exist_ok=False)
    save(out / f"{profile}-launch.json", launch)
    with serving(profile, out, launch=launch):
        check_nonstream()
        warmup_session(out, profile)
        for rep in range(1, 4):
            path = out / f"repeat-{rep}"
            path.mkdir()
            measure(path, profile, 20)
            print(rep, describe(path / f"{profile}-agent-20", 20), flush=True)
        sustain(out, profile, 600)
    result = verify_traffic(out / "traffic20", profile)
    print(result["steady"], flush=True)
    save(out / "steady.json", result)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("source", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    run(args.source, args.out)
