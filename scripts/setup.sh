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
  curl -fsSL --retry 3 https://github.com/astral-sh/uv/releases/download/0.8.22/uv-x86_64-unknown-linux-gnu.tar.gz | tar xz
fi
uv="$runtime/uv-x86_64-unknown-linux-gnu/uv"
[[ -x serving/bin/python ]] || "$uv" venv --python /usr/bin/python3 serving
"$uv" pip sync --python serving/bin/python "$script_dir/serving.lock"
base=https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/resolve/989aa7980e4cf806f80c7fef2b1adb7bc71aa306
for file in LICENSE config.json tokenizer_config.json generation_config.json merges.txt tokenizer.json vocab.json model.safetensors; do
  if [[ ! -s weights/$file ]]; then
    curl -fsSL --retry 3 "$base/$file" -o "weights/$file.part"
    mv "weights/$file.part" "weights/$file"
  fi
done
"$uv" python install 3.13.7
py=$("$uv" python find --managed-python 3.13.7)
cd "$root/private/bundle"
sha256sum -c SHA256SUMS --quiet
PATH="$(dirname "$py"):$PATH" bash instalace_offline.sh
