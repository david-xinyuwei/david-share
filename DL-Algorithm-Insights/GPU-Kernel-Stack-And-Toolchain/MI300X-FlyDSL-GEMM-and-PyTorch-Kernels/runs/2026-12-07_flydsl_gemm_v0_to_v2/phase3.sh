#!/usr/bin/env bash
# Phase 3: clock and power under a steady load on GPU 0: each case runs 12 s back to back (sustain.py) while
# amd-smi samples GPU 0 continuously.  Started on the VM:  setsid nohup bash /mnt/gemm-e2e/src/phase3.sh > /mnt/gemm-e2e/nohup3.log 2>&1 < /dev/null &
set -u
RUN=/mnt/gemm-e2e
cd "$RUN" || exit 2
mkdir -p out3 logs3 state
log() { echo "$(date -u +%FT%TZ) P3 $*" >> progress.log; }
sudo -n docker cp src/sustain.py gemm:/work/repo/kernels/gemm/sustain.py
log START
for c in v2 v0_128x128 torch; do
  touch state/p3_sampling
  ( while [ -f state/p3_sampling ]; do echo "T $(date +%s.%N)"; amd-smi metric -g 0 -c -p -u 2>&1; done > "out3/smi_$c.txt" ) &
  sp=$!
  sudo -n docker exec -e HIP_VISIBLE_DEVICES=0 -e PYTHONUNBUFFERED=1 -w /work/repo/kernels/gemm gemm \
    timeout -k 15 300 bash -c "export PATH=/work/venv/bin:/opt/rocm/bin:\$PATH; python3 sustain.py $c 12" > "out3/sustain_$c.txt" 2> "logs3/sustain_$c.err"
  rc=$?
  rm -f state/p3_sampling; wait $sp
  log "STEP sustain_$c rc=$rc"
  sleep 5
done
sha256sum src/sustain.py src/phase3.sh out3/* logs3/* > SHA256SUMS3.txt
tar -czf results3.tgz out3 logs3 src/sustain.py src/phase3.sh SHA256SUMS3.txt
sha256sum results3.tgz > results3.tgz.sha256
log ALL_DONE
echo DONE > state/P3_DONE
