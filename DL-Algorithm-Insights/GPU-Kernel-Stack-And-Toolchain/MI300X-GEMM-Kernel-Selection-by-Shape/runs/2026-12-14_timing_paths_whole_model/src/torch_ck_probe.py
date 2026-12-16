"""torch.compile 也能把 CK 当候选（PyTorch 2.11 torch/_inductor/config.py：max_autotune_gemm_backends 可选 ATen、Triton、CK、CKTILE），
前提是能 import ck4inductor（Composable Kernel 仓库的 python/ck4inductor）。镜像没单独装这个包；aiter 自带一份 CK 源码，
这里把它的 python 目录加进 sys.path、TORCHINDUCTOR_CK_DIR 指向它，再让 Inductor 在 ATen、Triton、CK 里按形状挑一个 bf16 的 F.linear。
找不到 ck4inductor 就如实打印 MISSING_OPTIONAL 并退出 0（可选探测，不是失败）。
运行：python3 torch_ck_probe.py 1 1024
"""
import json
import os
import sys
import tempfile

CK = "/sgl-workspace/aiter/3rdparty/composable_kernel"
print(f"ck dir {os.path.isdir(CK)}, ck4inductor dir {os.path.isdir(CK + '/python/ck4inductor')}", flush=True)
sys.path.insert(0, CK + "/python")
os.environ.setdefault("TORCHINDUCTOR_CK_DIR", CK)

import torch  # noqa: E402
import torch._inductor.config as ic  # noqa: E402
import torch.nn.functional as F  # noqa: E402

try:
    import ck4inductor  # noqa: F401
    print("ck4inductor", os.path.dirname(ck4inductor.__file__), flush=True)
except ImportError as e:
    print(f"ck4inductor import failed: {e}")
    print("CK_PROBE=MISSING_OPTIONAL")
    raise SystemExit(0)

ic.max_autotune_gemm_backends = "ATEN,TRITON,CK"
ic.rocm.ck_dir = CK
ic.rocm.ck_max_profiling_configs = 8
MS = [int(v) for v in sys.argv[1:]] or [1, 1024]
N, K = 4096, 2048
f = torch.compile(lambda a, b: F.linear(a, b), mode="max-autotune-no-cudagraphs", dynamic=False)
out = []
for m in MS:
    x = (torch.arange(K, device="cuda") // 128 + 1).to(torch.bfloat16).repeat(m, 1)
    W = torch.ones(N, K, dtype=torch.bfloat16, device="cuda")
    print(f"== M={m}", file=sys.stderr, flush=True)
    y = f(x, W)
    torch.cuda.synchronize()
    with torch.profiler.profile(activities=[torch.profiler.ProfilerActivity.CUDA]) as p:
        f(x, W)
        torch.cuda.synchronize()
    t = tempfile.mktemp(suffix=".json")
    p.export_chrome_trace(t)
    ks = [e["name"] for e in json.load(open(t))["traceEvents"] if e.get("cat") == "kernel"]
    ok = bool((y.float() == 17408).all())
    out.append({"M": m, "kernels": ks, "all_17408": ok})
    print(f"M={m}: y 全是 17408: {ok}  选中的 kernel: {ks}", flush=True)
with open("/work/out/torch_ck_probe.json", "w", encoding="utf-8") as fh:
    json.dump(out, fh, ensure_ascii=False, indent=1)
print("CK_PROBE=DONE")
