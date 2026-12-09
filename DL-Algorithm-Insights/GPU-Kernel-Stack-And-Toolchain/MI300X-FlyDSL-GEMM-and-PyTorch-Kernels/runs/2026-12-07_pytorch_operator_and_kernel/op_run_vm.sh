#!/usr/bin/env bash
# MI300X probe: which PyTorch operators and GPU kernels run for C = A·Bᵀ (Linear, torch.matmul), next to the
# tutorial's FlyDSL v0 kernel. Started by source/op_e2e.ps1:
#   setsid nohup bash /mnt/op-probe/src/op_run_vm.sh > /mnt/op-probe/nohup.log 2>&1 < /dev/null &
set -u
RUN=/mnt/op-probe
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
cstep() {  # container step: cstep <name> <timeout s> <gpu> <shell command>; runs in $W (default: the tutorial's kernels/gemm)
  local name=$1 to=$2 gpu=$3 cmd=$4; local t0=$EPOCHREALTIME
  sudo -n docker exec -e HIP_VISIBLE_DEVICES="$gpu" -e PYTHONUNBUFFERED=1 -w "${W:-/work/repo/kernels/gemm}" opprobe \
    timeout -k 15 "$to" bash -c "set -o pipefail; export PATH=/work/venv/bin:/opt/rocm/bin:\$PATH; $cmd" > "logs/$name.log" 2>&1
  local rc=$?; rec "$name" "$rc" "$(dt "$t0")" "$gpu"; return $rc
}
finish() {
  log "PACK core=$1"
  sudo -n docker exec opprobe chown -R "$(id -u):$(id -g)" /work/out /work/env > /dev/null 2>&1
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
hstep host_env 120 bash -c 'hostname; uname -r; cat /opt/rocm/.info/version; df -h /mnt | tail -n 1; sudo -n docker info 2>&1 | grep -i "Docker Root Dir"'
hstep pull 1500 sudo -n docker pull "$IMG" || finish ENV_FAIL
sudo -n docker image inspect --format '{{index .RepoDigests 0}} size={{.Size}}' "$IMG" > env/image_digest.txt 2>&1
sudo -n docker rm -f opprobe > /dev/null 2>&1
hstep container 180 sudo -n docker run -d --name opprobe --device=/dev/kfd --device=/dev/dri --ipc=host \
  --security-opt seccomp=unconfined --cap-add=SYS_PTRACE -v "$RUN":/work -w /work "$IMG" sleep infinity || finish ENV_FAIL
W=/work cstep cenv 2400 0 "bash /work/src/cenv_op.sh" || finish ENV_FAIL

cstep op_profile 900 0 "python3 op_profile.py /work/out/op"
W=/work cstep prof_venv 600 0 "bash /work/src/prof_venv.sh"
cstep op_rocprof 900 0 "export PATH=/work/venv_prof/bin:\$PATH; rocprofv3 --kernel-trace --stats -f csv -d /work/out/op/rocprof -o kt -- python3 op_kernels.py"

core=PASS
for s in cenv op_profile; do
  awk -F'\t' -v s="$s" '$1 == s && $2 == 0 {f = 1} END {exit !f}' steps.tsv || core=FAIL
done
finish "$core"
