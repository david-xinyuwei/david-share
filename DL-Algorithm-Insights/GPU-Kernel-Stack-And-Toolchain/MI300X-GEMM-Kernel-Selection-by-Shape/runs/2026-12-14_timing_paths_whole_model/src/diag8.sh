#!/usr/bin/env bash
# read-only: the gfx942 CK/Triton switch, fnuz helpers, and the triton e2e progress
cd /sgl-workspace/sglang/python/sglang
grep -rn "SGLANG_AITER_GFX942_BLOCKSCALE_USE_CK" srt/environ.py srt/envs.py 2>/dev/null | head -n 4
env | grep -E "^SGLANG|^AITER|^HIP|^ROCM" | sort | head -n 20
grep -rn "def is_fp8_fnuz" srt/utils/*.py srt/utils.py 2>/dev/null | head -n 3
grep -n "^from\|^import" kernels/ops/activation/silu_mul_fp8_group_quant.py
date -u +%T; tail -n 2 /work/progress.log; grep -v libtinfo /work/logs/e2e_triton.log | tail -n 6
