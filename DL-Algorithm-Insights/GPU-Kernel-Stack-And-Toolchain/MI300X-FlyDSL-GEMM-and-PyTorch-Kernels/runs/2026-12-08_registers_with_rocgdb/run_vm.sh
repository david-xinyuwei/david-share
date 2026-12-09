#!/usr/bin/env bash
# MI300X, one session: the 768 example below the kernel launch. What the HIP runtime writes into the GPU queue and
# whether the launch makes a system call; which call-stack layers have their own function; then the ROCm GPU debugger
# (rocgdb): the waves of the dispatch and, in every wave, the registers that hold C[3,5] (FlyDSL v0 and hipBLASLt),
# each instruction one wave executes; hardware instruction counters. Started by source/regs_e2e.ps1:
#   setsid nohup bash /mnt/reg-probe/src/run_vm.sh > /mnt/reg-probe/nohup.log 2>&1 < /dev/null &
set -u
RUN=/mnt/reg-probe
IMG=rocm/dev-ubuntu-24.04:7.2.4-complete
KHB=Cijk_Alik_Bljk_BBS_BH_Bias_HA_S_SAV_UserArgs_MT16x16x256_MI16x16x1_SN_LDSB1_AFC1_AFEM1_AFEM1_ASEM1_CLR1_CADS0_DTLA0_DTLB0_DTVA0_DTVB0_EPS0_FDSI0_GRPM1_GRVWA8_GRVWB8_GSUAMBSK_GLS0_ISA942_IU1_K1_LDSTI0_LBSPPA512_LBSPPB512_LBSPPM0_LPA16_LPB16_LPM0_LRVW8_LWPMn1_MIAV0_MIWT1_1_MO40_NTn1_NTA0_NTB0_NTC0_NTD4_NTM0_NEPBS16_NLCA1_NLCB1_ONLL1_PGR2_PLR1_PKA1_SIA3_SS1_SPO0_SRVW0_SSO0_SVW1_SK0_SKFTR0_SKXCCM0_TLDS1_ULSGRO0_USL1_UIOFGRO0_USFGROn1_VSn1_VWA1_VWB1_WSGRA0_WSGRB0_WS64_WG16_4_4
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
  sudo -n docker exec -e HIP_VISIBLE_DEVICES=0 -e PYTHONUNBUFFERED=1 -w "${W:-/work/prog}" regprobe \
    timeout -k 15 "$to" bash -c "set -o pipefail; export PATH=/work/venv/bin:/opt/rocm/bin:\$PATH; $cmd" > "logs/$name.log" 2>&1
  local rc=$?; rec "$name" "$rc" "$(dt "$t0")" 0; return $rc
}
finish() {
  log "PACK core=$1 gdb=$2"
  sudo -n docker exec regprobe chown -R "$(id -u):$(id -g)" /work/out /work/env > /dev/null 2>&1
  sudo -n chown -R "$(id -u):$(id -g)" out env > /dev/null 2>&1
  find out env logs src steps.tsv progress.log -type f -print0 2>/dev/null | sort -z | xargs -0 sha256sum > SHA256SUMS.txt
  tar -czf results.tgz out env logs src steps.tsv progress.log SHA256SUMS.txt
  sha256sum results.tgz > results.tgz.sha256
  log "ALL_DONE core=$1 gdb=$2"
  echo "$1 $2" > state/ALL_DONE
  exit 0
}

log "START host=$(hostname) image=$IMG"
hstep wait_gpus 600 bash -c 'for i in $(seq 1 60); do n=$(rocminfo 2>/dev/null | grep -c "Name: *gfx942"); echo "$(date -u +%T) host gfx942 agents: $n"; [ "$n" -ge 8 ] && exit 0; sleep 10; done; exit 1' || finish ENV_FAIL NOT_RUN
hstep host_env 120 bash -c 'hostname; uname -r; cat /opt/rocm/.info/version; df -h /mnt | tail -n 1; echo "amdgpu module: $(cat /sys/module/amdgpu/version 2>/dev/null)"; modinfo amdgpu 2>/dev/null | grep -E "^(version|vermagic)"'
hstep pull 1500 sudo -n docker pull "$IMG" || finish ENV_FAIL NOT_RUN
sudo -n docker image inspect --format '{{index .RepoDigests 0}} size={{.Size}}' "$IMG" > env/image_digest.txt 2>&1
sudo -n docker rm -f regprobe > /dev/null 2>&1
hstep container 180 sudo -n docker run -d --name regprobe --device=/dev/kfd --device=/dev/dri --ipc=host \
  --security-opt seccomp=unconfined --cap-add=SYS_PTRACE -v "$RUN":/work -w /work "$IMG" sleep infinity || finish ENV_FAIL NOT_RUN
W=/work cstep cenv 2400 "bash /work/src/cenv_regs.sh" || finish ENV_FAIL NOT_RUN
W=/work cstep dirs 60 "mkdir -p /work/out/amdlog /work/out/strace /work/out/gdb /work/out/gdb_prof"

# the two example programs, unchanged: 768 both ways
cstep run32 300 "python3 linear_768.py"
W=/work/repo/kernels/gemm cstep ex32 600 "python3 example_32x32x32.py"

# launch -> GPU: what the HIP runtime writes into the queue; whether the launch itself makes a system call
cstep amdlog32 300 "AMD_LOG_LEVEL=4 python3 linear_768_mark.py > /work/out/amdlog/stdout.txt 2> /work/out/amdlog/amdlog32.txt; rc=\$?; grep -n -E 'MARK|ShaderName|Dispatch Header' /work/out/amdlog/amdlog32.txt | tail -n 30; exit \$rc"
cstep ioctl32 300 "strace -f -tt -e trace=ioctl,write -o /work/out/strace/ioctl32.txt python3 linear_768_mark.py"
# the three call-stack layers without a frame of their own
cstep frames 900 "python3 frames.py"
W=/work cstep prof_venv 600 "bash /work/src/prof_venv.sh"

# the ROCm GPU debugger: hipBLASLt kernel of linear_768.py, every wave, registers where C[3,5] is made
G="rocgdb -q -nx -batch"
cstep gdb_regs 1200 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out/gdb KERNEL=$KHB $G -x /work/src/gdb_regs.py --args /work/venv/bin/python3 linear_768.py"
PYG=/work/venv/bin/python3
gdb=FAIL
if grep -q 'GDB_REGS=DONE' out/gdb/gdb_regs.txt 2> /dev/null; then gdb=PASS
else  # the torch wheel's own HIP/HSA runtime copies: retry with the venv that loads /opt/rocm's
  cstep gdb_regs_prof 1200 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out/gdb_prof KERNEL=$KHB $G -x /work/src/gdb_regs.py --args /work/venv_prof/bin/python3 linear_768.py"
  grep -q 'GDB_REGS=DONE' out/gdb_prof/gdb_regs.txt 2> /dev/null && { gdb=PASS; PYG=/work/venv_prof/bin/python3; }
fi
log "gdb=$gdb python=$PYG"
if [ "$gdb" = PASS ]; then
  W=/work/repo/kernels/gemm cstep gdb_step_v0 900 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out/gdb TAG=v0 KERNEL=gemm_v0_0 FULL=1 $G -x /work/src/gdb_step.py --args $PYG example_32x32x32.py"
  cstep gdb_step_hblt_w0 1500 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out/gdb TAG=hblt_w0 WAVE=0 KERNEL=$KHB $G -x /work/src/gdb_step.py --args $PYG linear_768.py"
  cstep gdb_step_hblt_w3 1500 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out/gdb TAG=hblt_w3 WAVE=3 KERNEL=$KHB $G -x /work/src/gdb_step.py --args $PYG linear_768.py"
fi

# hardware counters of the same dispatch (all 16 waves), HSA API trace of the launch
W=/work cstep counters 1800 "bash /work/src/counters_insts.sh"

core=PASS
for s in cenv run32 ex32 amdlog32 ioctl32 frames; do
  awk -F'\t' -v s="$s" '$1 == s && $2 == 0 {f = 1} END {exit !f}' steps.tsv || core=FAIL
done
finish "$core" "$gdb"
