# probe_isa.py：kernels.py 里的 6 个矩阵乘 kernel，不插 GPU，编译给 6 种芯片，看机器码里是哪条矩阵乘指令
# 运行：python probe_isa.py
#   （Linux；pip install triton==3.6.0 nvidia-cuda-cuobjdump==13.5.76 nvidia-cuda-nvdisasm==13.5.76；
#    Triton 自带 ptxas，反汇编用 CUDA 13.5 的 cuobjdump，它认得 GB300 的 sm_103a）
import collections
import os
import pathlib
import re
import subprocess
import tempfile

import nvidia.cu13

CU13 = pathlib.Path(list(nvidia.cu13.__path__)[0]) / "bin"
os.environ["TRITON_CUOBJDUMP_PATH"] = str(CU13 / "cuobjdump")
os.environ["TRITON_NVDISASM_PATH"] = str(CU13 / "nvdisasm")

import triton  # noqa: E402
from triton.backends.compiler import GPUTarget  # noqa: E402
from triton.compiler import ASTSource  # noqa: E402

import kernels as K  # noqa: E402

CHIPS = [("A100", GPUTarget("cuda", 80, 32)), ("H100", GPUTarget("cuda", 90, 32)),
         ("B200", GPUTarget("cuda", 100, 32)), ("GB300", GPUTarget("cuda", 103, 32)),
         ("MI300X", GPUTarget("hip", "gfx942", 64)), ("MI355X", GPUTarget("hip", "gfx950", 64))]
SHAPE = {"M": "i32", "N": "i32", "K": "i32", "BM": "constexpr", "BN": "constexpr", "BK": "constexpr"}
CASES = [("BF16", K.mm_bf16, {"a_ptr": "*bf16", "b_ptr": "*bf16", "c_ptr": "*bf16"}),
         ("FP8(E4M3)", K.mm_fp8, {"a_ptr": "*fp8e4nv", "b_ptr": "*fp8e4nv", "c_ptr": "*bf16",
                                  "sa_ptr": "*fp32", "sb_ptr": "*fp32"}),
         ("FP8(E4M3FNUZ)", K.mm_fp8, {"a_ptr": "*fp8e4b8", "b_ptr": "*fp8e4b8", "c_ptr": "*bf16",
                                      "sa_ptr": "*fp32", "sb_ptr": "*fp32"}),
         ("INT8", K.mm_int8, {"a_ptr": "*i8", "b_ptr": "*i8", "c_ptr": "*bf16", "sa_ptr": "*fp32", "sb_ptr": "*fp32"}),
         ("W8A16(INT8)", K.mm_w8a16, {"a_ptr": "*bf16", "b_ptr": "*i8", "s_ptr": "*fp32", "c_ptr": "*bf16"}),
         ("W4A16(INT4)", K.mm_w4a16, {"a_ptr": "*bf16", "b_ptr": "*u8", "s_ptr": "*bf16", "c_ptr": "*bf16"}),
         ("MXFP4", K.mm_mxfp4, {"a_ptr": "*u8", "sa_ptr": "*u8", "b_ptr": "*u8", "sb_ptr": "*u8", "c_ptr": "*bf16"})]
MMA = re.compile(r"\b(?:HMMA|IMMA|HGMMA|IGMMA|QGMMA|OMMA|QMMA|UTC\w*MMA|v_mfma\w*|v_wmma\w*)[\w.]*")
CVT = re.compile(r"\b(?:I2F|I2FP|F2FP|F2F|PRMT|LOP3|v_cvt\w*|v_perm\w*)[\w.]*")
PTX = re.compile(r"\b(?:mma\.sync|wgmma\.mma_async|tcgen05\.mma)[\w.:]*")
OUT = pathlib.Path(__file__).parent / "out" / "isa"
OUT.mkdir(parents=True, exist_ok=True)


def most_used(pattern, text, n=2):                # 出现最多的 n 种指令及条数
    c = collections.Counter(m.split()[0] for m in pattern.findall(text))
    return ", ".join(f"{k}×{v}" for k, v in c.most_common(n)) or "无"


def sass(cubin):                                  # cuobjdump 原样输出的机器码
    with tempfile.NamedTemporaryFile(suffix=".cubin") as f:
        f.write(cubin)
        f.flush()
        return subprocess.run([os.environ["TRITON_CUOBJDUMP_PATH"], "-sass", f.name],
                              capture_output=True, text=True, check=True).stdout


tools = {t: subprocess.run([os.environ[f"TRITON_{t.upper()}_PATH"], "--version"], capture_output=True,
                           text=True).stdout.split()[-1] for t in ("cuobjdump", "nvdisasm")}
print(f"triton {triton.__version__}；反汇编 {tools}；每个 kernel 都按 BM=BN=BK=128、4 个 warp 编译")
for case, fn, types in CASES:
    sig = {a: {**SHAPE, **types}[a] for a in fn.arg_names}
    for chip, target in CHIPS:
        try:
            ck = triton.compile(ASTSource(fn, sig, constexprs={"BM": 128, "BN": 128, "BK": 128}),
                                target=target, options={"num_warps": 4, "num_stages": 3})
            if target.backend == "cuda":
                isa, ptx = sass(ck.asm["cubin"]), ck.asm["ptx"]
                (OUT / f"{chip}_{case}.ptx").write_text(ptx)
                ptx_note = f"   PTX：{most_used(PTX, ptx, 1)}"
            else:
                isa, ptx_note = ck.asm["amdgcn"], ""
            (OUT / f"{chip}_{case}.txt").write_text(isa)
            print(f"{case:<14}{chip:<7} 矩阵乘指令：{most_used(MMA, isa)}   类型转换指令：{most_used(CVT, isa)}{ptx_note}")
        except Exception as e:                                       # 编不过也是结果：这块芯片没有这条路
            why = e.__cause__ if e.__cause__ is not None else e
            msg = " ".join(str(why).split())[:200]
            print(f"{case:<14}{chip:<7} 编译失败：{type(why).__name__}: {msg}")
