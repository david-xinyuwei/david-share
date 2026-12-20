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
):
    # One CTA owns the entire 128 x 128 state of a batch-head pair.
    bh = tl.program_id(0)
    h = bh % H

    rk = tl.arange(0, DK)
    rv = tl.arange(0, DV)

    qk_offsets = bh * DK + rk
    v_offsets = bh * DV + rv
    state_ptrs = (
        State + bh * (DK * DV) + rk[:, None] * DV + rv[None, :]
    )

    # Each input vector is consumed by exactly one CTA.
    a = tl.load(A_log + h)
    beta = tl.load(Beta + bh).to(tl.float32)
    q = tl.load(Q + qk_offsets).to(tl.float32)
    k = tl.load(K + qk_offsets).to(tl.float32)
    g = tl.load(G + qk_offsets).to(tl.float32)
    bias = tl.load(DT_bias + h * DK + rk, eviction_policy="evict_last")
    v = tl.load(V + v_offsets).to(tl.float32)

    # Eight warps, 64 FP32 state elements per thread.
    s = tl.load(state_ptrs, cache_modifier=".cg")

    q2, k2 = tl.reduce(
        (q * q, k * k),
        axis=0,
        combine_fn=_kda_sum_pair,
    )

    decay = tl.exp(-5.0 * tl.sigmoid(tl.exp(a) * (g + bias)))
    strength = tl.sigmoid(beta)

    # Decay the complete state and predict all 128 value channels.
    s = s * decay[:, None]
    k = k * tl.rsqrt(k2 + 1.0e-6)
    prediction = tl.sum(s * k[:, None], axis=0)

    # In-register FP32 rank-one update.
    u = (v - prediction) * strength
    s = s + k[:, None] * u[None, :]

    # Project the updated state without rereading global memory.
    q = q * tl.rsqrt(q2 + 1.0e-6) * SCALE
    o = tl.sum(s * q[:, None], axis=0)

    tl.store(state_ptrs, s)
    tl.store(Out + v_offsets, o.to(tl.bfloat16))


def kda_decode(
    q, k, v, g, beta, A_log, dt_bias, state, scale, out
) -> torch.Tensor:
    B, _, H, DK = q.shape
    DV = v.shape[-1]

    _kda_decode_kernel[(B * H,)](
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
        num_warps=8,
        num_stages=1,
        maxnreg=128,
    )
    return out
