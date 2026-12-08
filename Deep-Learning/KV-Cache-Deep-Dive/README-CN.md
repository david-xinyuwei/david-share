# LLM 推理中的 KV Cache：显存估算公式、量化、网络卸载与 TurboQuant

[![架构](https://img.shields.io/badge/%E6%9E%B6%E6%9E%84-GQA%20%C2%B7%20MLA%20%C2%B7%20Hybrid%20%C2%B7%20Mamba-0078D4)](#目的)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-H100%20NVL%2095%20GB%20%C2%B7%20A100%2080%20GB%20%C2%B7%20RTX%204090-0078D4)](#实现效果)
[![日期](https://img.shields.io/badge/%E5%B7%A5%E4%BD%9C%E6%97%A5%E6%9C%9F-2026%E5%B9%B44%E2%80%936%E6%9C%88%20%C2%B7%2012%E6%9C%88%E5%90%88%E5%B9%B6-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-15%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

在长上下文与高并发 LLM 推理中，KV Cache 随序列长度和并发批大小线性增长，显存占用可能超过模型权重本身。本专题目录将 L0–L5 原理与生产显存估算指南（[docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md)）和 2026 年 12 月 7 日并入的三个早期章节——[KV-Cache-Quantization/](KV-Cache-Quantization/)、[Network-Attached-KV-Cache/](Network-Attached-KV-Cache/) 与 [TurboQuant-Sub4bit-KV-Cache-Quantization/](TurboQuant-Sub4bit-KV-Cache-Quantization/)——合并在一起，回答 4 个问题：

1. 在标准 GQA、压缩 MLA 和混合架构下，KV Cache 有多大？显存估算公式能否对上 vLLM 的真实运行结果？
2. 高并发批处理下，KV Cache 量化（Transformers HQQ/Quanto 与 vLLM FP8）能省下多少 GPU 显存？
3. 消费级 GPU 显存不够时，把 KV Cache 卸载到本地或网络挂载 NVMe，能带来多少并发提升与延迟代价？
4. 低于 4-bit 的 KV Cache 量化（TurboQuant）能否把 KV 显存压缩 4× 到 5.3×，同时保住长上下文检索和推理精度？

4 个问题的答案见[实现效果](#实现效果)。完整的 L0–L5 推导、FlashAttention 与 PagedAttention 对比、NVIDIA Groq 3 LPX 架构笔记以及单层激活生命周期，保存在 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md)。要运行离线测试、显存计算器或各章节 GPU 实验，按[操作步骤](#操作步骤)执行；离线测试覆盖范围见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

<img src="images/cn-full-pipeline.png" width="900" alt="端到端 LLM 推理流程图：从分词和 Embedding 查表进入 36 层 Transformer，每层独立完成 Q、K、V 线性投影并把历史 K、V 存入 HBM 中的 KV Cache（由 PagedAttention 分页管理），Attention 经 FlashAttention 在片上存储完成打分与加权求和，经 FFN 与 LM Head 预测下一个 token 后进入 Decode 循环。">

图里画的是单次推理的完整路径：从 Step 1（CPU 分词）和 Step 2（Embedding 查表）进入 36 层独立 Transformer，每层做 Step 3（线性投影得到 Q、K、V）、把历史 K 和 V 存入 HBM 中的 KV Cache（紫色标注，由 PagedAttention 分页管理）、通过 FlashAttention（蓝色标注，Score 不落地 HBM）完成打分、Softmax 与加权求和，再经多头拼接、Step 5（FFN）和 Step 6（LM Head 预测与 Decode 循环，绿色标注，每步只新算 1 组 K/V）。这是作者绘制的原创解释图。

开始之前要知道 4 点：

- **日期与版本。** 显存估算指南标注日期为 2026 年 4 月（Azure H100 实测使用 vLLM 0.19.0）。TurboQuant 的 H100 评测运行于 2026 年 5 月 31 日至 6 月 1 日，使用 vLLM 0.22.0 与 `lm-eval` v0.4.12。Transformers HQQ/Quanto 章节和网络挂载 NVMe 章节原文未记录测试日期（本仓库最早可见提交为 2026 年 6 月 15 日）。三个章节于 2026 年 12 月 7 日并入本目录，原页面和结果未做改动。
- **四部分数据的来源与边界。** 结果 1 结合了 HuggingFace `config.json` 公式计算与 Azure H100 vLLM 实测。结果 2 结合了单卡 A100 80 GB 的 Notebook 实测（[KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb](KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb) 实际以 `nbits=4` 配置 Transformers 的 `HQQ` 和 `quanto` 后端，尽管早期交叉引用将该目录简称为 FP8/INT8）与 vLLM FP8 显存计算。结果 3 引用改编自 Natalia Trifonova [Medium 原文](https://medium.com/data-science-collective/how-to-give-your-rtx-gpu-nearly-infinite-memory-for-llm-inference-de2c57af1e82)的 4× RTX 4090 示例表，目录内未附原始压测日志或 `generate_multi_turn.json` 输入文件。结果 4 结合了 2025 年 4 月 TurboQuant 论文（[arXiv:2504.19874](https://arxiv.org/abs/2504.19874)）与独立 Azure H100 评测。
- **Git LFS 数据文件。** `TurboQuant-Sub4bit-KV-Cache-Quantization/data/` 下的 19 个结果 JSON 文件通过 Git LFS 存储；未执行 `git lfs pull` 的普通克隆只会看到指针文件，但所有汇总表均完整保留在 [TurboQuant-Sub4bit-KV-Cache-Quantization/](TurboQuant-Sub4bit-KV-Cache-Quantization/) 中。
- **速度与量化局限。** KV Cache 量化以计算换显存：在 Qwen3-8B 上，TurboQuant 生成速度为 45.0 tok/s，对比 BF16 的 75.1 tok/s（约 60%）。在权重层面，对 `linear_attn` 层或 MoE Shared Expert 做 INT4 量化会拉低精度，量化后的推理模型还可能出现过度思考与输出截断（见 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) L4.3–L4.4）。

## 实现效果

按工作的先后顺序，4 个结果：

1. [四种架构的 KV Cache 估算与 vLLM 实测验证](#结果-1四种架构的-kv-cache-估算与-vllm-实测验证)：在 32K tokens、BF16、batch 1 条件下，KV Cache 从 Qwen3-30B-A3B（GQA）的 3.00 GiB 降到 GLM-4.7-Flash（MLA）的 1.65 GiB（−45%）、Qwen3.5-35B-A3B（混合注意力）的 0.625 GiB（−79%）和 Nemotron-3-Nano-30B（混合 Mamba）的 0.19 GiB（−94%）；在 Azure H100 NVL 95 GB 上运行 vLLM 0.19.0 加载 Qwen3-8B 时，公式值（144 KiB/token）与 vLLM 报告的 514,944 tokens / 70.72 GiB 缓存池误差小于 0.01%。
2. [Transformers HQQ/Quanto 与 vLLM FP8 KV Cache 量化](#结果-2transformers-hqqquanto-与-vllm-fp8-kv-cache-量化)：在 200 个并发 prompt（`max_new_tokens=1000`，`gradientai/Llama-3-8B-Instruct-Gradient-1048k`）上，生成后的 GPU 预留显存从不量化的 55.99 GB 降到 HQQ 的 29.34 GB 和 Quanto 的 18.94 GB；在 vLLM 中，FP8 KV Cache 使 Qwen3-8B 在 32K 上下文下的 KV 占用从 4.5 GiB 减半到 2.25 GiB。
3. [消费级 GPU 的网络挂载 KV Cache 卸载](#结果-3消费级-gpu-的网络挂载-kv-cache-卸载)：在改编自原文的 4× RTX 4090 示例表中，对比 1.0x 纯显存基线，本地 NVMe 卸载将吞吐提升到 ~2.0x（TTFT ~+1%，TPOT ~0%），网络 NVMe 卸载达到 2.5–4.0x（TTFT ~+2%，TPOT ~0–3%）。
4. [TurboQuant 低于 4-bit 的 KV Cache 量化](#结果-4turboquant-低于-4-bit-的-kv-cache-量化)：论文在 3.5-bit 下报告 4.57× 压缩比与 0.997 NIAH 分数；在 Azure H100 NVL 95 GB（vLLM 0.22.0，Qwen3-8B）实测中，TurboQuant 4-bit（128K 理论省 4×，4.5 GB 对比 18.0 GB）和 3-bit（5.3×，3.4 GB）在完整 MMLU（14,042 题）保持 72.82%（BF16 为 72.91%），12 组最长 29,070 tokens 的 NIAH 全部通过，3 次 GSM8K（1,319 题）均值分别为 86.3% 与 84.5%（BF16 为 88.0%），速度为 45.0 对比 75.1 tok/s。

数据来源：结果 1 来自 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md)（标注日期 2026 年 4 月）与 [scripts/kv_cache_calculator.py](scripts/kv_cache_calculator.py)，实测环境为 Azure H100 NVL 95 GB 虚拟机（Driver 595.58.03、CUDA 13.2、vLLM 0.19.0）。结果 2 来自 [KV-Cache-Quantization/](KV-Cache-Quantization/)（单卡 A100 80 GB PCIe 截图、Driver 550.54.15、CUDA 12.4、[KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb](KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb)，参考 Benjamin Marie 的 [Kaitchup 文章](https://kaitchup.substack.com/p/kv-cache-quantization-for-memory)）以及 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) L4.2。结果 3 来自 [Network-Attached-KV-Cache/](Network-Attached-KV-Cache/)。结果 4 来自 [TurboQuant-Sub4bit-KV-Cache-Quantization/](TurboQuant-Sub4bit-KV-Cache-Quantization/)，结合了 [arXiv:2504.19874](https://arxiv.org/abs/2504.19874)（2025 年 4 月）和 2026 年 5 月 31 日至 6 月 1 日在 Azure `spaincentral` 的 `NC40ads_H100_v5` 实测（vLLM 0.22.0、`lm-eval` v0.4.12）。

### 结果 1：四种架构的 KV Cache 估算与 vLLM 实测验证

标准 Transformer 层的 KV Cache 字节数公式为 $L \times 2 \times H_{kv} \times D \times T \times B \times b$；MLA 层为 $L \times (r_{kv} + d_{rope}) \times T \times B \times b$。四个 ~30B MoE 模型在 32K tokens、BF16、batch 1 下的对比如下（[docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) Executive Summary 与 L3.5）：

| 模型 | 注意力架构 | Attention 层数 | 每 Token KV | 32K 上下文 KV Cache（相对基线） |
|---|---|---:|---:|---:|
| Qwen3-30B-A3B | 标准 GQA | 48/48 (100%) | 96 KiB | 3.00 GiB（基线） |
| GLM-4.7-Flash | 压缩 MLA | 47/47 (100%) | 52.9 KiB | 1.65 GiB (−45%) |
| Qwen3.5-35B-A3B | 混合注意力 | 10/40 (25%) | 20 KiB | 0.625 GiB (−79%) |
| Nemotron-3-Nano-30B | 混合 Mamba+Attn | 6/52 (12%) | 6 KiB | 0.19 GiB (−94%) |

减少使用 Attention 的层数（混合注意力或混合 Mamba）比单层内 MLA 压缩省下的 KV 空间更多。局限：Nemotron-3-Nano-30B 在 32K 下的精确 KV 值为 0.1875 GiB（约 192 MiB），且公式未计入 Mamba 固定循环状态（约 100–200 MiB）。

在 Azure H100 NVL 95 GB（95,830 MiB / 93.6 GiB）上使用 vLLM 0.19.0 加载 `Qwen/Qwen3-8B` BF16（36 层、8 KV 头、128 头维度 → 144 KiB/token；32K 为 4.5 GiB；128K 为 18.0 GiB），参数为 `--max-model-len 32768 --gpu-memory-utilization 0.95`（[docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) L5.2）：

| 指标 | 公式预测 | 实测结果 | 误差 |
|---|---:|---:|---:|
| 模型权重（BF16） | 16.38 GB (8.19B × 2) | 16.57 GB（加载后 16,565 MiB / 16.18 GiB） | +1.2% |
| vLLM 完全启动总显存 | — | 92,049 MiB (89.89 GiB) | — |
| 514,944 tokens 的 KV 缓存池 | 70.72 GiB (514,944 × 144 KiB) | vLLM 报告 70.72 GiB | <0.01% |
| 24K token 推理（FlashAttention v3） | — | 0.1 s | — |

### 结果 2：Transformers HQQ/Quanto 与 vLLM FP8 KV Cache 量化

[KV-Cache-Quantization/](KV-Cache-Quantization/) 在单卡上用 `gradientai/Llama-3-8B-Instruct-Gradient-1048k`（4-bit NF4 权重、`torch.float16`、`flash_attention_2`）并发生成 200 个 prompt（`max_new_tokens=1000`，Notebook 中 `cache_config` 设为 `nbits=4`、`q_group_size=128`、`residual_length=64`；`nvidia-smi` 截图显示 1× NVIDIA A100 80 GB PCIe）：

| KV Cache 后端 | 生成前 / 后已分配显存 | 生成前已预留显存 | 生成后已预留显存 |
|---|---:|---:|---:|
| 不量化（None） | 5.31 GB / 5.32 GB | 5.40 GB | 55.99 GB |
| HQQ（`backend="HQQ"`，`nbits=4`） | 5.31 GB / 5.32 GB | 5.40 GB | 29.34 GB |
| Quanto（`backend="quanto"`，`nbits=4`） | 5.31 GB / 5.32 GB | 5.40 GB | 18.94 GB |

在 vLLM 中（[docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) L4.2），启用 `--kv-cache-dtype fp8` 将单元素字节数从 2 字节（BF16）降到 1 字节（FP8），使 `Qwen3-8B` 在 32K 上下文下的 KV 占用从 4.5 GiB 减半到 2.25 GiB。

局限：单个短 prompt 场景下量化 KV Cache 省不了多少显存；HQQ 与 Quanto 都会降低生成速度，其中 HQQ 慢于 Quanto；该章节未记录具体吞吐数字和运行日期。

### 结果 3：消费级 GPU 的网络挂载 KV Cache 卸载

消费级 GPU（如 RTX 4090 24 GB）显存写满后，通过 RDMA、GPUDirect 或 TCP 将已算出的前缀 KV 卸载到本地或网络挂载 NVMe，可减少多轮对话中的缓存逐出与重算，并支持跨 GPU 节点共享。来自 [Network-Attached-KV-Cache/](Network-Attached-KV-Cache/) 的示例表（`4090 ×4，网络 NVMe`）：

| 配置 | 请求数/秒 | TTFT 延迟 | TPOT 延迟 |
|---|---:|---:|---:|
| 仅用显存 | 1.0x | 基线 | 基线 |
| NVMe 卸载（本地） | ~2.0x | ~+1% | ~0% |
| NVMe 卸载（网络） | 2.5–4.0x | ~+2% | ~0–3% |

局限：上表数字取自该章节对 Medium 原文的改编记录，本仓库未包含对应原始日志；多轮压测脚本内嵌在该章节 README 正文中，目录内未附 `generate_multi_turn.json` 输入数据集。

### 结果 4：TurboQuant 低于 4-bit 的 KV Cache 量化

TurboQuant（[arXiv:2504.19874](https://arxiv.org/abs/2504.19874)，2025 年 4 月）依次执行随机正交旋转、离线 Lloyd-Max 标量码本量化和 1-bit QJL 残差修正，在不依赖校准数据的前提下保持内积无偏（失真度 ≤2.7× Shannon 下界；3.5-bit 压缩 4.57×，2.5-bit 压缩 6.4×；Llama-3.1-8B 在 104K 上下文 NIAH 分数 0.997，与 FP16 的 0.997 持平）。

2026 年 5 月 31 日至 6 月 1 日在 Azure `NC40ads_H100_v5`（H100 NVL 95 GB，`spaincentral`，vLLM 0.22.0，`lm-eval` v0.4.12）上对 `Qwen/Qwen3-8B` 的独立评测（[TurboQuant-Sub4bit-KV-Cache-Quantization/](TurboQuant-Sub4bit-KV-Cache-Quantization/)）：

| 指标 | BF16 (`auto`) | FP8 (`fp8_e4m3`) | TQ 4-bit (`turboquant_4bit_nc`) | TQ 3-bit (`turboquant_3bit_nc`) |
|---|---:|---:|---:|---:|
| MMLU（14,042 题，2-shot） | 72.91% | 72.74% | 72.82% | 72.82% |
| GSM8K（1,319 题，3 次均值） | 88.0% | 87.2% | 86.3% | 84.5% |
| NIAH 8K / 16K / 32K（最长 29,070 tokens） | 通过 (3/3) | 通过 (3/3) | 通过 (3/3) | 通过 (3/3) |
| 生成速度（1,242 token 输入，64 输出） | 75.1 tok/s | 68.4 tok/s | 45.0 tok/s | 45.0 tok/s |
| 128K 理论 KV Cache（压缩比） | 18.0 GB (1×) | 9.0 GB (2×) | 4.5 GB (4×) | 3.4 GB (5.3×) |

规模验证（`Qwen3.5-27B`，完整 MMLU 14,042 题）：BF16 为 84.37%，TQ 4-bit 为 84.32%，TQ 3-bit 为 84.32%（极差 0.05%）。Qwen3-8B 的 3 次 GSM8K 波动：BF16 极差 0.0%（88.0% / 88.0% / 88.0%），TQ 4-bit 极差 1.1%（85.7% / 86.6% / 86.7%，均值 −1.7%），TQ 3-bit 极差 0.5%（84.2% / 84.5% / 84.7%，均值 −3.5%）。

局限：128K 理论 KV Cache 未计入旋转矩阵 Π、QJL 投影矩阵 S 与残差范数 γ 的元数据开销；生成速度降至 BF16 的约 60%（45.0 对比 75.1 tok/s）；27B GSM8K 因 `max_model_len=4096` 截断思维链（BF16 仅得 35.3%）而未计入；普通克隆下 `data/` 中的原始 JSON 文件为 Git LFS 指针。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试，15 项（第 1 步） | 本机 | 不到 1 秒 | 无 Azure 费用 |
| 读取 HuggingFace `config.json` 计算 KV Cache 大小（第 2 步，结果 1） | 本机 | 未记录 | 无 Azure 费用 |
| vLLM 0.19.0 显存验证，`Qwen/Qwen3-8B` BF16（第 3 步，结果 1） | Azure GPU 虚拟机，H100 NVL 95 GB | 未记录；一次 24K token 推理用了 0.1 秒 | 不列价格：未记录 VM 规格 |
| Transformers HQQ / Quanto Notebook，200 个 prompt（第 4 步，结果 2） | GPU 虚拟机，1 × A100 80 GB PCIe（章节截图） | 未记录 | 不列价格：未记录 VM 规格 |
| 网络挂载 NVMe 卸载压测（结果 3） | 4 × RTX 4090 加网络 NVMe（改编自 Medium 原文的示例表） | 未记录 | 不列价格：未记录 VM 规格 |
| TurboQuant NIAH、速度与 30 + 20 题快速检查，`Qwen/Qwen3-8B`，4 种 KV 配置（结果 4） | Azure `Standard_NC40ads_H100_v5`（1 × H100 NVL 95 GB），`spaincentral` | 阶段总用时未记录；单次 generate 调用记录为 0.2 到 6.1 秒 | 每小时 9.07 美元 |
| 完整 MMLU（14,042 题）与 GSM8K（1,319 题），`Qwen/Qwen3-8B`，4 种 KV 配置（第 5 步，结果 4） | Azure `Standard_NC40ads_H100_v5`，`spaincentral` | 38.4 分钟：BF16 731 秒，FP8 485 秒，TQ 4-bit 537 秒，TQ 3-bit 552 秒 | 5.81 美元 |
| GSM8K（1,319 题）跑 3 次，`Qwen/Qwen3-8B`，BF16 / TQ 4-bit / TQ 3-bit（结果 4） | Azure `Standard_NC40ads_H100_v5`，`spaincentral` | 20.4 分钟：BF16 每次 106 秒，TQ 4-bit 每次 142 到 143 秒，TQ 3-bit 每次 159 到 160 秒 | 3.09 美元 |
| 完整 MMLU 与 GSM8K，`Qwen3.5-27B` 规模验证，BF16 / TQ 4-bit / TQ 3-bit（结果 4） | Azure `Standard_NC40ads_H100_v5`，`spaincentral` | 91.5 分钟：BF16 1,920 秒，TQ 4-bit 1,860 秒，TQ 3-bit 1,710 秒 | 13.84 美元 |

数据来源：离线测试的用时，是 2026 年 12 月 8 日在 Windows 上用 Python 3.13 运行 `python -m unittest discover -s tests` 3 次测得的，每次约 0.2 秒。0.1 秒的推理用时来自 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) L5.2。TurboQuant 的用时取自各次运行写进 [TurboQuant-Sub4bit-KV-Cache-Quantization/data/](TurboQuant-Sub4bit-KV-Cache-Quantization/data/) 的 Git LFS 文件（先运行 `git lfs pull` 才能读到）：一是 lm-eval v0.4.12 在 2026 年 6 月 1 日写出的 16 个结果文件中的 `total_evaluation_time_seconds`（`results_*` 对应 Qwen3-8B，`repeat_run1_*` 到 `repeat_run3_*` 对应 GSM8K 的 3 次运行，`27b_*` 对应 Qwen3.5-27B）；二是 [turboquant_benchmark.json](TurboQuant-Sub4bit-KV-Cache-Quantization/data/turboquant_benchmark.json)、[niah_longctx.json](TurboQuant-Sub4bit-KV-Cache-Quantization/data/niah_longctx.json) 和 [turboquant_accuracy.json](TurboQuant-Sub4bit-KV-Cache-Quantization/data/turboquant_accuracy.json) 中的 `gen_s`、`time_s`、`mmlu_time_s` 和 `gsm8k_time_s`。操作步骤表里的约 8 小时，是 [turboquant_full_eval.sh](TurboQuant-Sub4bit-KV-Cache-Quantization/scripts/turboquant_full_eval.sh) 开头写的预计用时，不是实测值。本目录没有记录第 2 到 4 步和结果 3 的阶段用时，也没有记录第 3、4 步用的 VM 规格。价格是 Azure Retail Prices API 的 Linux 按需付费（pay-as-you-go）目录价，读取日期为 2026 年 12 月 8 日：`Standard_NC40ads_H100_v5` 在 TurboQuant 实际运行的 `spaincentral` 每小时 9.074 美元。费用只算 lm-eval 记录的时间，不含 VM 准备、模型下载、两次运行之间的间隔、空闲时间、存储和网络。

## 操作步骤

以下步骤用于运行离线测试套件、计算 HuggingFace 模型的 KV Cache 显存，并复现各章节中的 GPU 实测。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取目录并运行离线测试 | `git clone`，`python -m unittest discover -s tests` | 数秒 |
| 2 | 本机 | 读取 HuggingFace `config.json` 计算 KV Cache 大小 | `python scripts/kv_cache_calculator.py Qwen/Qwen3-8B` | 数秒 |
| 3 | GPU 虚拟机（H100 NVL 95 GB） | 运行 vLLM BF16 / FP8 显存验证 | `python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen3-8B --dtype bfloat16 --max-model-len 32768 --gpu-memory-utilization 0.95` | 未记录 |
| 4 | GPU 虚拟机（A100 80 GB） | 运行 Transformers HQQ / Quanto KV 量化单元 | 打开 `KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb` | 未记录 |
| 5 | GPU 虚拟机（H100 NVL 95 GB） | 启动 TurboQuant 服务或运行完整 `lm-eval` 评测 | `vllm serve Qwen/Qwen3-8B --kv-cache-dtype turboquant_4bit_nc --max-model-len 8192` 或 `bash TurboQuant-Sub4bit-KV-Cache-Quantization/scripts/turboquant_full_eval.sh` | 4 组配置合计约 8 小时（每组约 2 小时） |

前置条件：

- **离线测试（第 1 步）。** 仅需 Python 3 标准库；无需 GPU、Azure 账号或网络连接。
- **KV Cache 计算器（第 2 步）。** Python 与 `requests`（`pip install -r requirements.txt`），以及访问 `huggingface.co` 的 HTTPS 网络。
- **vLLM 显存与 FP8 验证（第 3 步）。** 安装 vLLM 的 CUDA GPU 环境（实测环境：Azure H100 NVL 95 GB、Driver 595.58.03、CUDA 13.2、vLLM 0.19.0）。
- **Transformers HQQ/Quanto 章节（第 4 步）。** 单卡 80 GB GPU（章节截图为 A100 80 GB PCIe、Driver 550.54.15、CUDA 12.4），安装 `transformers`（git main）、`torch`、`hqq`、`quanto`、`bitsandbytes`、`datasets`、`accelerate` 与 `flash-attn`。
- **TurboQuant 章节（第 5 步）。** 单卡 H100 NVL 95 GB（`NC40ads_H100_v5`）、支持 `turboquant_3bit_nc` / `turboquant_4bit_nc` 的 vLLM 0.22.0 与 `lm-eval` v0.4.12。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/KV-Cache-Deep-Dive
cd Deep-Learning/KV-Cache-Deep-Dive

python -m unittest discover -s tests
```

最后一条命令不需要 GPU 或联网，结尾输出：

```text
Ran 15 tests in <n>s

OK
```

### 2. 计算任意 HuggingFace 模型的 KV Cache 大小

```bash
pip install -r requirements.txt

python scripts/kv_cache_calculator.py Qwen/Qwen3-8B
python scripts/kv_cache_calculator.py Qwen/Qwen3.5-35B-A3B
python scripts/kv_cache_calculator.py zai-org/GLM-4.7-Flash
python scripts/kv_cache_calculator.py nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16
```

`Qwen/Qwen3-8B` 的预期输出（来自 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md)）：

```text
Model: Qwen/Qwen3-8B
Architecture: gqa
  layers:                        36
  num_kv_heads:                   8
  head_dim:                     128
  per_token_bytes:          147456
  per_token_kib:             144.0
  context_length:            32768
  total_gib:                4.5000

  >>> KV Cache = 4.5000 GiB (4.8318 GB) for 32768 tokens, batch=1
```

### 3. 在 vLLM 中验证实际显存分配与 FP8 KV Cache

```bash
python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen3-8B \
    --dtype bfloat16 \
    --max-model-len 32768 \
    --gpu-memory-utilization 0.95

vllm serve Qwen/Qwen3-8B --kv-cache-dtype fp8
```

在 Azure H100 NVL 95 GB 与 vLLM 0.19.0 上，BF16 服务加载模型后占用 16,565 MiB (16.18 GiB)，启动完成后总占用 92,049 MiB (89.89 GiB)，vLLM 报告 KV Cache 可用空间 70.72 GiB，可缓存 514,944 tokens。

### 4. 运行各章节基准测试

- **Transformers HQQ / Quanto：** 打开 [KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb](KV-Cache-Quantization/Quantize_the_KV_Cache.ipynb)，依次运行针对 `gradientai/Llama-3-8B-Instruct-Gradient-1048k`（200 个 prompt，`max_new_tokens=1000`）的 HQQ、Quanto 与不量化三个对比单元。
- **网络挂载 NVMe 卸载：** 参考 [Network-Attached-KV-Cache/](Network-Attached-KV-Cache/) 正文中内嵌的 `benchmark_serving_multi_turn.py` 示例脚本，并自行准备 `generate_multi_turn.json` 输入文件。
- **vLLM 0.22.0 上的 TurboQuant：** 将 [TurboQuant-Sub4bit-KV-Cache-Quantization/scripts/turboquant_full_eval.sh](TurboQuant-Sub4bit-KV-Cache-Quantization/scripts/turboquant_full_eval.sh) 中的 `YOUR_MODEL_PATH` 替换为本地路径或模型 ID，或直接启动服务：

```bash
vllm serve Qwen/Qwen3-8B \
    --kv-cache-dtype turboquant_4bit_nc \
    --max-model-len 8192

bash TurboQuant-Sub4bit-KV-Cache-Quantization/scripts/turboquant_full_eval.sh
```

`turboquant_full_eval.sh` 的预期输出：逐项打印各配置的 MMLU 与 GSM8K 汇总分数，结尾输出 `FULL_BENCHMARK_DONE`。

### 某一步停下来时

| 现象 | 处理方法 |
|---|---|
| `Please install requests: pip install requests` | 先执行 `pip install -r requirements.txt`，再运行 `scripts/kv_cache_calculator.py` |
| `fetch_config` 报 HTTP 401 / 404 或连接失败 | 检查 HuggingFace 模型 ID、`huggingface.co` 网络连通性，或确认受限模型已完成鉴权 |
| `ValueError: No hybrid_override_pattern found.` | 检查目标模型的 `config.json` 是否包含 `hybrid_override_pattern` 字段 |
| 量化推理模型输出截断（AIME25 约 ~70% 对比 ~30%），或 27B GSM8K 分数骤降（`max_model_len=4096` 下仅 35.3%） | 调大 `--max-model-len` 或设置 `max_completion_tokens`，避免截断思维链 |
| 整体精度崩塌 | 将敏感层保留为 16-bit（如 `--ignore_layers "linear_attn"` 以及 MoE Shared Expert，见 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) L4.3） |
| vLLM 拒绝 `--kv-cache-dtype turboquant_4bit_nc` 或 `turboquant_3bit_nc` | 升级到 vLLM 0.22.0 或包含 PR #38479+ 的版本 |
| `turboquant_full_eval.sh` 或 `turboquant_accuracy_test.py` 因 `YOUR_MODEL_PATH` 报错 | 将 `YOUR_MODEL_PATH`（以及 `turboquant_comprehensive.sh` 中的 `YOUR_27B_MODEL_PATH`）替换为本地模型目录或 HuggingFace 模型 ID |
| 多卡张量并行（`--tp N`）无法初始化 | 确认 `N` 能整除 `num_attention_heads`（见 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md) L5.4） |
| `Quantize_the_KV_Cache.ipynb` 报 `flash-attn` 或量化后端导入失败 | 运行 Notebook 第 1 个单元，升级 `transformers` 并安装 `hqq`、`quanto`、`bitsandbytes` 与 `flash-attn --no-build-isolation` |
