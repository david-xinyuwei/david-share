#!/usr/bin/env bash
# Rerun of the parts that failed in rdma2_bench.sh: perftest bandwidth with -e (sleep on CQ events), and NFS over RDMA vs TCP.
set -uo pipefail
R=10.81.1.6
O=/home/azureuser/rdma2; mkdir -p $O/raw/failed_first_try
exec > >(tee -a $O/bench.log) 2>&1
S="ssh -o BatchMode=yes $R"

D1=$(rdma link show | awk '/netdev eth0/{print $2}' | cut -d/ -f1)
D2=$($S "rdma link show" | awk '/netdev eth0/{print $2}' | cut -d/ -f1)
echo "=== v2 start $(date -Is)"
mde() { echo "vm1=$(systemctl is-active mdatp 2>/dev/null) vm2=$($S 'systemctl is-active mdatp 2>/dev/null')"; }
run() {
  local n=$1 sv=$2 cl=$3
  $S "pkill -x ib_write_bw; pkill -x ib_send_bw; true" 2>/dev/null
  [ -n "$sv" ] && $S "nohup $sv > /tmp/$n.server.out 2>&1 < /dev/null &" && sleep 2
  mpstat 1 > $O/raw/$n.vm1.mpstat 2>&1 & local M1=$!
  $S "nohup mpstat 1 > /tmp/$n.vm2.mpstat 2>&1 < /dev/null & echo \$! > /tmp/mp2"
  local t0=$(date +%s.%N)
  bash -c "$cl" > $O/raw/$n.client.out 2>&1; local rc=$?
  local t1=$(date +%s.%N)
  kill -INT $M1; $S 'kill -INT $(cat /tmp/mp2)'; sleep 1
  scp -q -o BatchMode=yes "$R:/tmp/$n.vm2.mpstat" "$O/raw/" 2>/dev/null
  [ -n "$sv" ] && scp -q -o BatchMode=yes "$R:/tmp/$n.server.out" "$O/raw/" 2>/dev/null
  echo "$n rc=$rc secs=$(awk -v a=$t1 -v b=$t0 'BEGIN{printf "%.1f", a-b}') mde[$(mde)]"
}
PT="-R -F --report_gbits"
for r in 1 2 3; do
  run rdmaw1_r$r "ib_write_bw -d $D2 $PT -s 1048576 -D 10 -q 1" "ib_write_bw -d $D1 $PT -s 1048576 -D 10 -q 1 $R"
  run rdmaw8_r$r "ib_write_bw -d $D2 $PT -s 1048576 -D 10 -q 8" "ib_write_bw -d $D1 $PT -s 1048576 -D 10 -q 8 $R"
  run rdmas1_r$r "ib_send_bw -d $D2 $PT -s 1048576 -D 10 -q 1" "ib_send_bw -d $D1 $PT -s 1048576 -D 10 -q 1 $R"
done
echo "=== v2 rdma done $(date -Is)"

sudo mkdir -p /etc/exports.d
echo "/mnt/nvme/nfsexp 10.81.1.0/24(rw,async,no_root_squash,insecure)" | sudo tee /etc/exports.d/brdma.exports >/dev/null
sudo exportfs -ra; sudo exportfs -v | head -n 3
echo "nfsd portlist: $(sudo cat /proc/fs/nfsd/portlist | tr '\n' ' ')"
$S "sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q linux-modules-extra-\$(uname -r) >/dev/null 2>&1; echo extra_rc=\$?; sudo modprobe rpcrdma; echo modprobe_rc=\$?; sudo umount /mnt/nfsr /mnt/nfst 2>/dev/null; sudo mount -t nfs -o vers=4.2,proto=rdma,port=20049 10.81.1.4:/mnt/nvme/nfsexp /mnt/nfsr; echo mount_rdma_rc=\$?; sudo mount -t nfs -o vers=4.2,proto=tcp,nconnect=16 10.81.1.4:/mnt/nvme/nfsexp /mnt/nfst; echo mount_tcp_rc=\$?; findmnt -t nfs4 -o TARGET,OPTIONS | cut -c1-170; sudo dmesg | grep -iE 'rpcrdma|frwr|rdma' | tail -n 6"
FIO="fio --name=mk --rw=read --bs=1M --size=8G --numjobs=8 --ioengine=libaio --iodepth=16 --direct=1 --runtime=20 --time_based --group_reporting --output-format=json"
for r in 1 2 3; do
  for p in r t; do
    sudo sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches'
    if $S "mountpoint -q /mnt/nfs$p"; then run nfs_${p}_r$r "" "$S '$FIO --directory=/mnt/nfs$p'"; else echo "nfs_${p}_r$r SKIPPED (not mounted)"; fi
  done
done
$S "sudo umount /mnt/nfsr /mnt/nfst 2>/dev/null; pkill -x qperf; true"
echo "=== v2 done $(date -Is)"
