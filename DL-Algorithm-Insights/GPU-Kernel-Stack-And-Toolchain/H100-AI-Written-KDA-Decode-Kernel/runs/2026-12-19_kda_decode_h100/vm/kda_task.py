"""KDA decode, one step, Kimi K3 shape: task constants, fp64 reference, input distributions, byte count.

Semantics follow fla fused_recurrent_kda_fwd with use_qk_l2norm_in_kernel, use_gate_in_kernel (lower_bound=-5),
use_beta_sigmoid_in_kernel and an in-place [K, V] fp32 state (Kimi Linear p.4 eq.1; Kimi K3 p.5 eq.5).
"""
import torch

B, H, K, V = 8, 96, 128, 128
LOWER_BOUND = -5.0
SCALE = K ** -0.5
DISTS = ["D1_std", "D2_x3", "D3_x0.01", "D4_neg", "gate_strong", "gate_none", "beta0", "beta1", "state_x8"]
NOMINAL_BW = 3.9e12  # H100 NVL, NVIDIA H100 product page, Product Specifications


def min_bytes(b=B, h=H, k=K, v=V):
    state = b * h * k * v * 4 * 2          # fp32 state read + write
    qkvgo = b * h * (4 * k + v) * 2        # q, k, g (K wide), v, o (V wide), bf16
    small = b * h * 2 + h * 4 + h * k * 4  # beta bf16, A_log fp32, dt_bias fp32
    return state + qkvgo + small


def t_sol_seconds(b=B):
    return min_bytes(b) / NOMINAL_BW


def params(device="cuda"):
    g = torch.Generator(device=device).manual_seed(7)
    a_log = (torch.randn(H, generator=g, device=device) * 0.5).float()
    dt_bias = (torch.randn(H, K, generator=g, device=device) * 0.5).float().contiguous()
    return a_log, dt_bias


def make_inputs(dist, seed, device="cuda", b=B):
    g = torch.Generator(device=device).manual_seed(seed)

    def rn(*s):
        return torch.randn(*s, generator=g, device=device, dtype=torch.float32)

    q, k, v, z = rn(b, 1, H, K), rn(b, 1, H, K), rn(b, 1, H, V), rn(b, 1, H, K)
    beta, state = rn(b, 1, H), rn(b, H, K, V)
    f = {"D2_x3": 3.0, "D3_x0.01": 0.01, "D4_neg": -1.0}.get(dist)
    if f is not None:
        q, k, v, z, beta, state = (t * f for t in (q, k, v, z, beta, state))
    elif dist == "gate_strong":
        z = 30.0 + 0.1 * z
    elif dist == "gate_none":
        z = -30.0 + 0.1 * z
    elif dist == "beta0":
        beta = -10.0 + 0.1 * beta
    elif dist == "beta1":
        beta = 10.0 + 0.1 * beta
    elif dist == "state_x8":
        state = state * 8.0
    bf = torch.bfloat16
    return {"q": q.to(bf), "k": k.to(bf), "v": v.to(bf), "g": z.to(bf), "beta": beta.to(bf),
            "state": state.contiguous()}


def reference(q, k, v, g, beta, a_log, dt_bias, state, scale=SCALE, lower_bound=LOWER_BOUND):
    """fp64; returns (o [B,1,H,V] fp64, S [B,H,K,V] fp64). Does not modify its inputs."""
    d = torch.float64
    q, k, v, z, b = (x.to(d)[:, 0] for x in (q, k, v, g, beta))
    s = state.to(d)
    q = q / torch.sqrt((q * q).sum(-1, keepdim=True) + 1e-6) * scale
    k = k / torch.sqrt((k * k).sum(-1, keepdim=True) + 1e-6)
    gk = lower_bound * torch.sigmoid(torch.exp(a_log.to(d))[None, :, None] * (z + dt_bias.to(d)[None]))
    s = s * torch.exp(gk)[..., None]
    u = (v - torch.einsum("bhkv,bhk->bhv", s, k)) * torch.sigmoid(b)[..., None]
    s = s + k[..., None] * u[..., None, :]
    o = torch.einsum("bhkv,bhk->bhv", s, q)
    return o[:, None], s


def toy_inputs(device="cuda"):
    """A 4x4 example placed in batch 0, head 0 of the full shape; every other value is zero.

    Zero padding keeps the 4x4 block exact: L2 norms ignore zeros and the zero state rows stay zero.
    """
    t = torch.tensor
    q4 = t([1.0, 2.0, 0.0, -1.0]); k4 = t([0.5, -0.5, 1.0, 0.0]); v4 = t([1.0, 0.0, -2.0, 0.5])
    z4 = t([0.0, 1.0, -1.0, 2.0]); b1 = 0.0
    s4 = t([[0.5, 0.0, 0.0, 0.0], [0.0, 0.5, 0.0, 0.0], [0.0, 0.0, 0.5, 0.0], [0.0, 0.0, 0.0, 0.5]])
    bf = torch.bfloat16
    q = torch.zeros(B, 1, H, K); k = torch.zeros(B, 1, H, K); v = torch.zeros(B, 1, H, V); z = torch.zeros(B, 1, H, K)
    beta = torch.zeros(B, 1, H); state = torch.zeros(B, H, K, V)
    q[0, 0, 0, :4] = q4; k[0, 0, 0, :4] = k4; v[0, 0, 0, :4] = v4; z[0, 0, 0, :4] = z4; beta[0, 0, 0] = b1
    state[0, 0, :4, :4] = s4
    a_log = torch.zeros(H); dt_bias = torch.zeros(H, K)
    inp = {"q": q.to(bf), "k": k.to(bf), "v": v.to(bf), "g": z.to(bf), "beta": beta.to(bf), "state": state}
    return {n: x.to(device) for n, x in inp.items()}, a_log.to(device), dt_bias.to(device)
