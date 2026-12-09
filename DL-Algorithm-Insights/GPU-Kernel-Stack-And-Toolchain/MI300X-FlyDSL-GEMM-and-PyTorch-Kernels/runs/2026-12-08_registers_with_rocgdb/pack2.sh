#!/usr/bin/env bash
# Pack the plan-B outputs (MFMA probe, ATT decoded output, its log) for return, manifest SHA256SUMS2.txt. The raw ATT
# streams (*.att) and the captured code objects (*.out, the hipBLASLt one is 77 MB) stay on the VM; their list is kept.
set -u
cd /mnt/reg-probe || exit 2
sudo -n docker exec regprobe chown -R "$(id -u):$(id -g)" /work/out > /dev/null 2>&1
sudo -n chown -R "$(id -u):$(id -g)" out logs > /dev/null 2>&1
ls -laR out/att > out/att_listing.txt 2>&1
find out/probe out/att out/att_listing.txt out/gdb/gdb_agents.txt logs/planb.log src -type f ! -name '*.att' ! -name '*.out' -print0 2> /dev/null \
  | sort -z | xargs -0 sha256sum > SHA256SUMS2.txt
cut -c67- SHA256SUMS2.txt | tar -czf results2.tgz -T - SHA256SUMS2.txt
sha256sum results2.tgz > results2.tgz.sha256
echo "PACK2 files=$(wc -l < SHA256SUMS2.txt) size=$(du -h results2.tgz | cut -f1)"
