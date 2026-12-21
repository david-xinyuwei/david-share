# probe_tcgen05_fp4.py：B300（sm_103a）的新矩阵乘指令 tcgen05.mma 认哪几种 4 位：MXFP4、NVFP4、INT4，各问一次 ptxas，编过的看机器码
# 做法：拿 probe_isa.py 为 GB300 生成的 MXFP4 kernel 的 PTX，只换 tcgen05.mma 的 kind 和每组大小；INT4 拿 FP8 kernel 的 PTX，
#      把 kind::f8f6f4 换成 kind::i4。只问 ptxas 认不认这条指令，换完的 kernel 不拿来算（比例尺的排法没跟着改）
# 运行：python probe_tcgen05_fp4.py   （先跑 probe_isa.py；ptxas 用 Triton 3.6 自带的 ptxas-blackwell，反汇编用 CUDA 13.5 的 cuobjdump）
import collections
import pathlib
import re
import subprocess
import tempfile

import nvidia.cu13
import triton

HERE = pathlib.Path(__file__).parent
PTXAS = pathlib.Path(triton.__file__).parent / "backends" / "nvidia" / "bin" / "ptxas-blackwell"
CUOBJDUMP = pathlib.Path(list(nvidia.cu13.__path__)[0]) / "bin" / "cuobjdump"
MX = "kind::mxf4.block_scale.scale_vec::2X"
CASES = [("MXFP4（32 个一组）", "GB300_MXFP4.ptx", MX, MX),
         ("NVFP4（16 个一组）", "GB300_MXFP4.ptx", MX, "kind::mxf4nvf4.block_scale.scale_vec::4X"),
         ("INT4", "B200_FP8(E4M3).ptx", "kind::f8f6f4", "kind::i4")]

print(subprocess.run([PTXAS, "--version"], capture_output=True, text=True).stdout.splitlines()[-1])
for name, src_file, old, new in CASES:
    src = (HERE / "out" / "isa" / src_file).read_text()
    for chip, arch in (("B200", "sm_100a"), ("B300", "sm_103a")):
        ptx = re.sub(r"\.target sm_10[03]a", f".target {arch}", src).replace(old, new)
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "k.ptx"
            p.write_text(ptx)
            cubin = p.with_suffix(".cubin")
            r = subprocess.run([PTXAS, f"-arch={arch}", str(p), "-o", str(cubin)], capture_output=True, text=True)
            if r.returncode == 0:
                sass = subprocess.run([CUOBJDUMP, "-sass", str(cubin)], capture_output=True, text=True, check=True).stdout
                ops = collections.Counter(re.findall(r"\bUTC\w*MMA[\w.]*", sass))
                what = "编译通过，机器码：" + ", ".join(f"{k}×{v}" for k, v in ops.most_common(2))
            else:
                what = "编译失败：" + " ".join(re.sub(r"\S*/k\.ptx,", "", r.stderr).split())[:150]
        print(f"tcgen05.mma {new.split('.')[0]:<14} {name:<12} {chip}({arch})  {what}")
