# Sourced only for the isolated Qwen4 environment. No system driver changes.
export EVAL_VLLM="$work/q4/bin/vllm"
export LD_LIBRARY_PATH="$work/compat/usr/local/cuda-13.0/compat${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export CUDA_HOME="$work/q4/lib/python3.12/site-packages/nvidia/cu13"
export VLLM_USE_RUST_FRONTEND=0
export VLLM_CACHE_ROOT="$work/cache/vllm"
export TORCHINDUCTOR_CACHE_DIR="$work/cache/inductor"
export TRITON_CACHE_DIR="$work/cache/triton"
export FLASHINFER_WORKSPACE_BASE="$work/cache/flashinfer"
