# probe_mma_types.py：最老、最通用的一条 Tensor Core 指令 mma.sync，分别用 BF16、FP8、INT8、INT4 四种输入，
# 交给 ptxas 编给 A100、H100、B200、GB300，看哪种能编、编成哪条机器指令（不需要 GPU）
# 运行：python probe_mma_types.py   （pip install triton==3.6.0 nvidia-cuda-cuobjdump==13.5.76）
import pathlib
import re
import subprocess
import tempfile

import nvidia.cu13
import triton

BIN = pathlib.Path(triton.__file__).parent / "backends" / "nvidia" / "bin"
CUOBJDUMP = pathlib.Path(list(nvidia.cu13.__path__)[0]) / "bin" / "cuobjdump"
CHIPS = [("A100", "sm_80", "ptxas", "8.4"), ("H100", "sm_90a", "ptxas", "8.4"),            # mma 带 FP8 要 PTX 8.4 以上
         ("B200", "sm_100a", "ptxas-blackwell", "8.6"), ("GB300", "sm_103a", "ptxas-blackwell", "8.8")]
TYPES = [("BF16", "m16n8k16.row.col.f32.bf16.bf16.f32", "f32"),
         ("FP8 E4M3", "m16n8k32.row.col.f32.e4m3.e4m3.f32", "f32"),
         ("INT8", "m16n8k32.row.col.s32.s8.s8.s32", "s32"),
         ("INT4", "m16n8k64.row.col.s32.s4.s4.s32", "s32")]


def ptx(version, arch, shape, acc):          # 一个 kernel，只做一次 mma.sync：从显存读 A、B、C，乘加，写回 D
    return f""".version {version}
.target {arch}
.address_size 64
.visible .entry k(.param .u64 p)
{{
  .reg .b32 a<4>, b<2>;
  .reg .{acc} c<4>, d<4>;
  .reg .b64 r;
  ld.param.u64 r, [p];
  ld.global.v4.b32 {{a0, a1, a2, a3}}, [r];
  ld.global.v2.b32 {{b0, b1}}, [r+16];
  ld.global.v4.{acc} {{c0, c1, c2, c3}}, [r+32];
  mma.sync.aligned.{shape} {{d0, d1, d2, d3}}, {{a0, a1, a2, a3}}, {{b0, b1}}, {{c0, c1, c2, c3}};
  st.global.v4.{acc} [r+48], {{d0, d1, d2, d3}};
  ret;
}}
"""


for name, shape, acc in TYPES:
    for chip, arch, ptxas, ver in CHIPS:
        with tempfile.TemporaryDirectory() as d:
            src, cub = pathlib.Path(d) / "k.ptx", pathlib.Path(d) / "k.cubin"
            src.write_text(ptx(ver, arch, shape, acc))
            r = subprocess.run([BIN / ptxas, f"-arch={arch}", src, "-o", cub], capture_output=True, text=True)
            if r.returncode != 0:
                print(f"{name:<9}{chip:<6} 编译失败：{' '.join(r.stderr.split())[:170]}")
                continue
            sass = subprocess.run([CUOBJDUMP, "-sass", cub], capture_output=True, text=True).stdout
        mma = re.findall(r"\b(?:HMMA|IMMA|QMMA|OMMA)[\w.]*", sass)
        print(f"{name:<9}{chip:<6} 机器指令：{', '.join(sorted(set(mma))) or '没有矩阵乘指令'}（{len(mma)} 条）")
