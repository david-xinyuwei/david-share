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
    # Each CTA owns a disjoint 128 x 32 tile of one head's state.
    # Adjacent CTAs share the same query, key, and gate vectors.
    pid = tl.program_id(0)
    NV: tl.constexpr = DV // BV
    bh = pid // NV
    h = bh % H
    iv = pid % NV

    rk = tl.arange(0, DK)
    rv = iv * BV + tl.arange(0, BV)

    qk_offsets = bh * DK + rk
    v_offsets = bh * DV + rv
    state_offsets = bh * (DK * DV) + rk[:, None] * DV + rv[None, :]

    # Issue independent input loads before the reduction dependencies.
    a = tl.load(A_log + h)
    beta = tl.load(Beta + bh).to(tl.float32)
    q = tl.load(Q + qk_offsets, eviction_policy="evict_last").to(tl.float32)
    k = tl.load(K + qk_offsets, eviction_policy="evict_last").to(tl.float32)
    g = tl.load(G + qk_offsets, eviction_policy="evict_last").to(tl.float32)
    bias = tl.load(DT_bias + h * DK + rk, eviction_policy="evict_last")
    v = tl.load(V + v_offsets).to(tl.float32)

    # Stream the state through registers without consuming L1 capacity
    # needed by the vectors shared across adjacent programs.
    s = tl.load(State + state_offsets, cache_modifier=".cg")

    # Combine the two normalization reductions into one collective.
    q2, k2 = tl.reduce(
        (q * q, k * k),
        axis=0,
        combine_fn=_kda_sum_pair,
    )

    # Compute the independent gate and write strength in FP32.
    decay = tl.exp(-5.0 * tl.sigmoid(tl.exp(a) * (g + bias)))
    strength = tl.sigmoid(beta)

    q = q * tl.rsqrt(q2 + 1.0e-6) * SCALE
    k = k * tl.rsqrt(k2 + 1.0e-6)

    # Decay, predict, and apply the rank-one correction in registers.
    s = s * decay[:, None]
    prediction = tl.sum(s * k[:, None], axis=0)
    u = (v - prediction) * strength
    s = s + k[:, None] * u[None, :]

    # Project the actual updated FP32 state.
    o = tl.sum(s * q[:, None], axis=0)

    tl.store(State + state_offsets, s)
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
    )
    return out
