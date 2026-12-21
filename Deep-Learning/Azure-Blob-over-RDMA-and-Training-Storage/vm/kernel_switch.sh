#!/usr/bin/env bash
# Install azure kernel 6.17 (Guest RDMA blog: "recommend 6.17") + the prebuilt AMLFS client for it; boot it next.
set -uo pipefail
B=/opt/brdma
exec > >(tee -a $B/logs/kernel_switch.log) 2>&1
K=6.17.0-1022-azure
CLIENT=amlfs-lustre-client-2.17.0-28-gc7c975e
export DEBIAN_FRONTEND=noninteractive
echo "=== kernel_switch start $(date -Is) running=$(uname -r) target=$K"
EXTRA=""; apt-cache show linux-modules-extra-$K >/dev/null 2>&1 && EXTRA=linux-modules-extra-$K
apt-get install -y -q linux-image-$K linux-modules-$K $EXTRA || { echo "FAIL kernel install"; exit 2; }
apt-get install -y -q "$CLIENT=$K" || { echo "FAIL lustre client install"; exit 3; }
dpkg -l | grep -E "lustre|amlfs" | awk '{print $2, $3}' | tee $B/env/lustre_client_version.txt
ls /lib/modules/$K/updates 2>/dev/null | head; find /lib/modules/$K -name 'lustre.ko*' | head -2
echo 'GRUB_DEFAULT=saved' > /etc/default/grub.d/99-brdma.cfg
update-grub 2>&1 | tail -n 4
grub-set-default "Advanced options for Ubuntu>Ubuntu, with Linux $K"
grub-editenv list
grep -c "with Linux $K'" /boot/grub/grub.cfg
mdadm --detail --scan | tee -a /etc/mdadm/mdadm.conf
echo "READY_TO_REBOOT $(date -Is)"
