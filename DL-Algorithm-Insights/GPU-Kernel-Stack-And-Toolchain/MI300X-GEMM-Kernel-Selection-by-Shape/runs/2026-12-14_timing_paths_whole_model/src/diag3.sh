#!/usr/bin/env bash
# read-only: print the ROCm branch of DenseSiluAndMulQuant and the triton quant helper it calls
cd /sgl-workspace/sglang/python/sglang
f=srt/layers/quantization/fp8_activation.py
n=$(grep -n "class DenseSiluAndMulQuant" "$f" | cut -d: -f1)
sed -n "$((n+52)),$((n+125))p" "$f"
echo "== helper"
g=$(grep -rln "def silu_and_mul_fp8_per_tensor\|def silu_and_mul_fp8_block\|silu_and_mul_fp8" kernels/ops/quantization/aiter_fp8_quant_triton.py 2>/dev/null | head -n 1)
grep -n "^def \|dtype\|fnuz\|e4m3" kernels/ops/quantization/aiter_fp8_quant_triton.py | head -n 40
tail -n 3 /work/progress.log
