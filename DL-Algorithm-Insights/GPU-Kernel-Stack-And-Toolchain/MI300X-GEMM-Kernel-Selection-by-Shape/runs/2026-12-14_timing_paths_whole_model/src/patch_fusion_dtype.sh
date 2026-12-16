#!/usr/bin/env bash
# One-line fix inside the container (the image itself is unchanged), third pass of this session.
# Found in the second pass (14:55Z): with aiter on (the image default), Qwen3-1.7B-FP8 stops while SGLang captures the
# decode CUDA graphs: "gemm_a8w8_blockscale_bpreshuffle failed for shape M=512, N=2048, K=6144 ... Weights and activations
# should have the same dtype!". The input of down_proj comes from SGLang's fused SiLU*mul + FP8 group quant
# (python/sglang/kernels/ops/activation/silu_mul_fp8_group_quant.py), which always allocates torch.float8_e4m3fn; on MI300X
# (gfx942) the block-FP8 weights aiter's preshuffled GEMM takes are torch.float8_e4m3fnuz (aiter dtypes.fp8, SGLang
# kernels/ops/quantization/fp8_kernel.py line 134). The fix picks e4m3fnuz on gfx94x; the Triton kernel then stores that
# type and clamps to its maximum 240, because FP8_MAX is torch.finfo(dtype).max.
# Run: bash /work/src/patch_fusion_dtype.sh   (inside the container; keeps the original as <file>.orig)
set -eu -o pipefail
f=/sgl-workspace/sglang/python/sglang/kernels/ops/activation/silu_mul_fp8_group_quant.py
[ -f "$f.orig" ] || cp "$f" "$f.orig"
echo "original:"
sha256sum "$f.orig"
python3 - "$f" "$f.orig" <<'EOF'
import sys
f, orig = sys.argv[1], sys.argv[2]
old = "    dtype = torch.float8_e4m3fn\n"
new = ('    dtype = torch.float8_e4m3fnuz if "gfx94" in torch.cuda.get_device_properties(x.device).gcnArchName '
       "else torch.float8_e4m3fn\n")
s = open(orig, encoding="utf-8").read()
if s.count(old) != 1:
    raise SystemExit(f"PATCH_FAIL: expected the line once, found {s.count(old)}")
open(f, "w", encoding="utf-8").write(s.replace(old, new))
EOF
diff -u "$f.orig" "$f" || true
echo "patched:"
sha256sum "$f"
python3 - <<'EOF' 2>&1 | grep -v libtinfo
import torch
import torch.nn.functional as F
from sglang.kernels.ops.activation.silu_mul_fp8_group_quant import silu_mul_fp8_group_quant

torch.manual_seed(0)
M, D = 4, 6144
x = torch.randn(M, 2 * D, dtype=torch.bfloat16, device="cuda")
q, s = silu_mul_fp8_group_quant(x, transpose_scale=False)
ref = F.silu(x[:, :D].float()) * x[:, D:].float()
deq = (q.float().view(M, D // 128, 128) * s.view(M, D // 128, 1)).view(M, D)
rel = float((deq - ref).abs().max() / ref.abs().max())
print(f"arch {torch.cuda.get_device_properties(0).gcnArchName}  q.dtype {q.dtype}  max|q| {float(q.float().abs().max()):g}  "
      f"scale shape {tuple(s.shape)}  max error / max|ref| {rel:.4f}")
EOF
echo PATCH_DONE
