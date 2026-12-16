#!/usr/bin/env bash
# read-only: where does "Weights and activations should have the same dtype" come from, and what feeds down_proj
cd /sgl-workspace
echo "== error text"
grep -rn "Weights and activations" aiter/aiter aiter/csrc sglang/python/sglang 2>/dev/null | head -n 8
echo "== aiter gemm_a8w8_blockscale_bpreshuffle python entry"
grep -n "def gemm_a8w8_blockscale_bpreshuffle\b\|def gemm_a8w8_blockscale_bpreshuffle(" aiter/aiter/ops/gemm_op_a8w8.py | head -n 5
echo "== sglang aiter_w8a8_block_fp8_linear"
grep -n "def aiter_w8a8_block_fp8_linear" -A 45 sglang/python/sglang/srt/layers/quantization/fp8_utils.py | head -n 70
echo "== qwen3 / qwen2 MLP forward"
grep -n "class Qwen2MLP" -A 60 sglang/python/sglang/srt/models/qwen2.py | grep -n "def forward\|act_fn\|down_proj\|quant\|fp8" | head -n 20
echo "== fp8 dtype"
python3 - <<'EOF' 2>&1 | grep -v libtinfo
import torch
from aiter import dtypes
print("aiter dtypes.fp8 =", dtypes.fp8)
EOF
tail -n 3 /work/progress.log
