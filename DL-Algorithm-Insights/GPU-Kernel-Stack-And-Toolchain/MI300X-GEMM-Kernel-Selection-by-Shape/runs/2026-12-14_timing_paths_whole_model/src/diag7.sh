#!/usr/bin/env bash
# read-only: how aiter_w8a8_block_fp8_linear takes a pre-quantized input on gfx942, and the scale-layout helpers
cd /sgl-workspace/sglang/python/sglang
f=srt/layers/quantization/fp8_utils.py
sed -n '2276,2335p' "$f"
for fn in emit_transposed_bpreshuffle_scale view_aiter_fused_rms_transposed_fp8_scale; do
  n=$(grep -n "def $fn" "$f" | head -n 1 | cut -d: -f1)
  echo "-- $fn at $n"
  sed -n "$((n)),$((n+16))p" "$f"
done
g=kernels/ops/activation/silu_mul_fp8_group_quant.py
echo "-- $g 40-75"
sed -n '40,75p' "$g"
date -u +%T; tail -n 2 /work/progress.log
