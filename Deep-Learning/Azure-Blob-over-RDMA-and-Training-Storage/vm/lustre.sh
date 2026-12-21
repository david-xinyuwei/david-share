#!/usr/bin/env bash
# lustre.sh install            : install the AMLFS Lustre client built for the running kernel
# lustre.sh mount <mgs_ip>     : mount lustrefs at /mnt/amlfs and record layout/tunables
set -uo pipefail
B=/opt/brdma
exec > >(tee -a $B/logs/lustre.log) 2>&1
echo "=== lustre $1 $(date -Is) kernel=$(uname -r)"
case "$1" in
install)
  K=$(uname -r)
  PKG=""
  for p in $(apt-cache pkgnames amlfs-lustre-client | sort -V -r); do
    if apt-cache madison "$p" | awk '{print $3}' | grep -qxF "$K"; then PKG=$p; break; fi
  done
  if [ -z "$PKG" ]; then echo "NO_CLIENT_FOR_KERNEL $K"; exit 3; fi
  echo "installing $PKG=$K"
  DEBIAN_FRONTEND=noninteractive apt-get install -y -q "$PKG=$K" || exit 4
  dpkg -l | grep -E 'amlfs|lustre' | awk '{print $2, $3}' | tee $B/env/lustre_client_version.txt
  modprobe lustre && lsmod | grep -E '^lustre|^lnet' 
  ;;
mount)
  MGS=$2
  mkdir -p /mnt/amlfs
  mountpoint -q /mnt/amlfs || mount -t lustre -o noatime,flock "$MGS@tcp:/lustrefs" /mnt/amlfs || exit 5
  {
    echo "## mount"; findmnt /mnt/amlfs
    echo "## lfs df -h"; lfs df -h /mnt/amlfs
    echo "## default layout"; lfs getstripe -d /mnt/amlfs
    echo "## client tunables"
    lctl get_param osc.*.max_rpcs_in_flight osc.*.max_dirty_mb llite.*.max_read_ahead_mb llite.*.max_read_ahead_per_file_mb llite.*.max_cached_mb 2>/dev/null | sort | uniq -c | head -20
  } > $B/env/amlfs_layout.txt 2>&1
  cat $B/env/amlfs_layout.txt
  ;;
esac
echo "=== lustre $1 done $(date -Is)"
