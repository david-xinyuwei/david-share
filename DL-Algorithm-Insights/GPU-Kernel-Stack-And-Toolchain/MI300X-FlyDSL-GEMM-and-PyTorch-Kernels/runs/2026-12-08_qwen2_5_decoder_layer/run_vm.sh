#!/usr/bin/env bash
# MI300X, one session: Qwen2.5-7B layer 0 (real weights) through every op it issues, sorted into
# matrix multiply / matrix multiply-add / add, at 3 and 2048 tokens; hipBLASLt's own log of the bias epilogue;
# the tutorial's v2 kernel put in place of the layer's 7 matrix multiplies. Started by source/dec_e2e.ps1:
#   setsid nohup bash /mnt/decoder-probe/src/run_vm.sh > /mnt/decoder-probe/nohup.log 2>&1 < /dev/null &
# RESUME=1 reuses a running container whose environment already passed (state/CENV_OK).
set -u
RUN=/mnt/decoder-probe
IMG=rocm/dev-ubuntu-24.04:7.2.4-complete
G=/work/repo/kernels/gemm
cd "$RUN" || exit 2
mkdir -p logs out/hipblaslt env state
[ -f steps.tsv ] || printf 'step\trc\tseconds\tgpu\tlog\n' > steps.tsv
log() { echo "$(date -u +%FT%TZ) $*" >> progress.log; }
dt() { awk -v a="$1" -v b="$EPOCHREALTIME" 'BEGIN{printf "%.1f", b-a}'; }
rec() { printf '%s\t%s\t%s\t%s\tlogs/%s.log\n' "$1" "$2" "$3" "$4" "$1" >> steps.tsv; log "STEP $1 rc=$2 ${3}s gpu=$4"; }
hstep() {  # host step: hstep <name> <timeout s> <command...>
  local name=$1 to=$2; shift 2; local t0=$EPOCHREALTIME
  timeout -k 15 "$to" "$@" > "logs/$name.log" 2>&1; local rc=$?
  rec "$name" "$rc" "$(dt "$t0")" -; return $rc
}
cstep() {  # container step: cstep <name> <timeout s> <shell command>; runs in $W (default the tutorial's kernels/gemm) on GPU 0
  local name=$1 to=$2 cmd=$3; local t0=$EPOCHREALTIME
  sudo -n docker exec -e HIP_VISIBLE_DEVICES=0 -e PYTHONUNBUFFERED=1 -w "${W:-$G}" decprobe \
    timeout -k 15 "$to" bash -c "set -o pipefail; export PATH=/work/venv/bin:/opt/rocm/bin:\$PATH; $cmd" > "logs/$name.log" 2>&1
  local rc=$?; rec "$name" "$rc" "$(dt "$t0")" 0; return $rc
}
finish() {
  log "PACK core=$1"
  sudo -n docker exec decprobe chown -R "$(id -u):$(id -g)" /work/out /work/env > /dev/null 2>&1
  sudo -n chown -R "$(id -u):$(id -g)" out env > /dev/null 2>&1
  find out env logs src steps.tsv progress.log -type f -print0 2>/dev/null | sort -z | xargs -0 sha256sum > SHA256SUMS.txt
  tar -czf results.tgz out env logs src steps.tsv progress.log SHA256SUMS.txt
  sha256sum results.tgz > results.tgz.sha256
  log "ALL_DONE core=$1"
  echo "$1" > state/ALL_DONE
  exit 0
}

log "START host=$(hostname) image=$IMG resume=${RESUME:-0}"
if [ "${RESUME:-0}" = 1 ] && [ -f state/CENV_OK ] && sudo -n docker ps --format '{{.Names}}' | grep -qx decprobe; then
  log "RESUME: container and environment reused"
  W=/work cstep recopy 60 "cp /work/src/fetch_layer0.py /work/src/decoder_layer.py /work/src/layer_gemm_v2.py $G/ && sha256sum $G/*.py | grep -E 'fetch_layer0|decoder_layer|layer_gemm_v2' | tee /work/env/programs_sha256_resume.txt"
else
  hstep wait_gpus 600 bash -c 'for i in $(seq 1 60); do n=$(rocminfo 2>/dev/null | grep -c "Name: *gfx942"); echo "$(date -u +%T) host gfx942 agents: $n"; [ "$n" -ge 8 ] && exit 0; sleep 10; done; exit 1' || finish ENV_FAIL
  hstep host_env 120 bash -c 'hostname; uname -r; cat /opt/rocm/.info/version; df -h /mnt | tail -n 1'
  if sudo -n docker ps --format '{{.Names}}' | grep -qx decprobe; then  # 12-08 04:10: created by hand after runc was reinstalled
    log "container decprobe already running: reused"
    sudo -n docker image inspect --format '{{index .RepoDigests 0}} size={{.Size}}' "$IMG" > env/image_digest.txt 2>&1
  else
    hstep pull 1500 sudo -n docker pull "$IMG" || finish ENV_FAIL
    sudo -n docker image inspect --format '{{index .RepoDigests 0}} size={{.Size}}' "$IMG" > env/image_digest.txt 2>&1
    sudo -n docker rm -f decprobe > /dev/null 2>&1
    hstep container 180 sudo -n docker run -d --name decprobe --device=/dev/kfd --device=/dev/dri --ipc=host \
      --security-opt seccomp=unconfined -v "$RUN":/work -w /work "$IMG" sleep infinity || finish ENV_FAIL
  fi
  W=/work cstep cenv 2400 "bash /work/src/cenv_dec.sh" || finish ENV_FAIL
  touch state/CENV_OK
fi

cstep fetch 900 "python3 fetch_layer0.py"
cstep layer3 600 "python3 decoder_layer.py"
cstep layer2048 900 "python3 decoder_layer.py 2048"
cstep blaslog3 600 "HIPBLASLT_LOG_MASK=32 HIPBLASLT_LOG_FILE=/work/out/hipblaslt/bench3_%i.log python3 decoder_layer.py"
cstep gemm_v2 1800 "python3 layer_gemm_v2.py"

core=PASS
for s in fetch layer3 layer2048 gemm_v2; do  # the last row of each step decides (a resumed run appends rows)
  awk -F'\t' -v s="$s" '$1 == s {rc = $2} END {exit !(rc == "0")}' steps.tsv || core=FAIL
done
finish "$core"
