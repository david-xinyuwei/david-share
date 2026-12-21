#!/usr/bin/env bash
# gen_data.sh gen <account>   : make 256x1 GiB + 50,000x1 MiB random files on NVMe, upload to Blob (timed)
# gen_data.sh amlfs           : copy the same files into AMLFS (timed)
set -uo pipefail
B=/opt/brdma
exec > >(tee -a $B/logs/gen_data.log) 2>&1
export AZCOPY_AUTO_LOGIN_TYPE=MSI AZCOPY_LOG_LOCATION=$B/logs/azcopy AZCOPY_JOB_PLAN_LOCATION=/mnt/nvme/azcopy_plans
ts() { date +%s.%N; }
side() { echo "{\"side\":\"$1\",\"seconds\":$2,\"GiB\":$3,\"rc\":$4,\"time\":\"$(date -Is)\"}" >> $B/results/side_measurements.jsonl; }
mkdir -p $B/results
case "$1" in
gen)
  ACC=$2; URL=https://$ACC.blob.core.windows.net
  echo "=== gen start $(date -Is)"
  mkdir -p /mnt/nvme/src/big /mnt/nvme/src/small
  seq 0 255 | sed 's#^#big/f#; s#$#.bin#' > $B/big.list
  python3 - <<'EOF'
import os
from multiprocessing import Pool
root = "/mnt/nvme/src/small"
def mk(d):
    p = f"{root}/d{d:02d}"; os.makedirs(p, exist_ok=True)
    for i in range(500):
        with open(f"{p}/f{i:03d}.bin", "wb") as f:
            f.write(os.urandom(1 << 20))
with Pool(50) as pool:
    pool.map(mk, range(100))
with open("/opt/brdma/small.list", "w") as f:
    for d in range(100):
        for i in range(500):
            f.write(f"small/d{d:02d}/f{i:03d}.bin\n")
EOF
  echo "small files: $(find /mnt/nvme/src/small -type f | wc -l)"
  fio --name=gen --directory=/mnt/nvme/src/big --filename_format='f$jobnum.bin' --rw=write --bs=16M --size=1G \
      --numjobs=256 --ioengine=psync --direct=1 --refill_buffers --group_reporting --output-format=terse >/dev/null
  echo "big files: $(ls /mnt/nvme/src/big | wc -l)  $(du -sh /mnt/nvme/src/big | cut -f1)"
  t0=$(ts); azcopy copy /mnt/nvme/src/big "$URL/data" --recursive --log-level=ERROR --output-level=essential; rc=$?
  side blob_upload_big_azcopy $(awk -v a=$(ts) -v b=$t0 'BEGIN{printf "%.3f", a-b}') 256 $rc
  t0=$(ts); azcopy copy /mnt/nvme/src/small "$URL/data" --recursive --log-level=ERROR --output-level=essential; rc=$?
  side blob_upload_small_azcopy $(awk -v a=$(ts) -v b=$t0 'BEGIN{printf "%.3f", a-b}') 48.83 $rc
  echo "=== gen done $(date -Is)"
  ;;
amlfs)
  echo "=== amlfs copy start $(date -Is)"
  mkdir -p /mnt/amlfs/big /mnt/amlfs/small /mnt/amlfs/ckpt
  t0=$(ts); ls /mnt/nvme/src/big | xargs -P 64 -I{} cp /mnt/nvme/src/big/{} /mnt/amlfs/big/{}; sync; rc=$?
  side amlfs_write_big_cp64 $(awk -v a=$(ts) -v b=$t0 'BEGIN{printf "%.3f", a-b}') 256 $rc
  t0=$(ts); ls /mnt/nvme/src/small | xargs -P 100 -I{} cp -r /mnt/nvme/src/small/{} /mnt/amlfs/small/{}; sync; rc=$?
  side amlfs_write_small_cp100 $(awk -v a=$(ts) -v b=$t0 'BEGIN{printf "%.3f", a-b}') 48.83 $rc
  echo "amlfs big: $(ls /mnt/amlfs/big | wc -l)  small: $(find /mnt/amlfs/small -type f | wc -l)"
  echo "=== amlfs copy done $(date -Is)"
  ;;
esac
