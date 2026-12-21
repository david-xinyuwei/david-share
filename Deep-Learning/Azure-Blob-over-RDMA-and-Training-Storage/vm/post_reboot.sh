#!/usr/bin/env bash
# post_reboot.sh <storage account>. After the reboot into 6.17: remount NVMe, re-check Guest RDMA, load Lustre, then start SDK build + data generation.
set -uo pipefail
B=/opt/brdma
exec > >(tee -a $B/logs/post_reboot.log) 2>&1
echo "=== post_reboot $(date -Is) kernel=$(uname -r)"
MD=$(ls /dev/md* 2>/dev/null | grep -E '/dev/md[0-9]+$' | head -1)
[ -z "$MD" ] && mdadm --assemble --scan && MD=$(ls /dev/md* | grep -E '/dev/md[0-9]+$' | head -1)
mkdir -p /mnt/nvme; mountpoint -q /mnt/nvme || mount -o noatime "$MD" /mnt/nvme
df -h /mnt/nvme
{
  echo "## kernel"; uname -r
  echo "## rdma-core"; dpkg-query -W rdma-core ibverbs-utils libibverbs1
  echo "## lsmod"; lsmod | grep -E '^mana|^ib_core|^lustre|^lnet' || true
  echo "## ibv_devinfo"; ibv_devinfo -v 2>&1 | grep -E 'hca_id|transport|node_guid|port:|state|link_layer|active_mtu|max_qp:'
  echo "## rdma link"; rdma link show
  echo "## nic"; ethtool -i eth0 | head -3; ip -br link
} > $B/env/guest_rdma_check_6.17.txt 2>&1
modprobe lustre && echo "lustre module loaded"
{
  echo "## lscpu"; lscpu | grep -E 'Model name|^CPU\(s\)|Thread|Socket|NUMA node\(s\)'
  echo "## mem"; free -g
  echo "## lsblk"; lsblk -o NAME,SIZE,MODEL,TYPE,MOUNTPOINT
  echo "## versions"; fio --version; azcopy --version; blobfuse2 --version; python3 --version
  dpkg -l | grep -E 'lustre|amlfs' | awk '{print $2, $3}'
} > $B/env/env_test.txt 2>&1
setsid nohup $B/build_sdk.sh > $B/logs/build_sdk.nohup 2>&1 < /dev/null &
echo "build_sdk pid=$!"
setsid nohup $B/gen_data.sh gen "$1" > $B/logs/gen_data.nohup 2>&1 < /dev/null &
echo "gen_data pid=$!"
echo "=== post_reboot done $(date -Is)"
