#!/usr/bin/env bash
# read-only: the aiter group-quant branch of forward_decode, and the helper it calls
cd /sgl-workspace/sglang/python/sglang
f=srt/layers/quantization/fp8_activation.py
n=$(grep -n "    def forward_decode" "$f" | head -n 1 | cut -d: -f1)
sed -n "$((n)),$((n+60))p" "$f"
echo "== git"
cd /sgl-workspace/sglang && git log -1 --format='%H %ci' 2>/dev/null; git log -3 --format='%h %ci %s' -- python/sglang/srt/layers/quantization/fp8_activation.py 2>/dev/null
tail -n 3 /work/progress.log
