#!/bin/bash
# On h100-vm: a venv with torch 2.11.0+cu128 (same as the 2026-12-03/04 runs) on the temporary disk, then the
# two timing programs, alternately, 3 rounds: tiny_time.py (no compile) and tiny_time_compile.py (one added line
# m = torch.compile(m)), each with 4 numbers and with rows=16777216 (67,108,864 numbers). Each command line and its output
# (stdout + stderr, in order) go to out/<nn>_<name>.txt. The compile caches are emptied before every command, so every
# compiled run compiles from scratch. Last line: E2E_RUN=<n>.
cd /mnt/e2edemo || exit 2
export PIP_CACHE_DIR=/mnt/e2edemo/pipcache TMPDIR=/mnt/e2edemo/tmp PYTHONUNBUFFERED=1
export TORCHINDUCTOR_CACHE_DIR=/mnt/e2edemo/inductor_cache TRITON_CACHE_DIR=/mnt/e2edemo/triton_cache
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH
mkdir -p "$TMPDIR" out
# Triton builds its launcher against Python.h
if ! python3 -c "import os,sys,sysconfig; sys.exit(0 if os.path.exists(os.path.join(sysconfig.get_paths()['include'],'Python.h')) else 1)"; then
  echo "STEP python3-dev $(date -u +%H:%M:%S)"
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q python3-dev > apt.log 2>&1 || {
    sudo apt-get update -q >> apt.log 2>&1
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q python3-dev >> apt.log 2>&1
  }
fi
echo "STEP venv $(date -u +%H:%M:%S)"
if [ ! -x venv/bin/python ]; then
  python3 -m venv venv || { echo "E2E_RUN=venv_failed"; exit 3; }
  venv/bin/pip install -q --upgrade pip
  venv/bin/pip install -q torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128 || { echo "E2E_RUN=torch_install_failed"; exit 4; }
  venv/bin/pip install -q numpy
fi
venv/bin/pip freeze > pip_freeze.txt
nvidia-smi --query-gpu=name,driver_version --format=csv,noheader > out/gpu.txt
n=0
run() {
  n=$((n+1)); f=$(printf 'out/%02d_%s.txt' "$n" "$1")
  rm -rf "$TORCHINDUCTOR_CACHE_DIR" "$TRITON_CACHE_DIR"
  echo "\$ python $2" > "$f"
  eval "venv/bin/python $2" >> "$f" 2>&1
  echo "exit=$?" >> "$f"
  echo "STEP $f $(date -u +%H:%M:%S)"
}
for r in 1 2 3; do
  run "r${r}_eager_4" 'tiny_time.py 1,2,3,4'
  run "r${r}_compile_4" 'tiny_time_compile.py 1,2,3,4'
  run "r${r}_eager_rows" 'tiny_time.py rows=16777216'
  run "r${r}_compile_rows" 'tiny_time_compile.py rows=16777216'
done
echo "STEP done $(date -u +%H:%M:%S)"
echo "E2E_RUN=$n"
