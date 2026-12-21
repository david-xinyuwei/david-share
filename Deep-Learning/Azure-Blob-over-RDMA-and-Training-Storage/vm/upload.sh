#!/usr/bin/env bash
# Upload the generated NVMe data to Blob through the private endpoint (timed side measurement).
set -uo pipefail
B=/opt/brdma; ACC=$1; URL=https://$ACC.blob.core.windows.net
exec > >(tee -a $B/logs/upload.log) 2>&1
export AZCOPY_AUTO_LOGIN_TYPE=MSI AZCOPY_LOG_LOCATION=$B/logs/azcopy AZCOPY_JOB_PLAN_LOCATION=/mnt/nvme/azcopy_plans
ts() { date +%s.%N; }
side() { echo "{\"side\":\"$1\",\"seconds\":$2,\"GiB\":$3,\"rc\":$4,\"path\":\"private_endpoint\",\"time\":\"$(date -Is)\"}" >> $B/results/side_measurements.jsonl; }
echo "=== upload start $(date -Is) $(getent hosts $ACC.blob.core.windows.net)"
t0=$(ts); azcopy copy /mnt/nvme/src/big "$URL/data" --recursive --log-level=ERROR --output-level=essential; rc=$?
side blob_upload_big_azcopy $(awk -v a=$(ts) -v b=$t0 'BEGIN{printf "%.3f", a-b}') 256 $rc
t0=$(ts); azcopy copy /mnt/nvme/src/small "$URL/data" --recursive --log-level=ERROR --output-level=essential; rc=$?
side blob_upload_small_azcopy $(awk -v a=$(ts) -v b=$t0 'BEGIN{printf "%.3f", a-b}') 48.83 $rc
echo "=== upload done $(date -Is)"
