#!/usr/bin/env bash
# Why rocgdb never stopped in a GPU wave on this VM: stop on the host side once HIP is up (torch.cuda.synchronize
# calls hipDeviceSynchronize after the kernel ran), then ask rocgdb which GPU agents it sees, with the amd-dbgapi
# library's own log at level info. Output: /work/out/gdb/gdb_agents.txt
set -u
mkdir -p /work/out/gdb
cd /work/prog || exit 3
export PATH=/work/venv/bin:/opt/rocm/bin:$PATH
timeout -k 10 300 rocgdb -batch -nx \
  -ex 'set pagination off' -ex 'set confirm off' -ex 'set breakpoint pending on' \
  -ex 'set debug amd-dbgapi-lib log-level info' \
  -ex 'break hipDeviceSynchronize' \
  -ex 'run' \
  -ex 'info agents' -ex 'info queues' -ex 'info dispatches' -ex 'info threads' \
  -ex 'kill' \
  --args python3 linear_768.py > /work/out/gdb/gdb_agents.txt 2>&1
echo "gdb_agents rc=$?"
grep -n -i -E 'agent|sriov|sr-iov|not supported|unsupported|restrict|error|warning' /work/out/gdb/gdb_agents.txt | head -n 30
