#!/usr/bin/env bash
# Run on the GPU host with the private, extracted inputs already in place.
set -euo pipefail
umask 077
script_dir=$(cd "$(dirname "$0")" && pwd)
read -r uv_version uv_checksum scorer_python < <(python3 "$script_dir/runtime.py" pins)
root=${EVAL_ROOT:-"$HOME/llm-eval"}
runtime="$root/runtime"
mkdir -p "$runtime/weights" "$root/runs"
cd "$runtime"
if [[ ! -x uv-x86_64-unknown-linux-gnu/uv ]]; then
  archive=uv-x86_64-unknown-linux-gnu.tar.gz
  curl -fsSL --retry 3 "https://github.com/astral-sh/uv/releases/download/$uv_version/$archive" -o "$archive.part"
  printf '%s  %s\n' "$uv_checksum" "$archive.part" | sha256sum -c -
  tar -xzf "$archive.part"
  rm "$archive.part"
fi
uv="$runtime/uv-x86_64-unknown-linux-gnu/uv"
python3 "$script_dir/runtime.py" sync "$uv" "$runtime/serving" "${EVAL_SERVING_LOCK:-$script_dir/serving.lock}"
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
"$uv" python install "$scorer_python"
py=$("$uv" python find --managed-python "$scorer_python")
cd "$root/private/bundle"
sha256sum -c SHA256SUMS --quiet
PATH="$(dirname "$py"):$PATH" bash instalace_offline.sh
