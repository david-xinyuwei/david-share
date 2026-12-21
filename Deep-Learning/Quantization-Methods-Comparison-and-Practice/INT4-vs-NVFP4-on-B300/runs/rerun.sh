#!/usr/bin/env bash
# Rerun the eleven programs of runs/2026-12-20_cpu in a new empty folder and compare each output with its published log,
# then compare the machine code and PTX of the four GB300 kernels with the published files.
# Usage: bash runs/rerun.sh [python]   (default python3; needs the packages of Step 2 and network for the last four programs)
set -u
PY="${1:-python3}"
HERE="$(cd "$(dirname "$0")" && pwd)"
RUN="$HERE/2026-12-20_cpu"
export TMPDIR=/tmp
# The published logs hold no Python warnings. With warnings on, probe_isa.py also prints Triton's UserWarning that fp8e4b8
# is AMD gfx942 specific and is upcast to FP16 on gfx950 (the MI355X row of the log shows that upcast anyway).
export PYTHONWARNINGS=ignore::UserWarning
WORK="$(mktemp -d /tmp/b300_rerun_XXXX)"
cp "$RUN"/*.py "$WORK"/
cd "$WORK" || exit 2
pass=0
total=0
norm() {  # temporary folders differ from run to run; the published files name them, or name no folder at all
  sed -e 's#/tmp/[A-Za-z0-9_.-]*/##g' "$1"
}
same() {  # same <label> <published file> <new file>
  total=$((total + 1))
  if cmp -s <(norm "$2") <(norm "$3"); then
    echo "SAME $1"
    pass=$((pass + 1))
  else
    echo "DIFF $1"
    diff <(norm "$2") <(norm "$3") | head -n 6
  fi
}
for k in probe_isa probe_tcgen05_fp4 probe_tcgen05_i8 probe_mma_types quant32 fp8_example int8_vs_fp8 \
         real_weights_4bit model_parts read_headers vllm_block_fp8; do
  { echo "\$ python $k.py"; "$PY" "$k.py" 2>&1; echo "exit=$?"; } > "$k.log"
  same "$k" "$RUN/out/$k.log" "$k.log"
done
for f in "$RUN"/out/isa/*; do
  same "out/isa/$(basename "$f")" "$f" "out/isa/$(basename "$f")"
done
echo "outputs in $WORK"
if [ "$pass" -eq "$total" ]; then echo "RERUN=PASS $pass/$total"; else echo "RERUN=FAIL $pass/$total"; exit 1; fi
