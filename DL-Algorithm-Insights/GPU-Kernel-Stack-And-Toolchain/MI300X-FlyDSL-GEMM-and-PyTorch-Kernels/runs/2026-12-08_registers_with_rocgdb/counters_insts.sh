#!/usr/bin/env bash
# Hardware counters of the hipBLASLt kernel (MT16x16x256) of linear_768.py, per dispatch: how many waves ran and how
# many instructions of each kind all of them issued; then an HSA API trace of linear_768_mark.py (the queue write and
# doorbell of each dispatch). Uses /work/venv_prof.
set -u
export PATH=/work/venv_prof/bin:/opt/rocm/bin:$PATH
OUT=/work/out/counters
mkdir -p "$OUT"
rocprofv3 -L > "$OUT/avail.txt" 2>&1
echo "list rc=$? lines=$(wc -l < "$OUT/avail.txt")"
want="SQ_WAVES SQ_INSTS_VALU SQ_INSTS_SALU SQ_INSTS_SMEM SQ_INSTS_LDS SQ_INSTS_VMEM_RD SQ_INSTS_VMEM_WR SQ_INSTS_BRANCH SQ_INSTS_MFMA SQ_INSTS_VALU_MFMA_MOPS_BF16 SQ_INSTS_SENDMSG SQ_INSTS_FLAT SQ_INSTS_VMEM SQ_INSTS_WAVE32"
have=()
for c in $want; do grep -qw "$c" "$OUT/avail.txt" && have+=("$c"); done
echo "counters available: ${have[*]}"
n=${#have[@]}
g=0
for ((j = 0; j < n; j += 3)); do
  g=$((g + 1))
  grp="${have[*]:j:3}"
  (cd /work/prog && timeout -k 15 300 rocprofv3 --pmc $grp --kernel-include-regex Cijk -d "$OUT/hblt_$g" -o pmc -f csv \
    -- python3 linear_768.py > "$OUT/hblt_$g.log" 2>&1)
  echo "hblt group $g [$grp] rc=$?"
done
find "$OUT" -name '*counter_collection*.csv' | sort
(cd /work/prog && timeout -k 15 300 rocprofv3 --hsa-trace --kernel-trace -d /work/out/hsatrace -o hsa -f csv \
  -- python3 linear_768_mark.py > /work/out/hsatrace.log 2>&1)
echo "hsa trace rc=$?"
find /work/out/hsatrace -name '*.csv' | sort
echo COUNTERS_DONE
