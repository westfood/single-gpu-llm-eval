#!/usr/bin/env bash
# Run on the GPU host with the private, extracted inputs already in place.
set -euo pipefail
umask 077
script_dir=$(cd "$(dirname "$0")" && pwd)
root=${EVAL_ROOT:-"$HOME/llm-eval"}
runtime="$root/runtime"
mkdir -p "$runtime/weights" "$root/runs"
cd "$runtime"
if [[ ! -x uv-x86_64-unknown-linux-gnu/uv ]]; then
  archive=uv-x86_64-unknown-linux-gnu.tar.gz
  curl -fsSL --retry 3 "https://github.com/astral-sh/uv/releases/download/0.8.22/$archive" -o "$archive.part"
  printf '%s  %s\n' 741ff1f5742c5a4a25d2f829e8395355e43f7a5ae2ebc6368e9ae2df0efb69cf "$archive.part" | sha256sum -c -
  tar -xzf "$archive.part"
  rm "$archive.part"
fi
uv="$runtime/uv-x86_64-unknown-linux-gnu/uv"
if [[ ! -x serving/bin/python ]]; then
  "$uv" python install 3.12.3
  serving_python=$("$uv" python find --managed-python 3.12.3)
  "$uv" venv --python "$serving_python" serving
fi
"$uv" pip sync --python serving/bin/python "${EVAL_SERVING_LOCK:-$script_dir/serving.lock}"
if [[ ${EVAL_PREPARE_35B:-0} == 1 ]]; then
  python3 "$script_dir/comparison_weights.py" "$runtime" qwen35-moe
else
  base=https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/resolve/989aa7980e4cf806f80c7fef2b1adb7bc71aa306
  for file in LICENSE config.json tokenizer_config.json generation_config.json merges.txt tokenizer.json vocab.json model.safetensors; do
    if [[ ! -s weights/$file ]]; then
      curl -fsSL --retry 3 "$base/$file" -o "weights/$file.part"
      mv "weights/$file.part" "weights/$file"
    fi
  done
  printf '%s  %s\n' dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee weights/model.safetensors | sha256sum -c -
fi
"$uv" python install 3.13.7
py=$("$uv" python find --managed-python 3.13.7)
cd "$root/private/bundle"
sha256sum -c SHA256SUMS --quiet
PATH="$(dirname "$py"):$PATH" bash instalace_offline.sh
