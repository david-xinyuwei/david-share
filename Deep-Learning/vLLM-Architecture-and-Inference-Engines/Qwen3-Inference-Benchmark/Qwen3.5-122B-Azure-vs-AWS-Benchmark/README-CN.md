# Qwen3.5-122B-A10B-FP8 基准测试复现指南

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../../README.MD) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](README.md) | **中文**

## 概述

> 用 SGLang 对 Qwen3.5-122B-A10B-FP8 做可复现的基准测试，用于 Azure 与 AWS 的对比测试。

---

## 1. 环境

| 项目             | 版本                                                                         |
| ---------------- | ---------------------------------------------------------------------------- |
| **模型**  | [Qwen/Qwen3.5-122B-A10B-FP8](https://huggingface.co/Qwen/Qwen3.5-122B-A10B-FP8) |
| **操作系统** | Ubuntu 24.04 LTS                                                         |
| **Python** | 3.11                                                                         |
| **引擎** | SGLang（main 分支）                                                            |
| **NVIDIA 驱动** | 590.48                                                                    |
| **CUDA**   | 12.8（SGLang/PyTorch 自带）                                                  |
| **PyTorch** | 2.9.1+cu128（由 SGLang 自动安装）                                           |
| **CuDNN**  | 9.16.0.29                                                                    |

## 2. 安装

```bash
# Install uv
curl -LsSf https://astral.sh/uv/install.sh | sh && source ~/.bashrc

# Create env
uv venv /root/sglang-env --python 3.11
source /root/sglang-env/bin/activate

# Install SGLang (must be main branch for Qwen3.5)
uv pip install 'sglang[all]@git+https://github.com/sgl-project/sglang.git#subdirectory=python'
uv pip install nvidia-cudnn-cu12==9.16.0.29
```

## 3. 下载模型

```bash
pip install huggingface_hub[cli]
huggingface-cli download Qwen/Qwen3.5-122B-A10B-FP8 --local-dir /root/models/Qwen3.5-122B-A10B-FP8
```

## 4. 启动服务

```bash
source /root/sglang-env/bin/activate

python3 -u -m sglang.launch_server \
    --model-path /root/models/Qwen3.5-122B-A10B-FP8 \
    --served-model-name Qwen3.5-122B-A10B-FP8 \
    --host 0.0.0.0 --port 8000 \
    --tp-size <GPU_COUNT> \
    --tool-call-parser qwen3_coder \
    --reasoning-parser qwen3 \
    --trust-remote-code \
    --mem-fraction-static 0.90 \
    --chunked-prefill-size 8192 \
    --context-length 4096 \
    --kv-cache-dtype fp8_e4m3 \
    --num-continuous-decode-steps 2
```

> 把 `<GPU_COUNT>` 换成实际的 GPU 数量（例如 2×H100 填 `2`，4×RTX PRO 6000 填 `4`）。

启动大约需要 10 分钟（DeepGEMM 预热 + CUDA graph 捕获）。请等到输出 `"The server is fired up and ready to roll!"`。

## 5. 运行基准测试

> **在 GPU 服务器本机上运行**（先 SSH 登录这台机器，再在本机执行下面的命令）。如果从远程客户端运行，请把 `localhost` 换成服务器的 IP/FQDN。

```bash
# Full test: ITL + concurrency 1→512 + Function Calling + stability
python3 scripts/sglang_bench_122b.py --url http://localhost:8000 --mode all --max-concurrency 512 --runs 3

# Performance only
python3 scripts/sglang_bench_122b.py --url http://localhost:8000 --mode perf --max-concurrency 512 --runs 3

# ITL only (single request)
python3 scripts/sglang_bench_122b.py --url http://localhost:8000 --mode itl

# Function Calling only
python3 scripts/sglang_bench_122b.py --url http://localhost:8000 --mode func
```

## 6. 测试配置

| 参数                 | 取值                                  |
| -------------------- | ------------------------------------- |
| 输入 token 数        | 1,024                                 |
| 输出 token 数        | 1,024                                 |
| 流式输出             | true                                  |
| 思考模式             | 关闭                                  |
| 每个并发度的运行次数 | 3（取中位数）                         |
| 并发度               | 1, 2, 4, 8, 16, 32, 64, 128, 256, 512 |

## 7. 需要采集的指标

- **TTFT (ms)** — 首 token 延迟（Time to First Token）
- **ITL 平均值 / P50 / P99 (ms)** — token 间延迟（Inter-Token Latency；单请求，`--mode itl`）
- **Tokens/s** — 各并发度下的吞吐量
- **QPS** — 每秒请求数（Queries per Second）
- **Function Calling** — 是否 5/5 全部通过？
- **nvidia-smi** — GPU 显存的已用量/总量
- **引擎日志** — `max_running_requests` 和 `max_total_num_tokens`

## 8. Azure 测试结果（2×H100 NVL 94GB，TP=2，SGLang）

**ITL（1024→1024，单请求）：**

|  TTFT  | ITL 平均值 | ITL P50 | ITL P99 |  TPS  |
| :----: | :-----: | :-----: | :-----: | :---: |
| 102 ms | 8.0 ms | 8.0 ms | 8.1 ms | 125.4 |

**并发扫描（1024→1024，3 次运行取中位数）：**

| 并发数 | TTFT (ms) | Tokens/s |  QPS  |
| :-: | :-------: | :------: | :---: |
|  1  |    103    |  111.8  | 1.08 |
|  2  |    114    |  184.7  | 1.70 |
|  4  |    138    |  293.4  | 2.46 |
|  8  |    218    |  439.2  | 3.91 |
| 16 |    167    |  699.7  | 6.51 |
| 32 |    196    |  937.9  | 9.17 |
| 64 |   1,075   | 1,111.5 | 10.24 |
| 128 |   6,225   | 1,010.9 | 9.35 |
| 256 |  10,925  | 1,013.2 | 9.25 |
| 512 |  10,518  | 1,004.8 | 9.46 |

Function Calling：5/5 ✅ | 稳定性：516/516 ✅

---

**作者**: 魏新宇 (Xinyu Wei)
