#!/usr/bin/env bash
# Inside the ROCm 7.2.4 container (root): venv with torch (ROCm 7.2 wheel), gdb and strace, our programs in /work/prog.
set -u
export DEBIAN_FRONTEND=noninteractive
cd /work
echo "== apt"
apt-get update -qq > /dev/null && apt-get install -y -qq python3-venv python3-pip curl gdb strace binutils > /dev/null
echo "apt rc=$?"
command -v gdb strace
gdb --version | head -n 1; strace -V | head -n 1
echo "== rocm"
cat /opt/rocm/.info/version
ls /opt/rocm/llvm/bin | grep -E '^(llvm-objdump|llvm-readelf|clang-offload-bundler)$'
echo "== venv"
python3 -m venv /work/venv && . /work/venv/bin/activate || exit 3
pip install -q --upgrade pip
pip install -q torch --index-url https://download.pytorch.org/whl/rocm7.2 || exit 4
pip install -q numpy || exit 5
pip freeze > /work/env/pip_freeze.txt
n=$(rocminfo 2>/dev/null | grep -c "Name: *gfx942"); echo "gfx942 agents visible in the container: $n"; [ "$n" -ge 8 ] || exit 8
python3 -c "import torch; assert torch.cuda.is_available(); print(torch.__version__, torch.cuda.get_device_name(0))" || exit 6
mkdir -p /work/prog
cp /work/src/linear_768.py /work/src/linear_768_trace.py /work/src/versions.py /work/src/codeobj.py /work/prog/ || exit 9
sha256sum /work/prog/*.py | tee /work/env/programs_sha256.txt
echo CENV_OK
