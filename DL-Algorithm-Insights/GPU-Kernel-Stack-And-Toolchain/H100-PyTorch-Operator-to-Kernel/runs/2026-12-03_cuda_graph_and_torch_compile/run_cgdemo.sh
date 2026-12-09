#!/bin/bash
# On h100-vm: a venv with the PyTorch of op_demo (torch 2.11.0+cu128) on the temporary disk, then cg_demo.py
# for 4 numbers and for 2^26 numbers, each in its own process. Last line: CGDEMO_RUN=<tiny exit>,<big exit>.
cd /mnt/cgdemo || exit 2
export PIP_CACHE_DIR=/mnt/cgdemo/pipcache TMPDIR=/mnt/cgdemo/tmp
export TORCHINDUCTOR_CACHE_DIR=/mnt/cgdemo/inductor_cache TRITON_CACHE_DIR=/mnt/cgdemo/triton_cache
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH
mkdir -p "$TMPDIR" out
echo "STEP check $(date -u +%H:%M:%S)"
gcc --version | head -1
# Triton builds its launcher against Python.h
if ! python3 -c "import os,sys,sysconfig; sys.exit(0 if os.path.exists(os.path.join(sysconfig.get_paths()['include'],'Python.h')) else 1)"; then
  echo "STEP python3-dev $(date -u +%H:%M:%S)"
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q python3-dev > apt.log 2>&1 || {
    sudo apt-get update -q >> apt.log 2>&1
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q python3-dev >> apt.log 2>&1
  }
fi
python3 -c "import os,sysconfig; print('PYTHON_H', os.path.exists(os.path.join(sysconfig.get_paths()['include'],'Python.h')))"
echo "STEP venv $(date -u +%H:%M:%S)"
if [ ! -x venv/bin/python ]; then
  python3 -m venv venv || { echo "CGDEMO_RUN=venv_failed"; exit 3; }
  venv/bin/pip install -q --upgrade pip
  venv/bin/pip install -q torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128 || { echo "CGDEMO_RUN=torch_install_failed"; exit 4; }
  venv/bin/pip install -q numpy
fi
venv/bin/pip freeze > pip_freeze.txt
echo "STEP tiny $(date -u +%H:%M:%S)"
venv/bin/python cg_demo.py out tiny
T=$?
echo "STEP big $(date -u +%H:%M:%S)"
venv/bin/python cg_demo.py out big
B=$?
echo "STEP done $(date -u +%H:%M:%S)"
echo "CGDEMO_RUN=$T,$B"
