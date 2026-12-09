#!/usr/bin/env bash
# Hardware counters per dispatch, the tutorial's own groups and command (slides/measure.sh),
# writing to /work/out/counters instead of the repo's slides/data.  Run in kernels/gemm.
set -u
OUT=/work/out/counters
mkdir -p "$OUT"
for case in v0_128x128 v0_preshuffle v1 v2; do
  for grp in "SQ_LDS_BANK_CONFLICT SQ_INSTS_LDS" "TCC_HIT_sum TCC_MISS_sum" \
             "TCC_EA0_RDREQ_sum TCC_EA0_RDREQ_32B_sum" "SQ_VALU_MFMA_BUSY_CYCLES GRBM_GUI_ACTIVE"; do
    tag="${case}__$(echo "$grp" | cut -d' ' -f1)"
    timeout -k 15 900 rocprofv3 --pmc $grp --kernel-include-regex "gemm_v" -d "$OUT/$tag" -o pmc -f csv \
      -- python3 bench.py "$case" > "$OUT/$tag.log" 2>&1
    echo "$(date -u +%T) $case [$grp] rc=$?"
  done
done
python3 /work/src/counters_summary.py "$OUT" | tee "$OUT/counters.txt"
