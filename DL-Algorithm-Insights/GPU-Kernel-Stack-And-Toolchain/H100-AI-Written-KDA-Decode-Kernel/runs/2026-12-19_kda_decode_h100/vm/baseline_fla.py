"""Engineer baseline: fla fused_recurrent_kda_fwd (commit c93edc2) behind the task interface."""
from fla.ops.kda.fused_recurrent import fused_recurrent_kda_fwd


def kda_decode(q, k, v, g, beta, A_log, dt_bias, state, scale, out):
    fused_recurrent_kda_fwd(
        q=q, k=k, v=v, g=g, beta=beta, A_log=A_log, dt_bias=dt_bias, scale=scale,
        initial_state=state, inplace_final_state=True,
        use_qk_l2norm_in_kernel=True, use_gate_in_kernel=True, use_beta_sigmoid_in_kernel=True,
        lower_bound=-5.0, out=out,
    )
    return out
