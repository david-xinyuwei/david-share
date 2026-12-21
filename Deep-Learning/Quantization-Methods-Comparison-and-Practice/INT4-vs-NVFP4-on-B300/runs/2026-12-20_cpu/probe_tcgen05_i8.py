# probe_tcgen05_i8.py：Blackwell 的新矩阵乘指令 tcgen05.mma 有没有 INT8 这一种（kind::i8），B200 和 GB300 各问一次 ptxas
# 做法：拿 probe_isa.py 为 B200 生成的 FP8 kernel 的 PTX，只把 kind::f8f6f4 换成 kind::i8，再交给 ptxas 编给 sm_100a（B200）和 sm_103a（GB300）
# 运行：python probe_tcgen05_i8.py   （先跑 probe_isa.py；ptxas 用 Triton 3.6 自带的 ptxas-blackwell，CUDA 12.9）
import pathlib
import subprocess
import tempfile

import triton

HERE = pathlib.Path(__file__).parent
PTXAS = pathlib.Path(triton.__file__).parent / "backends" / "nvidia" / "bin" / "ptxas-blackwell"
src = (HERE / "out" / "isa" / "B200_FP8(E4M3).ptx").read_text()

print(subprocess.run([PTXAS, "--version"], capture_output=True, text=True).stdout.splitlines()[-1])
for kind in ("f8f6f4", "i8"):
    for chip, arch in (("B200", "sm_100a"), ("GB300", "sm_103a")):
        ptx = src.replace(".target sm_100a", f".target {arch}").replace("kind::f8f6f4", f"kind::{kind}")
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "k.ptx"
            p.write_text(ptx)
            r = subprocess.run([PTXAS, f"-arch={arch}", str(p), "-o", str(p.with_suffix(".cubin"))],
                               capture_output=True, text=True)
        why = " ".join((r.stderr or "").split())[:220]
        print(f"tcgen05.mma kind::{kind:<7} {chip:<6}({arch})  {'编译通过' if r.returncode == 0 else '编译失败：' + why}")
