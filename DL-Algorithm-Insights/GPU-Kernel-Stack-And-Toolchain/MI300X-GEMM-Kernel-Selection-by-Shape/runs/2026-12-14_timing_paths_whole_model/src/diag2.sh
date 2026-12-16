#!/usr/bin/env bash
# read-only: the fused SiLU*mul + FP8 quant that feeds down_proj during decode
cd /sgl-workspace/sglang/python/sglang
f=$(grep -rln "class DenseSiluAndMulQuant" srt | head -n 1)
echo "== $f"
n=$(grep -n "class DenseSiluAndMulQuant" "$f" | cut -d: -f1)
sed -n "$((n)),$((n+90))p" "$f" | grep -n "def \|dtype\|fp8\|fnuz\|e4m3\|quant\|aiter\|enabled\|_use\|return" | head -n 60
echo "== which models use it"
grep -rln "DenseSiluAndMulQuant" srt/models | head -n 10
echo "== fp8_dtype definitions near it"
grep -n "fp8_dtype\s*=\|float8_e4m3fn\b\|float8_e4m3fnuz" "$f" | head -n 12
tail -n 4 /work/progress.log
