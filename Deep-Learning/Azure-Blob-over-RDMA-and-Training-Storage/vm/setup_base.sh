#!/usr/bin/env bash
# Base setup on vm-brdma (run as root). Logs to /opt/brdma/logs/setup_base.log
set -uo pipefail
B=/opt/brdma; mkdir -p $B/logs $B/env
exec > >(tee -a $B/logs/setup_base.log) 2>&1
echo "=== setup_base start $(date -Is)"
export DEBIAN_FRONTEND=noninteractive

{
  echo "## uname"; uname -a
  echo "## os-release"; cat /etc/os-release
  echo "## lscpu"; lscpu | grep -E 'Model name|^CPU\(s\)|Thread|Socket|NUMA node\(s\)'
  echo "## mem"; free -g
  echo "## lsblk"; lsblk -o NAME,SIZE,MODEL,TYPE,MOUNTPOINT
  echo "## nic"; ip -br addr; ethtool -i eth0 2>/dev/null || true
  echo "## lsmod mana"; lsmod | grep -i mana || true
  echo "## /sys/class/infiniband"; ls -l /sys/class/infiniband 2>/dev/null || echo none
} > $B/env/env_boot.txt 2>&1

apt-get update -q
apt-get install -y -q fio jq mdadm xfsprogs nvme-cli rdma-core ibverbs-utils perftest sysstat \
  build-essential cmake ninja-build pkg-config git curl zip unzip tar python3-venv fuse3 libfuse3-3 \
  ca-certificates apt-transport-https lsb-release gnupg >/dev/null
echo "apt base rc=$?"

{
  echo "## kernel"; uname -r
  echo "## rdma-core"; dpkg-query -W rdma-core ibverbs-utils libibverbs1 2>/dev/null
  echo "## lsmod mana"; lsmod | grep -i -E 'mana|ib_core' || true
  echo "## ibv_devinfo"; ibv_devinfo -v 2>&1 | grep -E 'hca_id|transport|fw_ver|node_guid|port:|state|link_layer|active_mtu|max_qp:' || true
  echo "## rdma link"; rdma link show 2>&1 || true
  echo "## ethtool eth0"; ethtool -i eth0 2>&1 || true
} > $B/env/guest_rdma_check.txt 2>&1
echo "guest rdma check written"

# Local NVMe (Microsoft NVMe Direct Disk) -> RAID0 /mnt/nvme
LOCAL=$(nvme list -o json | jq -r '.Devices[] | select(.ModelNumber|test("Direct Disk")) | .DevicePath' | sort)
echo "local nvme: $LOCAL"
N=$(echo "$LOCAL" | grep -c nvme || true)
if [ "$N" -ge 1 ] && ! mountpoint -q /mnt/nvme; then
  mdadm --create /dev/md0 --level=0 --raid-devices=$N --chunk=512 --force --run $LOCAL
  mkfs.xfs -f /dev/md0 >/dev/null
  mkdir -p /mnt/nvme && mount -o noatime /dev/md0 /mnt/nvme
fi
df -h /mnt/nvme

# azcopy
curl -sSL https://aka.ms/downloadazcopy-v10-linux -o /tmp/azcopy.tgz && \
  tar -xzf /tmp/azcopy.tgz -C /tmp && cp /tmp/azcopy_linux_amd64_*/azcopy /usr/local/bin/ && chmod 755 /usr/local/bin/azcopy
azcopy --version

# blobfuse2 + AMLFS client repo (packages.microsoft.com)
curl -sSL https://packages.microsoft.com/config/ubuntu/24.04/packages-microsoft-prod.deb -o /tmp/pmc.deb && dpkg -i /tmp/pmc.deb >/dev/null
. /etc/lsb-release
curl -sL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor --yes -o /etc/apt/trusted.gpg.d/microsoft-amlfs.gpg
echo "deb [arch=amd64] https://packages.microsoft.com/repos/amlfs-${DISTRIB_CODENAME}/ ${DISTRIB_CODENAME} main" > /etc/apt/sources.list.d/amlfs.list
apt-get update -q
apt-get install -y -q blobfuse2 >/dev/null; echo "blobfuse2 rc=$?"; blobfuse2 --version
{
  echo "## running kernel $(uname -r)"
  for p in $(apt-cache pkgnames amlfs-lustre-client | sort); do
    echo "## $p"; apt-cache madison "$p" | awk '{print $3}' | grep -F "$(uname -r)" || echo "  (no build for $(uname -r))"
  done
  echo "## kernels available for all clients (last 15 of first pkg)"
  p1=$(apt-cache pkgnames amlfs-lustre-client | sort | tail -1); apt-cache madison "$p1" | awk '{print $3}' | sort -V | tail -15
} > $B/env/amlfs_client_candidates.txt 2>&1
cat $B/env/amlfs_client_candidates.txt | head -40
echo "=== setup_base done $(date -Is)"
