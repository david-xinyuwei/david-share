#!/usr/bin/env bash
# Inside the ROCm 7.2.4 container (root): Python venv with torch (ROCm 7.2 wheel) and flydsl 0.5.5,
# the tutorial at the pinned commit (file hashes checked), our programs copied in. Copied from the 14:39 run's cenv.sh
# without the ATT decoder (no ATT in this probe).
set -u
export DEBIAN_FRONTEND=noninteractive
COMMIT=024cc58ce2729fb0530d5a4a048413ce21e80387
cd /work
echo "== apt"
apt-get update -qq > /dev/null && apt-get install -y -qq python3-venv python3-pip git libdw1 curl > /dev/null
echo "apt rc=$?"
echo "== rocm"
cat /opt/rocm/.info/version
rocprofv3 --version 2>&1 | head -n 4
hipcc --version 2>&1 | head -n 2
echo "== venv"
python3 -m venv /work/venv && . /work/venv/bin/activate || exit 3
pip install -q --upgrade pip
pip install -q torch --index-url https://download.pytorch.org/whl/rocm7.2 || exit 4
pip install -q flydsl==0.5.5 numpy || exit 5
pip freeze > /work/env/pip_freeze.txt
n=$(rocminfo 2>/dev/null | grep -c "Name: *gfx942"); echo "gfx942 agents visible in the container: $n"; [ "$n" -ge 8 ] || exit 8
python3 - << 'EOF' | tee /work/env/device.txt
import importlib.metadata as md
import torch
p = torch.cuda.get_device_properties(0)
print("torch", torch.__version__, "hip", torch.version.hip, "flydsl", md.version("flydsl"))
print("device", p.name, p.gcnArchName, "CUs", p.multi_processor_count, "memory GiB", round(p.total_memory / 2**30, 1))
print("visible devices", torch.cuda.device_count())
EOF
python3 -c "import torch; assert torch.cuda.is_available()" || exit 6
echo "== tutorial repo"
git clone -q https://github.com/tingqli/gfx942-flydsl-tutorials /work/repo && git -C /work/repo checkout -q "$COMMIT" || exit 7
git -C /work/repo log -1 --format='%H %ci %s' | tee /work/env/repo_head.txt
(cd /work/repo && sha256sum -c /work/src/expected_files.sha256) > /work/env/repo_sha256_check.txt 2>&1
echo "sha256 check rc=$? ($(grep -c ': OK$' /work/env/repo_sha256_check.txt) files OK)"
cp /work/src/example_32x32x32.py /work/src/op_profile.py /work/src/op_kernels.py /work/repo/kernels/gemm/ || exit 9
sha256sum /work/repo/kernels/gemm/example_32x32x32.py /work/repo/kernels/gemm/op_*.py | tee /work/env/examples_sha256.txt
echo CENV_OK
