"""Published checkpoint revisions used for the cross-family Czech comparison."""

import sys
from pathlib import Path

from comparison_weights import fetch

CHECKPOINTS = {
    "gemma": (
        "google/gemma-4-31B-it-qat-w4a16-ct",
        "52f3f65bc7a02d555763bc923bd1d9094898219d",
    ),
    "mistral": (
        "RedHatAI/Mistral-Small-3.2-24B-Instruct-2506-FP8",
        "4b2b248b4b452f7ba93e1c7c757c3df261672d67",
    ),
    "llama": (
        "NousResearch/Meta-Llama-3.1-8B-Instruct",
        "d10aef7999a2b5ba950ab3974312feeedbfe0b77",
    ),
    "ctu": (
        "ctu-aic/Llama-3.1-8B-Instruct_it-mix",
        "6087c9ab5d24c4b716994d9e38c51a983ddf507b",
    ),
}

if __name__ == "__main__":
    for key in sys.argv[2:]:
        fetch(Path(sys.argv[1]), key, CHECKPOINTS[key])
