#!/usr/bin/env bash
# Inside the SGLang ROCm container: the GPU, versions, commits, hashes of the files the film quotes, and two probes
# (is ck4inductor importable; which launch_server flags exist).
set -u
cd /work
mkdir -p env out/tune out/e2e
A=/sgl-workspace/aiter
S=/sgl-workspace/sglang
echo "== os"; head -n 2 /etc/os-release
echo "== rocm"; cat /opt/rocm/.info/version 2>/dev/null || true
python3 - <<'PY' | tee env/device.txt
import sys
import torch
import triton
import aiter
p = torch.cuda.get_device_properties(0)
print("python", sys.version.split()[0], "torch", torch.__version__, "hip", torch.version.hip, "triton", triton.__version__)
print("devices", torch.cuda.device_count(), "name", torch.cuda.get_device_name(0), "CU", p.multi_processor_count, "arch", getattr(p, "gcnArchName", ""))
print("L2_cache_size", getattr(p, "L2_cache_size", None), "total_memory_GiB", round(p.total_memory / 2**30, 1))
print("fp8", aiter.dtypes.fp8, "max", torch.finfo(aiter.dtypes.fp8).max)
PY
[ "${PIPESTATUS[0]}" = 0 ] || exit 3
echo "== aiter"; git -C $A rev-parse HEAD | tee env/aiter_head.txt; git -C $A log -1 --format='%ci %s' | tee -a env/aiter_head.txt
echo "== sglang"; (git -C $S rev-parse HEAD 2>/dev/null || echo no-git) | tee env/sglang_head.txt
python3 -c "import importlib.metadata as m; print('sglang', m.version('sglang'))" | tee -a env/sglang_head.txt
echo "== env"; env | grep -E '^(SGLANG_USE_AITER|SGLANG_AITER|AITER_|HIP_VISIBLE|PYTHONPATH|TORCHINDUCTOR)=' | sort | tee env/env_vars.txt
echo "== sha256 of the files the film quotes"
(cd $A && sha256sum csrc/ck_gemm_a8w8_blockscale/gemm_a8w8_blockscale_tune.py aiter/test_common.py aiter/utility/mp_tuner.py \
  aiter/utility/base_tuner.py aiter/ops/gemm_op_a8w8.py csrc/ck_gemm_a8w8_blockscale_bpreshuffle/gemm_a8w8_blockscale_bpreshuffle.cu \
  csrc/ck_gemm_a8w8_blockscale_bpreshuffle/gemm_a8w8_blockscale_bpreshuffle_common.py) | tee env/aiter_files_sha256.txt
(cd $S/python && sha256sum sglang/kernels/ops/gemm/fp8_kernel.py sglang/kernels/ops/gemm/fused_a_gemm.py \
  sglang/srt/layers/quantization/fp8_utils.py sglang/srt/layers/quantization/fp8.py sglang/srt/environ.py) | tee env/sglang_files_sha256.txt
python3 - <<'PY' | tee env/torch_files_sha256.txt
import hashlib, os, torch
root = os.path.dirname(torch.__file__)
for rel in ["_inductor/config.py", "_inductor/select_algorithm.py", "_inductor/utils.py"]:
    print(hashlib.sha256(open(os.path.join(root, rel), "rb").read()).hexdigest(), "torch/" + rel)
PY
echo "== ck4inductor"
CK=$A/3rdparty/composable_kernel
ls -d $CK $CK/python/ck4inductor 2>&1 | tee env/ck4inductor_probe.txt
python3 -c "import ck4inductor, os; print('installed', os.path.dirname(ck4inductor.__file__))" 2>&1 | tail -n 1 | tee -a env/ck4inductor_probe.txt
echo "== launch_server flags"
python3 -m sglang.launch_server --help > env/sglang_help.txt 2>&1
for f in --fp8-gemm-backend --disable-radix-cache --mem-fraction-static --cuda-graph-max-bs --log-level --model-path; do
  grep -q -- "$f" env/sglang_help.txt && echo "flag ok $f" || echo "flag MISSING $f"
done | tee env/sglang_flags.txt
pip freeze > env/pip_freeze.txt 2>/dev/null
grep -iE '^(torch|aiter|sglang|triton|pandas|einops|huggingface)' env/pip_freeze.txt
(cd /work/src && sha256sum *.py *.csv *.sh) | tee env/programs_sha256.txt
echo CENV_OK
