#!/usr/bin/env bash
# MI300X round 2 (2026-12-08). Round 1 (09:30-09:41): rocgdb attached to the process and listed the 8 GPUs, but its
# `break <kernel name>` never stopped a wave of the hipBLASLt kernel, and ATT stopped at "No module named 'yaml'".
# (1) Can rocgdb stop a wave on this VM at all: our one-wave MFMA kernel built with -g (gdb_probe.py).
# (2) The hipBLASLt kernel of linear_768.py, stopped through a host stop in its launch call and a breakpoint at the
#     kernel's address (gdb_entry.py): registers of every wave, MFMA count per wave, host call stack of the launch.
# (3) If (2) stops: single-step one wave of FlyDSL v0 (every instruction) and waves 0 and 3 of the hipBLASLt kernel.
# (4) ATT of the hipBLASLt kernel with pyyaml in the profiling venv (att2.sh).
# Started by source/regs2_e2e.ps1:
#   setsid nohup bash /mnt/reg-probe/src/run_vm2.sh > /mnt/reg-probe/nohup2.log 2>&1 < /dev/null &
set -u
RUN=/mnt/reg-probe
IMG=rocm/dev-ubuntu-24.04:7.2.4-complete
KHB=Cijk_Alik_Bljk_BBS_BH_Bias_HA_S_SAV_UserArgs_MT16x16x256_MI16x16x1_SN_LDSB1_AFC1_AFEM1_AFEM1_ASEM1_CLR1_CADS0_DTLA0_DTLB0_DTVA0_DTVB0_EPS0_FDSI0_GRPM1_GRVWA8_GRVWB8_GSUAMBSK_GLS0_ISA942_IU1_K1_LDSTI0_LBSPPA512_LBSPPB512_LBSPPM0_LPA16_LPB16_LPM0_LRVW8_LWPMn1_MIAV0_MIWT1_1_MO40_NTn1_NTA0_NTB0_NTC0_NTD4_NTM0_NEPBS16_NLCA1_NLCB1_ONLL1_PGR2_PLR1_PKA1_SIA3_SS1_SPO0_SRVW0_SSO0_SVW1_SK0_SKFTR0_SKXCCM0_TLDS1_ULSGRO0_USL1_UIOFGRO0_USFGROn1_VSn1_VWA1_VWB1_WSGRA0_WSGRB0_WS64_WG16_4_4
cd "$RUN" || exit 2
mkdir -p logs out3 env state att_lib
[ -f steps2.tsv ] || printf 'step\trc\tseconds\tgpu\tlog\n' > steps2.tsv
log() { echo "$(date -u +%FT%TZ) $*" >> progress.log; }
dt() { awk -v a="$1" -v b="$EPOCHREALTIME" 'BEGIN{printf "%.1f", b-a}'; }
rec() { printf '%s\t%s\t%s\t%s\tlogs/%s.log\n' "$1" "$2" "$3" "$4" "$1" >> steps2.tsv; log "STEP $1 rc=$2 ${3}s gpu=$4"; }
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
  log "PACK3 gdb=$1"
  sudo -n docker exec regprobe chown -R "$(id -u):$(id -g)" /work/out3 /work/env > /dev/null 2>&1
  sudo -n chown -R "$(id -u):$(id -g)" out3 env > /dev/null 2>&1
  ls -laR out3/att > out3/att_listing.txt 2>&1
  find out3 env logs src steps2.tsv progress.log -type f ! -name '*.att' ! -name '*.out' ! -name '*.hipi' -print0 2>/dev/null \
    | sort -z | xargs -0 sha256sum > SHA256SUMS3.txt
  cut -c67- SHA256SUMS3.txt | tar -czf results3.tgz -T - SHA256SUMS3.txt
  sha256sum results3.tgz > results3.tgz.sha256
  log "ALL_DONE2 gdb=$1 files=$(wc -l < SHA256SUMS3.txt)"
  echo "$1" > state/ALL_DONE2
  exit 0
}

log "ROUND2 START host=$(hostname) image=$IMG"
hstep wait_gpus2 600 bash -c 'for i in $(seq 1 60); do n=$(rocminfo 2>/dev/null | grep -c "Name: *gfx942"); echo "$(date -u +%T) host gfx942 agents: $n"; [ "$n" -ge 8 ] && exit 0; sleep 10; done; exit 1' || finish ENV_FAIL
hstep host_env2 120 bash -c 'hostname; uname -r; cat /opt/rocm/.info/version; df -h /mnt | tail -n 1; lspci -nn | grep -i -m 2 -E "MI300|74b5"; ls -la /opt/rocm/lib/librocprof-trace-decoder.so* 2>&1; cp -a /opt/rocm/lib/librocprof-trace-decoder.so* /mnt/reg-probe/att_lib/ 2>&1; true'
hstep pull2 900 sudo -n docker pull "$IMG" || finish ENV_FAIL
sudo -n docker image inspect --format '{{index .RepoDigests 0}} size={{.Size}}' "$IMG" > env/image_digest2.txt 2>&1
sudo -n docker rm -f regprobe > /dev/null 2>&1
hstep container2 180 sudo -n docker run -d --name regprobe --device=/dev/kfd --device=/dev/dri --ipc=host \
  --security-opt seccomp=unconfined --cap-add=SYS_PTRACE -v "$RUN":/work -w /work "$IMG" sleep infinity || finish ENV_FAIL
W=/work cstep cenv2 1200 "bash /work/src/cenv_regs.sh" || finish ENV_FAIL
W=/work cstep dirs2 60 "mkdir -p /work/out3/probe /work/out3/gdb /work/out3/att && cp /work/src/linear_768_loop.py /work/prog/"
G="rocgdb -q -nx -batch"

# (1) our one-wave kernel with debug info: does a GPU breakpoint stop a wave on this VM
W=/work/out3/probe cstep probe_build 300 "cp /work/src/mfma_probe.hip . && hipcc --offload-arch=gfx942 -O2 -g -save-temps -o mfma_probe_g mfma_probe.hip > build_g.log 2>&1 && s=\$(ls *gfx942*.s | head -n 1) && awk '/^_Z8two_mfmaPKtS0_Pf:/{f=1} f && /^[[:space:]]+(v_mfma|global_store|s_endpgm)/ {print NR\": \"\$0} /s_endpgm/ {if (f) exit}' \"\$s\" > probe_g_isa_lines.txt && cat probe_g_isa_lines.txt && ./mfma_probe_g | tee probe_g_output.txt"
W=/work/out3/probe cstep gdb_probe 240 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out3/gdb DBGAPI_LOG=info $G -x /work/src/gdb_probe.py --args ./mfma_probe_g; tail -n 3 /work/out3/gdb/gdb_probe.txt"

# (2) the hipBLASLt kernel of linear_768.py: every wave, registers where C[3,5] is made, host call stack of the launch
cstep gdb_regs2 600 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out3/gdb KERNEL=$KHB DBGAPI_LOG=info $G -x /work/src/gdb_regs.py --args /work/venv/bin/python3 linear_768.py; tail -n 3 /work/out3/gdb/gdb_regs.txt"
gdb=FAIL
grep -q 'GDB_REGS=DONE' out3/gdb/gdb_regs.txt 2> /dev/null && gdb=PASS
grep -q 'GDB_PROBE=DONE' out3/gdb/gdb_probe.txt 2> /dev/null && probe=PASS || probe=FAIL
log "probe=$probe gdb_regs=$gdb"

# (3) one wave instruction by instruction: FlyDSL v0 (all 43), the hipBLASLt kernel's waves 0 and 3 of workgroup 0
if [ "$gdb" = PASS ]; then
  W=/work/repo/kernels/gemm cstep gdb_step_v0 300 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out3/gdb TAG=v0 KERNEL=gemm_v0_0 FULL=1 $G -x /work/src/gdb_step.py --args /work/venv/bin/python3 example_32x32x32.py; tail -n 2 /work/out3/gdb/gdb_step_v0.txt"
  cstep gdb_step_hblt_w0 600 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out3/gdb TAG=hblt_w0 WAVE=0 WGX=0 MAXSTEPS=3000 KERNEL=$KHB $G -x /work/src/gdb_step.py --args /work/venv/bin/python3 linear_768.py; tail -n 2 /work/out3/gdb/gdb_step_hblt_w0.txt"
  cstep gdb_step_hblt_w3 600 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out3/gdb TAG=hblt_w3 WAVE=3 WGX=0 MAXSTEPS=3000 KERNEL=$KHB $G -x /work/src/gdb_step.py --args /work/venv/bin/python3 linear_768.py; tail -n 2 /work/out3/gdb/gdb_step_hblt_w3.txt"
fi

# (4) ATT of the same kernel: instructions per wave
W=/work cstep prof_venv2 600 "bash /work/src/prof_venv.sh"
W=/work cstep att2 900 "bash /work/src/att2.sh"
finish "$gdb"
