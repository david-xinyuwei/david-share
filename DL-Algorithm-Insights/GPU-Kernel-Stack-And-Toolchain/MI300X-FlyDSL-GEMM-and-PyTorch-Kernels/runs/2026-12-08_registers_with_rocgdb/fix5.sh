#!/usr/bin/env bash
# Round 3c (diagnostic, still-running VM with HOLD): why the hipBLASLt kernel breakpoint never fires.
# 1) rocprofv3 kernel trace of the same program (linear_768_dbg2.py): is the dispatched kernel the one we break on?
# 2) rocgdb: anchor stop, pending `break <kernel>` from the GPU wave, `catch syscall exit_group`, continue; at the exit
#    stop (code objects still loaded) print the breakpoint locations, every symbol with that name, the code objects.
# Packs results6.tgz with SHA256SUMS6.txt. Run: bash /mnt/reg-probe/src/fix5.sh
set -u
RUN=/mnt/reg-probe
cd "$RUN" || exit 2
mkdir -p out6/kt out6/gdb logs
KHB=$(grep -m1 -o 'KHB=[A-Za-z0-9_]*' src/fix4.sh | cut -c5-)
HSACO=/work/out4/probe/mfma_probe_g.hsaco
log() { echo "$(date -u +%FT%TZ) $*" >> progress.log; }
dx() {  # dx <name> <timeout s> <command>; in /work/prog on GPU 0
  local t0=$EPOCHREALTIME
  sudo -n docker exec -e HIP_VISIBLE_DEVICES=0 -e PYTHONUNBUFFERED=1 -w /work/prog regprobe \
    timeout -k 15 "$2" bash -c "export PATH=/work/venv/bin:/opt/rocm/bin:\$PATH; $3" > "logs/$1.log" 2>&1
  local rc=$?
  log "STEP $1 rc=$rc $(awk -v a="$t0" -v b="$EPOCHREALTIME" 'BEGIN{printf "%.1f", b-a}')s"
  return $rc
}
log "ROUND3C START"
echo "$KHB" > out6/kernel_name_broken_on.txt
dx kt_dbg2 300 "rocprofv3 --kernel-trace --output-format csv -d /work/out6/kt -- python3 linear_768_dbg2.py $HSACO"
dx gdb_diag 300 "ROCR_VISIBLE_DEVICES=0 rocgdb -q -nx -batch -ex 'set pagination off' -ex 'set width 0' \
 -ex 'set breakpoint pending on' -ex 'break two_mfma' -ex 'break hipblasLtMatmul' -ex 'catch syscall 231' \
 -ex 'run' -ex 'thread' -ex 'delete 1' -ex 'break $KHB' -ex 'info breakpoints' -ex 'continue' -ex 'thread' \
 -ex 'bt 3' -ex 'info breakpoints' -ex 'finish' -ex 'thread' -ex 'info breakpoints' -ex 'info dispatches' \
 -ex 'info functions ^$KHB\$' -ex 'info sharedlibrary' -ex 'kill' \
 --args /work/venv/bin/python3 linear_768_dbg2.py $HSACO > /work/out6/gdb/gdb_diag.txt 2>&1; tail -n 5 /work/out6/gdb/gdb_diag.txt"
sudo -n docker exec regprobe chown -R "$(id -u):$(id -g)" /work/out6 > /dev/null 2>&1
sudo -n chown -R "$(id -u):$(id -g)" out6 > /dev/null 2>&1
CSV=$(find out6/kt -name '*kernel_trace.csv' | head -n 1)
python3 - "$CSV" "$KHB" > out6/kt_summary.txt 2>&1 << 'EOF'
import csv, sys
path, khb = sys.argv[1], sys.argv[2]
rows = list(csv.DictReader(open(path)))
print("csv", path, "dispatches", len(rows))
for r in rows:
    k = r.get("Kernel_Name", "")
    print("dispatch", r.get("Dispatch_Id"), "grid", r.get("Grid_Size_X"), r.get("Grid_Size_Y"), r.get("Grid_Size_Z"),
          "wg", r.get("Workgroup_Size_X"), "same_as_breakpoint_name", k == khb, "same_prefix100", k[:100] == khb[:100],
          "len", len(k), len(khb), k[:160])
print("BREAKPOINT_NAME_DISPATCHED", any(r.get("Kernel_Name", "") == khb for r in rows))
EOF
cat out6/kt_summary.txt
grep -n -E 'Breakpoint|Catchpoint|breakpoint +keep|catchpoint|<PENDING>|^0x|memory://|AMDGPU|warning|Non-debugging' \
  out6/gdb/gdb_diag.txt | cut -c1-220 | head -n 40
find out6 logs/kt_dbg2.log logs/gdb_diag.log src/fix5.sh progress.log -type f -print0 2>/dev/null \
  | sort -z | xargs -0 sha256sum > SHA256SUMS6.txt
cut -c67- SHA256SUMS6.txt | tar -czf results6.tgz -T - SHA256SUMS6.txt
sha256sum results6.tgz > results6.tgz.sha256
log "ROUND3C DONE files=$(wc -l < SHA256SUMS6.txt)"
echo "ROUND3C_DONE"
