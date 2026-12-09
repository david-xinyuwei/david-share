#!/usr/bin/env bash
# Round 3b on the still-running VM (HOLD), in the same container: gdb_regs.py with ENTRY=anchor_first on
# linear_768_dbg2.py (anchor before any lin(A), pending `break <kernel>` created from the anchor wave); if it stops,
# single-step waves 0 and 3 of workgroup 0 the same way; FlyDSL v0 again with the fixed wave name parsing.
# Packs results5.tgz with SHA256SUMS5.txt. Run: bash /mnt/reg-probe/src/fix4.sh
set -u
RUN=/mnt/reg-probe
cd "$RUN" || exit 2
mkdir -p out5/gdb logs
KHB=Cijk_Alik_Bljk_BBS_BH_Bias_HA_S_SAV_UserArgs_MT16x16x256_MI16x16x1_SN_LDSB1_AFC1_AFEM1_AFEM1_ASEM1_CLR1_CADS0_DTLA0_DTLB0_DTVA0_DTVB0_EPS0_FDSI0_GRPM1_GRVWA8_GRVWB8_GSUAMBSK_GLS0_ISA942_IU1_K1_LDSTI0_LBSPPA512_LBSPPB512_LBSPPM0_LPA16_LPB16_LPM0_LRVW8_LWPMn1_MIAV0_MIWT1_1_MO40_NTn1_NTA0_NTB0_NTC0_NTD4_NTM0_NEPBS16_NLCA1_NLCB1_ONLL1_PGR2_PLR1_PKA1_SIA3_SS1_SPO0_SRVW0_SSO0_SVW1_SK0_SKFTR0_SKXCCM0_TLDS1_ULSGRO0_USL1_UIOFGRO0_USFGROn1_VSn1_VWA1_VWB1_WSGRA0_WSGRB0_WS64_WG16_4_4
G="rocgdb -q -nx -batch"
HSACO=/work/out4/probe/mfma_probe_g.hsaco
log() { echo "$(date -u +%FT%TZ) $*" >> progress.log; }
dx() {  # dx <name> <timeout s> <command>; in $W (default /work/prog) on GPU 0
  local t0=$EPOCHREALTIME
  sudo -n docker exec -e HIP_VISIBLE_DEVICES=0 -e PYTHONUNBUFFERED=1 -w "${W:-/work/prog}" regprobe \
    timeout -k 15 "$2" bash -c "export PATH=/work/venv/bin:/opt/rocm/bin:\$PATH; $3" > "logs/$1.log" 2>&1
  local rc=$?
  log "STEP $1 rc=$rc $(awk -v a="$t0" -v b="$EPOCHREALTIME" 'BEGIN{printf "%.1f", b-a}')s"
  return $rc
}
log "ROUND3B START"
sudo -n cp src/linear_768_dbg2.py prog/ || exit 3
dx dbg2_run 300 "python3 linear_768_dbg2.py $HSACO | tee /work/out5/dbg2_run_output.txt"
dx gdb_regs4 600 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out5/gdb ENTRY=anchor_first ANCHOR=two_mfma KERNEL=$KHB DBGAPI_LOG=info $G -x /work/src/gdb_regs.py --args /work/venv/bin/python3 linear_768_dbg2.py $HSACO; tail -n 3 /work/out5/gdb/gdb_regs.txt"
gdb=FAIL
grep -q 'GDB_REGS=DONE' out5/gdb/gdb_regs.txt 2> /dev/null && gdb=PASS
log "gdb_regs4=$gdb"
if [ "$gdb" = PASS ]; then
  dx gdb_step4_w0 600 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out5/gdb TAG=hblt_w0 WAVE=0 WGX=0 MAXSTEPS=3000 ENTRY=anchor_first ANCHOR=two_mfma KERNEL=$KHB $G -x /work/src/gdb_step.py --args /work/venv/bin/python3 linear_768_dbg2.py $HSACO; tail -n 2 /work/out5/gdb/gdb_step_hblt_w0.txt"
  dx gdb_step4_w3 600 "ROCR_VISIBLE_DEVICES=0 OUT=/work/out5/gdb TAG=hblt_w3 WAVE=3 WGX=0 MAXSTEPS=3000 ENTRY=anchor_first ANCHOR=two_mfma KERNEL=$KHB $G -x /work/src/gdb_step.py --args /work/venv/bin/python3 linear_768_dbg2.py $HSACO; tail -n 2 /work/out5/gdb/gdb_step_hblt_w3.txt"
fi
W=/work/repo/kernels/gemm dx gdb_step4_v0 300 "FLYDSL_DEBUG_ENABLE_DEBUG_INFO=1 ROCR_VISIBLE_DEVICES=0 OUT=/work/out5/gdb TAG=v0 ENTRY=pending KERNEL=gemm_v0_0 FULL=1 $G -x /work/src/gdb_step.py --args /work/venv/bin/python3 example_32x32x32.py; tail -n 2 /work/out5/gdb/gdb_step_v0.txt"
sudo -n docker exec regprobe chown -R "$(id -u):$(id -g)" /work/out5 > /dev/null 2>&1
sudo -n chown -R "$(id -u):$(id -g)" out5 > /dev/null 2>&1
find out5 logs/dbg2_run.log logs/gdb_regs4.log logs/gdb_step4_*.log src progress.log -type f -print0 2>/dev/null \
  | sort -z | xargs -0 sha256sum > SHA256SUMS5.txt
cut -c67- SHA256SUMS5.txt | tar -czf results5.tgz -T - SHA256SUMS5.txt
sha256sum results5.tgz > results5.tgz.sha256
log "ROUND3B DONE gdb=$gdb files=$(wc -l < SHA256SUMS5.txt)"
echo "ROUND3B_DONE gdb=$gdb"
