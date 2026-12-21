#!/usr/bin/env bash
# rdma_bench.sh <private IP of vm-brdma2>
# Guest RDMA VM to VM on MANA: TCP vs RDMA bandwidth, latency, CPU; then NFS over RDMA vs NFS over TCP.
# Run as azureuser on vm-brdma (sender, D96ds_v6). Receiver and NFS client: vm-brdma2 (E48ds_v6).
# The measured run used three scripts, kept byte for byte in data/rdma/rdma2/: rdma2_bench.sh (socket tests and
# latency), rdma2_bench_v2.sh (NFS) and rdma2_bench_v3.sh (RDMA bandwidth). This file joins them; see docs/TESTING.md.
set -uo pipefail
R=${1:?usage: rdma_bench.sh <private IP of vm-brdma2>}
L=$(hostname -I | awk '{print $1}')
O=/home/azureuser/rdma2; mkdir -p $O/raw
exec > >(tee -a $O/bench.log) 2>&1
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q qperf iperf3 nfs-kernel-server >/dev/null; echo "vm1 apt rc=$?"
S="ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new $R"
D1=$(rdma link show | awk '/netdev eth0/{print $2}' | cut -d/ -f1)
D2=$($S "rdma link show" | awk '/netdev eth0/{print $2}' | cut -d/ -f1)
echo "=== start $(date -Is) dev vm1=$D1 vm2=$D2 kernel vm1=$(uname -r) vm2=$($S uname -r)"
mde() { echo "vm1=$(systemctl is-active mdatp 2>/dev/null) vm2=$($S 'systemctl is-active mdatp 2>/dev/null')"; }

run() {  # name server_cmd client_cmd
  local n=$1 sv=$2 cl=$3
  $S "pkill -x ib_write_bw; pkill -x ib_send_bw; pkill -x ib_write_lat; pkill -x iperf3; true" 2>/dev/null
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

# -R: connect through rdma_cm. Polling mode: perftest's event mode (-e / --use_event) does not run with -D on WRITE.
PT="-R -F --report_gbits"
$S "pkill -x qperf; nohup qperf > /tmp/qperf.out 2>&1 < /dev/null &"
for r in 1 2 3; do
  run tcp1_r$r  "iperf3 -s -1" "iperf3 -c $R -t 10 -P 1 -J"
  run tcp8_r$r  "iperf3 -s -1" "iperf3 -c $R -t 10 -P 8 -J"
  run rdmaw1_r$r "ib_write_bw -d $D2 $PT -s 1048576 -D 10 -q 1" "ib_write_bw -d $D1 $PT -s 1048576 -D 10 -q 1 $R"
  run rdmaw8_r$r "ib_write_bw -d $D2 $PT -s 1048576 -D 10 -q 8" "ib_write_bw -d $D1 $PT -s 1048576 -D 10 -q 8 $R"
  run rdmas1_r$r "ib_send_bw -d $D2 $PT -s 1048576 -D 10 -q 1" "ib_send_bw -d $D1 $PT -s 1048576 -D 10 -q 1 $R"
  run lat_rdma8_r$r "ib_write_lat -d $D2 -R -F -s 8 -n 20000" "ib_write_lat -d $D1 -R -F -s 8 -n 20000 $R"
  run lat_rdma4k_r$r "ib_write_lat -d $D2 -R -F -s 4096 -n 20000" "ib_write_lat -d $D1 -R -F -s 4096 -n 20000 $R"
  run lat_tcp8_r$r "" "qperf $R -t 10 -m 8 -vu tcp_lat"
  run lat_tcp4k_r$r "" "qperf $R -t 10 -m 4096 -vu tcp_lat"
done
echo "=== socket tests done $(date -Is)"

# NFS: vm-brdma exports a directory on its local NVMe; vm-brdma2 mounts it over RDMA (port 20049) and over TCP (nconnect=16).
sudo mkdir -p /mnt/nvme/nfsexp /etc/exports.d && sudo chown azureuser /mnt/nvme/nfsexp
fio --name=mk --directory=/mnt/nvme/nfsexp --rw=write --bs=16M --size=8G --numjobs=8 --ioengine=psync --end_fsync=1 --group_reporting >/dev/null
echo "/mnt/nvme/nfsexp 10.81.1.0/24(rw,async,no_root_squash,insecure)" | sudo tee /etc/exports.d/brdma.exports >/dev/null
sudo systemctl restart nfs-server && sudo exportfs -ra
sudo modprobe svcrdma 2>/dev/null || sudo modprobe rpcrdma
echo "rdma 20049" | sudo tee /proc/fs/nfsd/portlist >/dev/null; echo "nfsd portlist: $(sudo cat /proc/fs/nfsd/portlist | tr '\n' ' ')"
$S "sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q linux-modules-extra-\$(uname -r) >/dev/null 2>&1; echo extra_rc=\$?; sudo modprobe rpcrdma; echo modprobe_rc=\$?; sudo mkdir -p /mnt/nfsr /mnt/nfst; sudo mount -t nfs -o vers=4.2,proto=rdma,port=20049 $L:/mnt/nvme/nfsexp /mnt/nfsr; echo mount_rdma_rc=\$?; sudo mount -t nfs -o vers=4.2,proto=tcp,nconnect=16 $L:/mnt/nvme/nfsexp /mnt/nfst; echo mount_tcp_rc=\$?; findmnt -t nfs4 -o TARGET,OPTIONS | cut -c1-170; sudo dmesg | grep -iE 'rpcrdma|frwr|rdma' | tail -n 6"
FIO="fio --name=mk --rw=read --bs=1M --size=8G --numjobs=8 --ioengine=libaio --iodepth=16 --direct=1 --runtime=20 --time_based --group_reporting --output-format=json"
for r in 1 2 3; do
  for p in r t; do
    sudo sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches'
    if $S "mountpoint -q /mnt/nfs$p"; then run nfs_${p}_r$r "" "$S '$FIO --directory=/mnt/nfs$p'"; else echo "nfs_${p}_r$r SKIPPED (not mounted)"; fi
  done
done
$S "sudo umount /mnt/nfsr /mnt/nfst 2>/dev/null; pkill -x qperf; true"
echo "=== done $(date -Is)"
