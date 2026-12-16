#!/usr/bin/env bash
# copy the source files the explainer quotes about the end-to-end failure out of the container (read-only for the container)
set -u
D=/mnt/gemm-r2/out/srccopy
mkdir -p "$D"
S=/sgl-workspace/sglang/python/sglang
for f in kernels/ops/activation/silu_mul_fp8_group_quant.py.orig kernels/ops/activation/silu_mul_fp8_group_quant.py \
         srt/layers/quantization/fp8_activation.py srt/layers/quantization/fp8_utils.py srt/models/qwen2.py srt/models/qwen3.py \
         kernels/ops/quantization/fp8_kernel.py srt/environ.py \
         srt/model_executor/runner/decode_cuda_graph_runner.py; do
  sudo -n docker cp "gemmr2:$S/$f" "$D/$(echo "$f" | tr '/' '__')" 2>&1 | head -n 2
done
for f in csrc/ck_gemm_a8w8_blockscale_bpreshuffle/gemm_a8w8_blockscale_bpreshuffle.cu aiter/utility/dtypes.py; do
  sudo -n docker cp "gemmr2:/sgl-workspace/aiter/$f" "$D/aiter__$(echo "$f" | tr '/' '__')" 2>&1 | head -n 2
done
sudo -n docker exec gemmr2 bash -c 'cd /sgl-workspace/sglang && git log -1 --format="%H %ci"; git status --short | head -n 5' > "$D/sglang_git.txt" 2>&1
sudo -n chown -R "$(id -u):$(id -g)" "$D"
cd "$D" && sha256sum * > SHA256SUMS.txt && ls -l | head -n 20
grep -n "same dtype" aiter__csrc__ck_gemm_a8w8_blockscale_bpreshuffle__gemm_a8w8_blockscale_bpreshuffle.cu | head -n 3
grep -n "fp8 = \|fp8=" aiter__aiter__utility__dtypes.py | head -n 5
cat sglang_git.txt
tail -n 2 /mnt/gemm-r2/progress.log
