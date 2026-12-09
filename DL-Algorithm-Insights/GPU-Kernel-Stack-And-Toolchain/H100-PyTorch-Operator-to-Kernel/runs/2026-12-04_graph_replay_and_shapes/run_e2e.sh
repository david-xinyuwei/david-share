#!/bin/bash
# On h100-vm: a venv with torch 2.11.0+cu128 (same as the 2026-12-03 runs) on the temporary disk, then every demo
# command; each command line and its output (stdout + stderr) go to out/<nn>_<name>.txt. Last line: E2E_RUN=<commands run>.
cd /mnt/e2edemo || exit 2
export PIP_CACHE_DIR=/mnt/e2edemo/pipcache TMPDIR=/mnt/e2edemo/tmp
mkdir -p "$TMPDIR" out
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
  echo "\$ python $2" > "$f"
  eval "venv/bin/python $2" >> "$f" 2>&1
  echo "exit=$?" >> "$f"
  echo "STEP $f $(date -u +%H:%M:%S)"
}
run left_1row 'tiny_input.py 1,2,3,4'
run left_3rows 'tiny_input.py 5,6,7,8 9,10,11,12 7,8,9,10'
run left_8nums 'tiny_input.py 1,2,3,4,5,6,7,8'
run graph_values 'tiny_graph.py "1,2,3,4" "5,6,7,8" "9,10,11,12"'
run graph_rows 'tiny_graph.py "1,2,3,4" "1,2,3,4 5,6,7,8"'
run graph_noshape 'tiny_graph_noshape.py "1,2,3,4"'
run graph_4rows_then_1row 'tiny_graph.py "1,2,3,4 5,6,7,8 9,10,11,12 7,8,9,10" "2,2,2,2"'
run probe_direct 'tiny_graph_probe.py direct 1,2,3,4 5,6,7,8'
run probe_replay_arg 'tiny_graph_probe.py replay_arg 1,2,3,4 5,6,7,8'
echo "STEP done $(date -u +%H:%M:%S)"
echo "E2E_RUN=$n"
