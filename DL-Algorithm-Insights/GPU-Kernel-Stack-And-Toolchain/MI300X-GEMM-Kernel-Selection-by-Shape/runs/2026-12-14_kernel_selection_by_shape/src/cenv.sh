#!/usr/bin/env bash
# Inside the SGLang ROCm container: record the GPU, versions, the aiter / SGLang commits and the hashes of the files the film quotes.
set -u
cd /work
mkdir -p env out/tune out/codeobj
A=/sgl-workspace/aiter
S=/sgl-workspace/sglang
echo "== os"; head -n 2 /etc/os-release
echo "== rocm"; cat /opt/rocm/.info/version 2>/dev/null || true
python3 - <<'PY' | tee env/device.txt
import sys
import torch
import aiter
p = torch.cuda.get_device_properties(0)
print("python", sys.version.split()[0], "torch", torch.__version__, "hip", torch.version.hip)
print("devices", torch.cuda.device_count(), "name", torch.cuda.get_device_name(0), "CU", p.multi_processor_count, "arch", getattr(p, "gcnArchName", ""))
print("fp8", aiter.dtypes.fp8, "max", torch.finfo(aiter.dtypes.fp8).max)
PY
[ "${PIPESTATUS[0]}" = 0 ] || exit 3
echo "== aiter"; git -C $A rev-parse HEAD | tee env/aiter_head.txt; git -C $A log -1 --format='%ci %s' | tee -a env/aiter_head.txt
echo "== sglang"; (git -C $S rev-parse HEAD 2>/dev/null || echo no-git) | tee env/sglang_head.txt
python3 -c "import importlib.metadata as m; print('sglang', m.version('sglang'))" | tee -a env/sglang_head.txt
echo "== env"; env | grep -E '^(SGLANG_USE_AITER|SGLANG_AITER|AITER_|HIP_VISIBLE|PYTHONPATH)=' | sort | tee env/env_vars.txt
echo "== jit modules already built in the image"; ls -l $A/aiter/jit/*.so 2>/dev/null | grep -E 'blockscale|opus' | tee env/jit_prebuilt.txt
echo "== asm kernels"; ls -l $A/hsa/gfx942/fp8gemm_blockscale/; cat $A/hsa/gfx942/fp8gemm_blockscale/fp8gemm_bf16_blockscale.csv
echo "== sha256 of the files the film quotes"
(cd $A && sha256sum csrc/ck_gemm_a8w8_blockscale/gemm_a8w8_blockscale_tune.py csrc/ck_gemm_a8w8_blockscale/README.md \
  csrc/ck_gemm_a8w8_blockscale_bpreshuffle/gemm_a8w8_blockscale_bpreshuffle.cu \
  csrc/ck_gemm_a8w8_blockscale_bpreshuffle/gemm_a8w8_blockscale_bpreshuffle_common.py \
  aiter/ops/gemm_op_a8w8.py aiter/jit/core.py aiter/jit/optCompilerConfig.json hsa/gfx942/fp8gemm_blockscale/*) | tee env/aiter_files_sha256.txt
(cd $S/python && sha256sum sglang/srt/layers/quantization/fp8_utils.py sglang/srt/layers/quantization/fp8.py sglang/srt/environ.py) | tee env/sglang_files_sha256.txt
pip freeze > env/pip_freeze.txt 2>/dev/null
grep -iE '^(torch|aiter|sglang|triton|pandas)' env/pip_freeze.txt
(cd /work/src && sha256sum *.py *.csv *.sh) | tee env/programs_sha256.txt
echo CENV_OK
