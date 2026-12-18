#!/usr/bin/env bash
# Bring your own weights, step 2b on the H100 VM: the azcopy call of azure-ai-projects' models.create, run here because
# the weights are here. The SAS URI comes from the signed-in machine through ssh stdin into a 0600 file and is deleted after the copy.
#   bash byow/upload.sh <sas file> <source dir> <log>
set -uo pipefail
SAS_FILE=$1; SRC=$2; LOG=$3
export AZCOPY_LOG_LOCATION=/nvme/run/azcopy_logs AZCOPY_JOB_PLAN_LOCATION=/nvme/run/azcopy_plans
mkdir -p "$AZCOPY_LOG_LOCATION" "$AZCOPY_JOB_PLAN_LOCATION"
echo "UPLOAD_START $(date -Is) src=$SRC bytes=$(du -sb "$SRC" | cut -f1) files=$(ls "$SRC" | wc -l)" >> /nvme/run/pipeline.log
/nvme/tools/azcopy copy "$SRC/*" "$(cat "$SAS_FILE")" --from-to LocalBlob --recursive --output-level essential > "$LOG" 2>&1
rc=$?
rm -f "$SAS_FILE"
echo "UPLOAD_RC=$rc $(date -Is) src=$SRC" >> /nvme/run/pipeline.log
sed -i -E 's/(sig|se|st|sv|sp|sr|skoid|sktid|skt|ske|sks|skv|saoid|suoid|scid)=[^&" ]+/\1=REDACTED/g' "$LOG"
exit $rc
