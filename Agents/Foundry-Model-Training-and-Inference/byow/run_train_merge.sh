#!/usr/bin/env bash
# Bring your own weights on the H100 VM: train the adapter, then merge and check it. One line per stage in pipeline.log.
set -uo pipefail
source /nvme/venv/bin/activate
export HF_HOME=/nvme/cache/hf TMPDIR=/nvme/cache/tmp PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
cd /nvme/run
echo "TRAIN_START $(date -Is)" >> /nvme/run/pipeline.log
python /nvme/run/scripts/train_lora.py --micro "${MICRO:-8}" > /nvme/run/train.out 2>&1
rc=$?; echo "TRAIN_RC=$rc $(date -Is)" >> /nvme/run/pipeline.log
[ $rc -eq 0 ] || exit $rc
python /nvme/run/scripts/merge_lora.py > /nvme/run/merge.out 2>&1
rc=$?; echo "MERGE_RC=$rc $(date -Is)" >> /nvme/run/pipeline.log
echo "PIPELINE_END $(date -Is)" >> /nvme/run/pipeline.log
exit $rc
