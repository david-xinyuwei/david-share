# kernels.py：同一个分块矩阵乘 C[M,N] = A[M,K] × B[K,N]，六种数据类型各一个 Triton kernel
# 和 mm_bf16 不一样的行都标了「改」；probe_isa.py 编译它们，gemm_h100.py 在 H100 上跑它们
import triton
import triton.language as tl


@triton.jit
def mm_bf16(a_ptr, b_ptr, c_ptr, M, N, K, BM: tl.constexpr, BN: tl.constexpr, BK: tl.constexpr):
    rm = tl.program_id(0) * BM + tl.arange(0, BM)              # 这一块负责 C 的哪些行
    rn = tl.program_id(1) * BN + tl.arange(0, BN)              # 和哪些列
    acc = tl.zeros((BM, BN), dtype=tl.float32)
    for k0 in range(0, K, BK):
        rk = k0 + tl.arange(0, BK)
        a = tl.load(a_ptr + rm[:, None] * K + rk[None, :], mask=rm[:, None] < M, other=0.0)
        b = tl.load(b_ptr + rk[:, None] * N + rn[None, :])
        acc = tl.dot(a, b, acc)                                # BF16 × BF16，累加在 FP32
    tl.store(c_ptr + rm[:, None] * N + rn[None, :], acc.to(tl.bfloat16), mask=rm[:, None] < M)


@triton.jit
def mm_fp8(a_ptr, b_ptr, c_ptr, sa_ptr, sb_ptr, M, N, K, BM: tl.constexpr, BN: tl.constexpr, BK: tl.constexpr):
    rm = tl.program_id(0) * BM + tl.arange(0, BM)
    rn = tl.program_id(1) * BN + tl.arange(0, BN)
    acc = tl.zeros((BM, BN), dtype=tl.float32)
    for k0 in range(0, K, BK):
        rk = k0 + tl.arange(0, BK)
        a = tl.load(a_ptr + rm[:, None] * K + rk[None, :], mask=rm[:, None] < M, other=0.0)
        b = tl.load(b_ptr + rk[:, None] * N + rn[None, :])
        acc = tl.dot(a, b, acc)                                # 改：FP8 × FP8，累加在 FP32
    acc = acc * tl.load(sa_ptr) * tl.load(sb_ptr)              # 改：乘完再乘两边的比例尺
    tl.store(c_ptr + rm[:, None] * N + rn[None, :], acc.to(tl.bfloat16), mask=rm[:, None] < M)


@triton.jit
def mm_int8(a_ptr, b_ptr, c_ptr, sa_ptr, sb_ptr, M, N, K, BM: tl.constexpr, BN: tl.constexpr, BK: tl.constexpr):
    rm = tl.program_id(0) * BM + tl.arange(0, BM)
    rn = tl.program_id(1) * BN + tl.arange(0, BN)
    acc = tl.zeros((BM, BN), dtype=tl.int32)                   # 改：整数累加
    for k0 in range(0, K, BK):
        rk = k0 + tl.arange(0, BK)
        a = tl.load(a_ptr + rm[:, None] * K + rk[None, :], mask=rm[:, None] < M, other=0)
        b = tl.load(b_ptr + rk[:, None] * N + rn[None, :])
        acc = tl.dot(a, b, acc, out_dtype=tl.int32)            # 改：INT8 × INT8，累加在 INT32
    sa = tl.load(sa_ptr + rm, mask=rm < M, other=0.0)          # 改：每行一个比例尺
    sb = tl.load(sb_ptr + rn)                                  # 改：每列一个比例尺
    out = acc.to(tl.float32) * sa[:, None] * sb[None, :]       # 改：乘完再乘比例尺
    tl.store(c_ptr + rm[:, None] * N + rn[None, :], out.to(tl.bfloat16), mask=rm[:, None] < M)


@triton.jit
def mm_w4a16(a_ptr, b_ptr, s_ptr, c_ptr, M, N, K, BM: tl.constexpr, BN: tl.constexpr, BK: tl.constexpr):
    rm = tl.program_id(0) * BM + tl.arange(0, BM)
    rn = tl.program_id(1) * BN + tl.arange(0, BN)
    acc = tl.zeros((BM, BN), dtype=tl.float32)
    for k0 in range(0, K, BK):
        rk = k0 + tl.arange(0, BK)
        a = tl.load(a_ptr + rm[:, None] * K + rk[None, :], mask=rm[:, None] < M, other=0.0)
        rp = k0 // 2 + tl.arange(0, BK // 2)
        p = tl.load(b_ptr + rp[:, None] * N + rn[None, :])     # 改：一个字节装 2 个 4 位权重
        lo = (p & 0xF).to(tl.int8) - 8                         # 改：低 4 位，-8..7
        hi = (p >> 4).to(tl.int8) - 8                          # 改：高 4 位
        b = tl.join(lo, hi).permute(0, 2, 1).reshape(BK, BN)   # 改：按 K 方向排回 BK 行
        s = tl.load(s_ptr + (k0 // BK) * N + rn)               # 改：这一组 BK 个数的比例尺
        b = b.to(tl.bfloat16) * s[None, :]                     # 改：换成 BF16、乘比例尺，这就是反量化
        acc = tl.dot(a, b, acc)                                # 乘的还是 BF16
    tl.store(c_ptr + rm[:, None] * N + rn[None, :], acc.to(tl.bfloat16), mask=rm[:, None] < M)


@triton.jit
def mm_mxfp4(a_ptr, sa_ptr, b_ptr, sb_ptr, c_ptr, M, N, K, BM: tl.constexpr, BN: tl.constexpr, BK: tl.constexpr):
    rm = tl.program_id(0) * BM + tl.arange(0, BM)
    rn = tl.program_id(1) * BN + tl.arange(0, BN)
    acc = tl.zeros((BM, BN), dtype=tl.float32)
    for k0 in range(0, K, BK):
        rp = k0 // 2 + tl.arange(0, BK // 2)                   # 改：一个字节装 2 个 FP4
        rs = k0 // 32 + tl.arange(0, BK // 32)                 # 改：每 32 个数一个比例尺（E8M0）
        a = tl.load(a_ptr + rm[:, None] * (K // 2) + rp[None, :], mask=rm[:, None] < M, other=0)
        sa = tl.load(sa_ptr + rm[:, None] * (K // 32) + rs[None, :], mask=rm[:, None] < M, other=127)
        b = tl.load(b_ptr + rp[:, None] * N + rn[None, :])
        sb = tl.load(sb_ptr + rn[:, None] * (K // 32) + rs[None, :])
        acc = tl.dot_scaled(a, sa, "e2m1", b, sb, "e2m1", acc)  # 改：带比例尺的 FP4 矩阵乘
    tl.store(c_ptr + rm[:, None] * N + rn[None, :], acc.to(tl.bfloat16), mask=rm[:, None] < M)


@triton.jit
def mm_w8a16(a_ptr, b_ptr, s_ptr, c_ptr, M, N, K, BM: tl.constexpr, BN: tl.constexpr, BK: tl.constexpr):
    rm = tl.program_id(0) * BM + tl.arange(0, BM)
    rn = tl.program_id(1) * BN + tl.arange(0, BN)
    acc = tl.zeros((BM, BN), dtype=tl.float32)
    for k0 in range(0, K, BK):
        rk = k0 + tl.arange(0, BK)
        a = tl.load(a_ptr + rm[:, None] * K + rk[None, :], mask=rm[:, None] < M, other=0.0)
        b = tl.load(b_ptr + rk[:, None] * N + rn[None, :])     # 改：权重是 INT8
        acc = tl.dot(a, b.to(tl.bfloat16), acc)                # 改：先换成 BF16，乘的还是 BF16
    out = acc * tl.load(s_ptr + rn)[None, :]                   # 改：每个输出通道一个比例尺，乘完再乘
    tl.store(c_ptr + rm[:, None] * N + rn[None, :], out.to(tl.bfloat16), mask=rm[:, None] < M)
