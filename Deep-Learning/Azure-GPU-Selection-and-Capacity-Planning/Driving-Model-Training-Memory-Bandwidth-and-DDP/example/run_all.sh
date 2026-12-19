#!/usr/bin/env bash
# run_all.sh: runs the six programs in order in a scratch folder; each program's output goes to <out>/<step>.txt.
#   bash run_all.sh [out dir]      (default: out/ next to this script)
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "${1:-$HERE/out}"
OUT="$(cd "${1:-$HERE/out}" && pwd)"
W="$(mktemp -d)"
cp "$HERE"/*.py "$W"/
cd "$W" || exit 1
export PYTHONDONTWRITEBYTECODE=1
: > "$OUT/exit_codes.txt"
run() {
  local name="$1"; shift
  { echo "\$ $*"; "$@" 2> "$OUT/$name.err.txt"; } > "$OUT/$name.txt"
  echo "$name exit=$?" >> "$OUT/exit_codes.txt"
}
{
  date -Is
  uname -srm
  echo "vcpu $(nproc)"
  (. /etc/os-release && echo "$PRETTY_NAME")
  python -c "import platform, torch, onnx, onnxruntime; print('python', platform.python_version(), 'torch', torch.__version__, 'onnx', onnx.__version__, 'onnxruntime', onnxruntime.__version__)"
} > "$OUT/env.txt" 2>&1
run 01_train_one python train_one.py
run 02_train_ddp torchrun --nproc_per_node=2 train_ddp.py
run 03_split_w torchrun --nproc_per_node=2 split_w.py
run 04_export_onnx python export_onnx.py
run 05_infer python infer.py
run 06_quantize_int8 python quantize_int8.py
sha256sum ./*.py steer.pt steer.onnx steer_int8.onnx > "$OUT/sha256.txt" 2>&1
date -Is >> "$OUT/env.txt"
cd "$HERE" && rm -rf "$W"
cat "$OUT/exit_codes.txt"
if grep -qv 'exit=0$' "$OUT/exit_codes.txt"; then
  echo "RUN_ALL=FAIL: the messages are in <out>/<step>.err.txt"
  exit 1
fi
echo "RUN_ALL=PASS"
