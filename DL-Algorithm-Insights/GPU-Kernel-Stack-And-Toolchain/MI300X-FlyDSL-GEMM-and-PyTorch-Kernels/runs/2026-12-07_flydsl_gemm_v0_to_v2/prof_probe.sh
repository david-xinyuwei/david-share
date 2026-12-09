#!/usr/bin/env bash
# Can the container's rocprofv3 profile the venv's torch? The torch ROCm wheel bundles its own HSA runtime and
# rocprofiler-register; try the run with the container's copies preloaded (same SONAMEs).  Run in kernels/gemm on GPU 2.
set -u
L=/work/venv/lib/python3.12/site-packages/torch/lib
for f in libamdhip64.so libhsa-runtime64.so librocprofiler-register.so librocprofiler-sdk.so; do
  echo "$f torch: $(readelf -d $L/$f 2>/dev/null | grep -o 'SONAME.*') system: $(ls /opt/rocm/lib/$f.* 2>/dev/null | head -n 3 | tr '\n' ' ')"
done
PRE=""
for f in libhsa-runtime64.so.1 libamdhip64.so.7 librocprofiler-register.so.0; do [ -e /opt/rocm/lib/$f ] && PRE="$PRE:/opt/rocm/lib/$f"; done
PRE=${PRE#:}
echo "preload: $PRE"
rm -rf /tmp/pp
LD_PRELOAD="$PRE" timeout -k 10 300 rocprofv3 --pmc SQ_LDS_BANK_CONFLICT SQ_INSTS_LDS --kernel-include-regex gemm_v -d /tmp/pp -o pmc -f csv -- python3 bench.py v1 > /tmp/pp.log 2>&1
echo "rocprofv3 rc=$?"
grep -E "TFLOPS|error|Error|failed" /tmp/pp.log | head -n 6 | cut -c1-220
find /tmp/pp -name '*counter_collection.csv' | head -n 2
f=$(find /tmp/pp -name '*counter_collection.csv' | head -n 1); [ -n "$f" ] && head -n 3 "$f" | cut -c1-300
