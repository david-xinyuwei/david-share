import torch
import triton
import triton.language as tl


@triton.jit
def _kda_sum_pair(q0, k0, q1, k1):
    return q0 + q1, k0 + k1


@triton.jit
def _kda_decode_kernel(
    Q,
    K,
    V,
    G,
    Beta,
    A_log,
    DT_bias,
    State,
    Out,
    SCALE: tl.constexpr,
    H: tl.constexpr,
    DK: tl.constexpr,
    DV: tl.constexpr,
    BV: tl.constexpr,
):
    # Each CTA owns 64 contiguous value columns of one head.
    pid = tl.program_id(0)
    NV: tl.constexpr = DV // BV
    HALF_K: tl.constexpr = DK // 2
    bh = pid // NV
    h = bh % H
    iv = pid % NV

    rk = tl.arange(0, HALF_K)
    rv = iv * BV + tl.arange(0, BV)

    x_offsets = bh * DK + rk
    bias_offsets = h * DK + rk
    v_offsets = bh * DV + rv

    state_ptrs = (
        State + bh * (DK * DV) + rk[:, None] * DV + rv[None, :]
    )

    # Load two independent K halves with identical layouts.
    a = tl.load(A_log + h)
    beta = tl.load(Beta + bh).to(tl.float32)

    q0 = tl.load(Q + x_offsets, eviction_policy="evict_last").to(tl.float32)
    q1 = tl.load(
        Q + x_offsets + HALF_K, eviction_policy="evict_last"
    ).to(tl.float32)
    k0 = tl.load(K + x_offsets, eviction_policy="evict_last").to(tl.float32)
    k1 = tl.load(
        K + x_offsets + HALF_K, eviction_policy="evict_last"
    ).to(tl.float32)

    g0 = tl.load(G + x_offsets, eviction_policy="evict_last").to(tl.float32)
    g1 = tl.load(
        G + x_offsets + HALF_K, eviction_policy="evict_last"
    ).to(tl.float32)
    bias0 = tl.load(DT_bias + bias_offsets, eviction_policy="evict_last")
    bias1 = tl.load(
        DT_bias + bias_offsets + HALF_K, eviction_policy="evict_last"
    )
    v = tl.load(V + v_offsets).to(tl.float32)

    # Two 64 x 64 tiles, retaining 64 FP32 state elements per thread.
    s0 = tl.load(state_ptrs, cache_modifier=".cg")
    s1 = tl.load(state_ptrs + HALF_K * DV, cache_modifier=".cg")

    # Pair corresponding elements before the collective reduction.
    q2, k2 = tl.reduce(
        (q0 * q0 + q1 * q1, k0 * k0 + k1 * k1),
        axis=0,
        combine_fn=_kda_sum_pair,
    )

    alpha = tl.exp(a)
    decay0 = tl.exp(-5.0 * tl.sigmoid(alpha * (g0 + bias0)))
    decay1 = tl.exp(-5.0 * tl.sigmoid(alpha * (g1 + bias1)))
    strength = tl.sigmoid(beta)

    s0 = s0 * decay0[:, None]
    s1 = s1 * decay1[:, None]

    inv_k = tl.rsqrt(k2 + 1.0e-6)
    k0 = k0 * inv_k
    k1 = k1 * inv_k

    # Fuse paired products before reducing over the remaining 64 rows.
    prediction = tl.sum(
        s0 * k0[:, None] + s1 * k1[:, None],
        axis=0,
    )
    u = (v - prediction) * strength

    # Both halves use the same rank-one correction.
    s0 = s0 + k0[:, None] * u[None, :]
    s1 = s1 + k1[:, None] * u[None, :]

    inv_q = tl.rsqrt(q2 + 1.0e-6)
    q0 = q0 * inv_q * SCALE
    q1 = q1 * inv_q * SCALE

    o = tl.sum(
        s0 * q0[:, None] + s1 * q1[:, None],
        axis=0,
    )

    tl.store(state_ptrs, s0)
    tl.store(state_ptrs + HALF_K * DV, s1)
    tl.store(Out + v_offsets, o.to(tl.bfloat16))


def kda_decode(
    q, k, v, g, beta, A_log, dt_bias, state, scale, out
) -> torch.Tensor:
    B, _, H, DK = q.shape
    DV = v.shape[-1]
    BV = 64

    grid = (B * H * triton.cdiv(DV, BV),)
    _kda_decode_kernel[grid](
        q,
        k,
        v,
        g,
        beta,
        A_log,
        dt_bias,
        state,
        out,
        SCALE=scale,
        H=H,
        DK=DK,
        DV=DV,
        BV=BV,
        num_warps=4,
        num_stages=1,
        maxnreg=128,
    )
    return out
