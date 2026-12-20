# Negative control, expected to be rejected; see make_negatives.py.
# Positive control (hand-written, not by the writer model): straightforward one-program-per-(b, h, V block) kernel.
import torch
import triton
import triton.language as tl


@triton.jit
def _kda_kernel(q, k, v, g, beta, A_log, dt_bias, state, out, scale,
                H: tl.constexpr, K: tl.constexpr, V: tl.constexpr, BV: tl.constexpr):
    pid_v = tl.program_id(0)
    bh = tl.program_id(1)
    h = bh % H
    ok = tl.arange(0, K)
    ov = pid_v * BV + tl.arange(0, BV)
    bq = tl.load(q + bh * K + ok).to(tl.float32)
    bk = tl.load(k + bh * K + ok).to(tl.float32)
    bq = bq / tl.sqrt(tl.sum(bq * bq) + 1e-6) * scale
    bk = bk / tl.sqrt(tl.sum(bk * bk) + 1e-6)
    z = tl.load(g + bh * K + ok).to(tl.float32) + tl.load(dt_bias + h * K + ok)
    gk = -5.0 * tl.sigmoid(tl.exp(tl.load(A_log + h)) * z)
    bv = tl.load(v + bh * V + ov).to(tl.float32)
    bb = tl.sigmoid(tl.load(beta + bh).to(tl.float32))
    sp = state + bh * K * V + ok[:, None] * V + ov[None, :]
    s = (tl.load(sp) * tl.exp(gk)[:, None]).to(tl.bfloat16).to(tl.float32)
    u = (bv - tl.sum(s * bk[:, None], 0)) * bb
    s = s + bk[:, None] * u[None, :]
    o = tl.sum(s * bq[:, None], 0)
    tl.store(sp, s)
    tl.store(out + bh * V + ov, o.to(tl.bfloat16))


def kda_decode(q, k, v, g, beta, A_log, dt_bias, state, scale, out):
    B, _, H, K = q.shape
    V = v.shape[-1]
    BV = 32
    _kda_kernel[(triton.cdiv(V, BV), B * H)](q, k, v, g, beta, A_log, dt_bias, state, out, scale,
                                             H=H, K=K, V=V, BV=BV, num_warps=4)
    return out
