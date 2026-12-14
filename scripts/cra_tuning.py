"""Verify the additional vLLM trials separately from the CRA capacity decision."""

from statistics import median

from capacity import MAX_TTFT_SECONDS, MIN_USER_TPS
from cra_checks import require
from cra_protocol import LEVELS, RUN_FILES
from results import read
from tune_35b_report import trial

TRIALS = (
    ("grid", "4096-32"),
    ("refine", "4096-32-pace"),
    ("refine", "4096-32-ssm"),
    ("confirm", "4096-32-ssm"),
)


def files():
    """Only these four measured trials and their frozen source snapshots go to CRA."""
    yield "reference.json"
    for job in sorted({job for job, _ in TRIALS}):
        yield f"{job}-audit.json"
        yield f"{job}-replay.log"
        for name in ("serve.sh", "experiment.py", "load.py", "hybrid_compare.py", "tune_35b.py"):
            yield f"{job}-source/{name}"
    for job, profile in TRIALS:
        path = f"{job}/{profile}"
        for name in (
            "config.json",
            "complete",
            "ticket.json",
            "gate.json",
            "launch.txt",
            f"quality/{profile}.json",
        ):
            yield f"{path}/{name}"
        repeats = 3 if job == "confirm" else 1
        for rep in range(1, repeats + 1):
            for n in LEVELS:
                for name in RUN_FILES:
                    yield f"{path}/r{rep}/{profile}-agent-{n}/{name}"
        if job == "confirm":
            yield f"{path}/steady.json"
            for name in (*RUN_FILES, "window.json"):
                yield f"{path}/traffic20/{name}"


def check_config(job, profile, cfg):
    env = cfg["env"]
    command = ["prefix"]
    if profile.endswith("-ssm"):
        command.extend(["--mamba-ssm-cache-dtype", "float16"])
    require(
        cfg["command"][2:] == command
        and env["EVAL_FAMILY"] == "qwen35-moe"
        and env["EVAL_ENABLE_THINKING"] == "0"
        and env["EVAL_MAX_BATCHED_TOKENS"] == "4096"
        and env["EVAL_MAX_NUM_SEQS"] == "32"
        and env["EVAL_ATTENTION_BACKEND"] == "FLASHINFER"
        and not env["EVAL_KV_CACHE_DTYPE"]
        and not env["EVAL_QUANTIZATION"]
        and env["EVAL_LINKED_TOOL_RESULTS"] == "1"
        and env["EVAL_ARRIVAL_SPACING_S"] == ("0.35" if profile.endswith("-pace") else "0")
        and cfg.get("repeats", 1) == (3 if job == "confirm" else 1)
        and cfg.get("sustain_seconds", 0) == (600 if job == "confirm" else 0)
        and not cfg.get("loaded"),
        f"Unexpected configuration for {job}/{profile}",
    )


def build(run):
    root = run / "tuning"
    require(
        read(root / "reference.json") == read(run / "configuration.json"),
        "The trials must use the same model and CRA inputs",
    )
    refs = [run / f"quality/baseline-{i}.json" for i in range(1, 4)]
    rows = []
    for job, profile in TRIALS:
        path = root / job / profile
        check_config(job, profile, read(path / "config.json"))
        for row in trial(root, job, path, refs, verify_steady=True):
            require(
                row["recall"] == row["sessions"]
                and row["stops"] == row["turns"]
                and row["peak_input"] >= 16000,
                "Incomplete tuning workload",
            )
            if row["mode"] != "sustained":
                require(
                    row["quality_ok"] and row["strict_replay"] and row["errors"] == 0,
                    "Reassess the quality of the tuning trial",
                )
            if row["mode"] == "burst":
                require(
                    row["burst_pass"] == (row["offered"] <= 5), "Reassess simultaneous capacity"
                )
            rows.append(row)
    steady = read(root / "confirm/4096-32-ssm/steady.json")
    require(
        steady
        and steady["recall"] == steady["sessions"]
        and not steady["users_ge_15"]
        and steady["p95_s"] <= MAX_TTFT_SECONDS,
        "Reassess sustained traffic",
    )
    return {"runs": rows, "steady": steady}


def summary(data):
    rows = data["runs"]
    bursts = [
        r for r in rows if r["job"] == "confirm" and r["mode"] == "burst" and r["offered"] == 20
    ]
    require(len(bursts) == 3, "Three confirmation bursts required")

    def select(job, mode, n=20):
        (row,) = [r for r in rows if r["job"] == job and r["mode"] == mode and r["offered"] == n]
        return row

    pace = select("refine", "paced")
    require(
        pace["p95_s"] <= MAX_TTFT_SECONDS < pace["queued_p95_s"] and pace["max_tps"] < MIN_USER_TPS,
        "Reassess the effect of pacing",
    )
    return {
        "batch": select("grid", "burst"),
        "paced": pace,
        "paced10": select("refine", "paced", 10),
        "initial": select("refine", "burst"),
        "traffic": select("confirm", "sustained"),
        "steady": data["steady"],
        "bursts": bursts,
        "medians": {
            key: median(r[key] for r in bursts) for key in ("p95_s", "min_tps", "quality_pct")
        },
    }
