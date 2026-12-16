#!/usr/bin/env bash
# read-only: output dtype of silu_mul_fp8_group_quant, and the switches that allow this fusion
cd /sgl-workspace/sglang/python/sglang
g=kernels/ops/activation/silu_mul_fp8_group_quant.py
echo "== $g"
grep -n "dtype\|fnuz\|e4m3\|^def \|FP8_MAX\|fp8_max" "$g" | head -n 30
echo "== fp8_group_quant_fusion_allowed / aiter_takes_fp8_group_input / aiter_prefers_bf16_input"
for fn in fp8_group_quant_fusion_allowed aiter_takes_fp8_group_input aiter_prefers_bf16_input; do
  h=$(grep -rln "def $fn" srt kernels | head -n 1)
  n=$(grep -n "def $fn" "$h" | head -n 1 | cut -d: -f1)
  echo "-- $h:$n"
  sed -n "$((n)),$((n+22))p" "$h"
done
date -u +%T; tail -n 2 /work/progress.log
