import torch
import triton
import triton.language as tl


@triton.jit
def _sum_pair(q0, k0, q1, k1):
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
    Scale,
    Out,
    H: tl.constexpr,
    DK: tl.constexpr,
    DV: tl.constexpr,
    BV: tl.constexpr,
):
    pid = tl.program_id(0)
    bh = pid // (DV // BV)
    h = bh % H
    tile_v = pid % (DV // BV)

    rk = tl.arange(0, DK)
    rv = tile_v * BV + tl.arange(0, BV)

    offset_k = bh * DK + rk
    offset_v = bh * DV + rv
    state_ptrs = State + (bh * DK + rk[:, None]) * DV + rv[None, :]

    # Start the large, non-reused state transaction first.
    # Bypass L1 for state, leaving it available for shared head vectors.
    s = tl.load(state_ptrs, cache_modifier=".cg")

    q = tl.load(Q + offset_k).to(tl.float32)
    k = tl.load(K + offset_k).to(tl.float32)
    z = tl.load(G + offset_k).to(tl.float32)
    bias = tl.load(DT_bias + h * DK + rk)
    a = tl.load(A_log + h)
    b = tl.load(Beta + bh).to(tl.float32)
    v = tl.load(V + offset_v).to(tl.float32)

    # Compute both normalization factors with one reduction tree.
    q_sq, k_sq = tl.reduce(
        (q * q, k * k),
        axis=0,
        combine_fn=_sum_pair,
    )

    q_inv = tl.rsqrt(q_sq + 1.0e-6) * Scale
    k_inv = tl.rsqrt(k_sq + 1.0e-6)

    # FP32 gate with a compensated quotient for the base-2 exponent.
    x = tl.exp(a) * (z + bias)
    e = tl.exp(tl.minimum(-x, 32.0))
    inv = 1.0 / (1.0 + e)

    C: tl.constexpr = -5.0 * 1.4426950408889634
    log2_decay = C * inv
    residual = (C - log2_decay) - log2_decay * e
    log2_decay = log2_decay + residual * inv
    decay = tl.exp2(log2_decay)

    strength = tl.sigmoid(b)
    k = k * k_inv

    # Each thread owns 32 FP32 state elements.
    s = s * decay[:, None]
    prediction = tl.sum(s * k[:, None], axis=0)
    u = (v - prediction) * strength

    s = s + k[:, None] * u[None, :]
    tl.store(state_ptrs, s)

    # Consume the updated state directly from registers.
    q = q * q_inv
    o = tl.sum(s * q[:, None], axis=0)
    tl.store(Out + offset_v, o.to(tl.bfloat16))


def kda_decode(
    q, k, v, g, beta, A_log, dt_bias, state, scale, out
) -> torch.Tensor:
    B, H, K, V = state.shape
    BV = 32
    grid = (B * H * (V // BV),)

    _kda_decode_kernel[grid](
        q,
        k,
        v,
        g,
        beta,
        A_log,
        dt_bias,
        state,
        scale,
        out,
        H=H,
        DK=K,
        DV=V,
        BV=BV,
        num_warps=4,
    )
    return out
