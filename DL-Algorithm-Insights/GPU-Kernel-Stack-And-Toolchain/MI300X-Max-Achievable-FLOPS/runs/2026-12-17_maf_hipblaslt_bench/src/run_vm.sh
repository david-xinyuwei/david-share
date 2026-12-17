#!/usr/bin/env bash
# MI300X instance 0, one session: Max-Achievable FLOPs with hipblaslt-bench (AMD ROCm blog Part 2, Appendix B commands)
# for BF16, FP16 and FP8, the lowest median XCD clock hipblaslt-bench reads, and the zero-input control of footnote [1].
# amd-smi on the host samples GPU 0 (clocks of the 8 XCDs, socket power, activity) around every step.
# Started by source/e2e.ps1:  setsid nohup bash /mnt/maf/src/run_vm.sh > /mnt/maf/nohup.log 2>&1 < /dev/null &
set -u
RUN=/mnt/maf
IMG=rocm/dev-ubuntu-24.04:7.2.4-complete
DIGEST=sha256:92f309c51b52cef8762867848f1529dee821624f23cd5df38455e819538f762f
C=maf
cd "$RUN" || exit 2
mkdir -p logs out env state smi
[ -f steps.tsv ] || printf 'step\trc\tseconds\tlog\n' > steps.tsv
log() { echo "$(date -u +%FT%TZ) $*" >> progress.log; }
dt() { awk -v a="$1" -v b="$EPOCHREALTIME" 'BEGIN{printf "%.1f", b-a}'; }
rec() { printf '%s\t%s\t%s\tlogs/%s.log\n' "$1" "$2" "$3" "$1" >> steps.tsv; log "STEP $1 rc=$2 ${3}s"; }
hstep() {  # host step: hstep <name> <timeout s> <command...>
  local name=$1 to=$2; shift 2; local t0=$EPOCHREALTIME
  timeout -k 15 "$to" "$@" > "logs/$name.log" 2>&1; local rc=$?
  rec "$name" "$rc" "$(dt "$t0")"; return $rc
}
bstep() {  # bench step on GPU 0: bstep <name> <timeout s> <maf_bench.sh case>; amd-smi samples GPU 0 from 2 s before to 2 s after
  local name=$1 to=$2 cs=$3; local t0=$EPOCHREALTIME
  touch "state/sampling_$name"
  ( while [ -f "state/sampling_$name" ]; do echo "T $(date +%s.%N)"; amd-smi metric -g 0 -c -p -u 2>&1; done > "smi/$name.txt" ) &
  local sp=$!
  case "$name" in *_long) ( sleep 6; amd-smi metric -g 0 > "smi/full_mid_$name.txt" 2>&1 ) & ;; esac
  sleep 2
  echo "BENCH_START $(date +%s.%N)" > "logs/$name.log"
  sudo -n docker exec -e HIP_VISIBLE_DEVICES=0 -e BENCH=/work/bin/hipblaslt-bench -e NOFREQ="${NOFREQ:-}" \
    -e LD_LIBRARY_PATH=/work/bin/lib:/opt/rocm/llvm/lib -w /work $C \
    timeout -k 15 "$to" bash /work/src/maf_bench.sh "$cs" >> "logs/$name.log" 2>&1
  local rc=$?
  echo "BENCH_END $(date +%s.%N) rc=$rc" >> "logs/$name.log"
  grep -q 'hipblaslt-Gflops' "logs/$name.log" || { [ $rc -eq 0 ] && rc=99; }
  sleep 2; rm -f "state/sampling_$name"; wait $sp
  rec "$name" "$rc" "$(dt "$t0")"; return $rc
}
finish() {
  log "PACK core=$1"
  sudo -n chown -R "$(id -u):$(id -g)" out env logs smi > /dev/null 2>&1
  find out env logs smi src steps.tsv progress.log -type f -print0 2>/dev/null | sort -z | xargs -0 sha256sum > SHA256SUMS.txt
  tar -czf results.tgz out env logs smi src steps.tsv progress.log SHA256SUMS.txt
  sha256sum results.tgz > results.tgz.sha256
  log "ALL_DONE core=$1"
  echo "$1" > state/ALL_DONE
  exit 0
}

log "START host=$(hostname) image=$IMG"
hstep wait_gpus 900 bash -c 'for i in $(seq 1 90); do n=$(rocminfo 2>/dev/null | grep -c "Name: *gfx942"); up=$(cut -d. -f1 /proc/uptime); echo "$(date -u +%T) gfx942=$n uptime=${up}s"; [ "$n" -ge 8 ] && [ "$up" -gt 240 ] && exit 0; sleep 10; done; exit 1' || finish ENV_FAIL
hstep host_env 240 bash -c 'hostname; uname -r; head -n 2 /etc/os-release; cat /opt/rocm/.info/version 2>/dev/null; df -h /mnt | tail -n 1;
  echo "== amd-smi version"; amd-smi version 2>&1;
  echo "== amd-smi static -g 0"; amd-smi static -g 0 2>&1;
  echo "== amd-smi metric -g 0 (idle)"; amd-smi metric -g 0 2>&1;
  echo "== rocm-smi power/clocks"; rocm-smi -d 0 --showpower --showmaxpower --showclocks --showperflevel 2>&1;
  echo "== amd-smi metric --help"; amd-smi metric --help 2>&1 | head -n 80;
  sudo -n docker info --format "{{.DockerRootDir}} {{.ServerVersion}}"; sudo -n dpkg --verify moby-runc moby-containerd; echo "dpkg_verify_rc=$?"'
hstep pull 1500 sudo -n docker pull "$IMG" || finish ENV_FAIL
sudo -n docker image inspect --format '{{json .RepoDigests}} size={{.Size}}' "$IMG" > env/image_digest.txt 2>&1
grep -q "$DIGEST" env/image_digest.txt || { log "DIGEST_MISMATCH $(cat env/image_digest.txt)"; finish ENV_FAIL; }
sudo -n docker rm -f $C > /dev/null 2>&1
hstep container 300 sudo -n docker run -d --name $C --device=/dev/kfd --device=/dev/dri --group-add video --ipc=host --shm-size 16g \
  --security-opt seccomp=unconfined -v "$RUN":/work -w /work "$IMG" sleep infinity || finish ENV_FAIL
hstep cenv 300 sudo -n docker exec -e HIP_VISIBLE_DEVICES=0 -e LD_LIBRARY_PATH=/work/bin/lib:/opt/rocm/llvm/lib -w /work $C bash /work/src/cenv.sh || finish ENV_FAIL

# 0 one warm-up run (not counted); if hipblaslt-bench cannot read the clock through rocm_smi in the container, say so
#   and run on without HIPBLASLT_BENCH_FREQ (the clock then comes from amd-smi on the host only)
bstep warmup 600 bf16
if ! grep -q 'lowest_median_freq\|lowest-median-freq' logs/warmup.log; then
  log "NOFREQ: no clock in the warm-up output ($(grep -m1 -i 'rsmi\|error' logs/warmup.log))"; export NOFREQ=1; bstep warmup_nofreq 600 bf16
fi

# 1 AMD's MAF commands, three runs each, in the blog's order of precisions
for p in bf16 fp16 fp8; do
  for i in 1 2 3; do bstep "${p}_$i" 600 "$p"; done
done
# 2 the clock of every XCD in one bf16 run
bstep bf16_xcd 600 bf16_xcd
# 3 the zero-input control: the same bf16 GEMM, then FP8 4096 x 4096 x 4096 as in the blog's footnote [1]
for i in 1 2 3; do bstep "bf16_zero_$i" 600 bf16_zero; done
for i in 1 2 3; do bstep "fp8_4096_$i" 600 fp8_4096; bstep "fp8_4096_zero_$i" 600 fp8_4096_zero; done
# 4 about 8 s each, for the amd-smi time series of clocks and power
for cs in bf16_long bf16_zero_long fp8_4096_long fp8_4096_zero_long; do bstep "$cs" 600 "$cs"; done
hstep host_after 120 bash -c 'amd-smi metric -g 0 2>&1'

core=PASS
for s in cenv bf16_1 bf16_2 bf16_3 fp16_1 fp16_2 fp16_3 fp8_1 fp8_2 fp8_3 bf16_zero_1 fp8_4096_1 fp8_4096_zero_1; do
  awk -F'\t' -v s="$s" '$1 == s {rc = $2} END {exit !(rc == "0")}' steps.tsv || core=FAIL
done
finish "$core"
