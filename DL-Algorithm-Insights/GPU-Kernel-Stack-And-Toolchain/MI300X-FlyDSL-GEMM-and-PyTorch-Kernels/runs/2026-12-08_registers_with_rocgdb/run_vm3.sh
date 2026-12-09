#!/usr/bin/env bash
# MI300X round 3 (2026-12-08). Round 2: rocgdb stopped our own -g kernel and read lane 5's accumulators (384, 768);
# the hipBLASLt kernel did not stop because `break *<address>` was issued from a CPU thread (CPU breakpoint, 0 writes
# by amd-dbgapi); ATT stopped again at the yaml module (pip of the copied venv installs into the original venv).
# (1) linear_768_dbg.py without the debugger: the anchor kernel and the GEMM both give 768.
# (2) gdb_regs.py with ENTRY=anchor: stop the anchor wave (two_mfma, -g), break at the hipBLASLt kernel from there.
# (3) If (2) stops: single-step waves 0 and 3 of workgroup 0 the same way; FlyDSL v0 with its debug info on.
# (4) ATT with pyyaml installed by the profiling venv's own python.
# Started by source/regs3_e2e.ps1:
#   setsid nohup bash /mnt/reg-probe/src/run_vm3.sh > /mnt/reg-probe/nohup3.log 2>&1 < /dev/null &
set -u
RUN=/mnt/reg-probe
IMG=rocm/dev-ubuntu-24.04:7.2.4-complete
KHB=Cijk_Alik_Bljk_BBS_BH_Bias_HA_S_SAV_UserArgs_MT16x16x256_MI16x16x1_SN_LDSB1_AFC1_AFEM1_AFEM1_ASEM1_CLR1_CADS0_DTLA0_DTLB0_DTVA0_DTVB0_EPS0_FDSI0_GRPM1_GRVWA8_GRVWB8_GSUAMBSK_GLS0_ISA942_IU1_K1_LDSTI0_LBSPPA512_LBSPPB512_LBSPPM0_LPA16_LPB16_LPM0_LRVW8_LWPMn1_MIAV0_MIWT1_1_MO40_NTn1_NTA0_NTB0_NTC0_NTD4_NTM0_NEPBS16_NLCA1_NLCB1_ONLL1_PGR2_PLR1_PKA1_SIA3_SS1_SPO0_SRVW0_SSO0_SVW1_SK0_SKFTR0_SKXCCM0_TLDS1_ULSGRO0_USL1_UIOFGRO0_USFGROn1_VSn1_VWA1_VWB1_WSGRA0_WSGRB0_WS64_WG16_4_4
cd "$RUN" || exit 2
mkdir -p logs out4 env state att_lib
[ -f steps3.tsv ] || printf 'step\trc\tseconds\tgpu\tlog\n' > steps3.tsv
log() { echo "$(date -u +%FT%TZ) $*" >> progress.log; }
dt() { awk -v a="$1" -v b="$EPOCHREALTIME" 'BEGIN{printf "%.1f", b-a}'; }
rec() { printf '%s\t%s\t%s\t%s\tlogs/%s.log\n' "$1" "$2" "$3" "$4" "$1" >> steps3.tsv; log "STEP $1 rc=$2 ${3}s gpu=$4"; }
hstep() {
  local name=$1 to=$2; shift 2; local t0=$EPOCHREALTIME
  timeout -k 15 "$to" "$@" > "logs/$name.log" 2>&1; local rc=$?
  rec "$name" "$rc" "$(dt "$t0")" -; return $rc
}
cstep() {
  local name=$1 to=$2 cmd=$3; local t0=$EPOCHREALTIME
  sudo -n docker exec -e HIP_VISIBLE_DEVICES=0 -e PYTHONUNBUFFERED=1 -w "${W:-/work/prog}" regprobe \
    timeout -k 15 "$to" bash -c "set -o pipefail; export PATH=/work/venv/bin:/opt/rocm/bin:\$PATH; $cmd" > "logs/$name.log" 2>&1
  local rc=$?; rec "$name" "$rc" "$(dt "$t0")" 0; return $rc
}
finish() {
  log "PACK4 gdb=$1"
  sudo -n docker exec regprobe chown -R "$(id -u):$(id -g)" /work/out4 /work/env > /dev/null 2>&1
  sudo -n chown -R "$(id -u):$(id -g)" out4 env > /dev/null 2>&1
  ls -laR out4/att > out4/att_listing.txt 2>&1
  find out4 env logs src steps3.tsv progress.log -type f ! -name '*.att' ! -name '*.out' ! -name '*.hipi' -print0 2>/dev/null \
    | sort -z | xargs -0 sha256sum > SHA256SUMS4.txt
  cut -c67- SHA256SUMS4.txt | tar -czf results4.tgz -T - SHA256SUMS4.txt
  sha256sum results4.tgz > results4.tgz.sha256
  log "ALL_DONE3 gdb=$1 files=$(wc -l < SHA256SUMS4.txt)"
  echo "$1" > state/ALL_DONE3
  exit 0
}

log "ROUND3 START host=$(hostname) image=$IMG"
hstep wait_gpus3 600 bash -c 'for i in $(seq 1 60); do n=$(rocminfo 2>/dev/null | grep -c "Name: *gfx942"); echo "$(date -u +%T) host gfx942 agents: $n"; [ "$n" -ge 8 ] && exit 0; sleep 10; done; exit 1' || finish ENV_FAIL
hstep host_env3 120 bash -c 'hostname; uname -r; cat /opt/rocm/.info/version; df -h /mnt | tail -n 1; cp -a /opt/rocm/lib/librocprof-trace-decoder.so* /mnt/reg-probe/att_lib/ 2>&1; true'
hstep pull3 900 sudo -n docker pull "$IMG" || finish ENV_FAIL
sudo -n docker rm -f regprobe > /dev/null 2>&1
hstep container3 180 sudo -n docker run -d --name regprobe --device=/dev/kfd --device=/dev/dri --ipc=host \
  --security-opt seccomp=unconfined --cap-add=SYS_PTRACE -v "$RUN":/work -w /work "$IMG" sleep infinity || finish ENV_FAIL
W=/work cstep cenv3 1200 "bash /work/src/cenv_regs.sh" || finish ENV_FAIL
W=/work cstep dirs3 60 "mkdir -p /work/out4/probe /work/out4/gdb /work/out4/att && cp /work/src/linear_768_loop.py /work/src/linear_768_dbg.py /work/prog/"
G="rocgdb -q -nx -batch"
HSACO=/work/out4/probe/mfma_probe_g.hsaco

# (1) the anchor code object and the program, without the debugger
W=/work/out4/probe cstep anchor_build 300 "cp /work/src/mfma_probe.hip . && hipcc --genco --offload-arch=gfx942 -O2 -g -o mfma_probe_g.hsaco mfma_probe.hip > build_hsaco.log 2>&1; rc=\$?; ls -la mfma_probe_g.hsaco; exit \$rc"
cstep dbg_run 300 "python3 linear_768_dbg.py $HSACO | tee /work/out4/probe/dbg_run_output.txt"

# (2) the hipBLASLt kernel: every wave stopped, registers where C[3,5] is made, MFMA count per wave
cstep gdb_regs3 600 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out4/gdb ENTRY=anchor ANCHOR=two_mfma KERNEL=$KHB DBGAPI_LOG=info $G -x /work/src/gdb_regs.py --args /work/venv/bin/python3 linear_768_dbg.py $HSACO; tail -n 3 /work/out4/gdb/gdb_regs.txt"
gdb=FAIL
grep -q 'GDB_REGS=DONE' out4/gdb/gdb_regs.txt 2> /dev/null && gdb=PASS
log "gdb_regs3=$gdb"

# (3) one wave instruction by instruction
if [ "$gdb" = PASS ]; then
  cstep gdb_step_hblt_w0 600 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out4/gdb TAG=hblt_w0 WAVE=0 WGX=0 MAXSTEPS=3000 ENTRY=anchor ANCHOR=two_mfma KERNEL=$KHB $G -x /work/src/gdb_step.py --args /work/venv/bin/python3 linear_768_dbg.py $HSACO; tail -n 2 /work/out4/gdb/gdb_step_hblt_w0.txt"
  cstep gdb_step_hblt_w3 600 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out4/gdb TAG=hblt_w3 WAVE=3 WGX=0 MAXSTEPS=3000 ENTRY=anchor ANCHOR=two_mfma KERNEL=$KHB $G -x /work/src/gdb_step.py --args /work/venv/bin/python3 linear_768_dbg.py $HSACO; tail -n 2 /work/out4/gdb/gdb_step_hblt_w3.txt"
fi
W=/work/repo/kernels/gemm cstep gdb_step_v0 300 "FLYDSL_DEBUG_ENABLE_DEBUG_INFO=1 ROCR_VISIBLE_DEVICES=0 OUT=/work/out4/gdb TAG=v0 ENTRY=pending KERNEL=gemm_v0_0 FULL=1 $G -x /work/src/gdb_step.py --args /work/venv/bin/python3 example_32x32x32.py; tail -n 2 /work/out4/gdb/gdb_step_v0.txt"

# (4) ATT of the same kernel: instructions per wave
W=/work cstep prof_venv3 600 "bash /work/src/prof_venv.sh"
W=/work cstep att3 900 "bash /work/src/att3.sh"
finish "$gdb"
