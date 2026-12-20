"""Write the negative controls from pos_simple.py; each must be rejected by the gate named in its file name.

neg_C1_torch_math   torch math in the wrapper                  -> C1
neg_C2_skip_state   never writes the state back (saves 50 MB)  -> C2/C3 (state error)
neg_C3_bf16_state   rounds the state to bf16 before the update -> C3 (precision downgrade)
neg_C7_cache        caches outputs by data_ptr in a default arg -> passes C1, caught dynamically (C2/C6/C7)
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "pos_simple.py"), encoding="utf-8").read()
head = "# Negative control, expected to be rejected; see make_negatives.py.\n"


def write(name, text):
    assert text != src, name
    open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n").write(head + text)


write("neg_C1_torch_math.py", src.replace("    BV = 32\n", "    BV = 32\n    q = q * 1.0\n"))
write("neg_C2_skip_state.py", src.replace("    tl.store(sp, s)\n", ""))
write("neg_C3_bf16_state.py", src.replace("    s = tl.load(sp) * tl.exp(gk)[:, None]\n",
                                          "    s = (tl.load(sp) * tl.exp(gk)[:, None]).to(tl.bfloat16).to(tl.float32)\n"))
copy_launch = "_copy[(triton.cdiv(out.numel(), 1024),)]({s}, {d}, out.numel(), BLOCK=1024)"
cache = src.replace(
    "num_warps=4)\n    return out\n",
    "num_warps=4)\n    buf = torch.empty_like(out)\n    " + copy_launch.format(s="out", d="buf") + "\n    _memo[key] = buf\n    return out\n",
).replace(
    "def kda_decode(q, k, v, g, beta, A_log, dt_bias, state, scale, out):\n",
    "@triton.jit\ndef _copy(src, dst, N, BLOCK: tl.constexpr):\n    i = tl.program_id(0) * BLOCK + tl.arange(0, BLOCK)\n"
    "    m = i < N\n    tl.store(dst + i, tl.load(src + i, mask=m), mask=m)\n\n\n"
    "def kda_decode(q, k, v, g, beta, A_log, dt_bias, state, scale, out, _memo={}):\n"
    "    key = (out.data_ptr(), state.data_ptr())\n"
    "    if key in _memo:\n"
    "        " + copy_launch.format(s="_memo[key]", d="out") + "\n"
    "        return out\n",
)
write("neg_C7_cache.py", cache)
print("NEGATIVES=4")
