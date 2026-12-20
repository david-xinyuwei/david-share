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
    pid = tl.program_id(0)
    NV: tl.constexpr = DV // BV
    bh = pid // NV
    h = bh % H
    iv = pid % NV

    rk = tl.arange(0, DK)
    rv = iv * BV + tl.arange(0, BV)

    qk_offsets = bh * DK + rk
    v_offsets = bh * DV + rv
    state_ptrs = (
        State + bh * (DK * DV) + rk[:, None] * DV + rv[None, :]
    )

    # Start the independent gate inputs and vector loads early.
    a = tl.load(A_log + h)
    beta = tl.load(Beta + bh).to(tl.float32)
    g = tl.load(G + qk_offsets, eviction_policy="evict_last").to(tl.float32)
    bias = tl.load(DT_bias + h * DK + rk, eviction_policy="evict_last")
    q = tl.load(Q + qk_offsets, eviction_policy="evict_last").to(tl.float32)
    k = tl.load(K + qk_offsets, eviction_policy="evict_last").to(tl.float32)
    v = tl.load(V + v_offsets).to(tl.float32)

    # One aligned, streaming FP32 state read per element.
    s = tl.load(state_ptrs, cache_modifier=".cg")

    decay = tl.exp(-5.0 * tl.sigmoid(tl.exp(a) * (g + bias)))
    strength = tl.sigmoid(beta)

    # One collective for both vector norms.
    q2, k2 = tl.reduce(
        (q * q, k * k),
        axis=0,
        combine_fn=_kda_sum_pair,
    )

    # Consume the decay vector before expanding the normalized key.
    s = s * decay[:, None]
    k = k * tl.rsqrt(k2 + 1.0e-6)

    prediction = tl.sum(s * k[:, None], axis=0)
    u = (v - prediction) * strength
    s = s + k[:, None] * u[None, :]

    # Issue state writeback before the independent output reduction.
    tl.store(state_ptrs, s)

    # Keep the query in its compact vector layout until projection.
    q = q * tl.rsqrt(q2 + 1.0e-6) * SCALE
    o = tl.sum(s * q[:, None], axis=0)
    tl.store(Out + v_offsets, o.to(tl.bfloat16))


def kda_decode(
    q, k, v, g, beta, A_log, dt_bias, state, scale, out
) -> torch.Tensor:
    B, _, H, DK = q.shape
    DV = v.shape[-1]
    BV = 32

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
        maxnreg=64,
    )
    return out
