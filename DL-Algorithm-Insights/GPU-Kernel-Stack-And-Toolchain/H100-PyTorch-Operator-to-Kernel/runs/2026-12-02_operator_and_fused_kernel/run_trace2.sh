#!/bin/bash
# On h100-vm, after run_opdemo.sh: op_trace2.py in the same venv. Last line: OPTRACE2_RUN=<exit>.
cd /mnt/opdemo || exit 2
export TMPDIR=/mnt/opdemo/tmp TORCH_EXTENSIONS_DIR=/mnt/opdemo/torch_ext
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH
venv/bin/python op_trace2.py out
echo "OPTRACE2_RUN=$?"
