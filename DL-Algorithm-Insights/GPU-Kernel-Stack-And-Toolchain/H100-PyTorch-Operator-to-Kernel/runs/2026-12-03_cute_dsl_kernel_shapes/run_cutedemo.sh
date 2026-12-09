#!/bin/bash
# On h100-vm: a venv on the temporary disk with the PyTorch of the earlier runs (torch 2.11.0+cu128)
# and CuTe DSL (nvidia-cutlass-dsl 4.9.0), then cute_demo.py; then SASS and register use of every kept cubin.
# Last line: CUTEDEMO_RUN=<exit of cute_demo.py>.
cd /mnt/cutedemo || exit 2
export PIP_CACHE_DIR=/mnt/cutedemo/pipcache TMPDIR=/mnt/cutedemo/tmp TORCH_EXTENSIONS_DIR=/mnt/cutedemo/torch_ext
export TORCHINDUCTOR_CACHE_DIR=/mnt/cutedemo/inductor_cache TRITON_CACHE_DIR=/mnt/cutedemo/triton_cache
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH
export CUTE_DSL_KEEP=ptx,cubin CUTE_DSL_DUMP_DIR=/mnt/cutedemo/out/dsl_dump CUTE_DSL_CACHE_DIR=/mnt/cutedemo/cute_cache
mkdir -p "$TMPDIR" "$TORCH_EXTENSIONS_DIR" out/dsl_dump
echo "STEP check $(date -u +%H:%M:%S)"
gcc --version | head -1
nvcc --version | tail -1
python3 -c "import os,sysconfig; print('PYTHON_H', os.path.exists(os.path.join(sysconfig.get_paths()['include'],'Python.h')))"
echo "STEP venv $(date -u +%H:%M:%S)"
if [ ! -x venv/bin/python ]; then
  python3 -m venv venv || { echo "CUTEDEMO_RUN=venv_failed"; exit 3; }
  venv/bin/pip install -q --upgrade pip
  venv/bin/pip install -q torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128 || { echo "CUTEDEMO_RUN=torch_install_failed"; exit 4; }
  venv/bin/pip install -q nvidia-cutlass-dsl==4.9.0 "cuda-bindings>=12.8,<13" numpy ninja setuptools || { echo "CUTEDEMO_RUN=cutedsl_install_failed"; exit 5; }
fi
venv/bin/pip freeze > pip_freeze.txt
echo "STEP run $(date -u +%H:%M:%S)"
venv/bin/python cute_demo.py out
RC=$?
echo "STEP sass $(date -u +%H:%M:%S)"
for f in out/dsl_dump/*.cubin; do
  [ -e "$f" ] || continue
  cuobjdump -sass "$f" > "${f%.cubin}.sass.txt" 2>&1
  cuobjdump -res-usage "$f" > "${f%.cubin}.res.txt" 2>&1
done
echo "STEP done $(date -u +%H:%M:%S)"
echo "CUTEDEMO_RUN=$RC"
