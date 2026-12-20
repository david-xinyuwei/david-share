#!/usr/bin/env bash
# Start the H100 VM if it is deallocated (a running VM whose GPU is busy is left alone), wait for SSH,
# copy the harness and the five controls to /mnt/kda, normalize line endings and compare SHA-256.
# Last line: VM_UP=READY, VM_UP=HOLD <reason> (exit 3) or VM_UP=FAIL <reason> (exit 1).
# Variables: KDA_RG and KDA_VM (resource group and VM name), KDA_SSH (user@host), KDA_SSH_PORT (default 22),
#            KDA_SUBSCRIPTION (optional; default: the Azure CLI's current subscription).
set -u
run="$(cd "$(dirname "$0")/.." && pwd)/runs/2026-12-19_kda_decode_h100"
: "${KDA_RG:?set KDA_RG}" "${KDA_VM:?set KDA_VM}" "${KDA_SSH:?set KDA_SSH to user@host}"
port="${KDA_SSH_PORT:-22}"
sub=()
if [ -n "${KDA_SUBSCRIPTION:-}" ]; then sub=(--subscription "$KDA_SUBSCRIPTION"); fi
ssh_opts=(-n -p "$port" -o BatchMode=yes -o ConnectTimeout=15 -o ServerAliveInterval=30)
log() { echo "$(date +%Y-%m-%dT%H:%M:%S%z) $*"; }
power() { az vm get-instance-view -g "$KDA_RG" -n "$KDA_VM" "${sub[@]}" --query 'instanceView.statuses[].code' -o tsv --only-show-errors 2>&1 | paste -sd, -; }
remote() { ssh "${ssh_opts[@]}" "$KDA_SSH" "$1" 2>&1; }

p="$(power)"
log "P power $p"
if [[ "$p" == *PowerState/running* ]]; then
  busy="$(remote 'nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader' | paste -sd'|' -)"
  if [ -n "$busy" ]; then log "VM_UP=HOLD VM already running and its GPU is busy ($busy); not touched"; exit 3; fi
  log "P VM already running and idle"
else
  log "P vm start submitted"
  if ! az vm start -g "$KDA_RG" -n "$KDA_VM" "${sub[@]}" --only-show-errors; then log "VM_UP=FAIL vm start failed"; exit 1; fi
  log "P power $(power) (billing started)"
fi
up=0
for _ in $(seq 1 36); do
  if remote 'echo SSH_OK' | grep -q SSH_OK; then up=1; break; fi
  sleep 10
done
if [ "$up" != 1 ]; then log "VM_UP=HOLD ssh not reachable; the VM is running and billing"; exit 3; fi
log "P gpu $(remote 'nvidia-smi --query-gpu=name,driver_version,memory.used,memory.total --format=csv,noheader')"
remote 'sudo mkdir -p /mnt/kda/cands /mnt/kda/results && sudo chown -R "$USER": /mnt/kda && echo MKDIR_OK' > /dev/null
vm_files=("$run"/vm/*.py "$run"/vm/run_vm.sh)
ctl=("$run"/controls/pos_simple.py "$run"/controls/neg_*.py)
if ! scp -q -P "$port" -o BatchMode=yes "${vm_files[@]}" "$KDA_SSH:/mnt/kda/" || \
   ! scp -q -P "$port" -o BatchMode=yes "${ctl[@]}" "$KDA_SSH:/mnt/kda/cands/"; then
  log "VM_UP=HOLD scp failed; the VM is running and billing"; exit 3
fi
sums="$(remote 'cd /mnt/kda && sed -i "s/\r$//" *.py run_vm.sh cands/*.py && sha256sum *.py run_vm.sh cands/*.py')"
bad=()
for f in "${vm_files[@]}" "${ctl[@]}"; do
  case "$f" in */controls/*) rel="cands/$(basename "$f")" ;; *) rel="$(basename "$f")" ;; esac
  h="$(sed 's/\r$//' "$f" | sha256sum | cut -d' ' -f1)"
  grep -qxF "$h  $rel" <<< "$sums" || bad+=("$rel")
done
if [ ${#bad[@]} -ne 0 ]; then log "VM_UP=HOLD hash mismatch: ${bad[*]}; the VM is running and billing"; exit 3; fi
log "VM_UP=READY files=$(( ${#vm_files[@]} + ${#ctl[@]} )) sha256 equal"
