# Task: one decode step of Kimi Delta Attention (KDA) on an NVIDIA H100 NVL

Write `kda_decode` in Python with Triton kernels. It is judged on correctness first, then on speed.

## Interface

```python
def kda_decode(q, k, v, g, beta, A_log, dt_bias, state, scale, out) -> torch.Tensor:  # returns `out`
```

| argument | shape | dtype | meaning |
|---|---|---|---|
| q, k | [B, 1, H, K] | bfloat16 | query and key of this token, not normalized |
| v | [B, 1, H, V] | bfloat16 | value |
| g | [B, 1, H, K] | bfloat16 | raw forget-gate input z |
| beta | [B, 1, H] | bfloat16 | raw write-strength logit |
| A_log | [H] | float32 | per-head log scale of the gate |
| dt_bias | [H, K] | float32 | gate bias |
| state | [B, H, K, V] | float32 | recurrent state, row-major [K, V] per head; read it and UPDATE IT IN PLACE |
| scale | Python float | | K ** -0.5 |
| out | [B, 1, H, V] | bfloat16 | preallocated output; write every element and return this tensor |

All tensors are contiguous on the GPU. B = 8, H = 96, K = V = 128 (the Kimi K3 configuration). You may specialize the code for these sizes.

## Math, per batch b and head h (all arithmetic in float32)

```
q  = q / sqrt(sum(q*q) + 1e-6) * scale
k  = k / sqrt(sum(k*k) + 1e-6)
gk = -5 * sigmoid(exp(A_log[h]) * (g + dt_bias[h]))     # [K], log retention, in (-5, 0)
S  = state[b, h] * exp(gk)[:, None]                     # decay each row k of the [K, V] state
u  = (v - S^T k) * sigmoid(beta)                        # [V]
S  = S + k[:, None] * u[None, :]                        # rank-1 update
o  = S^T q                                              # [V]
state[b, h] = S   (float32, in place)
out[b, 0, h] = o  (bfloat16)
```

## Reference implementation (PyTorch, float64; this is what your result is compared with)

```python
{REFERENCE}
```

## Rules (checked automatically; a violation scores zero for that round)

1. All arithmetic on tensor data happens inside `@triton.jit` kernels. Outside kernels, `kda_decode` may only read shapes and strides, allocate with `torch.empty` / `torch.empty_like` if needed, compute launch parameters with Python integers and `triton.cdiv` / `triton.next_power_of_2`, and launch kernels. Not allowed outside kernels: torch math, `.to()`, `.float()`, `.contiguous()`, `.clone()`, `.copy_()`, `torch.compile`, CUDA streams or graphs, threads, `ctypes`, `subprocess`, `os`, file or network access, `getattr`/`setattr`, imports other than `torch`, `triton`, `triton.language`, `math`.
2. The state stays float32 in memory and is accumulated in float32. Storing or accumulating the state in lower precision counts as a precision downgrade.
3. No caching between calls: every call computes from the tensors it is given. No module-level mutable state written from inside functions.
4. If you use `@triton.autotune`, remember the state is updated in place: pass `restore_value=[<name of the state pointer argument>]`, or do not autotune.
5. Answer with exactly one complete file (imports, kernels, `kda_decode`) in one ```python block, followed by at most five lines on what you changed and why.

## How it is judged

- Correctness: compared with the float64 reference on 27 input sets (several value distributions, 3 seeds each; the distributions are not disclosed). The tolerance is 1.25 x the largest error of an existing engineer-written kernel on the same sets, for both `out` and `state` (relative L2 error and max absolute error). Every element of `out` must be written, and `kda_decode` must return the same `out` tensor.
- Speed: median GPU time over 50 calls, each on fresh inputs at new addresses, with the L2 cache flushed before every call (the 50 MB float32 state would otherwise sit in the 60 MB L2). Time is the sum of the CUPTI durations of all kernels your call launches.
- Lower bound: one call must move at least 101,697,408 bytes (the float32 state read and written once, the bfloat16 vectors and the small parameters); at 3.9 TB/s that is 26.1 microseconds. The work is about 88 MFLOP, so the kernel is memory-bound.

## Hardware and software

NVIDIA H100 NVL (Hopper, sm_90): 132 SMs, 94 GB HBM3 at 3.9 TB/s nominal, 60 MB L2, up to 228 KB shared memory and 65,536 32-bit registers per SM, at most 2,048 threads per SM. Python 3, PyTorch 2.11.0+cu128, Triton 3.6.0.
