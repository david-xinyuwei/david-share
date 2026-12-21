#!/usr/bin/env bash
# Where the CPU goes: mpstat + pidstat while AMLFS, BlobFuse2, azcopy and the C++ SDK read the same kind of data.
set -uo pipefail
B=/opt/brdma; ACC=${1:?usage: diag.sh <storage account>}; URL=https://$ACC.blob.core.windows.net
export AZCOPY_AUTO_LOGIN_TYPE=MSI AZCOPY_LOG_LOCATION=$B/logs/azcopy AZCOPY_JOB_PLAN_LOCATION=/mnt/nvme/azcopy_plans
O=$B/results/diag; mkdir -p $O
exec > >(tee -a $B/logs/diag.log) 2>&1
echo "=== diag start $(date -Is)"
head -n 64 $B/big.list > $B/big64.list
drop() { sync; echo 3 > /proc/sys/vm/drop_caches; lctl set_param -n ldlm.namespaces.*.lru_size=clear >/dev/null 2>&1; }
run() {
  local n=$1; shift
  drop; sleep 2
  mpstat 1 > $O/$n.mpstat & local M=$!
  pidstat -u 1 > $O/$n.pidstat & local P=$!
  sleep 1
  local t0=$(date +%s.%N)
  "$@" > $O/$n.out 2>&1; local rc=$?
  local t1=$(date +%s.%N)
  kill $M $P; wait $M $P 2>/dev/null
  echo "$n rc=$rc seconds=$(awk -v a=$t1 -v b=$t0 'BEGIN{printf "%.2f", a-b}')" | tee -a $O/summary.txt
}
run amlfs_read64 python3 $B/reader.py --root /mnt/amlfs --list $B/big64.list --threads 64
blobfuse2 mount /mnt/bf2data --config-file=$B/bf2_data.yaml; sleep 2
run bf2_read64 python3 $B/reader.py --root /mnt/bf2data --list $B/big64.list --threads 64
blobfuse2 unmount /mnt/bf2data
mkdir -p /mnt/nvme/diag && rm -rf /mnt/nvme/diag/* /mnt/nvme/diag_dl
fio --name=ck --directory=/mnt/nvme/diag --rw=write --bs=16M --size=20G --numjobs=2 --ioengine=psync --end_fsync=1 --group_reporting >/dev/null
azcopy copy /mnt/nvme/diag "$URL/ckpt/diag" --recursive --log-level=ERROR --output-level=quiet; echo "upload rc=$?"
run azcopy_dl_2x20G azcopy copy "$URL/ckpt/diag" /mnt/nvme/diag_dl --recursive --log-level=ERROR --output-level=quiet
$B/blobbench/build/blobbench --url $URL --container sdk --mode upload --prefix big20_ --size $((20<<30)) --count 2 --threads 2 --concurrency 16 --chunk $((8<<20)) > $O/sdk_upload_2x20G.out 2>&1; echo "sdk upload rc=$?"
run sdk_dl_2x20G $B/blobbench/build/blobbench --url $URL --container sdk --mode download --prefix big20_ --size $((20<<30)) --count 2 --threads 2 --concurrency 32 --chunk $((8<<20))
rm -rf /mnt/nvme/diag /mnt/nvme/diag_dl
azcopy remove "$URL/ckpt/diag" --recursive --log-level=ERROR --output-level=quiet
# per-run averages: core-equivalents busy = vCPUs * (100 - %idle - %iowait) / 100, and the share in usr/sys/soft/steal
for f in $O/*.mpstat; do
  awk -v n=$(basename $f .mpstat) -v cpus=$(nproc) '$1=="Average:" && $2=="all" {
     busy=100-$NF-$6; printf "%s busy_cores=%.1f usr=%.1f%% sys=%.1f%% soft=%.1f%% irq=%.1f%% steal=%.1f%% iowait=%.1f%%\n", n, cpus*busy/100, $3, $5, $8, $7, $9, $6 }' $f | tee -a $O/summary.txt
done
echo "=== diag done $(date -Is)"
