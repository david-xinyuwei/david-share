#!/usr/bin/env bash
# Trial of the profiling venv: one counter group on v1.  Run in kernels/gemm.
set -u
bash /work/src/prof_venv.sh || exit 2
export PATH=/work/venv_prof/bin:/opt/rocm/bin:$PATH
rm -rf /tmp/pp
timeout -k 10 300 rocprofv3 --pmc SQ_LDS_BANK_CONFLICT SQ_INSTS_LDS --kernel-include-regex gemm_v -d /tmp/pp -o pmc -f csv -- python3 bench.py v1 > /tmp/pp.log 2>&1
echo "rocprofv3 rc=$?"
grep -E "TFLOPS|rror|failed" /tmp/pp.log | head -n 6 | cut -c1-220
f=$(find /tmp/pp -name '*counter_collection.csv' 2> /dev/null | head -n 1); echo "csv: $f"; [ -n "$f" ] && head -n 3 "$f" | cut -c1-300
