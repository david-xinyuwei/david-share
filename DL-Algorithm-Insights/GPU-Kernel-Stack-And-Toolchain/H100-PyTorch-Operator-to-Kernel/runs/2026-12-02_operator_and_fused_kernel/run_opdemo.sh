#!/bin/bash
# On h100-vm: a venv with CUDA PyTorch on the temporary disk, then op_demo.py. Last line: OPDEMO_RUN=<exit>.
cd /mnt/opdemo || exit 2
export PIP_CACHE_DIR=/mnt/opdemo/pipcache TMPDIR=/mnt/opdemo/tmp TORCH_EXTENSIONS_DIR=/mnt/opdemo/torch_ext
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH
mkdir -p "$TMPDIR" "$TORCH_EXTENSIONS_DIR"
if [ ! -x venv/bin/python ]; then
  python3 -m venv venv || { echo "OPDEMO_RUN=venv_failed"; exit 3; }
  venv/bin/pip install -q --upgrade pip
  venv/bin/pip install -q torch --index-url https://download.pytorch.org/whl/cu128 || { echo "OPDEMO_RUN=torch_install_failed"; exit 4; }
  venv/bin/pip install -q ninja numpy setuptools
fi
venv/bin/pip freeze > pip_freeze.txt
venv/bin/python op_demo.py out
echo "OPDEMO_RUN=$?"
