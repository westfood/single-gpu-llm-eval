"""Run the real capacity calculation on invented timings without a model or test bundle."""

from capacity import decide
from load import summarize


def demo():
    measurements = {}
    for level in (1, 5, 10, 20):
        rows = []
        delay = 0.1 * level
        for session in range(level):
            for step in range(1, 7):
                start = step * (delay + 1)
                row = {
                    "session": session,
                    "step": step,
                    "status": "stop",
                    "start": start,
                    "end": start + delay + 1,
                    "duration": delay + 1,
                    "ttft": delay,
                    "output_tokens": 31 - level,
                    "first_tokens": 1,
                    "prompt_tokens": 3000 * step,
                }
                if step == 6:
                    row["recall"] = True
                rows.append(row)
        measurements[f"demo-agent-{level}"] = summarize(rows)
    return decide(
        {
            "performance": measurements,
            "overlap": {"profile": "demo"},
            "quality": {"demo": {"accepted": True}, "loaded20": {"accepted": True}},
        }
    )


if __name__ == "__main__":
    print("Synthetic demonstration only. Both quality gates are assumed to pass.")
    result = demo()
    for level, row in result["levels"].items():
        print(
            f"{level:2} sessions   {row['slowest_session_tps']:5.1f} tok/s minimum   "
            f"{'pass' if row['accepted'] else 'fail'}"
        )
    print("Synthetic capacity:", result["highest_passing"])
