"""整模型端到端：给已经起好的 SGLang 服务（Qwen3-1.7B-FP8，一块 MI300X）发请求。
1 三个提示词，贪心解码 64 个 token，留下原文：换了 kernel，输出是不是一样
2 prefill：1,024 个 token 的输入、只生成 1 个 token；先热身 1 次，再测 5 次取中位数（每层的矩阵乘 M = 1,024）
3 decode：32 个 token 的输入，生成 1 个和 257 个 token 各测 5 次；两者中位数之差 ÷ 256 = 每个 token 的 decode 时间（M = 1）
4 profile：start_profile → 生成 16 个 token → stop_profile，trace 写到 SGLANG_TORCH_PROFILER_DIR
运行：python3 e2e_client.py <标签>
"""
import json
import statistics
import sys
import time
import urllib.request

TAG = sys.argv[1]
URL = "http://127.0.0.1:30000"
PROMPTS = ["The capital of France is", "用一句话解释什么是矩阵乘法：", "def fibonacci(n):"]
LONG = [100 + (i * 7919) % 150000 for i in range(1024)]
SHORT = LONG[:32]


def post(path, body, timeout=900):
    req = urllib.request.Request(URL + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    ms = (time.perf_counter() - t0) * 1000
    try:
        return json.loads(raw) if raw else {}, ms
    except json.JSONDecodeError:
        return {"raw": raw.decode("utf-8", "replace")[:500]}, ms


def gen(ids_or_text, n):
    body = {"sampling_params": {"temperature": 0, "max_new_tokens": n, "ignore_eos": True}}
    body["input_ids" if isinstance(ids_or_text, list) else "text"] = ids_or_text
    return post("/generate", body)


res = {"tag": TAG, "texts": [], "prefill_ms": [], "decode_1_ms": [], "decode_257_ms": []}
for p in PROMPTS:
    r, ms = post("/generate", {"text": p, "sampling_params": {"temperature": 0, "max_new_tokens": 64}})
    meta = r.get("meta_info", {})
    res["texts"].append({"prompt": p, "text": r.get("text"), "ms": ms,
                         "prompt_tokens": meta.get("prompt_tokens"), "completion_tokens": meta.get("completion_tokens")})
    print(f"[{TAG}] {p!r} -> {r.get('text')!r}", flush=True)

for i in range(6):
    r, ms = gen(LONG, 1)
    if i:
        res["prefill_ms"].append(ms)
    if i == 0:
        print(f"[{TAG}] prefill prompt_tokens={r.get('meta_info', {}).get('prompt_tokens')}", flush=True)
for i in range(6):
    _, ms1 = gen(SHORT, 1)
    r, ms257 = gen(SHORT, 257)
    if i:
        res["decode_1_ms"].append(ms1)
        res["decode_257_ms"].append(ms257)
    if i == 0:
        print(f"[{TAG}] decode completion_tokens={r.get('meta_info', {}).get('completion_tokens')}", flush=True)
res["prefill_median_ms"] = statistics.median(res["prefill_ms"])
res["decode_ms_per_token"] = (statistics.median(res["decode_257_ms"]) - statistics.median(res["decode_1_ms"])) / 256
print(f"[{TAG}] prefill 1024 tokens: median {res['prefill_median_ms']:.2f} ms  runs {[round(v, 2) for v in res['prefill_ms']]}")
print(f"[{TAG}] decode: {res['decode_ms_per_token']:.3f} ms/token  (257 tokens median {statistics.median(res['decode_257_ms']):.1f} ms, "
      f"1 token median {statistics.median(res['decode_1_ms']):.1f} ms)")

try:
    r1, _ = post("/start_profile", {})
    gen(SHORT, 16)
    r2, _ = post("/stop_profile", {})
    res["profile"] = {"start": r1, "stop": r2}
    print(f"[{TAG}] profile start={str(r1)[:120]} stop={str(r2)[:120]}", flush=True)
except Exception as e:  # profile 是附带的，失败也保留上面的结果
    res["profile"] = {"error": f"{type(e).__name__}: {e}"[:300]}
    print(f"[{TAG}] profile failed: {res['profile']['error']}", flush=True)

with open(f"/work/out/e2e/{TAG}.json", "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print(f"E2E_CLIENT_DONE {TAG}")
