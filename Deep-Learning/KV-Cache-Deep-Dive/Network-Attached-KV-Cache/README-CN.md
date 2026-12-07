# 用网络挂载的 KV Cache 扩展消费级 GPU 上的 LLM 推理

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

> **说明：** 本文是一篇经过增强和重新组织的技术文章，灵感来自 Medium 原文  
> [《如何让你的 RTX GPU 在 LLM 推理时拥有近乎无限的显存》](https://medium.com/data-science-collective/how-to-give-your-rtx-gpu-nearly-infinite-memory-for-llm-inference-de2c57af1e82)，作者 Natalia Trifonova。  
> 这里的内容针对 GitHub 做了改编，补充了可复现的脚本、示意图和通用化的实现说明。


## 💡 概述
在 RTX GPU 上运行大语言模型（LLM）时，经常会遇到 **KV cache 显存瓶颈**。  
把 **KV cache 卸载到高速 NVMe 存储**（本地或网络挂载，配合 RDMA/GPUDirect）后，你可以：

- 让 **并发用户数达到原来的 2–4×**
- 延迟几乎不变
- 在长上下文、多轮对话的负载中大幅减少重复计算

本仓库介绍 **KV cache 卸载的工作原理**，并提供一个 **多轮对话 benchmark** 示例来衡量收益。

---

## 📜 KV Cache 为什么重要
Transformer 逐个生成 token。不使用 KV cache 时：

每个 token 的开销 = O(n²)   # 重新计算前面所有的 token

```
With KV caching:
```

第一个 token：O(n)   # 完整处理一次上下文 后续 token：O(1)   # 复用已存储的 key/value

**问题：** KV cache 的大小随上下文长度、层数和并发会话数增长。  
消费级 GPU（例如 RTX 4090 24GB）的显存很快就会耗尽 → 缓存逐出 → 重新计算 → 延迟飙升。

---

## 🏗 架构：网络挂载 KV Cache
```
       +-------------------+
         |   Client Requests |
         +---------+---------+
                   |
                   v
         +---------+---------+
         |   LLM Server (GPU)|
         +----+--------+-----+
              |        |
        KV Cache   New KV Compute
              |
              v
   +----------+-----------+
   | KV Cache Manager     |
   +----------+-----------+
              |
   RDMA / GPUDirect / TCP
              |
  +-----------+-----------+
  |  NVMe Storage Server  |
  +-----------------------+
     Shared Across GPUs
```

- 每个前缀只计算一次 KV  
- 显存占满时存到外部  
- 遇到重复前缀 / 多轮对话时立即取回  
- 支持在多个 GPU 节点之间共享 KV

---

## 🚀 快速开始

### 环境要求
- Python 3.9+
- [vLLM](https://github.com/vllm-project/vllm)
- 一块或多块 GPU（在 RTX 4090 上测试过）
- NVMe 存储（本地或网络均可，RDMA 可选）

### 安装
```bash
pip install vllm requests flask
```

### 运行基准测试

```
export MODEL_NAME=/models/llama/llama-3.1-8b-instruct
python benchmark_serving_multi_turn.py \
    --model $MODEL_NAME \
    --input-file generate_multi_turn.json \
    --num-clients 2 \
    --max-active-conversations 6 \
    --warmup-steps 1
```

------

## 📊 示例结果（4090 ×4，网络 NVMe）

| 配置                   | 请求数/秒    | TTFT 延迟    | TPOT 延迟    |
| ---------------------- | ------------ | ------------ | ------------ |
| 仅用显存               | 1.0x         | 基线         | 基线         |
| NVMe 卸载（本地）      | ~2.0x        | ~+1%         | ~0%          |
| NVMe 卸载（网络）      | 2.5–4.0x     | ~+2%         | ~0–3%        |

------

## 🔬 基准测试脚本

```
# benchmark_serving_multi_turn.py
import argparse
import json
import time
import random
import requests
from multiprocessing import Process, Queue

def client_process(client_id, tasks_queue, results_queue, api_url):
    while not tasks_queue.empty():
        try:
            convo = tasks_queue.get_nowait()
        except:
            break
        start = time.time()
        r = requests.post(api_url, json={"prompt": convo["prompt"], "max_tokens": convo["max_tokens"]})
        ttft = time.time() - start
        if r.ok:
            results_queue.put({"client": client_id, "ttft": ttft})
        else:
            results_queue.put({"client": client_id, "error": r.status_code})

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=str, required=True)
    parser.add_argument("--input-file", type=str, required=True)
    parser.add_argument("--num-clients", type=int, default=2)
    parser.add_argument("--max-active-conversations", type=int, default=6)
    parser.add_argument("--warmup-steps", type=int, default=1)
    parser.add_argument("--server-url", type=str, default="http://localhost:8000/generate")
    args = parser.parse_args()

    with open(args.input_file) as f:
        conversations = json.load(f)
    random.shuffle(conversations)

    tasks_queue = Queue()
    results_queue = Queue()

    for convo in conversations:
        tasks_queue.put(convo)

    procs = [
        Process(target=client_process, args=(i, tasks_queue, results_queue, args.server_url))
        for i in range(args.num_clients)
    ]
    for p in procs:
        p.start()
    for p in procs:
        p.join()

    results = []
    while not results_queue.empty():
        results.append(results_queue.get())

    avg_ttft = sum(r["ttft"] for r in results if "ttft" in r) / len(results)
    print(f"Average TTFT: {avg_ttft:.3f}s over {len(results)} requests")
```

------

## 🛠 替代方案

- CPU DRAM 卸载 — 延迟更低，不支持跨节点共享
- 分布式 NVMe 存储池 — 例如 WEKA、Hammerspace
- GPU-Direct Storage — GPU↔NVMe 的数据路径绕过 CPU

------

## 📚 参考资料

- [Medium 原文](https://medium.com/data-science-collective/how-to-give-your-rtx-gpu-nearly-infinite-memory-for-llm-inference-de2c57af1e82)
- [vLLM 前缀缓存（Prefix Caching）](https://docs.vllm.ai/en/latest/)
- [NVIDIA GPUDirect Storage](https://developer.nvidia.com/gpudirect-storage)
