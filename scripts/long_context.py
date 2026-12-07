"""Probe absolute prompt lengths on an OpenAI completions endpoint, one user at a time."""

import argparse
import hashlib
import json
import random
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

# Exact prompt sizes. The review endpoint also needs room for generated tokens.
REVIEW_INPUTS = (1024, 4096, 8192, 16384, 24576, 32000)
PROFILES = {
    "review": REVIEW_INPUTS,
    "native": (*REVIEW_INPUTS, 65536, 131072),
    # Direct checks at the supplied replay's p95 and just above its largest prompt.
    "review-tail": (25800, 26080),
}


def build_prompt(tokenizer, size, seed):
    rng = random.Random(seed)
    codes = [f"REF-{n:07d}" for n in rng.sample(range(1_000_000, 10_000_000), 3)]
    placeholder = "___LOG_BODY___"
    message = (
        "V deníku jsou tři schválené záznamy označené ALFA, BETA a GAMA.\n"
        + placeholder
        + "\nVypište pouze schválené kódy pro ALFA, BETA a GAMA v tomto pořadí,"
        " každý na samostatném řádku, přesně ve tvaru REF- a sedm číslic."
    )
    template = tokenizer.apply_chat_template(
        [{"role": "user", "content": message}],
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    head, tail = template.split(placeholder)

    def encode(text):
        return tokenizer.encode(text, add_special_tokens=False)

    prompt, suffix = encode(head), encode(tail)
    markers = [
        encode(f"\nSCHVÁLENO {tag}: {code}\n")
        for tag, code in zip(("ALFA", "BETA", "GAMA"), codes)
    ]
    starts = [int(size * depth) for depth in (0.10, 0.50, 0.90)]
    if not (
        len(prompt) <= starts[0] and starts[-1] + len(markers[-1]) + len(suffix) <= size
    ):
        raise ValueError("Tier is too small for the formatted probe")
    for start, marker in zip([*starts, size - len(suffix)], [*markers, suffix]):
        while len(prompt) < start:
            count = min(512, 1 + (start - len(prompt)) // 12)
            text = "".join(
                f"Záznam {rng.randrange(10**7):07d}, uzel {rng.randrange(800)}: "
                f"{rng.choice(('kontrola napájení', 'revize linky', 'měření odezvy', 'výměna zdroje'))}.\n"
                for _ in range(count)
            )
            prompt.extend(encode(text)[: start - len(prompt)])
        prompt.extend(marker)
    assert len(prompt) == size
    return prompt, codes, starts


def probe(url, model, ids, expected, reserve, timeout):
    payload = {
        "model": model,
        "prompt": ids,
        "temperature": 0,
        "max_tokens": reserve,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    req = urllib.request.Request(
        url.rstrip("/") + "/completions",
        json.dumps(payload).encode(),
        {"Content-Type": "application/json"},
    )
    start = time.monotonic()
    first = None
    parts = []
    usage = {}
    finished = None
    done = False
    result = {"status": "incomplete"}
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            for line in response:
                if not line.startswith(b"data:"):
                    continue
                data = line[5:].strip()
                if data == b"[DONE]":
                    done = True
                    break
                chunk = json.loads(data)
                if chunk.get("error"):
                    result["error"] = str(chunk["error"])[:800]
                    break
                usage = chunk.get("usage") or usage
                for choice in chunk.get("choices", []):
                    if choice.get("text"):
                        if first is None:
                            first = time.monotonic() - start
                        parts.append(choice["text"])
                    finished = choice.get("finish_reason") or finished
            if done and finished in ("stop", "length") and first is not None:
                result["status"] = "generated"
    except urllib.error.HTTPError as error:
        result.update(
            status="rejected",
            http=error.code,
            error=error.read(1200).decode(errors="replace"),
        )
    except (OSError, ValueError) as error:
        result.update(status="transport_error", error=str(error))
    reply = "".join(parts)
    found = re.findall(r"REF-[0-9]{7}(?![0-9])", reply)
    exact = result["status"] == "generated" and usage.get("prompt_tokens") == len(ids)
    result.update(
        ttft_s=first,
        elapsed_s=time.monotonic() - start,
        finish_reason=finished,
        usage=usage,
        reply=reply,
        retrieved=found,
        exact_input_verified=exact,
        ordered_recall=(found == expected) if exact else None,
    )
    return result


def main(args):
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
    sizes = list(PROFILES[args.profile] if args.profile else args.input_tokens)
    if args.repetitions < 1:
        raise ValueError("Repetitions must be positive")
    if args.warmup:
        measure(args, tokenizer, [4096], args.seed + 1000000, args.output / "warmup")
    for run in range(args.repetitions):
        order = sizes.copy()
        if run:
            random.Random(args.seed + run).shuffle(order)
        output = args.output if args.repetitions == 1 else args.output / f"rep{run + 1}"
        measure(args, tokenizer, order, args.seed + run, output)


def measure(args, tokenizer, sizes, base_seed, output):
    output.mkdir(parents=True, exist_ok=True)
    for size in sizes:
        if size <= 0 or args.reserve <= 0:
            raise ValueError("Token budgets must be positive")
        path = output / f"{size}.json"
        if path.exists():
            raise FileExistsError(f"Existing measurement: {path}")
        seed = base_seed + size
        ids, codes, offsets = build_prompt(tokenizer, size, seed)
        digest = hashlib.sha256(
            json.dumps(ids, separators=(",", ":")).encode()
        ).hexdigest()
        result = probe(args.url, args.model, ids, codes, args.reserve, args.timeout)
        result.update(
            input_tokens=size,
            output_allowance=args.reserve,
            seed=seed,
            expected=codes,
            marker_positions=offsets,
            input_ids_sha256=digest,
            deployment=args.deployment,
        )
        pending = path.with_suffix(".tmp")
        pending.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
        pending.replace(path)
        print(
            size,
            result["status"],
            result["ttft_s"],
            result["ordered_recall"],
            flush=True,
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--url", required=True, help="Local endpoint base, including /v1")
    cli.add_argument("--model", default="local-model")
    cli.add_argument("--tokenizer", type=Path, required=True)
    cli.add_argument("--deployment", required=True)
    sizes = cli.add_mutually_exclusive_group(required=True)
    sizes.add_argument("--input-tokens", nargs="+", type=int)
    sizes.add_argument("--profile", choices=PROFILES)
    cli.add_argument("--repetitions", type=int, default=1)
    cli.add_argument(
        "--warmup", action="store_true", help="Run a separate 4096-token prompt first"
    )
    cli.add_argument("--reserve", type=int, default=400)
    cli.add_argument(
        "--timeout", type=int, default=3600, help="Socket read timeout in seconds"
    )
    cli.add_argument("--seed", type=int, default=42)
    cli.add_argument("--output", type=Path, required=True)
    main(cli.parse_args())
