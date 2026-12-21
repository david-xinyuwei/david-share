# vllm_block_fp8.py：千问3-8B 官方 FP8 版每 128×128 一个比例尺（read_headers.py）。vLLM 怎么乘这种 FP8？
# 读 vLLM 自带的 Triton 版 kernel 源码（固定在 2026-12-18 改过这个文件的那次提交上），打印比例尺乘在哪一步。
# 运行：python vllm_block_fp8.py   （联网，只读 GitHub 上的一个文件）
import urllib.request

SHA = "08628f8631864b88562e5df6816f07884c05691a"
PATH = "vllm/model_executor/layers/quantization/utils/fp8_utils.py"
url = f"https://raw.githubusercontent.com/vllm-project/vllm/{SHA}/{PATH}"
lines = urllib.request.urlopen(url, timeout=60).read().decode("utf-8").splitlines()
print(f"vllm-project/vllm @ {SHA[:12]}：{PATH}，共 {len(lines)} 行")
for n in [1003, 1017, 1018, 1019, 1020, 1100, 936, 942, 943, 945]:
    print(f"{n:>5}: {lines[n - 1].strip()}")
