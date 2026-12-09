#!/usr/bin/env bash
# Resume in a fresh container: the venv (/work/venv) and the tutorial (/work/repo) are on the bind mount and stay;
# the container-local parts are redone (libdw1 and the ATT decoder for rocprofv3), numpy is added
# (flydsl 0.5.5 imports numpy but did not install it), and all 8 GPUs must be visible.
set -u
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq > /dev/null && apt-get install -y -qq libdw1 > /dev/null
echo "apt rc=$?"
cp -a /work/att_lib/librocprof-trace-decoder.so* /opt/rocm/lib/ && echo DECODER_FROM_HOST
ls -la /opt/rocm/lib | grep -i decoder
. /work/venv/bin/activate || exit 3
pip install -q numpy || exit 5
pip freeze > /work/env/pip_freeze.txt
grep -iE "^(torch|flydsl|numpy)==" /work/env/pip_freeze.txt
n=$(rocminfo 2>/dev/null | grep -c "Name: *gfx942"); echo "gfx942 agents visible in the container: $n"; [ "$n" -ge 8 ] || exit 8
git -C /work/repo log -1 --format='%H %ci %s'
(cd /work/repo && sha256sum -c /work/src/expected_files.sha256) > /work/env/repo_sha256_check.txt 2>&1
echo "sha256 check rc=$? ($(grep -c ': OK$' /work/env/repo_sha256_check.txt) files OK)"
cp /work/src/example_32x32x32.py /work/src/example_256x256x192.py /work/src/shape_scan.py /work/src/att_run.py /work/repo/kernels/gemm/
sha256sum /work/repo/kernels/gemm/example_*.py | tee /work/env/examples_sha256.txt
python3 -c "import torch, flydsl.compiler, numpy; print('imports ok', torch.cuda.get_device_name(0))" || exit 6
echo CENV_OK
