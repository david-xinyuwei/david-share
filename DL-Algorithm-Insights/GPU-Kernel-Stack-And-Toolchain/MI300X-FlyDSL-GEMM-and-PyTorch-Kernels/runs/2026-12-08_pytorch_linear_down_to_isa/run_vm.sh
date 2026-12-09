#!/usr/bin/env bash
# MI300X, one session: the 768 example (nn.Linear, bf16) through every layer of the PyTorch -> hipBLASLt path:
# program output, profiler op tree, hipBLASLt logs, gdb call stacks, the code object file opened, its metadata and
# machine code; the same at 8192 x 9728 x 8192. Started by source/layers_e2e.ps1:
#   setsid nohup bash /mnt/layer-probe/src/run_vm.sh > /mnt/layer-probe/nohup.log 2>&1 < /dev/null &
set -u
RUN=/mnt/layer-probe
IMG=rocm/dev-ubuntu-24.04:7.2.4-complete
cd "$RUN" || exit 2
mkdir -p logs out env state
[ -f steps.tsv ] || printf 'step\trc\tseconds\tgpu\tlog\n' > steps.tsv
log() { echo "$(date -u +%FT%TZ) $*" >> progress.log; }
dt() { awk -v a="$1" -v b="$EPOCHREALTIME" 'BEGIN{printf "%.1f", b-a}'; }
rec() { printf '%s\t%s\t%s\t%s\tlogs/%s.log\n' "$1" "$2" "$3" "$4" "$1" >> steps.tsv; log "STEP $1 rc=$2 ${3}s gpu=$4"; }
hstep() {  # host step: hstep <name> <timeout s> <command...>
  local name=$1 to=$2; shift 2; local t0=$EPOCHREALTIME
  timeout -k 15 "$to" "$@" > "logs/$name.log" 2>&1; local rc=$?
  rec "$name" "$rc" "$(dt "$t0")" -; return $rc
}
cstep() {  # container step: cstep <name> <timeout s> <shell command>; runs in $W (default /work/prog) on GPU 0
  local name=$1 to=$2 cmd=$3; local t0=$EPOCHREALTIME
  sudo -n docker exec -e HIP_VISIBLE_DEVICES=0 -e PYTHONUNBUFFERED=1 -w "${W:-/work/prog}" layerprobe \
    timeout -k 15 "$to" bash -c "set -o pipefail; export PATH=/work/venv/bin:/opt/rocm/bin:\$PATH; $cmd" > "logs/$name.log" 2>&1
  local rc=$?; rec "$name" "$rc" "$(dt "$t0")" 0; return $rc
}
finish() {
  log "PACK core=$1"
  sudo -n docker exec layerprobe chown -R "$(id -u):$(id -g)" /work/out /work/env > /dev/null 2>&1
  sudo -n chown -R "$(id -u):$(id -g)" out env > /dev/null 2>&1
  find out env logs src steps.tsv progress.log -type f -print0 2>/dev/null | sort -z | xargs -0 sha256sum > SHA256SUMS.txt
  tar -czf results.tgz out env logs src steps.tsv progress.log SHA256SUMS.txt
  sha256sum results.tgz > results.tgz.sha256
  log "ALL_DONE core=$1"
  echo "$1" > state/ALL_DONE
  exit 0
}

log "START host=$(hostname) image=$IMG"
hstep wait_gpus 600 bash -c 'for i in $(seq 1 60); do n=$(rocminfo 2>/dev/null | grep -c "Name: *gfx942"); echo "$(date -u +%T) host gfx942 agents: $n"; [ "$n" -ge 8 ] && exit 0; sleep 10; done; exit 1' || finish ENV_FAIL
hstep host_env 120 bash -c 'hostname; uname -r; cat /opt/rocm/.info/version; df -h /mnt | tail -n 1'
hstep pull 1500 sudo -n docker pull "$IMG" || finish ENV_FAIL
sudo -n docker image inspect --format '{{index .RepoDigests 0}} size={{.Size}}' "$IMG" > env/image_digest.txt 2>&1
sudo -n docker rm -f layerprobe > /dev/null 2>&1
hstep container 180 sudo -n docker run -d --name layerprobe --device=/dev/kfd --device=/dev/dri --ipc=host \
  --security-opt seccomp=unconfined --cap-add=SYS_PTRACE -v "$RUN":/work -w /work "$IMG" sleep infinity || finish ENV_FAIL
W=/work cstep cenv 2400 "bash /work/src/cenv_layers.sh" || finish ENV_FAIL
W=/work cstep dirs 60 "mkdir -p /work/out/hipblaslt /work/out/strace /work/out/rocprof"

# 32 x 32 x 32: the example itself
cstep versions 300 "python3 versions.py /work/out/versions"
cstep run32 300 "python3 linear_768.py"
cstep trace32 300 "python3 linear_768_trace.py /work/out/trace32"
cstep api32 300 "HIPBLASLT_LOG_LEVEL=5 HIPBLASLT_LOG_FILE=/work/out/hipblaslt/api32_%i.log python3 linear_768.py"
cstep bench32 300 "HIPBLASLT_LOG_MASK=32 HIPBLASLT_LOG_FILE=/work/out/hipblaslt/bench32_%i.log python3 linear_768.py"
cstep profile32 300 "HIPBLASLT_LOG_MASK=192 HIPBLASLT_LOG_FILE=/work/out/hipblaslt/profile32_%i.log python3 linear_768.py"
cstep strace32 600 "strace -f -e trace=openat -o /work/out/strace/strace32.txt python3 linear_768.py"
cstep codeobj32 600 "python3 codeobj.py /work/out/strace/strace32.txt /work/out/trace32/kernels.json /work/out/codeobj32"
cstep gdb_matmul 900 "bash /work/src/gdb_bt.sh hipblasLtMatmul python3 linear_768.py"
cstep gdb_heuristic 900 "bash /work/src/gdb_bt.sh hipblasLtMatmulAlgoGetHeuristic python3 linear_768.py"
cstep gdb_launch 900 "bash /work/src/gdb_bt.sh hipExtModuleLaunchKernel python3 linear_768.py"

# 8192 x 9728 x 8192: the same program at the real size of the tutorial's bench.py
cstep run_real 600 "python3 linear_768.py 8192 9728 8192"
cstep trace_real 600 "python3 linear_768_trace.py /work/out/trace_real 8192 9728 8192"
cstep bench_real 600 "HIPBLASLT_LOG_MASK=32 HIPBLASLT_LOG_FILE=/work/out/hipblaslt/bench_real_%i.log python3 linear_768.py 8192 9728 8192"
cstep strace_real 900 "strace -f -e trace=openat -o /work/out/strace/strace_real.txt python3 linear_768.py 8192 9728 8192"
cstep codeobj_real 600 "python3 codeobj.py /work/out/strace/strace_real.txt /work/out/trace_real/kernels.json /work/out/codeobj_real"

# rocprofv3 view of the same dispatches (grid, workgroup, LDS, registers), venv copy that loads /opt/rocm's runtime
W=/work cstep prof_venv 600 "bash /work/src/prof_venv.sh"
cstep rocprof32 600 "export PATH=/work/venv_prof/bin:\$PATH; rocprofv3 --kernel-trace -f csv -d /work/out/rocprof -o kt32 -- python3 linear_768.py"
cstep rocprof_real 900 "export PATH=/work/venv_prof/bin:\$PATH; rocprofv3 --kernel-trace -f csv -d /work/out/rocprof -o ktreal -- python3 linear_768.py 8192 9728 8192"

core=PASS
for s in cenv versions run32 trace32 strace32 codeobj32 gdb_matmul; do
  awk -F'\t' -v s="$s" '$1 == s && $2 == 0 {f = 1} END {exit !f}' steps.tsv || core=FAIL
done
finish "$core"
