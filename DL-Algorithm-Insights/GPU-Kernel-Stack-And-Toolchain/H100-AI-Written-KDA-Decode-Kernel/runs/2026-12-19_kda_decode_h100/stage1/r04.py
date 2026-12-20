import torch
import triton
import triton.language as tl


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

    # Load head vectors and the independent state tile.
    q = tl.load(Q + offset_k).to(tl.float32)
    k = tl.load(K + offset_k).to(tl.float32)
    z = tl.load(G + offset_k).to(tl.float32)
    bias = tl.load(DT_bias + h * DK + rk)
    a = tl.load(A_log + h)
    b = tl.load(Beta + bh).to(tl.float32)
    v = tl.load(V + offset_v).to(tl.float32)
    s = tl.load(state_ptrs)

    # Both normalization reductions are entirely warp-local.
    q_sq = tl.sum(q * q, axis=0)
    k_sq = tl.sum(k * k, axis=0)
    q = q * (tl.rsqrt(q_sq + 1.0e-6) * Scale)
    k = k * tl.rsqrt(k_sq + 1.0e-6)

    # Compensated FP32 gate calculation from the passing first version.
    x = tl.exp(a) * (z + bias)
    e = tl.exp(tl.minimum(-x, 32.0))
    inv = 1.0 / (1.0 + e)

    C: tl.constexpr = -5.0 * 1.4426950408889634
    log2_decay = C * inv
    residual = (C - log2_decay) - log2_decay * e
    log2_decay = log2_decay + residual * inv
    decay = tl.exp2(log2_decay)

    strength = tl.sigmoid(b)

    # One warp owns the entire 128x16 tile. Both matrix-vector
    # reductions can finish without inter-warp communication.
    s = s * decay[:, None]
    prediction = tl.sum(s * k[:, None], axis=0)
    u = (v - prediction) * strength

    s = s + k[:, None] * u[None, :]
    tl.store(state_ptrs, s)

    o = tl.sum(s * q[:, None], axis=0)
    tl.store(Out + offset_v, o.to(tl.bfloat16))


def kda_decode(
    q, k, v, g, beta, A_log, dt_bias, state, scale, out
) -> torch.Tensor:
    B, H, K, V = state.shape
    BV = 16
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
        num_warps=1,
    )
    return out
