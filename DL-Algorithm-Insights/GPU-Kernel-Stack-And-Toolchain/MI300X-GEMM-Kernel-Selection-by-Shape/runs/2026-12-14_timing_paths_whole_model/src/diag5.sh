#!/usr/bin/env bash
# read-only: _forward_decode_aiter and the aiter quant it uses
cd /sgl-workspace/sglang/python/sglang
f=srt/layers/quantization/fp8_activation.py
n=$(grep -n "    def _forward_decode_aiter" "$f" | head -n 1 | cut -d: -f1)
sed -n "$((n)),$((n+55))p" "$f"
echo "== fp8 dtype in sglang for hip"
grep -rn "^fp8_dtype\|^_fp8_dtype\|fp8_dtype = " srt/layers/quantization/fp8_kernel.py srt/layers/quantization/fp8_utils.py kernels/ops/quantization/fp8_kernel.py 2>/dev/null | head -n 8
date -u +%T; tail -n 3 /work/progress.log; tail -n 2 /work/logs/e2e_triton.log
