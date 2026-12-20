#!/bin/bash
# On the H100 VM, in /mnt/kda (temporary disk). Steps: setup | calibrate | eval <file> <tag> | final <file> <tag> | layers
cd /mnt/kda || exit 2
export PIP_CACHE_DIR=/mnt/kda/pipcache TMPDIR=/mnt/kda/tmp CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH
mkdir -p tmp results cands
PY=/mnt/kda/venv/bin/python
FLA_SHA=c93edc20718d70a677a0cdc855115173e1fc8f3b
case "$1" in
  setup)
    if [ ! -x venv/bin/python ]; then
      python3 -m venv venv || { echo "SETUP=venv_failed"; exit 3; }
      venv/bin/pip install -q --upgrade pip
      venv/bin/pip install -q torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128 || { echo "SETUP=torch_failed"; exit 4; }
      venv/bin/pip install -q "flash-linear-attention @ git+https://github.com/fla-org/flash-linear-attention@${FLA_SHA}" einops || { echo "SETUP=fla_failed"; exit 5; }
    fi
    venv/bin/pip freeze > results/pip_freeze.txt
    $PY -c "import torch, triton; print('TORCH', torch.__version__, 'TRITON', triton.__version__, torch.cuda.get_device_name(0))"
    $PY -c "from fla.ops.kda.fused_recurrent import fused_recurrent_kda_fwd; print('FLA_IMPORT_OK')" || { echo "SETUP=fla_import_failed"; exit 6; }
    cp "$($PY -c 'import fla.ops.kda.fused_recurrent as m; print(m.__file__)')" results/fla_fused_recurrent.py
    nvidia-smi > results/nvidia_smi.txt
    echo "SETUP=0" ;;
  calibrate)
    TRITON_CACHE_DIR=/mnt/kda/results/cache_baseline timeout 900 $PY harness.py calibrate --out calibrate.json > results/calibrate.log 2>&1
    echo "CALIBRATE_EXIT=$?"; cp -f calibrate.json results/ 2>/dev/null; tail -3 results/calibrate.log ;;
  eval)
    TRITON_CACHE_DIR=/mnt/kda/results/cache_$3 timeout 600 $PY harness.py eval --candidate "$2" --out results/$3.json > results/$3.log 2>&1
    echo "EVAL_EXIT=$?"; tail -1 results/$3.log ;;
  final)
    MAXC=$(nvidia-smi --query-gpu=clocks.max.sm --format=csv,noheader,nounits | head -1)
    { sudo nvidia-smi -lgc "$MAXC,$MAXC"; echo "LOCK_EXIT=$?"; nvidia-smi --query-gpu=clocks.sm,clocks.mem --format=csv; } > results/lock_clocks_$3.log 2>&1
    TRITON_CACHE_DIR=/mnt/kda/results/cache_$3 timeout 1800 $PY harness.py final --candidate "$2" --out results/$3.json > results/$3.log 2>&1
    echo "FINAL_EXIT=$?"
    { sudo nvidia-smi -rgc; echo "UNLOCK_EXIT=$?"; } >> results/lock_clocks_$3.log 2>&1
    tail -1 results/$3.log ;;
  layers)
    n=0
    while IFS= read -r f; do
      cuobjdump -sass "$f" > "${f%.cubin}.sass.txt" 2>&1
      cuobjdump -res-usage "$f" > "${f%.cubin}.res.txt" 2>&1
      n=$((n+1))
    done < <(find results -name '*.cubin')
    echo "LAYERS=$n" ;;
  *) echo "usage: run_vm.sh setup|calibrate|eval <file> <tag>|final <file> <tag>|layers"; exit 1 ;;
esac
