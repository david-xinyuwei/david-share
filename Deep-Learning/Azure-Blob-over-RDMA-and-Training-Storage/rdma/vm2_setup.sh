#!/usr/bin/env bash
# vm-brdma2: test tools + the same kernel as vm-brdma (6.17.0-1022-azure), booted next. Run as root.
set -uo pipefail
exec > >(tee -a /var/log/vm2_setup.log) 2>&1
export DEBIAN_FRONTEND=noninteractive
K=6.17.0-1022-azure
echo "=== vm2_setup $(date -Is) running=$(uname -r)"
apt-get update -q >/dev/null
apt-get install -y -q perftest qperf iperf3 sysstat nfs-common rdma-core ibverbs-utils fio "linux-image-$K" "linux-modules-$K" >/dev/null
echo "apt rc=$?"
echo 'GRUB_DEFAULT=saved' > /etc/default/grub.d/99-brdma.cfg
update-grub >/dev/null 2>&1
grub-set-default "Advanced options for Ubuntu>Ubuntu, with Linux $K"
grub-editenv list
dpkg-query -W rdma-core perftest qperf iperf3
echo "=== READY $(date -Is)"
