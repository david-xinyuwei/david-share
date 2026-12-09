#!/usr/bin/env bash
# MI300X end-to-end run: FlyDSL GEMM tutorial (tingqli/gfx942-flydsl-tutorials @024cc58c) plus our two small examples.
# Started by the local orchestrator:  setsid nohup bash /mnt/gemm-e2e/src/run_vm.sh > /mnt/gemm-e2e/nohup.log 2>&1 < /dev/null &
set -u
RUN=/mnt/gemm-e2e
IMG=rocm/dev-ubuntu-24.04:7.2.4-complete
cd "$RUN" || exit 2
mkdir -p logs out env state att_lib
[ -f steps.tsv ] || printf 'step\trc\tseconds\tgpu\tlog\n' > steps.tsv
log() { echo "$(date -u +%FT%TZ) $*" >> progress.log; }
dt() { awk -v a="$1" -v b="$EPOCHREALTIME" 'BEGIN{printf "%.1f", b-a}'; }
rec() { printf '%s\t%s\t%s\t%s\tlogs/%s.log\n' "$1" "$2" "$3" "$4" "$1" >> steps.tsv; log "STEP $1 rc=$2 ${3}s gpu=$4"; }
hstep() {  # host step: hstep <name> <timeout s> <command...>
  local name=$1 to=$2; shift 2; local t0=$EPOCHREALTIME
  timeout -k 15 "$to" "$@" > "logs/$name.log" 2>&1; local rc=$?
  rec "$name" "$rc" "$(dt "$t0")" -; return $rc
}
cstep() {  # container step: cstep <name> <timeout s> <gpu> <shell command>; runs in $W (default: the tutorial's kernels/gemm)
  local name=$1 to=$2 gpu=$3 cmd=$4; local t0=$EPOCHREALTIME
  sudo -n docker exec -e HIP_VISIBLE_DEVICES="$gpu" -e PYTHONUNBUFFERED=1 -w "${W:-/work/repo/kernels/gemm}" gemm \
    timeout -k 15 "$to" bash -c "set -o pipefail; export PATH=/work/venv/bin:/opt/rocm/bin:\$PATH; $cmd" > "logs/$name.log" 2>&1
  local rc=$?; rec "$name" "$rc" "$(dt "$t0")" "$gpu"; return $rc
}
finish() {
  log "PACK core=$1"
  sudo -n docker exec gemm chown -R "$(id -u):$(id -g)" /work/out /work/env > /dev/null 2>&1
  sudo -n chown -R "$(id -u):$(id -g)" out env > /dev/null 2>&1
  find out env logs src steps.tsv progress.log attempt* -type f -print0 2>/dev/null | sort -z | xargs -0 sha256sum > SHA256SUMS.txt
  tar -czf results.tgz out env logs src steps.tsv progress.log SHA256SUMS.txt $(ls -d attempt* 2>/dev/null)
  sha256sum results.tgz > results.tgz.sha256
  log "ALL_DONE core=$1"
  echo "$1" > state/ALL_DONE
  exit 0
}

if [ "${RESUME:-0}" = 1 ]; then  # keep /work/venv and /work/repo; archive the previous attempt's logs and outputs
  k=1; while [ -e "attempt$k" ]; do k=$((k + 1)); done
  mkdir "attempt$k"; mv logs out steps.tsv "attempt$k"/ 2> /dev/null
  rm -f state/ALL_DONE results.tgz results.tgz.sha256 SHA256SUMS.txt
  mkdir -p logs out state; printf 'step\trc\tseconds\tgpu\tlog\n' > steps.tsv
  log "RESUME previous attempt archived as attempt$k"
fi
log "START host=$(hostname) image=$IMG resume=${RESUME:-0}"
hstep wait_gpus 600 bash -c 'for i in $(seq 1 60); do n=$(rocminfo 2>/dev/null | grep -c "Name: *gfx942"); echo "$(date -u +%T) host gfx942 agents: $n"; [ "$n" -ge 8 ] && exit 0; sleep 10; done; exit 1' || finish ENV_FAIL
hstep host_env 180 bash -c 'hostname; uname -r; head -n 2 /etc/os-release; nproc; free -g | head -n 2; df -h /mnt / | tail -n 2;
  cat /opt/rocm/.info/version; rocm-smi --showproductname 2>&1 | head -n 30; amd-smi static -g 0 2>&1 | head -n 80;
  amd-smi metric -g 0 -c -p 2>&1 | head -n 60; systemctl list-timers --all 2>&1 | head -n 20;
  ls -la /opt/rocm/lib | grep -i decoder; sudo -n docker info 2>&1 | grep -i "Docker Root Dir"'
cp -a /opt/rocm/lib/librocprof-trace-decoder.so* att_lib/ 2> /dev/null
hstep pull 1500 sudo -n docker pull "$IMG" || finish ENV_FAIL
sudo -n docker image inspect --format '{{index .RepoDigests 0}} size={{.Size}}' "$IMG" > env/image_digest.txt 2>&1
sudo -n docker rm -f gemm > /dev/null 2>&1
hstep container 180 sudo -n docker run -d --name gemm --device=/dev/kfd --device=/dev/dri --ipc=host \
  --security-opt seccomp=unconfined --cap-add=SYS_PTRACE -v "$RUN":/work -w /work "$IMG" sleep infinity || finish ENV_FAIL
if [ "${RESUME:-0}" = 1 ]; then
  W=/work cstep cenv 900 0 "bash /work/src/cenv_resume.sh" || finish ENV_FAIL
else
  W=/work cstep cenv 2400 0 "bash /work/src/cenv.sh" || finish ENV_FAIL
fi

lane_a() {  # GPU 0: the two small examples (plain run = the copy test, then with IR / ISA dumps), then the shape scan
  cstep ex32 300 0 "python3 example_32x32x32.py"
  cstep ex32_dump 300 0 "FLYDSL_RUNTIME_ENABLE_CACHE=0 FLYDSL_DUMP_IR=1 FLYDSL_DUMP_DIR=/work/out/dumps_ex32 FLYDSL_DEBUG_DUMP_ASM=1 python3 example_32x32x32.py"
  cstep ex256 600 0 "python3 example_256x256x192.py"
  cstep ex256_dump 600 0 "FLYDSL_RUNTIME_ENABLE_CACHE=0 FLYDSL_DUMP_IR=1 FLYDSL_DUMP_DIR=/work/out/dumps_ex256 FLYDSL_DEBUG_DUMP_ASM=1 python3 example_256x256x192.py"
  cstep shape_scan 2400 0 "python3 shape_scan.py | tee /work/out/shape_scan.csv"
}
lane_b() {  # GPU 1: the tutorial's own entry points on the full shape, then the full-shape IR / ISA dumps
  cstep tut_v0 900 1 "python3 v0.py"
  cstep tut_v0_preshuffle 900 1 "python3 v0_preshuffle.py"
  cstep tut_v1 600 1 "python3 v1.py"
  cstep tut_v2 600 1 "python3 v2.py"
  cstep dumps_full 900 1 "FLYDSL_RUNTIME_ENABLE_CACHE=0 FLYDSL_DUMP_IR=1 FLYDSL_DUMP_DIR=/work/out/dumps_full FLYDSL_DEBUG_DUMP_ASM=1 python3 bench.py v0_128x128 v0_preshuffle v1 v2"
}
lane_c() { cstep counters 4800 2 "bash /work/src/counters.sh"; }  # GPU 2: the tutorial's counter groups
lane_d() {  # GPU 3: ATT thread trace with the tutorial's trace.yaml (CU 0, kernel iterations 5-6)
  for c in v2 v0_128x128; do
    cstep "att_$c" 1200 3 "rm -rf att-trace; ROCPROF_ATT_LIBRARY_PATH=/opt/rocm/lib FLYDSL_DEBUG_ENABLE_DEBUG_INFO=1 rocprofv3 -i trace.yaml -- python3 att_run.py $c; rc=\$?; mkdir -p /work/out/att_$c; [ -d att-trace ] && mv att-trace/* /work/out/att_$c/; exit \$rc"
  done
}
lane_e() {  # GPU 4: CTA placement probe with v1/v2-like and v0-like launch shapes
  cstep probe_build 300 4 "mkdir -p /work/out/probe && hipcc -O2 --offload-arch=gfx942 -o /work/out/probe/cta_probe /work/src/cta_probe.hip"
  cstep probe_v2like 120 4 "/work/out/probe/cta_probe 32 38 256 65536 200 > /work/out/probe/v2like_32x38.csv"
  cstep probe_v0like 120 4 "/work/out/probe/cta_probe 64 76 64 16384 200 > /work/out/probe/v0like_64x76.csv"
  for n in 8 16 17 32 33 48 49 64; do
    cstep "probe_19x$n" 120 4 "/work/out/probe/cta_probe 19 $n 256 65536 200 > /work/out/probe/scan_19x$n.csv"
  done
}
log "LANES start"
lane_a & lane_b & lane_c & lane_d & lane_e &
wait
log "LANES done"

# GPU 0 alone: the tutorial's bench.py three times, with clock / power / use sampling every 0.5 s
touch state/sampling
( while [ -f state/sampling ]; do echo "T $(date +%s.%N)"; amd-smi metric -g 0 -c -p -u 2>&1; sleep 0.5; done > out/smi_gpu0_bench.txt ) &
for r in 1 2 3; do cstep "bench_$r" 1200 0 "python3 bench.py | tee /work/out/bench_run$r.txt"; done
rm -f state/sampling
wait
hstep smi_after 120 bash -c 'amd-smi metric -g 0 2>&1 | head -n 150; rocm-smi -d 0 --showclocks --showpower --showmaxpower 2>&1 | head -n 60'

core=PASS
for s in cenv ex32 ex256 bench_1; do
  awk -F'\t' -v s="$s" '$1 == s && $2 == 0 {f = 1} END {exit !f}' steps.tsv || core=FAIL
done
finish "$core"
