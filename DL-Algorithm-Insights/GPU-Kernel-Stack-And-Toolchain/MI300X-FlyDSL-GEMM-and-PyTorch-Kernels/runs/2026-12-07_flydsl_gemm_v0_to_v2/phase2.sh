#!/usr/bin/env bash
# Phase 2: the rocprofv3 runs, with /work/venv_prof (torch on the container's ROCm runtime, see prof_venv.sh).
#   GPU 2: the tutorial's counter groups (slides/measure.sh) for v0_128x128, v0_preshuffle, v1, v2
#   GPU 3: ATT with the tutorial's trace.yaml for v2 and v0_128x128
#   GPU 4: kernel trace of our two examples (grid, workgroup, registers, LDS, duration per dispatch)
# Started on the VM:  setsid nohup bash /mnt/gemm-e2e/src/phase2.sh > /mnt/gemm-e2e/nohup2.log 2>&1 < /dev/null &
set -u
RUN=/mnt/gemm-e2e
cd "$RUN" || exit 2
mkdir -p logs2 out2 state
printf 'step\trc\tseconds\tgpu\tlog\n' > steps2.tsv
log() { echo "$(date -u +%FT%TZ) P2 $*" >> progress.log; }
dt() { awk -v a="$1" -v b="$EPOCHREALTIME" 'BEGIN{printf "%.1f", b-a}'; }
pstep() {  # pstep <name> <timeout s> <gpu> <shell command>, in the tutorial's kernels/gemm, profiling venv first on PATH
  local name=$1 to=$2 gpu=$3 cmd=$4; local t0=$EPOCHREALTIME
  sudo -n docker exec -e HIP_VISIBLE_DEVICES="$gpu" -e PYTHONUNBUFFERED=1 -w /work/repo/kernels/gemm gemm \
    timeout -k 15 "$to" bash -c "set -o pipefail; export PATH=/work/venv_prof/bin:/opt/rocm/bin:\$PATH; $cmd" > "logs2/$name.log" 2>&1
  local rc=$?
  printf '%s\t%s\t%s\t%s\tlogs2/%s.log\n' "$name" "$rc" "$(dt "$t0")" "$gpu" "$name" >> steps2.tsv
  log "STEP $name rc=$rc $(dt "$t0")s gpu=$gpu"
  return $rc
}
log START
pstep prof_env 600 2 "bash /work/src/prof_venv.sh && python3 -m pip install -q pyyaml && python3 -c 'import sys, yaml; print(sys.prefix, \"yaml\", yaml.__version__)' && python3 -m pip freeze > /work/out2/pip_freeze_prof.txt" || { log "ALL_DONE core=ENV_FAIL"; echo ENV_FAIL > state/P2_DONE; exit 0; }

lane_c() {
  for case in v0_128x128 v0_preshuffle v1 v2; do
    for grp in "SQ_LDS_BANK_CONFLICT SQ_INSTS_LDS" "TCC_HIT_sum TCC_MISS_sum" \
               "TCC_EA0_RDREQ_sum TCC_EA0_RDREQ_32B_sum" "SQ_VALU_MFMA_BUSY_CYCLES GRBM_GUI_ACTIVE"; do
      tag="${case}__$(echo "$grp" | cut -d' ' -f1)"
      pstep "pmc_$tag" 900 2 "rocprofv3 --pmc $grp --kernel-include-regex gemm_v -d /work/out2/counters/$tag -o pmc -f csv -- python3 bench.py $case"
    done
  done
  pstep pmc_summary 120 2 "python3 /work/src/counters_summary.py /work/out2/counters | tee /work/out2/counters/counters.txt"
}
lane_d() {
  for c in v2 v0_128x128; do
    pstep "att_$c" 1500 3 "rm -rf att-trace; FLYDSL_DEBUG_ENABLE_DEBUG_INFO=1 rocprofv3 -i trace.yaml -- python3 att_run.py $c; rc=\$?; mkdir -p /work/out2/att_$c; [ -d att-trace ] && cp -a att-trace/. /work/out2/att_$c/; exit \$rc"
  done
}
lane_k() {
  pstep ktrace_ex32 300 4 "rocprofv3 --kernel-trace --stats -f csv -d /work/out2/ktrace_ex32 -o kt -- python3 example_32x32x32.py"
  pstep ktrace_ex256 300 4 "rocprofv3 --kernel-trace --stats -f csv -d /work/out2/ktrace_ex256 -o kt -- python3 example_256x256x192.py"
}
lane_c & lane_d & lane_k &
wait
sudo -n docker exec gemm chown -R "$(id -u):$(id -g)" /work/out2 > /dev/null 2>&1
sudo -n chown -R "$(id -u):$(id -g)" out2 > /dev/null 2>&1
find out2 logs2 steps2.tsv src -type f -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS2.txt
tar -czf results2.tgz out2 logs2 steps2.tsv progress.log src SHA256SUMS2.txt
sha256sum results2.tgz > results2.tgz.sha256
log "ALL_DONE"
echo DONE > state/P2_DONE
