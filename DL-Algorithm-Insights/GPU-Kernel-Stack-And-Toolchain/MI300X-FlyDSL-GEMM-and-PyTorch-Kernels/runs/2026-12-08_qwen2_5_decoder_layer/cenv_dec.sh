#!/usr/bin/env bash
# Inside the ROCm 7.2.4 container (root): venv with torch (ROCm 7.2 wheel), flydsl 0.5.5, transformers 4.51.0;
# the tutorial at the pinned commit (file hashes checked); our programs copied into its kernels/gemm folder.
set -u
export DEBIAN_FRONTEND=noninteractive
COMMIT=024cc58ce2729fb0530d5a4a048413ce21e80387
cd /work
echo "== apt"
apt-get update -qq > /dev/null && apt-get install -y -qq python3-venv python3-pip git curl > /dev/null
echo "apt rc=$?"
cat /opt/rocm/.info/version
echo "== venv"
python3 -m venv /work/venv && . /work/venv/bin/activate || exit 3
pip install -q --upgrade pip
pip install -q torch --index-url https://download.pytorch.org/whl/rocm7.2 || exit 4
pip install -q flydsl==0.5.5 numpy transformers==4.51.0 safetensors || exit 5
pip freeze > /work/env/pip_freeze.txt
grep -iE "^(torch|flydsl|numpy|transformers|safetensors|tokenizers)==" /work/env/pip_freeze.txt
n=$(rocminfo 2>/dev/null | grep -c "Name: *gfx942"); echo "gfx942 agents visible in the container: $n"; [ "$n" -ge 8 ] || exit 8
python3 -c "import torch, flydsl.compiler, transformers; print(torch.__version__, torch.cuda.get_device_name(0), transformers.__version__)" \
  | tee /work/env/device.txt || exit 6
echo "== tutorial repo"
git clone -q https://github.com/tingqli/gfx942-flydsl-tutorials /work/repo && git -C /work/repo checkout -q "$COMMIT" || exit 7
git -C /work/repo log -1 --format='%H %ci %s' | tee /work/env/repo_head.txt
(cd /work/repo && sha256sum -c /work/src/expected_files.sha256) > /work/env/repo_sha256_check.txt 2>&1
echo "sha256 check rc=$? ($(grep -c ': OK$' /work/env/repo_sha256_check.txt) files OK)"
cp /work/src/fetch_layer0.py /work/src/decoder_layer.py /work/src/layer_gemm_v2.py /work/repo/kernels/gemm/ || exit 9
sha256sum /work/repo/kernels/gemm/fetch_layer0.py /work/repo/kernels/gemm/decoder_layer.py /work/repo/kernels/gemm/layer_gemm_v2.py \
  | tee /work/env/programs_sha256.txt
echo CENV_OK
