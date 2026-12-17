#!/usr/bin/env bash
# Max-Achievable FLOPs (MAF) on one MI300X with hipblaslt-bench.
# The commands are AMD's, from the ROCm blog "Measuring Max-Achievable FLOPs - Part 2", Appendix B, with
# HIPBLASLT_BENCH_FREQ=1 as in its "Frequency" section. The control cases change only what their name says.
# usage: bash maf_bench.sh <case>
#   bf16 | fp16 | fp8          the Appendix B command of that precision
#   bf16_xcd                   bf16 with HIPBLASLT_BENCH_FREQ_ALL=1: the clock of each of the 8 XCDs
#   bf16_zero                  bf16 with --initialization zero (every input is 0)
#   fp8_4096 | fp8_4096_zero   FP8, M = N = K = 4096, trig_float vs zero (the blog's footnote [1])
#   *_long                     the same with 10 times the iterations, about 8 s, for the amd-smi time series
# BENCH = path of hipblaslt-bench (default: hipblaslt-bench on PATH). NOFREQ=1 drops HIPBLASLT_BENCH_FREQ.
set -u
B=${BENCH:-hipblaslt-bench}
F=HIPBLASLT_BENCH_FREQ=1
[ -n "${NOFREQ:-}" ] && F=NOFREQ=1
run() { echo "\$ $*"; env "$@"; }
BF16="--a_type bf16_r --b_type bf16_r --c_type bf16_r --d_type bf16_r --compute_type f32_r"
FP16="--a_type f16_r --b_type f16_r --c_type f16_r --d_type f16_r --compute_type f32_r"
FP8="--a_type f8_fnuz_r --b_type f8_fnuz_r --c_type f8_fnuz_r --d_type f8_fnuz_r --compute_type f32_r"
COMMON="--alpha 1 --beta 0 --transA N --transB N"
TAIL="--function matmul --rotating 512 --use_gpu_timer"
case "$1" in
bf16)            run $F $B -m 4096 -n 4864 -k 32896 $COMMON --initialization trig_float --iters 431 --cold_iters 87 $BF16 $TAIL ;;
fp16)            run $F $B -m 4096 -n 4864 -k 32896 $COMMON --initialization trig_float --iters 466 --cold_iters 94 $FP16 $TAIL ;;
fp8)             run $F $B -m 4096 -n 3648 -k 32896 $COMMON --initialization trig_float --iters 1324 --cold_iters 265 $FP8 $TAIL ;;
bf16_xcd)        run HIPBLASLT_BENCH_FREQ_ALL=1 $B -m 4096 -n 4864 -k 32896 $COMMON --initialization trig_float --iters 431 --cold_iters 87 $BF16 $TAIL ;;
bf16_zero)       run $F $B -m 4096 -n 4864 -k 32896 $COMMON --initialization zero --iters 431 --cold_iters 87 $BF16 $TAIL ;;
fp8_4096)        run $F $B -m 4096 -n 4096 -k 4096 $COMMON --initialization trig_float --iters 8000 --cold_iters 1600 $FP8 $TAIL ;;
fp8_4096_zero)   run $F $B -m 4096 -n 4096 -k 4096 $COMMON --initialization zero --iters 8000 --cold_iters 1600 $FP8 $TAIL ;;
bf16_long)       run $F $B -m 4096 -n 4864 -k 32896 $COMMON --initialization trig_float --iters 4310 --cold_iters 87 $BF16 $TAIL ;;
bf16_zero_long)  run $F $B -m 4096 -n 4864 -k 32896 $COMMON --initialization zero --iters 4310 --cold_iters 87 $BF16 $TAIL ;;
fp8_4096_long)   run $F $B -m 4096 -n 4096 -k 4096 $COMMON --initialization trig_float --iters 80000 --cold_iters 1600 $FP8 $TAIL ;;
fp8_4096_zero_long) run $F $B -m 4096 -n 4096 -k 4096 $COMMON --initialization zero --iters 80000 --cold_iters 1600 $FP8 $TAIL ;;
*) echo "unknown case: $1" >&2; exit 2 ;;
esac
