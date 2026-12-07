# Azure AMD MI300X 指南

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

本指南面向搭载 AMD Instinct MI300X 加速器的 Azure ND MI300X（Standard_ND96isr_MI300X_v5）GPU 虚拟机，提供部署前沿开源基础模型、做基准测试和微调的完整指导和资源。

**涵盖的模型：**
- DeepSeek R1 671B（SGLang）
- Qwen3-235B-A22B（vLLM）
- Qwen 2.5 72B Instruct（vLLM）
- Qwen 2.5 VL 7B（vLLM）
- Llama 4（vLLM）

---


## 在 Azure 上运行

本项目的所有实验都在 **Azure GPU VM** 上完成。

| 项目 | 详情 |
|---|---|
| **Azure VM** | [Standard_ND96isr_MI300X_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nd-mi300x-v5-series) |
| **GPU** | AMD MI300X 192GB |


## 目录

- [第 1 部分：Azure ND MI300X GPU VM 环境准备](#第-1-部分azure-nd-mi300x-gpu-vm-环境准备)
- [第 2 部分：在 MI300X 上运行 DeepSeek R1 671B](#第-2-部分在-mi300x-上运行-deepseek-r1-671b)
  - [用 SGLang 部署](#用-sglang-部署-deepseek-r1-671b)
  - [自定义基准测试脚本](#deepseek-r1-自定义基准测试脚本)
  - [基准测试结果（3 个场景）](#deepseek-r1-基准测试结果)
  - [EvalScope 压测（默认数据集）](#用-evalscope-和默认数据集压测-deepseek-r1)
  - [EvalScope 压测（自定义 C3 数据集）](#用-evalscope-和自定义-c3-数据集压测-deepseek-r1)
- [第 3 部分：在 MI300X 上运行 Qwen3-235B-A22B](#第-3-部分在-mi300x-上运行-qwen3-235b-a22b)
  - [用 vLLM 部署](#用-vllm-部署-qwen3-235b-a22b)
  - [推理 / 思考模式测试](#推理--思考模式测试)
  - [EvalScope 压测](#用-evalscope-压测-qwen3-235b-a22b)
- [第 4 部分：在 MI300X 上运行 Qwen 2.5 72B](#第-4-部分在-mi300x-上运行-qwen-25-72b)
  - [用 vLLM 部署](#用-vllm-部署-qwen-25-72b)
  - [自定义基准测试脚本](#qwen-25-72b-自定义基准测试脚本)
  - [基准测试结果](#qwen-25-72b-基准测试结果)
  - [EvalScope 压测（默认数据集）](#用-evalscope-和默认数据集压测-qwen-25-72b)
  - [EvalScope 压测（自定义 C3 数据集）](#用-evalscope-和自定义-c3-数据集压测-qwen-25-72b)
- [第 5 部分：在 MI300X 上运行 Qwen 2.5 VL 7B（分步操作）](#第-5-部分在-mi300x-上运行-qwen-25-vl-7b分步操作)
- [第 6 部分：其他模型与资源](#第-6-部分其他模型与资源)
- [故障排查](#故障排查)
- [参考资料](#参考资料)

---

## 第 1 部分：Azure ND MI300X GPU VM 环境准备

### 创建 VM

用密码认证快速创建一台 Spot VM：

```
az vm create --name <VMNAME> --resource-group <RESOURCE_GROUP_NAME> --location <REGION>  --image microsoft-dsvm:ubuntu-hpc:2204-rocm:22.04.2025030701 --size Standard_ND96isr_MI300X_v5 --security-type Standard --priority Spot --max-price -1 --eviction-policy Deallocate --os-disk-size-gb 256 --os-disk-delete-option Delete --admin-username azureadmin --authentication-type password --admin-password <YOUR_PASSWORD> 
```

CLI 命令示例：

```
xinyu [ ~ ]$ az vm create --name mi300x-xinyu --resource-group amdrg --location westus --image microsoft-dsvm:ubuntu-hpc:2204-rocm:22.04.2025030701 --size Standard_ND96isr_MI300X_v5 --security-type Standard --priority Spot --max-price -1 --eviction-policy Deallocate --os-disk-size-gb 512 --os-disk-delete-option Delete --admin-username azureadmin --authentication-type password --admin-password azureadmin@123  
```

VM 部署输出：

```
Argument '--max-price' is in preview and under development. Reference and support levels: https://aka.ms/CLI_refstatus
Consider upgrading security for your workloads using Azure Trusted Launch VMs. To know more about Trusted Launch, please visit https://aka.ms/TrustedLaunch.
{
  "fqdns": "",
  "id": "/subscriptions/***/resourceGroups/amdrg/providers/Microsoft.Compute/virtualMachines/mi300x-xinyu",
  "location": "westus",
  "macAddress": "60-45-BD-01-4B-AF",
  "powerState": "VM running",
  "privateIpAddress": "10.0.0.4",
  "publicIpAddress": "<your-vm-public-ip>",
  "resourceGroup": "amdrg",
  "zones": ""
}
```

系统部署成功后，在 VM 的 NSG 上开放 22 端口，然后 SSH 登录 VM，完成下面的环境配置步骤。

### 配置 NVMe 临时磁盘

测试时，用本地 NVMe 临时磁盘作为 docker 的运行环境。注意：VM 重启后，临时磁盘上的数据会丢失。这种做法适合快速、低成本的测试场景；生产场景应使用持久化文件系统。

<!-- Image not found: images/1.png -->

```
mkdir -p /mnt/resource_nvme/
sudo mdadm --create /dev/md128 -f --run --level 0 --raid-devices 8 $(ls /dev/nvme*n1)  
sudo mkfs.xfs -f /dev/md128 
sudo mount /dev/md128 /mnt/resource_nvme 
sudo chmod 1777 /mnt/resource_nvme  
```

为 RAID0 创建挂载目录，并设置 HuggingFace 缓存：

```
mkdir -p /mnt/resource_nvme/hf_cache 
export HF_HOME=/mnt/resource_nvme/hf_cache 
```

### 配置 Docker

让 Docker 使用 NVMe 磁盘：

```
mkdir -p /mnt/resource_nvme/docker 
sudo tee /etc/docker/daemon.json > /dev/null <<EOF 
{ 
    "data-root": "/mnt/resource_nvme/docker" 
} 
EOF 
sudo chmod 0644 /etc/docker/daemon.json 
sudo systemctl restart docker 
```

### 验证 GPU 和 ROCm

```
rocm-smi
```

预期输出（节选）：

```
Device  Node  IDs      Temp  Power  ...  VRAM%  GPU%
0       2     0x74b5   41°C  139W   ...   0%     0%
...
```

如果 `rocm-smi` 报 “command not found”，说明 ROCm 没有正确安装——请完成 ROCm 6.3 的安装并重启。

### 安装 Docker（如果尚未安装）

```
apt-get update
apt-get install -y ca-certificates curl
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" \
> /etc/apt/sources.list.d/docker.list
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io \
                   docker-buildx-plugin docker-compose-plugin
```

启动 Docker 并设为开机自启：

```
systemctl enable --now docker
```

验证：

```
docker info | grep 'Server Version'
```

示例：

```
Server Version: 28.1.1
```

---

## 第 2 部分：在 MI300X 上运行 DeepSeek R1 671B

### 用 SGLang 部署 DeepSeek R1 671B

拉取 Docker 镜像：

```bash
docker pull rocm/sgl-dev:upstream_20250312_v1
```

启动 DeepSeek 671B 大约需要 5 分钟。

```bash
docker run \
  --device=/dev/kfd \
  --device=/dev/dri \
  --security-opt seccomp=unconfined \
  --cap-add=SYS_PTRACE \
  --group-add video \
  --privileged \
  --shm-size 128g \
  --ipc=host \
  -p 30000:30000 \
  -v /mnt/resource_nvme:/mnt/resource_nvme \
  -e HF_HOME=/mnt/resource_nvme/hf_cache \
  -e HSA_NO_SCRATCH_RECLAIM=1 \
  -e GPU_FORCE_BLIT_COPY_SIZE=64 \
  -e DEBUG_HIP_BLOCK_SYN=1024 \
  rocm/sgl-dev:upstream_20250312_v1 \
  python3 -m sglang.launch_server --model deepseek-ai/DeepSeek-R1 --tp 8 --trust-remote-code --chunked-prefill-size 131072  --host 0.0.0.0 
```

看到类似下面的输出，就说明容器已经成功启动，可以接受请求了：

```
[2025-04-01 03:42:11 DP7 TP7] Prefill batch. #new-seq: 1, #new-token: 7, #cached-token: 0, token usage: 0.00, #running-req: 0, #queue-req: 0, 
[2025-04-01 03:42:15] INFO:     127.0.0.1:37762 - "POST /generate HTTP/1.1" 200 OK
[2025-04-01 03:42:15] The server is fired up and ready to roll!
[2025-04-01 04:00:11] INFO:     172.17.0.1:55994 - "POST /v1/chat/completions HTTP/1.1" 200 OK
```

在本地验证能否访问：

```
curl http://localhost:30000/get_model_info 
{"model_path":"deepseek-ai/DeepSeek-R1","tokenizer_path":"deepseek-ai/DeepSeek-R1","is_generation":true} 
curl http://localhost:30000/generate -H "Content-Type: application/json" -d '{ "text": "Once upon a time,", "sampling_params": { "max_new_tokens": 16, "temperature": 0.6 } }'
```

然后在 Azure NSG 上开放 30000 端口，从远端测试访问。

### DeepSeek R1 自定义基准测试脚本

```python
# cat deepseek_benchmark_chat_vshow.py
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DeepSeek‑R1 benchmark  (TTFT & total tok/s)
随机打印 3 组 {prompt, completion} 便于人工核查
"""

import argparse, asyncio, aiohttp, json, random, statistics, sys, time
from pathlib import Path
from collections import defaultdict
from transformers import AutoTokenizer

SCENARIOS = {
    "focused":   ((256, 512),  ( 50, 150)),
    "analysis":  ((512, 1024), (150, 500)),
    "reasoning": ((256, 512),  (1024, 1024)),
}

DEFAULT_URL, DEFAULT_CONCURRENCY = "http://localhost:30000/v1/chat/completions", 300
TOKENIZER = AutoTokenizer.from_pretrained("deepseek-ai/DeepSeek-R1", trust_remote_code=True)

def load_buckets(p: Path):
    dat = json.loads(p.read_text())
    bk  = defaultdict(list)
    for rec in dat:
        dlg = "\n".join(rec["dialogue"])
        chs = "\n".join(f"{chr(65+i)}. {c}" for i, c in enumerate(rec["choices"]))
        prompt = ( "你是一位助理，需要阅读一段对话并回答随后的选择题。"
                   "只输出最终答案对应的文字，不要输出多余内容。\n\n"
                   f"{dlg}\n\n问题：{rec['question']}\n\n选项：{chs}\n\n答案：" )
        ptok = len(TOKENIZER.encode(prompt, add_special_tokens=False))
        for name,(pr,_ ) in SCENARIOS.items():
            if pr[0] <= ptok <= pr[1]:
                bk[name].append(prompt); break
    return bk

class Metrics:
    def __init__(self):
        self.ttft=[]; self.tok=0; self.lock=asyncio.Lock()
        self.samples=[]  # reservoir
    async def add(self, ttft, ctok, prompt, reply):
        async with self.lock:
            self.ttft.append(ttft); self.tok+=ctok
            # reservoir size 3
            k=len(self.samples)
            if k<3:
                self.samples.append((prompt, reply))
            else:
                idx=random.randint(0,k)
                if idx<3:
                    self.samples[idx]=(prompt, reply)

async def call(sess, url, prompt, comp_max, m:Metrics):
    payload={"model":"deepseek-r1","stream":True,
             "messages":[{"role":"user","content":prompt}],
             "max_tokens":comp_max,"temperature":0.7,"top_p":0.9}
    st=time.perf_counter(); first=None; ct=0; reply=[]
    async with sess.post(url,json=payload,timeout=900) as r:
        async for b in r.content:
            if not b.startswith(b"data:"): continue
            d=b[5:].strip()
            if d==b"[DONE]":
                if first: await m.add((first-st)*1000, ct, prompt, "".join(reply))
                return
            try:
                j=json.loads(d)
                delta=j["choices"][0]["delta"]
                if delta.get("content"):
                    tok=delta["content"]
                    if first is None: first=time.perf_counter()
                    ct+=1; reply.append(tok)
                if j["choices"][0].get("finish_reason") is not None:
                    if first: await m.add((first-st)*1000, ct, prompt, "".join(reply))
                    return
            except json.JSONDecodeError:
                continue

async def main(a):
    buckets=load_buckets(Path(a.data_file))
    if a.scenario=="reasoning" and not buckets["reasoning"]:
        buckets["reasoning"]=buckets["focused"][:]            # 复用 prompt

    pool=buckets[a.scenario]
    if not pool: print("No prompt"); return
    prompts=random.choices(pool,k=a.concurrency)
    comp_max=SCENARIOS[a.scenario][1][1]

    m=Metrics(); conn=aiohttp.TCPConnector(limit=a.concurrency)
    t0=time.perf_counter()
    async with aiohttp.ClientSession(connector=conn,
            headers={"Content-Type":"application/json"}) as sess:
        await asyncio.gather(*(call(sess,a.url,p,comp_max,m) for p in prompts))
    wall=time.perf_counter()-t0; n=len(m.ttft)
    if n==0: print("All failed"); return
    pct=lambda lst,p:statistics.quantiles(lst,n=100)[p-1]
    print("\n==== DeepSeek‑R1 Benchmark ====")
    print(f"Scenario        : {a.scenario}")
    print(f"Completed req   : {n}")
    print(f"TTFT ms         : avg={sum(m.ttft)/n:.1f} | "
          f"p50={pct(m.ttft,50):.1f} | p90={pct(m.ttft,90):.1f} | p99={pct(m.ttft,99):.1f}")
    print(f"Total tokens/s  : {m.tok/wall:.1f}")
    # 打印随机采样的 3 组结果
    print("\n--- Random 3 samples ---")
    for i,(p,r) in enumerate(m.samples,1):
        print(f"\n[SAMPLE {i}] Prompt excerpt:\n{p[:120]}...")
        print(f"Reply excerpt  :\n{r[:400]}...\n")
    print("================================\n")

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--data_file",default="external_dialogue_comprehension.json")
    ap.add_argument("--scenario",choices=SCENARIOS,required=True)
    ap.add_argument("--concurrency",type=int,default=DEFAULT_CONCURRENCY)
    ap.add_argument("--url",default=DEFAULT_URL)
    asyncio.run(main(ap.parse_args()))
```

### DeepSeek R1 基准测试结果

**场景 1：Focused（输入 256-512 个 token，输出 50-150 个 token，300 并发）**

```
python3 deepseek_benchmark_chat_vshow.py \
        --scenario focused \
        --concurrency 300 \
        --data_file external_dialogue_comprehension.json \
        --url http://<vm-public-ip>:30000/v1/chat/completions

==== DeepSeek‑R1 Benchmark ====
Scenario        : focused
Completed req   : 300
TTFT ms         : avg=2031.1 | p50=2030.8 | p90=2038.1 | p99=2042.3
Total tokens/s  : 2771.4
```

<details>
<summary>示例输出（点击展开）</summary>

```
[SAMPLE 1] Prompt excerpt:
你是一位助理，需要阅读一段对话并回答随后的选择题。只输出最终答案对应的文字，不要输出多余内容。

女：今天我们非常荣幸地请到了中国体操队的总指导黄玉斌。黄指导曾经是优秀的体操运动员，现在又是一位"金牌教练"。您在结束了运动员生涯之后，就走上...
Reply excerpt  :
好的，我现在需要仔细看一下这段对话，然后回答问题。问题是问在当教练之前，男的曾经做过什么，选项是四个不同的职业。

首先，对话一开始，女的介绍黄指导是中国体操队的总教练，提到他以前是优秀的体操运动员，现在是金牌教练。然后她问黄指导在结束运动员生涯后成为教练是不是人生的转折。男的回应说，退役后努力学习文化知识和训练方法，这些帮助了他的教学。所以这里明显提到他之前是运动员，之后转成教练。所以答案应该是C选项运动员。
```

</details>

**场景 2：Analysis（输入 512-1024 个 token，输出 150-500 个 token，300 并发）**

```
==== DeepSeek‑R1 Benchmark ====
Scenario        : analysis
Completed req   : 300
TTFT ms         : avg=1055.4 | p50=1106.2 | p90=1116.6 | p99=1120.6
Total tokens/s  : 2351.2
```

**场景 3：Reasoning（输入 256-512 个 token，输出 1024 个 token，300 并发）**

```
==== DeepSeek‑R1 Benchmark ====
Scenario        : reasoning
Completed req   : 300
TTFT ms         : avg=1075.9 | p50=1119.9 | p90=1129.6 | p99=1132.3
Total tokens/s  : 1652.3
```

### 用 EvalScope 和默认数据集压测 DeepSeek R1

安装 evalscope 压测工具：

```
pip install -U "evalscope[perf,dataset]" \
    @ git+https://github.com/modelscope/evalscope.git@main
pip install gradio
```

这个工具可以指定并发数、请求总数、输入/输出 token 数和测试数据集：

- 要最大化总吞吐：提高并发，同时减少每个请求的输入 token，重点看整体 tokens/s。
- 要测试单个请求的性能：降低并发、增加输入 token，重点看 TTFT 和单个请求的 tokens/s。

下面的测试用了一个比较极端的场景，输入为 10,000 个 token：

```
evalscope perf --url http://<your-vm>.cloudapp.azure.com:30000/v1/chat/completions --model "deepseek-ai/DeepSeek-R1" --parallel 1 --number 20 --api openai --min-prompt-length 10000 --dataset "longalpaca" --max-tokens 2048 --min-tokens 2048 --stream 
```

下面是几个不同并发数和请求数场景的测试结果：

**单并发：**

<!-- Image not found: images/2.jpg -->

**5 个并发请求：**

<!-- Image not found: images/3.jpg -->

**10 个并发请求：**

<!-- Image not found: images/4.jpg -->

**注意**：AMD MI300X 环境目前不支持 `--enable-torch-compile` 参数。`--enable-dp-attention` 参数可以使用，但在低并发下不能提升性能；它在高并发下的效果还有待进一步观察。

#### 用 longalpaca 数据集运行 EvalScope

```
evalscope perf --url http://localhost:30000/v1/chat/completions --model "deepseek-ai/DeepSeek-R1" --api openai --stream --parallel 300 --number 2000 --dataset "longalpaca"  --min-prompt-length 256 --min-tokens 50 --max-tokens 150

evalscope perf --url http://localhost:30000/v1/chat/completions --model "deepseek-ai/DeepSeek-R1" --api openai --stream --parallel 300 --number 400 --dataset "longalpaca" --min-prompt-length 512 --min-tokens 150 --max-tokens 500

evalscope perf --url http://localhost:30000/v1/chat/completions --model "deepseek-ai/DeepSeek-R1" --api openai --stream --parallel 300 --number 400 --dataset "longalpaca" --min-prompt-length 256 --min-tokens 1024 --max-tokens 1024
```

**结果：longalpaca，300 并发，2000 个请求，输入 256+，输出 50-150**

```
Benchmarking summary:
+-----------------------------------+-------------------------------------------------------+
| Key                               | Value                                                 |
+===================================+=======================================================+
| Time taken for tests (s)          | 1908.7585                                             |
+-----------------------------------+-------------------------------------------------------+
| Number of concurrency             | 300                                                   |
+-----------------------------------+-------------------------------------------------------+
| Total requests                    | 2000                                                  |
+-----------------------------------+-------------------------------------------------------+
| Succeed requests                  | 2000                                                  |
+-----------------------------------+-------------------------------------------------------+
| Failed requests                   | 0                                                     |
+-----------------------------------+-------------------------------------------------------+
| Output token throughput (tok/s)   | 157.1702                                              |
+-----------------------------------+-------------------------------------------------------+
| Total token throughput (tok/s)    | 8428.545                                              |
+-----------------------------------+-------------------------------------------------------+
| Average time to first token (s)   | 192.1444                                              |
+-----------------------------------+-------------------------------------------------------+
| Average input tokens per request  | 7894.0285                                             |
+-----------------------------------+-------------------------------------------------------+
| Average output tokens per request | 150.0                                                 |
+-----------------------------------+-------------------------------------------------------+
```

<details>
<summary>百分位结果（点击展开）</summary>

```
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
| Percentile | TTFT (s) | ITL (s) | TPOT (s) | Latency (s) | Input tokens | Output tokens | Output throughput(tok/s) | Total throughput(tok/s) |
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
|    10%     | 125.2711 | 0.0611  |  0.1415  |  239.5102   |     6220     |      150      |          0.435           |         22.6209         |
|    25%     | 147.5032 | 0.0666  |  0.2565  |  240.2333   |     6661     |      150      |          0.5193          |         26.9221         |
|    50%     | 185.1756 | 0.0709  |  0.4476  |  240.7587   |     7195     |      150      |          0.623           |         29.8891         |
|    66%     | 208.934  | 0.0726  |  0.5645  |  241.9315   |     7583     |      150      |          0.6243          |         31.8673         |
|    75%     | 221.5459 | 0.0737  |  0.6394  |  288.8619   |     7854     |      150      |          0.6244          |         33.3623         |
|    80%     | 229.0159 | 0.0744  |  0.6823  |  321.1012   |     8040     |      150      |          0.6255          |         34.6574         |
|    90%     | 298.5819 | 0.0787  |  0.7653  |  344.8243   |    12765     |      150      |          0.6263          |         48.7416         |
|    95%     | 346.7225 | 0.0828  |  0.8836  |  434.1349   |    14279     |      150      |          1.2317          |         57.478          |
|    98%     | 380.0461 | 0.1565  |  1.158   |  474.2577   |    15300     |      150      |          1.2319          |         64.6744         |
|    99%     | 392.8557 | 0.8745  |  1.2514  |  490.0534   |    15812     |      150      |          1.232           |         66.9624         |
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
```

</details>

**结果：longalpaca，300 并发，400 个请求，输入 512+，输出 150-500**

```
Benchmarking summary:
+-----------------------------------+-------------------------------------------------------+
| Key                               | Value                                                 |
+===================================+=======================================================+
| Time taken for tests (s)          | 396.5486                                              |
+-----------------------------------+-------------------------------------------------------+
| Number of concurrency             | 300                                                   |
+-----------------------------------+-------------------------------------------------------+
| Total requests                    | 400                                                   |
+-----------------------------------+-------------------------------------------------------+
| Succeed requests                  | 400                                                   |
+-----------------------------------+-------------------------------------------------------+
| Failed requests                   | 0                                                     |
+-----------------------------------+-------------------------------------------------------+
| Output token throughput (tok/s)   | 504.1274                                              |
+-----------------------------------+-------------------------------------------------------+
| Total token throughput (tok/s)    | 7704.4835                                             |
+-----------------------------------+-------------------------------------------------------+
| Average time to first token (s)   | 145.5601                                              |
+-----------------------------------+-------------------------------------------------------+
| Average input tokens per request  | 7138.2275                                             |
+-----------------------------------+-------------------------------------------------------+
| Average output tokens per request | 499.7775                                              |
+-----------------------------------+-------------------------------------------------------+
```

<details>
<summary>百分位结果（点击展开）</summary>

```
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
| Percentile | TTFT (s) | ITL (s) | TPOT (s) | Latency (s) | Input tokens | Output tokens | Output throughput(tok/s) | Total throughput(tok/s) |
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
|    10%     | 33.4355  | 0.0603  |  0.0831  |   142.122   |     6180     |      500      |          1.7833          |         24.8043         |
|    25%     | 77.9315  | 0.0622  |  0.1128  |  142.1716   |     6615     |      500      |          1.7837          |         27.1727         |
|    50%     | 167.9003 | 0.0656  |  0.1618  |  254.3657   |     7090     |      500      |          1.9657          |         30.6316         |
|    66%     | 191.4027 | 0.0672  |  0.1941  |  280.3073   |     7445     |      500      |          3.5165          |         44.7478         |
|    75%     | 204.3268 | 0.0699  |  0.2123  |  280.3209   |     7642     |      500      |          3.5169          |         50.4143         |
|    80%     | 211.4103 | 0.0718  |  0.2236  |  280.3322   |     7776     |      500      |          3.5177          |         52.0564         |
|    90%     | 225.9042 | 0.0734  |  0.2481  |  280.3818   |     8025     |      500      |          3.5181          |         57.0637         |
|    95%     | 241.6131 | 0.0745  |  0.2617  |  280.3932   |     8249     |      500      |          3.5183          |         58.5389         |
|    98%     | 283.4446 | 0.0763  |  0.2732  |  396.4733   |     8749     |      500      |          3.5184          |         61.139          |
|    99%     | 285.9595 | 0.0812  |  0.2758  |  396.4834   |     9038     |      500      |          3.5186          |         64.8766         |
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
```

</details>

**结果：longalpaca，300 并发，400 个请求，输入 256+，输出 1024**

```
Benchmarking summary:
+-----------------------------------+-------------------------------------------------------+
| Key                               | Value                                                 |
+===================================+=======================================================+
| Time taken for tests (s)          | 510.2013                                              |
+-----------------------------------+-------------------------------------------------------+
| Number of concurrency             | 300                                                   |
+-----------------------------------+-------------------------------------------------------+
| Total requests                    | 400                                                   |
+-----------------------------------+-------------------------------------------------------+
| Succeed requests                  | 400                                                   |
+-----------------------------------+-------------------------------------------------------+
| Failed requests                   | 0                                                     |
+-----------------------------------+-------------------------------------------------------+
| Output token throughput (tok/s)   | 802.8203                                              |
+-----------------------------------+-------------------------------------------------------+
| Total token throughput (tok/s)    | 6399.2207                                             |
+-----------------------------------+-------------------------------------------------------+
| Average time to first token (s)   | 177.9161                                              |
+-----------------------------------+-------------------------------------------------------+
| Average input tokens per request  | 7138.2275                                             |
+-----------------------------------+-------------------------------------------------------+
| Average output tokens per request | 1024.0                                                |
+-----------------------------------+-------------------------------------------------------+
```

<details>
<summary>百分位结果（点击展开）</summary>

```
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
| Percentile | TTFT (s) | ITL (s) | TPOT (s) | Latency (s) | Input tokens | Output tokens | Output throughput(tok/s) | Total throughput(tok/s) |
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
|    10%     | 37.6685  | 0.0636  |  0.0753  |  175.6955   |     6180     |     1024      |          2.9991          |         20.3847         |
|    25%     | 81.5646  | 0.0651  |  0.0895  |  175.7176   |     6615     |     1024      |          2.9999          |         22.7964         |
|    50%     | 207.0302 | 0.0667  |  0.1139  |  334.4339   |     7090     |     1024      |          3.0619          |         25.472          |
|    66%     | 230.9126 | 0.0678  |  0.1293  |  341.3319   |     7445     |     1024      |          3.0623          |         32.6671         |
|    75%     | 244.6862 | 0.0686  |  0.1375  |  341.3469   |     7642     |     1024      |          5.8275          |         43.3419         |
|    80%     | 251.8305 |  0.069  |  0.1439  |  341.4147   |     7776     |     1024      |          5.8278          |         44.8389         |
|    90%     | 266.3631 | 0.0701  |  0.155   |  341.4345   |     8025     |     1024      |          5.8283          |         48.1986         |
|    95%     | 348.8776 | 0.0712  |  0.1592  |  510.2014   |     8249     |     1024      |          5.8285          |         50.6913         |
|    98%     | 356.9199 | 0.0728  |  0.1634  |  510.2079   |     8749     |     1024      |          5.8287          |         52.4331         |
|    99%     | 359.9374 | 0.0746  |  0.2555  |  510.2104   |     9038     |     1024      |          5.8288          |         55.3024         |
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
```

</details>

### 用 EvalScope 和自定义 C3 数据集压测 DeepSeek R1

准备 JSONL 格式的 C3-dialog 数据集：

```python
python - <<'PY'
from datasets import load_dataset
import json, pathlib, tqdm, sys

# Load C3‑dialog subset
ds = load_dataset("c3", "dialog")
out = pathlib.Path("c3_evalscope.jsonl").open("w", encoding="utf-8")

def parse(item):
    """
    Yield tuples: (dialogue, question, choices, answer)
    Works for both the old and the new C3 schema.
    """
    if "documents" in item:               # New schema
        dlg = "\n".join(item["documents"])
        qs  = item["questions"]
        for q, ch, ans in zip(qs["question"], qs["choice"], qs["answer"]):
            yield dlg, q, ch, ans
    else:                                 # Old schema
        dlg = "\n".join(item.get("dialogue", item["context"]))
        ch  = item.get("choices", item["options"])
        ans = ch[item.get("label", 0)]
        yield dlg, item["question"], ch, ans

for split in ("train", "validation", "test"):
    for item in tqdm.tqdm(ds[split], desc=split):
        for dlg, q, ch, ans in parse(item):
            prompt = (
                f"以下是一段中文对话，请从给定选项中选出正确答案。\n\n{dlg}\n\n"
                f"问题：{q}\n选项：{' / '.join(ch)}\n请直接输出正确选项文本，不要解释。"
            )
            json.dump({"prompt": prompt, "answer": ans}, out, ensure_ascii=False)
            out.write("\n")

out.close()
print("✅ Lines written:", sum(1 for _ in open("c3_evalscope.jsonl")))
PY
```

```
train: 100%|█████████████████████████████████████████████████████████| 4885/4885 [00:00<00:00, 13936.95it/s]
validation: 100%|████████████████████████████████████████████████████| 1628/1628 [00:00<00:00, 14640.62it/s]
test: 100%|██████████████████████████████████████████████████████████| 1627/1627 [00:00<00:00, 14258.74it/s]
✅ Lines written: 9571
```

使用自定义数据集的压测命令：

```bash
# Instruction-S1-low 256→50
evalscope perf --url http://<vm-public-ip>:30000/v1/chat/completions --model deepseek-ai/DeepSeek-R1 --api openai --stream --parallel 300 --number 1000 --dataset custom --dataset-path ./c3_evalscope.jsonl --min-prompt-length 256 --min-tokens 50 --max-tokens 150

# Instruction-S1-high 512→150
evalscope perf --url http://<vm-public-ip>:30000/v1/chat/completions --model deepseek-ai/DeepSeek-R1 --api openai --stream --parallel 300 --number 1000 --dataset custom --dataset-path ./c3_evalscope.jsonl --min-prompt-length 512 --min-tokens 50 --max-tokens 150

# MultiStep-S2-low 512→150-500
evalscope perf --url http://<vm-public-ip>:30000/v1/chat/completions --model deepseek-ai/DeepSeek-R1 --api openai --stream --parallel 300 --number 1000 --dataset custom --dataset-path ./c3_evalscope.jsonl --min-prompt-length 512 --min-tokens 150 --max-tokens 500

# MultiStep-S2-high 1024→150-500
evalscope perf --url http://<vm-public-ip>:30000/v1/chat/completions --model deepseek-ai/DeepSeek-R1 --api openai --stream --parallel 300 --number 1000 --dataset custom --dataset-path ./c3_evalscope.jsonl --min-prompt-length 1024 --min-tokens 150 --max-tokens 500

# Reasoning-S3-low 256→1024
evalscope perf --url http://<vm-public-ip>:30000/v1/chat/completions --model deepseek-ai/DeepSeek-R1 --api openai --stream --parallel 300 --number 1000 --dataset custom --dataset-path ./c3_evalscope.jsonl --min-prompt-length 256 --min-tokens 1024 --max-tokens 1024

# Reasoning-S3-high 512→1024
evalscope perf --url http://<vm-public-ip>:30000/v1/chat/completions --model deepseek-ai/DeepSeek-R1 --api openai --stream --parallel 300 --number 1000 --dataset custom --dataset-path ./c3_evalscope.jsonl --min-prompt-length 512 --min-tokens 1024 --max-tokens 1024
```

原始测试输出（`results1.txt`）没有收录在本仓库中。

---

## 第 3 部分：在 MI300X 上运行 Qwen3-235B-A22B

Qwen3-235B-A22B 是 Qwen3 家族的旗舰 MoE 模型：

- 235B 总参数 / 22B 激活参数（Top-2 gating）
- 原生上下文长度为 32,768 个 token，用 YaRN 可以扩展到 131,072
- 支持“思考模式 / 非思考模式”
  - 开启思考模式时，模型会先输出 `<think> … </think>` 块，再给出最终答案

| 维度 | vLLM | SGLang |
| --------------------- | --------------------------------------------------- | ---------------------------- |
| OpenAI 兼容 API | 是（`/v1/chat/completions`） | 是（`/v1/chat/completions`） |
| 推理解析器 | `--enable-reasoning --reasoning-parser deepseek_r1` | `--reasoning-parser qwen3` |

### 用 vLLM 部署 Qwen3-235B-A22B

```bash
docker run -d --name qwen3_A \
  --device=/dev/kfd --device=/dev/dri --privileged \
  --security-opt seccomp=unconfined --cap-add SYS_PTRACE \
  -p 8000:8000 \
  -v /mnt/resource_nvme:/mnt/resource_nvme \
  -e HF_HOME=/mnt/resource_nvme/hf_cache \
  -e HSA_NO_SCRATCH_RECLAIM=1 \
  -e VLLM_USE_TRITON_FLASH_ATTN=0 \
  -e VLLM_USE_V1=0 \
  rocm/vllm-dev:nightly_main_20250423 \
  vllm serve Qwen/Qwen3-235B-A22B \
    --dtype float16 \
    --tensor-parallel-size 8 \
    --swap-space 16 \
    --max-model-len 8192 \
    --max-num-batched-tokens 65536 \
    --gpu-memory-utilization 0.95 \
    --num-scheduler-steps 10 \
    --disable-log-requests
```

### 推理 / 思考模式测试

用 `curl` 发送一道复杂的数学/概率/数论题，并开启思考模式来测试：

```bash
curl -s -w '\nTIME_NAMELOOKUP:%{time_namelookup}\nTIME_CONNECT:%{time_connect}\nTIME_STARTTRANSFER:%{time_starttransfer}\nTIME_TOTAL:%{time_total}\n' \
  http://<vm-public-ip>:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
        "model": "Qwen/Qwen3-235B-A22B",
        "enable_thinking": true,
        "messages": [
          {
            "role": "system",
            "content": "You are a bilingual (Chinese + English) mathematical reasoning assistant. Explain every step and finish with a bilingual conclusion."
          },
          {
            "role": "user",
            "content": "【复杂概率 + 数论综合题 / Advanced Mixed‑Probability & Number‑Theory Problem】\\n\\n袋子 A 内有 4 个红球、4 个蓝球与 2 个绿球 (total 10)。袋子 B 内有 6 个红球、3 个蓝球与 1 个绿球 (total 10)。\\nStep 1：先从袋子 A 随机取出 2 个球并放入袋子 B；\\nStep 2：再从现在的袋子 B (此时共 12 球) 随机取出 3 个球，不放回。\\n\\nQ1 求 Step 2 抽到"恰好 2 个蓝球且 1 个红球"的概率。\\nQ2 若把 Step 2 的 3 个球颜色按 (R=2, B=1) 记作三位数 RRL —— 用颜色编号 (R=1, B=2, G=3) 组成十进制数 —— 问该数能否被 3 整除？请说明理由，并给出一般判别法。\\n\\n要求：① 全程中英双语逐步推理；② 用组合数或条件概率公式写出每一步；③ 最后分别用中英文各 1 句话总结。"
          }
        ],
        "max_tokens": 8192,
        "temperature": 0.6,
        "top_p": 0.95,
        "top_k": 20,
        "stream": false
      }'
```

模型经过较长的推理，给出了正确结果。答案正确：Q1 的概率 = 1/6；Q2 不能被 3 整除（各位数字之和 = 4）。

curl 统计的性能耗时：

```
TIME_STARTTRANSFER: 150.380720
TIME_TOTAL: 150.380917
```

推理过程中的服务端指标：

```
Avg prompt throughput: 0.0 tokens/s, Avg generation throughput: 43.2 tokens/s, Running: 1 reqs
```

<details>
<summary>完整响应 JSON（点击展开）</summary>

响应中包含详细的 `reasoning_content`，展示逐步的数学推导；最终的 `content` 给出中英双语答案：

- Q1：概率 = 1/6（用全概率公式，对 6 种转移情况分别计算）
- Q2：各位数字之和（1+1+2=4）不能被 3 整除，所以这个数不能被 3 整除
- 一般规律：一个数能被 3 整除，当且仅当它的各位数字之和能被 3 整除

用量（usage）：prompt_tokens=339，completion_tokens=6675，total_tokens=7014

</details>

### 用 EvalScope 压测 Qwen3-235B-A22B

用 EvalScope 的 random 数据集做压测：

```bash
evalscope perf --url http://<vm-public-ip>:8000/v1/chat/completions \
  --model Qwen/Qwen3-235B-A22B --api openai --stream \
  --parallel 256 --number 1024 \
  --dataset random \
  --tokenizer-path Qwen/Qwen3-235B-A22B \
  --min-prompt-length 64 --max-prompt-length 64 \
  --min-tokens 64 --max-tokens 128
```

结果：

```
Benchmarking summary:
+-----------------------------------+-----------------------------------------------------------+
| Key                               | Value                                                     |
+===================================+===========================================================+
| Time taken for tests (s)          | 36.7434                                                   |
+-----------------------------------+-----------------------------------------------------------+
| Number of concurrency             | 256                                                       |
+-----------------------------------+-----------------------------------------------------------+
| Total requests                    | 1024                                                      |
+-----------------------------------+-----------------------------------------------------------+
| Succeed requests                  | 1024                                                      |
+-----------------------------------+-----------------------------------------------------------+
| Failed requests                   | 0                                                         |
+-----------------------------------+-----------------------------------------------------------+
| Output token throughput (tok/s)   | 3554.4601                                                 |
+-----------------------------------+-----------------------------------------------------------+
| Total token throughput (tok/s)    | 5428.2653                                                 |
+-----------------------------------+-----------------------------------------------------------+
| Request throughput (req/s)        | 27.8689                                                   |
+-----------------------------------+-----------------------------------------------------------+
| Average latency (s)               | 9.1115                                                    |
+-----------------------------------+-----------------------------------------------------------+
| Average time to first token (s)   | 1.4027                                                    |
+-----------------------------------+-----------------------------------------------------------+
| Average time per output token (s) | 0.0604                                                    |
+-----------------------------------+-----------------------------------------------------------+
| Average input tokens per request  | 67.2363                                                   |
+-----------------------------------+-----------------------------------------------------------+
| Average output tokens per request | 127.542                                                   |
+-----------------------------------+-----------------------------------------------------------+
```

<details>
<summary>百分位结果（点击展开）</summary>

```
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
| Percentile | TTFT (s) | ITL (s) | TPOT (s) | Latency (s) | Input tokens | Output tokens | Output throughput(tok/s) | Total throughput(tok/s) |
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
|    10%     |  0.8964  |  0.045  |  0.0554  |   8.6328    |      64      |      128      |          13.211          |         19.9599         |
|    25%     |  1.0316  |  0.05   |  0.0572  |   8.9201    |      65      |      128      |         13.2985          |         20.9292         |
|    50%     |  1.4154  | 0.0521  |  0.0604  |   9.1129    |      66      |      128      |         14.0408          |         21.3371         |
|    66%     |  1.6397  | 0.0532  |  0.0624  |   9.1501    |      67      |      128      |         14.1096          |         21.7367         |
|    75%     |  1.7551  | 0.0541  |  0.0637  |   9.2661    |      68      |      128      |         14.1733          |         22.2206         |
|    80%     |  1.8324  | 0.0551  |  0.0643  |   9.6476    |      69      |      128      |         14.7727          |         22.359          |
|    90%     |  1.9268  | 0.0685  |  0.0657  |   9.6874    |      72      |      128      |         14.8223          |         22.6624         |
|    95%     |  1.9417  | 0.0798  |  0.0677  |   9.7063    |      77      |      128      |         14.8601          |         23.0177         |
|    98%     |  2.0382  | 0.1591  |  0.0692  |   9.7183    |      83      |      128      |         14.8913          |         23.7145         |
|    99%     |  2.0397  | 0.2097  |  0.0695  |   9.7246    |      87      |      128      |         14.8994          |          24.73          |
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
```

</details>

---

## 第 4 部分：在 MI300X 上运行 Qwen 2.5 72B

### 用 vLLM 部署 Qwen 2.5 72B

#### 方案 A：使用预构建的 ROCm vLLM 镜像

```bash
docker run -d --name qwen72b_8x --device=/dev/kfd --device=/dev/dri --privileged \
  --security-opt seccomp=unconfined --cap-add SYS_PTRACE \
  -p 8000:8000 \
  -v /mnt/resource_nvme:/mnt/resource_nvme \
  -e HF_HOME=/mnt/resource_nvme/hf_cache \
  -e HSA_NO_SCRATCH_RECLAIM=1 \
  -e VLLM_USE_TRITON_FLASH_ATTN=0 \
  -e VLLM_USE_V1=0 \
  rocm/vllm-dev:nightly_main_20250423 \
  vllm serve Qwen/Qwen2.5-72B-Instruct \
    --dtype float16 \
    --tensor-parallel-size 8 \
    --swap-space 16 \
    --max-model-len 8192 \
    --max-num-batched-tokens 65536 \
    --gpu-memory-utilization 0.95 \
    --num-scheduler-steps 10 \
    --disable-log-requests
```

#### 方案 B：构建启用 V1 引擎的自定义 vLLM 镜像

Dockerfile：

```dockerfile
FROM rocm/vllm:rocm6.3.1_instinct_vllm0.8.3_20250410

# 1. Dependencies
RUN python -m pip install --upgrade pip && \
    python -m pip uninstall -y vllm && \
    python -m pip install numpy wheel ninja cmake packaging pyyaml==6.0.1

# 2. Install vLLM main from source (ROCm)
RUN export FORCE_ROCM=1 ROCM_HOME=/opt/rocm && \
    python -m pip install --no-build-isolation \
        "vllm @ git+https://github.com/vllm-project/vllm.git@main"
```

```bash
docker build -t vllm:rocm6.3.1_v1 .
```

构建输出：

```
[+] Building 823.5s (7/7) FINISHED
 => CACHED [1/3] FROM docker.io/rocm/vllm:rocm6.3.1_instinct_vllm0.8.3_20250410
 => [2/3] RUN python -m pip install --upgrade pip ...                              2.9s
 => [3/3] RUN export FORCE_ROCM=1 ROCM_HOME=/opt/rocm ...                       815.9s
 => exporting to image                                                             4.6s
 => => naming to docker.io/library/vllm:rocm6.3.1_v1
```

用 V1 引擎启动：

```bash
export VLLM_USE_V1=1

docker rm -f qwen72b_v1 2>/dev/null

docker run -d --name qwen72b_v1 --device=/dev/kfd --device=/dev/dri --privileged \
  --security-opt seccomp=unconfined --cap-add SYS_PTRACE \
  -p 8080:8080 \
  -v /mnt/resource_nvme:/mnt/resource_nvme \
  -e HF_HOME=/mnt/resource_nvme/hf_cache \
  -e HSA_NO_SCRATCH_RECLAIM=1 \
  -e VLLM_USE_V1=1 \
  -e FLASH_ATTENTION_FORCE_TRITON=1 \
  vllm:rocm6.3.1_v1 \
  bash -lc "python -m vllm.entrypoints.openai.api_server \
      --model Qwen/Qwen2.5-72B-Instruct \
      --dtype bfloat16 \
      --tensor-parallel-size 8 \
      --gpu-memory-utilization 0.7 \
      --port 8080 --host 0.0.0.0 \
      --trust-remote-code"
```

确认 V1 引擎已启用：

```bash
docker logs -f qwen72b_v1 | grep "V1 LLM engine"
# Initializing a V1 LLM engine (flash‑attn‑rocm)
```

### Qwen 2.5 72B 自定义基准测试脚本

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Qwen‑2.5‑72B‑Instruct benchmark (专用数据集版本)
数据文件: external_dialogue_comprehension_Qwen2.5-72B-Instruct.json
"""

import argparse, asyncio, aiohttp, json, random, statistics, time
from pathlib import Path
from collections import defaultdict
from transformers import AutoTokenizer

MODEL_ID = "Qwen/Qwen2.5-72B-Instruct"
SCENARIOS = {
    "focused":   ((256, 512),  ( 50, 150)),
    "analysis":  ((512, 1024), (150, 500)),
    "reasoning": ((256, 512),  (1024, 1024)),
}
DEFAULT_URL, DEFAULT_CONCURRENCY = "http://localhost:8080/v1/chat/completions", 300
TOKENIZER = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True)

# -------- load buckets (dict structure) --------
def load_buckets(path: Path):
    obj = json.loads(path.read_text())
    buckets = defaultdict(list)
    for meta in obj.values():                           # key = "0","1",...
        prompt = "".join(seg["prompt"] for seg in meta["origin_prompt"])
        ptok   = len(TOKENIZER.encode(prompt, add_special_tokens=False))
        for name, (rng, _) in SCENARIOS.items():
            if rng[0] <= ptok <= rng[1]:
                buckets[name].append(prompt)
                break
    return buckets

# -------- metrics --------
class Metrics:
    def __init__(self):
        self.ttft, self.tok, self.samples, self.fail = [], 0, [], 0
    async def ok(self, ttft, ctok, pr, rep):
        self.ttft.append(ttft); self.tok += ctok
        if len(self.samples) < 3:
            self.samples.append((pr, rep))
        else:
            i = random.randint(0, len(self.ttft))
            if i < 3: self.samples[i] = (pr, rep)

# -------- single request --------
async def call_one(sess, url, prompt, cmax, m: Metrics):
    payload = {
        "model": MODEL_ID,
        "stream": True,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": cmax,
        "temperature": 0.0
    }
    st = time.perf_counter(); first=None; ct=0; rep=[]
    try:
        async with sess.post(url, json=payload, timeout=900) as resp:
            async for line in resp.content:
                if not line.startswith(b"data:"): continue
                data = line[5:].strip()
                if data == b"[DONE]":
                    if first:
                        await m.ok((first-st)*1000, ct, prompt, "".join(rep))
                    return
                try:
                    j = json.loads(data)
                except json.JSONDecodeError:
                    continue
                if "choices" not in j:
                    continue
                ch = j["choices"][0]
                delta = ch.get("delta", {})
                if delta.get("content"):
                    if first is None: first = time.perf_counter()
                    ct += 1; rep.append(delta["content"])
                if ch.get("finish_reason"):
                    if first:
                        await m.ok((first-st)*1000, ct, prompt, "".join(rep))
                    return
    except Exception:
        m.fail += 1

# -------- main --------
async def main(a):
    buckets = load_buckets(Path(a.data_file))
    if a.scenario == "reasoning" and not buckets["reasoning"]:
        buckets["reasoning"] = buckets["focused"][:]

    pool = buckets[a.scenario]
    assert pool, "No prompt in this bucket"
    prompts = random.choices(pool, k=a.concurrency)
    cmax = SCENARIOS[a.scenario][1][1]

    m = Metrics()
    connector = aiohttp.TCPConnector(limit=a.concurrency)
    t0 = time.perf_counter()
    async with aiohttp.ClientSession(connector=connector) as s:
        await asyncio.gather(*(call_one(s, a.url, p, cmax, m) for p in prompts))
    wall = time.perf_counter() - t0
    n = len(m.ttft)
    if n == 0:
        print("all requests failed"); return

    pct = lambda arr, p: (statistics.quantiles(arr, n=100)[p-1]
                          if len(arr) >= 2 else float("nan"))
    print("\n===== Qwen 72B =====")
    print(f"Scenario : {a.scenario} | Completed : {n} | Failed : {m.fail}")
    print(f"TTFT ms  : avg={sum(m.ttft)/n:.1f} | "
          f"p50={pct(m.ttft,50):.1f} | p90={pct(m.ttft,90):.1f} | "
          f"p99={pct(m.ttft,99):.1f}")
    print(f"Tok/s    : {m.tok / wall:.1f}")
    print("--- Samples ---")
    for i, (pr, rep) in enumerate(m.samples, 1):
        print(f"[{i}] {pr[:80]} ... -> {rep[:120]} ...")

# -------- CLI --------
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data_file",
        default="external_dialogue_comprehension_Qwen2.5-72B-Instruct.json")
    ap.add_argument("--scenario", choices=SCENARIOS, required=True)
    ap.add_argument("--concurrency", type=int, default=DEFAULT_CONCURRENCY)
    ap.add_argument("--url", default=DEFAULT_URL)
    asyncio.run(main(ap.parse_args()))
```

### Qwen 2.5 72B 基准测试结果

运行基准测试：

```bash
python3 qwen_benchmark_8080.py --scenario focused   --concurrency 300
python3 qwen_benchmark_8080.py --scenario analysis  --concurrency 300
python3 qwen_benchmark_8080.py --scenario reasoning --concurrency 300
```

**Focused 场景结果（多轮运行）：**

| 轮次 | 并发数 | 完成请求数 | TTFT 平均值（ms） | TTFT p50（ms） | Tok/s |
|-----|-------------|-----------|---------------|---------------|--------|
| 1   | 300         | 300       | 11102.9       | 9924.8        | 134.5  |
| 2   | 300         | 300       | 9841.3        | 9659.1        | 166.4  |
| 3   | 300         | 300       | 8048.3        | 6514.9        | 168.9  |
| 4   | 100         | 100       | 4126.4        | 3904.1        | 141.7  |
| 5   | 100         | 100       | 6237.1        | 6128.0        | 100.8  |
| 6   | 50          | 50        | 5175.7        | 5127.1        | 63.9   |
| 7   | 5           | 5         | 2161.0        | 2161.0        | 16.9   |
| 8   | 1           | 1         | 2086.7        | -             | 2.8    |

**Analysis 场景结果（多轮运行）：**

| 轮次 | 并发数 | 完成请求数 | TTFT 平均值（ms） | TTFT p50（ms） | Tok/s |
|-----|-------------|-----------|---------------|---------------|--------|
| 1   | 300         | 300       | 15427.6       | 15263.0       | 92.2   |
| 2   | 300         | 300       | 9942.5        | 8526.9        | 130.1  |
| 3   | 300         | 300       | 10097.7       | 7943.7        | 136.4  |
| 4   | 100         | 100       | 5740.0        | 5220.6        | 104.5  |
| 5   | 100         | 100       | 3722.3        | 3228.6        | 155.8  |
| 6   | 50          | 50        | 3896.4        | 3581.1        | 78.6   |
| 7   | 10          | 10        | 2531.9        | 2531.8        | 25.6   |

**Reasoning 场景结果（多轮运行）：**

| 轮次 | 并发数 | 完成请求数 | TTFT 平均值（ms） | TTFT p50（ms） | Tok/s |
|-----|-------------|-----------|---------------|---------------|--------|
| 1   | 300         | 300       | 5768.2        | 4531.0        | 253.7  |
| 2   | 300         | 300       | 8075.8        | 6537.7        | 168.7  |
| 3   | 300         | 300       | 5981.3        | 5004.6        | 198.1  |

### 用 EvalScope 和默认数据集压测 Qwen 2.5 72B

```bash
evalscope perf --url http://localhost:8080/v1/chat/completions --model "Qwen/Qwen2.5-72B-Instruct" --api openai --stream --parallel 300 --number 2000 --dataset "longalpaca" --min-prompt-length 256 --min-tokens 50 --max-tokens 150
evalscope perf --url http://localhost:8080/v1/chat/completions --model "Qwen/Qwen2.5-72B-Instruct" --api openai --stream --parallel 300 --number 2000 --dataset "longalpaca" --min-prompt-length 512 --min-tokens 150 --max-tokens 500
evalscope perf --url http://localhost:8080/v1/chat/completions --model "Qwen/Qwen2.5-72B-Instruct" --api openai --stream --parallel 300 --number 2000 --dataset longalpaca --min-prompt-length 256 --min-tokens 1024 --max-tokens 1024
```

**结果：longalpaca，300 并发，2000 个请求，输入 256+，输出 50-150**

```
Benchmarking summary:
+-----------------------------------+----------------------------------------------------------------+
| Key                               | Value                                                          |
+===================================+================================================================+
| Time taken for tests (s)          | 1810.7969                                                      |
+-----------------------------------+----------------------------------------------------------------+
| Number of concurrency             | 300                                                            |
+-----------------------------------+----------------------------------------------------------------+
| Total requests                    | 2000                                                           |
+-----------------------------------+----------------------------------------------------------------+
| Succeed requests                  | 2000                                                           |
+-----------------------------------+----------------------------------------------------------------+
| Failed requests                   | 0                                                              |
+-----------------------------------+----------------------------------------------------------------+
| Output token throughput (tok/s)   | 165.2129                                                       |
+-----------------------------------+----------------------------------------------------------------+
| Total token throughput (tok/s)    | 9190.5007                                                      |
+-----------------------------------+----------------------------------------------------------------+
| Average time to first token (s)   | 128.1664                                                       |
+-----------------------------------+----------------------------------------------------------------+
| Average input tokens per request  | 8171.4815                                                      |
+-----------------------------------+----------------------------------------------------------------+
| Average output tokens per request | 149.5835                                                       |
+-----------------------------------+----------------------------------------------------------------+
```

<details>
<summary>百分位结果（点击展开）</summary>

```
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
| Percentile | TTFT (s) | ITL (s) | TPOT (s) | Latency (s) | Input tokens | Output tokens | Output throughput(tok/s) | Total throughput(tok/s) |
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
|    10%     | 50.0377  | 0.0829  |  0.3512  |  200.6691   |     6429     |      150      |          0.3611          |         17.9766         |
|    25%     | 74.7061  | 0.0847  |  0.5382  |  209.3805   |     6885     |      150      |          0.4958          |         29.1994         |
|    50%     | 123.0922 | 0.0871  |  0.8697  |   220.316   |     7435     |      150      |          0.6808          |         34.1403         |
|    66%     | 152.6436 | 0.0888  |  1.0786  |   228.496   |     7838     |      150      |          0.6983          |         36.5236         |
|    75%     | 170.2323 | 0.0907  |  1.2006  |   302.52    |     8121     |      150      |          0.7164          |         38.1459         |
|    80%     | 181.5637 | 0.1029  |  1.258   |  302.6109   |     8346     |      150      |          0.7295          |         39.3196         |
|    90%     |  223.22  | 0.5089  |  1.4175  |  415.0705   |    13155     |      150      |          0.7475          |         44.2413         |
|    95%     | 234.9383 |  2.125  |  1.6208  |  448.3035   |    14847     |      150      |          0.7476          |         54.0722         |
|    98%     | 265.0679 |  2.21   |  1.8875  |   530.326   |    15954     |      150      |          0.7478          |         64.6721         |
|    99%     | 301.6214 | 3.0639  |  1.9901  |  530.6473   |    16321     |      150      |          0.7478          |         67.3814         |
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
```

</details>

**结果：longalpaca，300 并发，1000 个请求，输入 512+，输出 150-500**

```
Benchmarking summary:
+-----------------------------------+----------------------------------------------------------------+
| Key                               | Value                                                          |
+===================================+================================================================+
| Time taken for tests (s)          | 1575.5161                                                      |
+-----------------------------------+----------------------------------------------------------------+
| Total requests                    | 1000                                                           |
+-----------------------------------+----------------------------------------------------------------+
| Succeed requests                  | 1000                                                           |
+-----------------------------------+----------------------------------------------------------------+
| Failed requests                   | 0                                                              |
+-----------------------------------+----------------------------------------------------------------+
| Output token throughput (tok/s)   | 258.3611                                                       |
+-----------------------------------+----------------------------------------------------------------+
| Total token throughput (tok/s)    | 4937.1365                                                      |
+-----------------------------------+----------------------------------------------------------------+
| Average time to first token (s)   | 96.5871                                                        |
+-----------------------------------+----------------------------------------------------------------+
| Average input tokens per request  | 7371.486                                                       |
+-----------------------------------+----------------------------------------------------------------+
| Average output tokens per request | 407.052                                                        |
+-----------------------------------+----------------------------------------------------------------+
```

<details>
<summary>百分位结果（点击展开）</summary>

```
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
| Percentile | TTFT (s) | ITL (s) | TPOT (s) | Latency (s) | Input tokens | Output tokens | Output throughput(tok/s) | Total throughput(tok/s) |
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
|    10%     | 52.4965  | 0.0783  |   0.42   |  250.2315   |     6397     |      299      |          0.6767          |         11.6492         |
|    25%     | 78.0104  | 0.0859  |  0.7675  |  361.4854   |     6810     |      349      |          0.7509          |         13.5258         |
|    50%     | 87.7938  | 0.0905  |  0.9939  |  478.3213   |     7318     |      407      |          0.8811          |         16.3032         |
|    66%     | 93.5391  | 0.5942  |  1.0807  |  549.0423   |     7646     |      475      |          0.9031          |         18.908          |
|    75%     | 100.222  | 2.0894  |  1.118   |  556.7161   |     7868     |      500      |          0.9787          |         21.5699         |
|    80%     | 108.6323 | 2.1255  |  1.1366  |  587.2937   |     7995     |      500      |          1.0402          |         23.3121         |
|    90%     | 154.3641 |  2.195  |  1.1954  |  655.2437   |     8311     |      500      |          1.4314          |         30.8714         |
|    95%     | 184.9905 | 3.3221  |  1.2291  |   700.129   |     8586     |      500      |          2.0466          |         41.3329         |
|    98%     | 268.8557 | 3.8601  |  1.348   |  747.0711   |     9180     |      500      |          2.7861          |         51.4136         |
|    99%     | 295.0391 | 4.1128  |  1.4306  |   838.265   |     9631     |      500      |          3.3498          |         56.2532         |
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
```

</details>

**结果：longalpaca，300 并发，2000 个请求，输入 256+，输出 1024**

```
Benchmarking summary:
+-----------------------------------+----------------------------------------------------------------+
| Key                               | Value                                                          |
+===================================+================================================================+
| Time taken for tests (s)          | 2191.3567                                                      |
+-----------------------------------+----------------------------------------------------------------+
| Total requests                    | 2000                                                           |
+-----------------------------------+----------------------------------------------------------------+
| Succeed requests                  | 2000                                                           |
+-----------------------------------+----------------------------------------------------------------+
| Failed requests                   | 0                                                              |
+-----------------------------------+----------------------------------------------------------------+
| Output token throughput (tok/s)   | 934.5808                                                       |
+-----------------------------------+----------------------------------------------------------------+
| Total token throughput (tok/s)    | 8392.5007                                                      |
+-----------------------------------+----------------------------------------------------------------+
| Average time to first token (s)   | 128.5064                                                       |
+-----------------------------------+----------------------------------------------------------------+
| Average input tokens per request  | 8171.4815                                                      |
+-----------------------------------+----------------------------------------------------------------+
| Average output tokens per request | 1024.0                                                         |
+-----------------------------------+----------------------------------------------------------------+
```

<details>
<summary>百分位结果（点击展开）</summary>

```
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
| Percentile | TTFT (s) | ITL (s) | TPOT (s) | Latency (s) | Input tokens | Output tokens | Output throughput(tok/s) | Total throughput(tok/s) |
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
|    10%     | 41.3834  | 0.0871  |  0.1108  |  218.1732   |     6429     |     1024      |          2.2751          |         18.3404         |
|    25%     | 65.6466  | 0.0909  |  0.1343  |   221.82    |     6885     |     1024      |          2.5992          |         25.8683         |
|    50%     | 103.9827 | 0.0956  |  0.1726  |  280.8245   |     7435     |     1024      |          3.6464          |         33.5236         |
|    66%     | 132.7753 | 0.0984  |  0.1946  |  344.4832   |     7838     |     1024      |          4.6139          |         37.0172         |
|    75%     | 170.3912 | 0.1015  |  0.2084  |  393.9659   |     8121     |     1024      |          4.6164          |         38.6355         |
|    80%     | 206.7594 | 0.1038  |  0.2216  |  394.0702   |     8346     |     1024      |          4.6545          |         39.6021         |
|    90%     | 244.5239 |  0.117  |  0.261   |  450.0822   |    13155     |     1024      |          4.6935          |         41.9353         |
|    95%     | 300.2397 | 0.1237  |  0.3054  |  564.1507   |    14847     |     1024      |          4.6949          |         44.1926         |
|    98%     | 403.7368 | 0.1278  |  0.3406  |  738.5439   |    15954     |     1024      |          4.6959          |         46.9588         |
|    99%     | 431.8423 | 0.2345  |  0.3603  |  738.5612   |    16321     |     1024      |          4.6963          |         50.2519         |
+------------+----------+---------+----------+-------------+--------------+---------------+--------------------------+-------------------------+
```

</details>

### 用 EvalScope 和自定义 C3 数据集压测 Qwen 2.5 72B

```bash
# Instruction-S1-low 256→50
evalscope perf --url http://<vm-public-ip>:8000/v1/chat/completions --model Qwen/Qwen2.5-72B-Instruct --api openai --stream --parallel 300 --number 1000 --dataset custom --dataset-path ./c3_evalscope.jsonl --min-prompt-length 256 --min-tokens 50 --max-tokens 150

# Instruction-S1-high 512→150
evalscope perf --url http://<vm-public-ip>:8000/v1/chat/completions --model Qwen/Qwen2.5-72B-Instruct --api openai --stream --parallel 300 --number 1000 --dataset custom --dataset-path ./c3_evalscope.jsonl --min-prompt-length 512 --min-tokens 50 --max-tokens 150

# MultiStep-S2-low 512→150-500
evalscope perf --url http://<vm-public-ip>:8000/v1/chat/completions --model Qwen/Qwen2.5-72B-Instruct --api openai --stream --parallel 300 --number 1000 --dataset custom --dataset-path ./c3_evalscope.jsonl --min-prompt-length 512 --min-tokens 150 --max-tokens 500

# MultiStep-S2-high 1024→150-500
evalscope perf --url http://<vm-public-ip>:8000/v1/chat/completions --model Qwen/Qwen2.5-72B-Instruct --api openai --stream --parallel 300 --number 1000 --dataset custom --dataset-path ./c3_evalscope.jsonl --min-prompt-length 1024 --min-tokens 150 --max-tokens 500

# Reasoning-S3-low 256→1024
evalscope perf --url http://<vm-public-ip>:8080/v1/chat/completions --model Qwen/Qwen2.5-72B-Instruct --api openai --stream --parallel 300 --number 1000 --dataset custom --dataset-path ./c3_evalscope.jsonl --min-prompt-length 256 --min-tokens 1024 --max-tokens 1024

# Reasoning-S3-high 512→1024
evalscope perf --url http://<vm-public-ip>:8000/v1/chat/completions --model Qwen/Qwen2.5-72B-Instruct --api openai --stream --parallel 300 --number 1000 --dataset custom --dataset-path ./c3_evalscope.jsonl --min-prompt-length 512 --min-tokens 1024 --max-tokens 1024
```

原始测试输出（`results2.txt`）没有收录在本仓库中。

---

## 第 5 部分：在 MI300X 上运行 Qwen 2.5 VL 7B（分步操作）

本节给出在 AMD MI300X 上用 vLLM（ROCm 版）部署和测试 Qwen2.5-VL-7B-Instruct 的完整分步指南。

参考：https://github.com/vllm-project/vllm/blob/main/vllm/model_executor/models/qwen2_5_vl.py

### 1. 拉取 vLLM ROCm 镜像

```bash
docker pull rocm/vllm-dev:main
```

镜像大小约 6 GB。验证：

```bash
docker images | grep vllm-dev
# rocm/vllm-dev   main   9a9582e6...   6.2GB
```

### 2. 创建宿主机共享目录

```bash
mkdir -p $HOME/dockerx/{models,data}
```

### 3. 运行容器

```bash
docker run -it --network host \
  --device=/dev/kfd --device=/dev/dri \
  --ipc=host --shm-size 16G --group-add video \
  --cap-add SYS_PTRACE --security-opt seccomp=unconfined \
  -v $HOME/dockerx:/dockerx \
  rocm/vllm-dev:main
```

如果看到 `docker: unknown server OS:`，多半是你在容器里运行了 docker——先 `exit` 回到宿主机。

### 4. 验证 vLLM 和模型插件

```python
python - <<'PY'
import vllm, importlib.util
print("vLLM:", vllm.__version__)
print("Qwen2.5-VL module:",
      bool(importlib.util.find_spec("vllm.model_executor.models.qwen2_5_vl")))
PY
```

预期输出：

```
vLLM: 0.7.4.dev388...
Qwen2.5-VL module: True
```

如果模块检查结果为 False：

```bash
pip install --no-cache-dir --upgrade 'vllm[rocm]' flash-attn-rocm xformers
```

### 5. 下载 Qwen2.5-VL-7B-Instruct 权重

```bash
export HUGGING_FACE_HUB_TOKEN=hf_xxx          # Replace with your token
cd /dockerx/models
huggingface-cli download Qwen/Qwen2.5-VL-7B-Instruct \
    --local-dir Qwen2_5-VL-7B
```

下载量约 20 GB；目录里会有 5 个 `model-0000*-of-00005.safetensors` 文件。

### 6. 纯文本延迟基准测试

```bash
python /app/vllm/benchmarks/benchmark_latency.py \
  --model /dockerx/models/Qwen2_5-VL-7B \
  --input-len 1024 --output-len 1024 \
  --batch-size 1 --num-iters 5 --num-iters-warmup 2 \
  --dtype float16 --max_model_len 4096
```

结果：

```
Avg latency: 6.52 seconds
p50 6.52 | p90 6.53 | p99 6.53
```

profiling 期间的服务端指标：

```
Avg prompt throughput: 204.8 tokens/s, Avg generation throughput: 156.6 tokens/s
```

注意：这个基准测试只用了 1 个 GPU（单卡推理，TP=1，world_size=1）。191 GiB 的总显存对应的是单张 MI300X 卡。多 GPU 测试这样运行：

```bash
export HIP_VISIBLE_DEVICES=0,1,2,3
python ... --tensor-parallel-size 4
```

### 7. 多模态推理演示

准备图片：

```bash
apt-get update
apt-get install -y wget
mkdir -p /dockerx/data
wget -O /dockerx/data/test.jpg \
  https://raw.githubusercontent.com/pytorch/hub/master/images/dog.jpg
```

创建脚本 `/dockerx/data/qwen_vl_demo.py`：

```python
from vllm import LLM, SamplingParams
from transformers import Qwen2_5_VLProcessor
from PIL import Image

MODEL = "/dockerx/models/Qwen2_5-VL-7B"
IMG   = "/dockerx/data/test.jpg"

llm  = LLM(model=MODEL, dtype="float16")
proc = Qwen2_5_VLProcessor.from_pretrained(MODEL, trust_remote_code=True)

batch = proc(text="请描述这张图片。", images=Image.open(IMG), return_tensors="pt")

out = llm.generate(
    input_ids       = batch["input_ids"],
    sampling_params = SamplingParams(max_tokens=64, temperature=0.2),
    pixel_values    = batch["pixel_values"],
    image_grid_thw  = batch["image_grid_thw"]
)
print(out[0].outputs[0].text)
```

运行：

```bash
python /dockerx/data/qwen_vl_demo.py
```

预期输出：一段描述图片内容的中文文字。

如果出现 `RuntimeError: ... backend not supported`：

```bash
pip install --force-reinstall flash-attn-rocm==2.5.6 xformers
```

或者临时这样处理：

```bash
export VLLM_ATTEN_BACKEND=torch
```

### 8. 退出与复用

```bash
exit   # Exit container
```

复用时：用同一个镜像和挂载目录重复第 3 步即可——模型已经在 `/dockerx/models` 下。

---

## 第 6 部分：其他模型与资源

### 用 Megatron-LM 训练 Qwen2-VL

如果在 AMD GPU 上用 Megatron-LM 框架训练 Qwen2-VL，只需替换 NVIDIA 版本中的 kernel 加载函数：

- NVIDIA：https://github.com/NVIDIA/Megatron-LM/blob/4429e8ebe21fb011529d7401c370841ce530785a/megatron/legacy/fused_kernels/__init__.py#L17
- AMD：https://github.com/ROCm/Megatron-LM/blob/rocm_dev/megatron/legacy/fused_kernels/__init__.py#L18

### 在 AMD 上运行 Llama 4

参考：https://rocm.blogs.amd.com/artificial-intelligence/llama4-day-0-support/README.html#how-to-run-llama4-on-line-inference-mode-with-vllm-on-amd-instinct-gpus

务必拉取最新推荐的镜像（目前是 `rocm/vllm-dev:llama4-20250407`）。

启用 V1 也能提升性能：`VLLM_USE_V1=1`

### 在 NVads V710 v5 系列上部署 vLLM

参考：https://github.com/dasilvajm/V710-VLLM-inference

### AMD 微调

参考：https://github.com/ROCm/gpuaidev/blob/main/docs/notebooks/fine_tune/fine_tuning_lora_qwen2vl.ipynb

### AMD 性能测试报告

参考：https://github.com/ROCm/MAD/tree/develop/benchmark

### 支持 Qwen3 的 Docker 镜像

`rocm/vllm:rocm6.3.1_instinct_vllm0.8.3_20250410` 镜像支持 Qwen3，其中的 vLLM 版本比较新。

---

## 故障排查

| 错误 | 解决方法 |
| ----- | --- |
| Cannot connect to the Docker daemon | `systemctl enable --now docker`（在宿主机上运行） |
| docker: unknown server OS | 你在容器里运行了 `docker` → 先 `exit` 回到宿主机 |
| ModuleNotFoundError: qwen2_5_vl | `pip install -U 'vllm[rocm]' flash-attn-rocm` |
| 401/404 下载失败 | 设置 `HUGGING_FACE_HUB_TOKEN`，检查模型名称拼写 |
| backend not supported (flash-attn) | 重新安装 flash-attn-rocm；或者 `export VLLM_ATTEN_BACKEND=torch` |
| GPU OOM | 调低 `--batch-size` / 降低 `gpu_memory_utilization` |
| `rocm-smi` command not found | 完成 ROCm 6.3 的安装并重启 |

---

## 参考资料

- [在单台 NDv5 MI300X VM 上运行 DeepSeek R1](https://techcommunity.microsoft.com/blog/azurehighperformancecomputingblog/running-deepseek-r1-on-a-single-ndv5-mi300x-vm/4372726)
- [AMD ROCm 对 Llama 4 的 Day-0 支持](https://rocm.blogs.amd.com/artificial-intelligence/llama4-day-0-support/README.html)
- [AMD MAD 基准测试](https://github.com/ROCm/MAD/tree/develop/benchmark)
- [V710 VLLM 推理](https://github.com/dasilvajm/V710-VLLM-inference)
- [AMD：用 LoRA 微调 Qwen2-VL](https://github.com/ROCm/gpuaidev/blob/main/docs/notebooks/fine_tune/fine_tuning_lora_qwen2vl.ipynb)
- [AMD Megatron-LM 的 ROCm 分支](https://github.com/ROCm/Megatron-LM/blob/rocm_dev/)

## 并入本目录的早期材料

2026 年 12 月 7 日之前，这些目录是独立的项目。每个目录保留自己的 README 和文件；其中的日期、版本和结果都是原项目当时的记录。

- [MI300X-vs-H200-Inference-Benchmark/](MI300X-vs-H200-Inference-Benchmark/)：MI300X 与 H200 在稠密模型和 MoE 模型推理上的对比

## 并入本目录的早期内容

下面这些目录在 2026-12-07 之前是独立项目，各自保留原来的 README 和文件；其中的日期、版本和结果以原文为准。

- [`MI300X-ROCm-Host-Driver-AllReduce-Regression/`](MI300X-ROCm-Host-Driver-AllReduce-Regression/)：Azure MI300X：宿主机驱动升级后的 AllReduce 性能回归
- [`LLM-Inference-Optimization-on-Azure-GPU-VMs/`](LLM-Inference-Optimization-on-Azure-GPU-VMs/)：在 Azure GPU 虚拟机上优化大模型推理
