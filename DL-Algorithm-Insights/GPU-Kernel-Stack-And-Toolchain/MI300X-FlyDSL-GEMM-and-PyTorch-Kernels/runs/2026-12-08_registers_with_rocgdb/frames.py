# The 2026-12-08 gdb call stack went from addmm_out_cuda_impl to at::cuda::blas::gemm_internal<BFloat16> and on to
# bgemm_internal_cublaslt<BFloat16>; launchGemmCublas, at::cuda::blas::gemm<BFloat16> and gemm_internal_cublaslt
# had no frame. This reads libtorch_hip.so itself: which of them is a function of its own (nm), and with which
# instruction each caller reaches the next layer (objdump: call = new frame, jmp = tail call, neither = inlined).
# usage: python3 frames.py
import os
import re
import subprocess

import torch

so = os.path.join(os.path.dirname(torch.__file__), "lib", "libtorch_hip.so")
print("library:", so, os.path.getsize(so), "bytes")
nm = subprocess.run(["nm", "-C", "-n", "--defined-only", so], capture_output=True, text=True).stdout.splitlines()
rows = []
for line in nm:
    p = line.split(" ", 2)
    if len(p) == 3 and re.fullmatch(r"[0-9a-f]+", p[0]):
        rows.append((int(p[0], 16), p[1], p[2]))
print("defined symbols:", len(rows))
NAMES = ["launchGemmCublas", "at::cuda::blas::gemm<c10::BFloat16>(", "gemm_internal_cublaslt<c10::BFloat16>(",
         "at::cuda::blas::gemm_internal<c10::BFloat16>(", "bgemm_internal_cublaslt<c10::BFloat16>(",
         "addmm_out_cuda_impl("]
for pat in NAMES:
    hits = [r for r in rows if pat in r[2]]
    print(f"-- {pat}  symbols: {len(hits)}")
    for a, t, n in hits[:4]:
        print(f"   {a:#x} {t} {n[:180]}")


def body(pat):
    for i, (a, t, n) in enumerate(rows):
        if pat in n and t in "Tt":
            end = next((rows[j][0] for j in range(i + 1, len(rows)) if rows[j][0] > a), a + 0x4000)
            return a, end, n
    return None


for pat in ("addmm_out_cuda_impl(", "at::cuda::blas::gemm_internal<c10::BFloat16>(",
            "at::cuda::blas::gemm<c10::BFloat16>("):
    r = body(pat)
    if r is None:
        print(f"== {pat}: no function body in the symbol table")
        continue
    a, end, n = r
    print(f"== {n[:160]}  [{a:#x}, {end:#x})  {end - a} bytes")
    out = subprocess.run(["objdump", "-d", "-C", "--no-show-raw-insn", f"--start-address={a:#x}",
                          f"--stop-address={end:#x}", so], capture_output=True, text=True).stdout
    shown = 0
    for line in out.splitlines():
        if re.search(r"\s(call|jmp)\s", line) and re.search(r"<[^>]*(blas|Blas|gemm|Gemm|Lt)[^>]*>", line):
            print("  ", re.sub(r"\s+", " ", line.strip())[:240])
            shown += 1
    print(f"   calls/jumps into blas or gemm functions: {shown}")
print("FRAMES_DONE")
