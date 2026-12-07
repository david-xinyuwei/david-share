# vLLM 中的 Multi‑LoRA Adapter：切换、性能，以及什么时候真正需要 Chat Template

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../../README.MD) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

## 要点速览

- vLLM 支持把多个 LoRA adapter 加载并常驻内存，通过 `LoRARequest`（离线）或 `--lora-modules`（服务端）按请求切换，切换延迟 ≈0。
- 切换 adapter **不需要** Chat Template；它的价值在于让 prompt 格式与每个 adapter 的微调数据保持一致，从而提升输出质量和可维护性。
- 执行固定领域任务的中小型 LLM 用 LoRA adapter 很省资源；需要实时检索知识的较大 LLM 更适合 RAG。

------

## 背景与问题

要用外部能力或领域知识扩展 LLM 的能力，常见做法有：

1. **微调 / LoRA adapter** — 高效，只调整一小部分参数。
2. **Function calling** — 集成工具 API。
3. **RAG（检索增强生成）** — 检索并使用最新的外部知识。

**要解决的问题：**

- 朴素做法：不同任务之间切换 LoRA → 卸载当前 adapter，加载新的 adapter → 产生数秒延迟。
- 在多任务/多用户环境中，需要让 adapter 常驻内存，按请求选择，切换延迟接近零。
- 用特定 prompt 格式微调的模型，推理时如果收到格式不匹配的 prompt，效果会下降。

------

## 方法 — 完全可复现的步骤

### 1. 安装 vLLM 和 HuggingFace Hub

```
pip install vllm huggingface_hub
```



------

### 2. 准备基座模型和 Adapter

两个示例基座模型：

- `Qwen/Qwen3-4B-Base`
- `meta-llama/Meta-Llama-3-8B`

Adapter：

- 翻译：英语→法语、英语→日语
- 特定任务：OASST 助手、xLAM 工具调用

下载 adapter：

```
huggingface-cli download kaitchup/Meta-Llama-3-8B-oasst-Adapter --local-dir ./oasst_adapter
huggingface-cli download kaitchup/Meta-Llama-3-8B-xLAM-Adapter --local-dir ./xlam_adapter
```



------

### 3. [可选] 准备 Jinja Chat Template

只有在希望 prompt 与微调时的格式完全一致时才需要。
示例：`/workspace/chat_template_translator.jinja`

```
{# Messages: list of {role, content} #}
{%- macro text_of(m) -%}
  {%- if m.content is string -%}{{ m.content | trim }}
  {%- else -%}{{ m.content | selectattr("type","equalto","text") | map(attribute="text") | join("\n") | trim }}
  {%- endif -%}
{%- endmacro -%}

{%- set sys = (messages | selectattr("role","equalto","system") | map(attribute="content") | list | first) -%}
{%- if sys %}<start>{{ sys | trim }}{% endif -%}

{%- for m in messages if m.role != "system" -%}
  {%- if m.role == "user" -%}<user>{{ text_of(m) }}
  {%- elif m.role in ["assistant","translator"] -%}<translator>{{ text_of(m) }}
  {%- endif -%}
{%- endfor -%}

{%- if add_generation_prompt %}<translator>{% endif -%}
```



------

### 4. 离线调用 Multi-LoRA

```
from vllm import LLM, SamplingParams
from vllm.lora.request import LoRARequest
from huggingface_hub import snapshot_download
import time
import torch

llm = LLM(model="Qwen/Qwen3-4B-Base", enable_lora=True, max_lora_rank=32, max_model_len=2048)

oasst_path = snapshot_download("kaitchup/Meta-Llama-3-8B-oasst-Adapter")
oasstLR = LoRARequest("oasst", 1, oasst_path)

xlam_path = snapshot_download("kaitchup/Meta-Llama-3-8B-xLAM-Adapter")
xlamLR = LoRARequest("xlam", 2, xlam_path)

fr_adapter_path = "/workspace/SFT-OPUS-en-fr/checkpoint-15469"
enja_adapter_path = "/workspace/SFT-OPUS-en-ja/checkpoint-15469"
adapter_enfr = LoRARequest("enfr", 3, fr_adapter_path)
adapter_enja = LoRARequest("enja", 4, enja_adapter_path)

try:
    with open("/workspace/chat_template_translator.jinja", "r", encoding="utf-8") as f:
        CHAT_TEMPLATE = f.read()
except FileNotFoundError:
    CHAT_TEMPLATE = None

sampling_params = SamplingParams(temperature=0.8, top_p=0.95, max_tokens=512)

def benchmark_adapter(adapter_req, prompts, use_chat_template=False):
    print(f"\nAdapter: {adapter_req.adapter_name}")
    start_t = time.monotonic()
    if use_chat_template and CHAT_TEMPLATE:
        outputs = llm.chat(prompts, sampling_params, lora_request=adapter_req, chat_template=CHAT_TEMPLATE)
    else:
        outputs = llm.generate(prompts, sampling_params, lora_request=adapter_req)
    end_t = time.monotonic()
    total_time = end_t - start_t
    total_tokens = sum(len(o.outputs[0].token_ids) for o in outputs if o.outputs and hasattr(o.outputs[0], "token_ids"))
    tokens_sec = total_tokens / total_time if total_time > 0 else 0
    ttft = None
    gpu_mem = torch.cuda.memory_allocated()/1024/1024 if torch.cuda.is_available() else None
    print(f"Tokens/sec: {tokens_sec:.2f}, TTFT: {ttft}, Time: {total_time:.3f}s, GPU Mem: {gpu_mem} MB")

benchmark_adapter(oasstLR, ["### Human: Check if the numbers 8 and 1233 are powers of two.### Assistant:"], use_chat_template=False)
benchmark_adapter(adapter_enfr, [[{"role": "system", "content": "You are a professional translator translating English to French."}, {"role": "user", "content": "I'm an English teacher."}]], use_chat_template=True)
```



------

### 5. 用多个 Adapter 提供在线服务

```
vllm serve Qwen/Qwen3-4B-Base \
  --enable-lora \
  --max-lora-rank 32 \
  --lora-modules oasst=./oasst_adapter \
                 xlam=./xlam_adapter \
                 enfr=/workspace/SFT-OPUS-en-fr/checkpoint-15469 \
                 enja=/workspace/SFT-OPUS-en-ja/checkpoint-15469
```



OpenAI 客户端查询：

```
from openai import OpenAI
client = OpenAI(api_key="EMPTY", base_url="http://localhost:8000/v1")
completion = client.chat.completions.create(
    model="enfr",
    messages=[
        {"role": "system", "content": "You are a professional translator translating English to French."},
        {"role": "user", "content": "I'm an English teacher."}
    ]
)
print(completion)
```

------

## 工程建议

- 把 `max_lora_rank` 设为所有 adapter 中最大的 rank，避免浪费显存。
- safetensors 中只保留 LoRA 的 A/B 矩阵。
- 如果多个 adapter 训练时用的 prompt 格式不同，就使用 Chat Template。
- 上生产前，监控每个 adapter 的 tokens/sec 和 TTFT。
- adapter 数量少的原型系统，可以把 prompt 格式硬编码。
- 优化服务端参数：`--gpu-memory-utilization`、`--tensor-parallel-size`、`--max-num-batched-tokens`。
- 多租户安全：把 adapter 名称和租户权限绑定。
- 可观测性：用 Prometheus/Grafana 采集 vLLM 指标。
- 灰度发布：新 adapter 先用小流量测试，再全量发布。

------

## 部署手册

**环境**：

- GPU 显存 ≥ 基座模型 + sum(adapter 增量参数)
- Python ≥3.9
- vLLM 最新版本

**步骤**：

1. 下载基座模型和 adapter。
2. 可选：保存 Chat Template 文件。
3. 用 `--lora-modules` 启动服务。
4. 查询时把 `model` 设为对应的 adapter 名称。

**QLoRA 离线示例**：

```
llm = LLM(model="Qwen/Qwen3-4B-Base", quantization="bitsandbytes", qlora_adapter_name_or_path="/path/to/qlora_adapter", enable_lora=True, max_lora_rank=32)
```



**QLoRA 服务示例**：

```
vllm serve Qwen/Qwen3-4B-Base --quantization bitsandbytes --load-format bitsandbytes --qlora-adapter-name-or-path /path/to/qlora_adapter --enable-lora --max-lora-rank 32
```



------

## 风险与故障排查

| 问题                       | 原因                            | 解决方法                               |
| -------------------------- | ------------------------------- | -------------------------------------- |
| OOM                        | 显存不足                        | 减少 adapter 数量 / 量化基座模型       |
| 输出质量差                 | prompt 格式不匹配               | 与训练格式保持一致                     |
| 用错 adapter               | model 名称不匹配                | 确保 ID 与注册时一致                   |
| 显存浪费                   | max_lora_rank 设得过高          | 设为 adapter 中最大的 rank             |
| adapter 格式不受支持       | 包含完整模块                    | 只使用 LoRA A/B 矩阵                   |
| 维度不匹配                 | adapter 与基座模型不匹配        | 基于兼容的基座版本重新导出             |

------

## 结论与后续步骤

1. 对每个 adapter 做基准测试，并填好表格。
2. 根据格式差异程度和 ROI，决定是否使用模板。
3. 部署时配好监控和回退机制。

------

## 关于 Chat Template

- Multi‑LoRA adapter 切换 **不需要** Chat Template。
- 它的作用：
  1. 确保 prompt 格式与微调数据一致。
  2. 把 adapter ID 映射到特定格式，不用重复写代码。
  3. 无需重新部署就能热更新 prompt 格式。

单个 adapter：可以减少硬编码。
多个 adapter：要让 adapter 与格式正确对应、质量保持稳定，它必不可少。

------

### Chat Template 决策树

```
             +-------------------------------+
             |  Are all adapters using the    |
             |  same prompt format structure? |
             +-----------------------+-------+
                                     |
                  YES                |              NO
       +---------------------+       |       +------------------+
       | Is the number of     |       |       | Do prompt formats |
       | adapters <= 2 ?      |       |       | differ heavily or |
       +----------+----------+       |       | are tasks highly  |
                  |                  |       | format-sensitive? |
       YES        |       NO         |       +---------+---------+
   +--------------+----+  +----------+----+            |      
   | Hardcode prompt   |  | Template optional, |    YES |    NO
   | format in code.   |  | for easier future  |  +-----+----+   
   |                   |  | maintenance.      |  | Use Chat |   
   | (No Template)     |  | (Weigh ROI)        |  | Template |   
   +-------------------+  +-------------------+  +----------+   
                                                    |     
                                               (Format diff, high
                                                maintainability gain)
```





