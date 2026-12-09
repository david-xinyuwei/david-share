#!/usr/bin/env bash
# Inside the ROCm 7.2.4 container (root): torch (ROCm 7.2 wheel) and flydsl 0.5.5 in /work/venv, the tutorial repo at
# the pinned commit (file hashes checked), strace/binutils, the ROCm GPU debugger rocgdb; our programs in /work/prog.
set -u
export DEBIAN_FRONTEND=noninteractive
COMMIT=024cc58ce2729fb0530d5a4a048413ce21e80387
cd /work
echo "== apt"
apt-get update -qq > /dev/null && apt-get install -y -qq python3-venv python3-pip git curl strace binutils libdw1 > /dev/null
echo "apt rc=$?"
echo "== rocm"
cat /opt/rocm/.info/version
echo "== rocgdb"
if [ ! -x /opt/rocm/bin/rocgdb ]; then apt-get install -y -qq rocm-gdb > /dev/null; echo "apt rocm-gdb rc=$?"; fi
/opt/rocm/bin/rocgdb --version | head -n 2 || exit 10
ls /opt/rocm/lib | grep -E '^librocm-dbgapi' | head -n 3
echo "== venv"
python3 -m venv /work/venv && . /work/venv/bin/activate || exit 3
pip install -q --upgrade pip
pip install -q torch --index-url https://download.pytorch.org/whl/rocm7.2 || exit 4
pip install -q flydsl==0.5.5 numpy || exit 5
pip freeze > /work/env/pip_freeze.txt
n=$(rocminfo 2>/dev/null | grep -c "Name: *gfx942"); echo "gfx942 agents visible in the container: $n"; [ "$n" -ge 8 ] || exit 8
python3 -c "import torch; assert torch.cuda.is_available(); print(torch.__version__, torch.cuda.get_device_name(0))" || exit 6
echo "== tutorial repo"
git clone -q https://github.com/tingqli/gfx942-flydsl-tutorials /work/repo && git -C /work/repo checkout -q "$COMMIT" || exit 7
git -C /work/repo log -1 --format='%H %ci %s' | tee /work/env/repo_head.txt
(cd /work/repo && sha256sum -c /work/src/expected_files.sha256) > /work/env/repo_sha256_check.txt 2>&1
echo "sha256 check rc=$? ($(grep -c ': OK$' /work/env/repo_sha256_check.txt) files OK)"
cp /work/src/example_32x32x32.py /work/repo/kernels/gemm/ || exit 9
mkdir -p /work/prog
cp /work/src/linear_768.py /work/src/linear_768_mark.py /work/src/frames.py /work/prog/ || exit 9
sha256sum /work/prog/*.py /work/repo/kernels/gemm/example_32x32x32.py | tee /work/env/programs_sha256.txt
echo CENV_OK
