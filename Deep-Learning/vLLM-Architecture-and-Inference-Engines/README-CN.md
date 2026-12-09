# Azure GPU 上的 vLLM 架构与推理引擎对比：注意力后端、多节点推理与 PD 分离

[![引擎](https://img.shields.io/badge/%E5%BC%95%E6%93%8E-vLLM%20%C2%B7%20SGLang%20%C2%B7%20Dynamo%20%C2%B7%20llama.cpp%20%C2%B7%20ExLlamaV2-0078D4)](#目的)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-Azure%20H100%20NVL%20%C2%B7%20A100%20%C2%B7%20RTX%20Pro%206000%20%C2%B7%20A10-0078D4)](#实现效果)
[![日期](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B%E6%97%A5%E6%9C%9F-2025--06%20%E8%87%B3%202026--05-0078D4)](#实现效果)
[![章节](https://img.shields.io/badge/%E5%90%88%E5%B9%B6%E7%AB%A0%E8%8A%82-9%20%E4%B8%AA%E5%AD%90%E7%9B%AE%E5%BD%95-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-19%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

在 GPU 虚拟机上部署开源大模型时，如果注意力后端、执行模式、并行策略或推理引擎与硬件和负载不匹配，即便不换显卡，吞吐或尾延迟也可能相差 2x 到 10x。本主题目录汇总了 2025 年 6 月至 2026 年 5 月在 Azure GPU 虚拟机上围绕 vLLM 架构与主流推理引擎完成的基准测试与功能验证。2026 年 12 月 7 日，9 个相关项目目录合并至此：其中 3 个（`Qwen-32B-vLLM-FlashInfer-Benchmark/`、`vLLM-ExLlamaV2-llama.cpp/`、`vLLM-V1/`）的正文已并入 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 并保留跳转桩，另 6 个（`SGLang-vs-LLM/`、`Qwen3-Inference-Benchmark/`、`Disaggregated-LLM-Inference/`、`Qwen-Reranker/`、`OAI-OSS-on-Azure/`、`Fara-7B-Azure-Demo/`）保留为独立章节目录及其原始 README 与脚本。全部内容围绕 7 个问题展开：

1. 在 A100、H100 NVL 和 RTX Pro 6000 上，vLLM 的 Eager 与 CUDAGraph 执行模式以及 FlashInfer 与 FlashAttention 后端表现如何？同一 vLLM 版本跑 H100 + FP8 时胜负是否反转？
2. vLLM V1 相比 V0 做了哪些架构调整？vLLM、SGLang、ExLlamaV2 和 llama.cpp 在多卡并行、前缀复用与硬件约束上如何取舍？
3. 在双节点 4× H100 NVL（`TP=2 + PP=2`）部署 `Qwen3-235B-A22B-FP8`，以及单节点 2× H100 NVL（`TP=2`）部署 `Qwen3.5-122B-A10B-FP8` 时，SGLang、vLLM V1 和 vLLM V0 的吞吐、ITL 与稳定性有何差异？
4. 在单节点 2× H100 NVL（NVLink）上，NVIDIA Dynamo 1P1D Prefill/Decode 分离、TP=2、RadixAttention 前缀缓存、FP8 KV 缓存和 Chunked Prefill 各自带来什么变化？
5. 为什么 `Qwen3-Reranker-0.6B` 在高并发单 token 负载下会触发 vLLM 底层 C++ 断言崩溃？稳定后单卡 H100 可承载多少文档每秒？
6. OpenAI 开源 MXFP4 MoE 模型（`gpt-oss-20b` 与 `gpt-oss-120b`）在 Azure CPU、NV A10 和 NC H100 虚拟机上的推理速度如何？LoRA 微调有哪些前提？
7. 如何在 Azure H100 上用 vLLM 部署 Microsoft `Fara-7B` 视觉操作智能体，并打通 Magentic-UI 的人机协作（HITL）暂停与恢复？

7 个问题的答案见[实现效果](#实现效果)。vLLM 注意力技术栈详解（PagedAttention、FlashAttention、FlashInfer、CUDAGraph、H100 上的 Qwen3-32B-FP8、ExLlamaV2 与 llama.cpp 对比及 vLLM V1）完整保留在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)，离线测试覆盖范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。复现离线测试与 GPU 基准请按[操作步骤](#操作步骤)执行。

<img src="images/benchmark_01_architecture.png" width="900" alt="vLLM 注意力后端流程图：1024 个输入 token 的用户请求进入同一个 vLLM 服务（vllm/vllm-openai:v0.11.2），再走默认的 FlashAttention 2（峰值 4,022.6 t/s，TTFT 1,116 ms，快 7.5%），或走用 VLLM_ATTENTION_BACKEND 指定的 FlashInfer（峰值 3,741.4 t/s，TTFT 1,866 ms，作为基线），最后给出建议：使用 FlashAttention 2。">

图里画的是作者绘制的流程图：同一个 vLLM 0.11.2 服务镜像（`vllm/vllm-openai:v0.11.2`）分别用 FlashAttention 2（默认）和 FlashInfer 处理同一个请求，两者之间没有版本差异，图中标出各自的峰值吞吐和 TTFT。图中的数字是结果 1 里 `Qwen3-32B-FP8` 在 Azure `Standard_NC40ads_H100_v5`（`1× H100 NVL 94GB`）上用 `scripts/bench_0112.py` 测得的并发 512 结果；图本身没有标出虚拟机、模型和脚本。

开始之前要知道 4 点：

- **测试日期与版本边界。** 全部实验完成于 2025 年 6 月至 2026 年 5 月，对应当时的引擎版本（vLLM `0.10.1` 至 `0.15.0`、SGLang `0.5.8.post1` 至 `0.5.10.post1`、NVIDIA Dynamo `1.0.1`）。FlashInfer `0.5.2` FP8 heuristic bug（vLLM issue #9471）、vLLM V1 `0.11.2` 的 `PP>1` Ray DAG 崩溃以及早期文章记录 SGLang 尚无官方 PP 均以测试当时版本为准。
- **验证口径限制。** `Disaggregated-LLM-Inference/` 是在单节点 2× H100 NVL（NVLink）上完成的功能验证，不代表多节点 RDMA 生产容量规划；跨节点生产 PD 部署必须具备 InfiniBand、RoCE v2 或 AWS EFA 网络。
- **Git LFS 数据文件。** 根目录 `results/` 下的 7 个文件以及 `Qwen-Reranker/h100_reranker_test_results_20250922_063411.csv` 使用 Git LFS 存储；未执行 `git lfs pull` 时本地为指针文件，完整实测表格和 RTX Pro 6000 的 3 次原始 JSON 均内联保留在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 与各章节 README 中。
- **费用边界。** 运行 `python -m unittest discover -s tests` 仅需 Python 标准库，不产生任何云费用；复现实时压测需要按小时计费的 Azure GPU 虚拟机（`NC40ads_H100_v5`、`NC80adis_H100_v5`、`NC A100 v4`、`NC RTX Pro 6000V6 BSE` 或 `NV A10`）。

## 实现效果

按工作的先后顺序，7 个结果：

1. [A100、H100 NVL 与 RTX Pro 6000 上的 vLLM 注意力后端与执行模式](#结果-1a100h100-nvl-与-rtx-pro-6000-上的-vllm-注意力后端与执行模式)：在 `Qwen2.5-0.5B-Instruct` 长序列（1024 tokens）开启 CUDAGraph 时，FlashInfer 在 A100 达到 1,757 对比 1,522 tok/s（+15.4%），在 RTX Pro 6000 达到 2,290 对比 2,096 tok/s（+9.3%）；但在 H100 NVL + `Qwen3-32B-FP8` 同版本 vLLM 0.11.2 并发 512 下，FlashAttention 2 达到 4,022.6 对比 3,741.4 t/s（+7.5%），TTFT 从 1,866 降至 1,116 ms（-40%）。
2. [vLLM V1、SGLang、ExLlamaV2 与 llama.cpp 的引擎架构取舍](#结果-2vllm-v1sglangexllamav2-与-llamacpp-的引擎架构取舍)：vLLM V1 引用官方博客称借助多进程拆分与 `torch.compile` 相对 V0 吞吐最高达 1.7x；8 卡运行 LLaMA 3.1 70B（50 条 2k token 请求耗时 2m29s）vLLM 约 800 tokens/sec，而 CPU-only llama.cpp 跑 DeepSeek 236B 约 1 token/sec；SGLang 采用 Radix Tree 变长前缀匹配及 MLA DP（解码吞吐 1.5–1.9x），vLLM 采用固定 16-token Block Hash。
3. [多节点 Qwen3-235B-A22B-FP8（4× H100）与 Qwen3.5-122B-A10B-FP8（2× H100）](#结果-3多节点-qwen3-235b-a22b-fp84-h100与-qwen35-122b-a10b-fp82-h100)：双节点 4× H100 NVL（`TP=2 + PP=2`）上，SGLang v0.5.8 峰值 1,320.4 t/s（C=128）、平均 ITL 13.3 ms，516 次稳压与 1,196 次客户负载 0 失败，对比 vLLM V1 v0.11.2 峰值 610.4 t/s（C=128 崩溃）和 vLLM V0 v0.10.1 峰值 304.4 t/s（1,801 次请求 0 崩溃、ITL 158 ms）；单节点 2× H100 NVL（`TP=2`）上，SGLang 跑 `Qwen3.5-122B-A10B-FP8` 单请求 125.4 TPS（ITL 8.0 ms），C=64 峰值 1,111.5 Tokens/s。
4. [单节点 2× H100 NVL Prefill/Decode 分离功能验证](#结果-4单节点-2-h100-nvl-prefilldecode-分离功能验证)：在单机 NVLink 下 TP=2 的吞吐和 TTFT 均优于 Dynamo PD 1P1D，但 PD 在 Qwen3-8B 上把 P99 ITL 压低 -52%（24.6 降至 11.8 ms；吞吐 2179 对比 2259 tok/s），在 Qwen2.5-32B 上压低 -85%（201 降至 31 ms；吞吐 830 对比 966 tok/s）；RadixAttention 前缀缓存把 8B TTFT 从 31.9 降至 18.7 ms（-41%），关闭 Chunked Prefill 使 32B TTFT 从 369 升至 1729 ms（4.7x）。
5. [高并发短生成稳定性：Qwen3-Reranker-0.6B](#结果-5高并发短生成稳定性qwen3-reranker-06b)：锁定 vLLM V0（`VLLM_USE_V1=0`）配合 FA2 与并发控制可避免 `assert(!_current_out)` 崩溃，单卡 H100 NVL 在 C=32 以内 100% 成功并达到 751.17–792.76 Docs/s（约 800 documents/s），C=64 降至 97.97%，C=128 降至 91.72%。
6. [Azure 上的 OpenAI OSS MXFP4 MoE 推理与微调](#结果-6azure-上的-openai-oss-mxfp4-moe-推理与微调)：单卡 Azure NC H100 上用 vLLM 压测 2000 请求（并发 256），`gpt-oss-20b`（总参 21B / 激活 3.6B）达到 7645.2 tok/s（29.9 req/s），`gpt-oss-120b`（总参 117B / 激活 5.1B）达到 4215.6 tok/s（32.9 req/s），对比 NV A10 Ollama 45~55 tokens/s 与 CPU 虚拟机 < 10 tokens/s；LoRA 微调须以 `dequantize=True` 反量化 MXFP4，1,000 条样本在 H100 上约 18 分钟。
7. [Microsoft Fara-7B 视觉操作智能体部署与 HITL 验证](#结果-7microsoft-fara-7b-视觉操作智能体部署与-hitl-验证)：在 Azure `NC40ads_H100_v5`（Korea Central）上以 `--max-model-len 32768` 用 vLLM 部署 `Fara-7B`（7.6B）占显存 87GB / 95GB（91%），单步推理 2–5 秒，跑通 6 个网页案例（Tesla Model Y `$37,490`、Azure NC A100 v4 `$3.673/hr`），修改 Magentic-UI 3 处代码后验证了 `pause_and_memorize_fact` 暂停与人工接管恢复（Microsoft 股价 `$483.47` → 人工重定向 → NVIDIA 股价 `$180.93`）。

数据来源：结果 1 与结果 2 来自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)（2026 年 1 月 2–3 日及 2026 年 2 月 5 日实测，以及并入正文的 [`Qwen-32B-vLLM-FlashInfer-Benchmark/`](Qwen-32B-vLLM-FlashInfer-Benchmark/)、[`vLLM-ExLlamaV2-llama.cpp/`](vLLM-ExLlamaV2-llama.cpp/)、[`vLLM-V1/`](vLLM-V1/)）和 [`SGLang-vs-LLM/`](SGLang-vs-LLM/)。结果 3 来自 [`Qwen3-Inference-Benchmark/`](Qwen3-Inference-Benchmark/)（2026 年 2 月 5–11 日）及其子目录 [`Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark/`](Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark/)。结果 4 来自 [`Disaggregated-LLM-Inference/`](Disaggregated-LLM-Inference/)（2026 年 4 月 20 日与 5 月 3 日）。结果 5 来自 [`Qwen-Reranker/`](Qwen-Reranker/)（2025 年 9 月 22 日）。结果 6 来自 [`OAI-OSS-on-Azure/`](OAI-OSS-on-Azure/)（2025 年 8 月）。结果 7 来自 [`Fara-7B-Azure-Demo/`](Fara-7B-Azure-Demo/)（2025 年 11 月 27 日与 12 月 12 日）。

### 结果 1：A100、H100 NVL 与 RTX Pro 6000 上的 vLLM 注意力后端与执行模式

2026 年 1 月 2–3 日用 `Qwen/Qwen2.5-0.5B-Instruct` 隔离注意力核函数开销的测试表明，执行模式（`enforce_eager=True` 对比默认 CUDAGraph）与注意力后端（`FLASHINFER` 对比 `FLASH_ATTN`）是正交维度。完整表格、3 次原始 JSON 与架构说明见 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)。

| 测试项与硬件（日期） | FlashInfer (tok/s) | FlashAttention (tok/s) | 胜出与幅度 | 口径 / 条件 |
|---|---:|---:|---|---|
| A100 80GB Eager + 短序列 256（2026-01-02/03） | 675 | 682 | FA +1.1% | `Qwen2.5-0.5B-Instruct`，batch=8，单次运行 |
| A100 80GB CUDAGraph + 长序列 1024（2026-01-02/03） | 1,757 | 1,522 | FI +15.4% | `Qwen2.5-0.5B-Instruct`，batch=8，单次运行（相对 FI Eager 663 为 2.65x） |
| RTX Pro 6000 Blackwell CUDAGraph + 长序列 1024（2026-01-02/03） | 2,290 | 2,096 | FI +9.3% | 3 次均值，vLLM 0.13.0，FlashInfer 0.6.0rc2 |
| H100 NVL 94GB Eager 模式，128 请求（2026-01-02/03） | 9,893 | 10,334 | FA +4.5% | `enforce_eager=True`，3 次均值（A100 FA +5.5%，RTX 6000 FA +4.0%） |
| H100 NVL 94GB `Qwen3-32B-FP8` C=512（2026-02-05） | 3,741.4 | 4,022.6 | FA2 +7.5% | Docker `vllm/vllm-openai:v0.11.2`，3 次中位数；TTFT 1,116 对比 1,866 ms（-40%） |

局限：2026 年 2 月 5 日 `Qwen3-32B-FP8` 的反转仅针对 H100 上 `vLLM 0.11.2` + `FlashInfer 0.5.2` + FP8 E4M3（与 [vLLM Issue #9471](https://github.com/vllm-project/vllm/issues/9471) 相关）。更早一组显示 FlashInfer 快 16%（4,531.3 对比 3,907.8 t/s）的数据混用了 vLLM 0.15.0 与 vLLM 0.11.2。跳转桩目录：[`Qwen-32B-vLLM-FlashInfer-Benchmark/`](Qwen-32B-vLLM-FlashInfer-Benchmark/)。

### 结果 2：vLLM V1、SGLang、ExLlamaV2 与 llama.cpp 的引擎架构取舍

综合 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)（包含已并入的 [`vLLM-V1/`](vLLM-V1/) 与 [`vLLM-ExLlamaV2-llama.cpp/`](vLLM-ExLlamaV2-llama.cpp/)）和 [`SGLang-vs-LLM/`](SGLang-vs-LLM/)，四类引擎的架构取舍如下：

| 引擎 / 版本 | KV 缓存与前缀复用 | 计算优化与调度 | 多卡并行支持 | 记录的基准数据或边界 |
|---|---|---|---|---|
| vLLM V1（2025-01-27 alpha 博客） | PagedAttention + 固定 16-token Block Hash，零开销前缀缓存 | 多进程拆分 API 与执行循环，`torch.compile` + 分段 CUDA Graph，FlashAttention 3 | 对称式 TP；初期 alpha 尚不支持 PP | 官方博客报告在 Llama 3.1 8B、Llama 3.3 70B、Qwen2-VL 上相对 V0 吞吐最高提升 1.7x |
| vLLM（多卡 LLaMA 对比） | PagedAttention，默认预分配 90% 显存 | 上层 Python Scheduler + 底层 C++ ExecutionEngine | 原生支持 TP、PP、DP | 8× GPU 跑 LLaMA 3.1 70B：50 条 2k token 请求耗时 2m29s（约 800 tokens/sec） |
| SGLang（[`SGLang-vs-LLM/`](SGLang-vs-LLM/)） | Block-KV + Radix Tree 变长前缀匹配 | 默认 CUDA Graph + Async-Python 协程；DeepSeek FP8 GEMM、NextN 推测解码、MLA | 原生 TP + MLA DP（解码提升 1.5–1.9x）；成文时记录尚无官方 PP | 后续 v0.5.8 已支持 PP=2，实测见结果 3 |
| ExLlamaV2 / llama.cpp | GPU 专用 EXL2（ExLlamaV2）对比 GGUF CPU/单卡（llama.cpp） | 轻量生成循环 | ExLlamaV2 原生 TP（`"tensor_parallel": 2`）；llama.cpp 无原生 TP | llama.cpp 纯 CPU 跑 DeepSeek 236B 约 1 token/sec；ExLlamaV2 强制使用 EXL2 权重 |

局限：vLLM V1 的 1.7x 提升与初期功能限制引自 2025 年 1 月 27 日 vLLM 官方发布博客，并非本地复测；[`SGLang-vs-LLM/`](SGLang-vs-LLM/) 中“无官方 PP”的状态对应成文时版本，已被 2026 年 2 月的 SGLang v0.5.8 实测覆盖。

### 结果 3：多节点 Qwen3-235B-A22B-FP8（4× H100）与 Qwen3.5-122B-A10B-FP8（2× H100）

<img src="Qwen3-Inference-Benchmark/images/architecture.png" width="900" alt="2× Azure NC80adis_H100_v5（4× H100 NVL，共 376 GB 显存）上的多节点 TP=2 + PP=2 架构图：Node 0（head）和 Node 1（worker）里各有两块 94GB GPU，经 600 GB/s NVLink 做 TP=2；Node 0 承载 PP Stage 0（第 0-39 层），Node 1 承载 PP Stage 1（第 40-79 层），两个节点之间经以太网（~10 Gbps）传递流水线数据。">

2026 年 2 月 5–11 日在双节点 Azure `NC80adis_H100_v5`（4× H100 NVL，总显存 376 GB，`TP=2 + PP=2`，1024 输入→1024 输出流式）完成的对比见 [`Qwen3-Inference-Benchmark/`](Qwen3-Inference-Benchmark/)，单节点 2× H100 NVL（`TP=2`）SGLang 测试见 [`Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark/`](Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark/)：

| 模型与推理引擎（日期） | 单请求速度 | 峰值吞吐 | 平均 ITL | 稳定性与负载验证 |
|---|---:|---|---:|---|
| `Qwen3-235B-A22B-FP8` · SGLang v0.5.8.post1（2026-02-11） | 70–75 t/s（C=1 为 70.1） | 1,320.4 t/s @ C=128 | 13.3 ms | 516/516 压测 0 失败，1,196 次客户负载耗时 11m22s 错误率 0%，Function Calling 5/5 |
| `Qwen3-235B-A22B-FP8` · vLLM V1 v0.11.2（2026-02-05） | 17.2 t/s | 610.4 t/s @ C=64（NCCL 修复前 553.0） | ~57 ms | C≥128 崩溃或卡死（Ray compiled DAG 缺陷，vllm #26899） |
| `Qwen3-235B-A22B-FP8` · vLLM V0 v0.10.1（2026-02-06） | 6.8 t/s | 304.4 t/s @ ~C=30 | ~158 ms | 1,801 次客户请求 0 崩溃，C=91 内稳定 |
| `Qwen3.5-122B-A10B-FP8` · SGLang main（2× H100 NVL，TP=2） | 125.4 TPS（扫并发 C=1 为 111.8） | 1,111.5 Tokens/s @ C=64（C=512 为 1,004.8） | 8.0 ms | 516/516 稳定，Function Calling 5/5，3 次中位数 |

局限：SGLang 在 `PP>1` 下必须加 `--disable-radix-cache` 与 `NCCL_SOCKET_IFNAME=eth0`；`--kv-cache-dtype fp8_e4m3`、`--enable-mixed-chunk`、`--num-continuous-decode-steps 2` 和 `NCCL_ALGO=Tree` 在 `PP>1` 下均失败。vLLM V0 数据来自客户生产流量验证，未单独做合成扫并发测试。

### 结果 4：单节点 2× H100 NVL Prefill/Decode 分离功能验证

<img src="Disaggregated-LLM-Inference/images/pd_vs_tp2_summary.png" width="900" alt="8B 高并发测试（200 prompts @ 20 req/s，2× H100 NVL）下 TP=2（蓝色）与 Dynamo PD（橙色）的柱状图：左侧平均指标 TP=2 领先，吞吐 2259 对比 2179 tok/s，平均 TTFT 25.3 对比 53.0 ms，平均 E2E 849 对比 995 ms；右侧尾延迟 PD 领先，P95 ITL 13.8 对比 8.2 ms（-41%），P99 ITL 24.6 对比 11.8 ms（-52%）。">

2026 年 4 月 20 日在 Azure `NC80adis_H100_v5`（`2× H100 NVL 95830 MiB`，NV12 NVLink）上基于 SGLang `0.5.10.post1` 与 NVIDIA Dynamo `1.0.1` + NIXL `1.0.1`（1024 输入 / 256 输出）的功能验证结果见 [`Disaggregated-LLM-Inference/`](Disaggregated-LLM-Inference/)：

| 实验项（2026-04-20） | 基线 / TP=2 | 变体 / PD 1P1D | 变化幅度 | 结论 |
|---|---:|---:|---|---|
| Qwen3-8B 高并发（200 @ 20 req/s） | 2259 tok/s，TTFT 25.3 ms，P99 ITL 24.6 ms | 2179 tok/s，TTFT 53.0 ms，P99 ITL 11.8 ms | 吞吐 -3.5%，TTFT +109%，P99 ITL -52% | TP=2 均值领先，PD 压低尾延迟 |
| Qwen2.5-32B-Instruct（100 @ 10 req/s） | 966 tok/s，TTFT 130 ms，P99 ITL 201 ms | 830 tok/s，TTFT 355 ms，P99 ITL 31 ms | 吞吐 -14%，TTFT +173%，P99 ITL -85% | 模型越大，PD 尾延迟收益越明显 |
| Qwen3-8B RadixAttention 前缀缓存（50 @ 5 req/s） | 冷缓存 TTFT 31.9 ms（清空对照 31.5 ms） | 热缓存 TTFT 18.7 ms（P99 53.2 → 26.1 ms） | 平均 TTFT -41%，P99 TTFT -51% | 单机零新增 GPU、性价比最高 |
| Qwen2.5-32B Chunked Prefill 开 vs 关（单卡） | 开启：749 tok/s，TTFT 369 ms，P99 ITL 680 ms | 关闭：618 tok/s，TTFT 1729 ms，P99 ITL 341 ms | 吞吐 -17%，TTFT 4.7x，P99 ITL -50% | 关闭分块预填充会导致 TTFT 恶化 4.7x |
| Qwen2.5-32B FP8 KV vs BF16 KV（单卡） | BF16：749 tok/s，TTFT 369 ms | FP8（`fp8_e5m2`）：741 tok/s，TTFT 393 ms | 吞吐 -1%，TTFT +6% | 1024 token 短上下文下无加速收益 |

局限：仅在单机 NVLink 上做了功能验证；TP=2 使用 `--backend sglang`，而 Dynamo 前端仅暴露 OpenAI 兼容接口 `--backend sglang-oai-chat`（估计附加 5–20 ms 接口开销）。

### 结果 5：高并发短生成稳定性：Qwen3-Reranker-0.6B

2025 年 9 月 22 日在 Azure `NC40ads_H100_v5`（`H100 NVL 94GB`）上测得的数据见 [`Qwen-Reranker/`](Qwen-Reranker/)（`server.py` 强制 `VLLM_USE_V1=0` + FA2）：

```text
[Concurrency 8, 80 requests]   TPS: 15.32, Docs/s: 765.92, Tokens/s: 24800.63 | Success: 100.0% | Avg: 516.16 ms, P95: 528.6 ms
[Concurrency 16, 160 requests] TPS: 15.07, Docs/s: 753.26, Tokens/s: 22688.26 | Success: 100.0% | Avg: 1055.31 ms, P95: 1277.12 ms
[Concurrency 32, 320 requests] TPS: 15.22, Docs/s: 760.84, Tokens/s: 25761.95 | Success: 100.0% | Avg: 2054.32 ms, P95: 2316.28 ms
[Concurrency 64, 640 requests] TPS: 15.00, Docs/s: 749.91, Tokens/s: 22887.34 | Success: 97.97% (627/640) | Avg: 3486.57 ms
[Concurrency 128, 1280 reqs]   TPS: 13.97, Docs/s: 698.38, Tokens/s: 21677.83 | Success: 91.72% (1174/1280) | P95: 17776.8 ms
```

同页记录的另一组压测在 C=16 达到 792.76 Docs/s（15.86 TPS，100.0% 成功）。生产上需要超过约 800 documents/s 的吞吐时，应横向多实例扩容，不要把单实例并发推过 C=32。

### 结果 6：Azure 上的 OpenAI OSS MXFP4 MoE 推理与微调

2025 年 8 月在 [`OAI-OSS-on-Azure/`](OAI-OSS-on-Azure/) 中对 `gpt-oss-20b`（24 层、总参 21B / 激活 3.6B、32 专家）与 `gpt-oss-120b`（36 层、总参 117B / 激活 5.1B、128 专家）的实测：

| 模型与 Azure 虚拟机 | 引擎与压测配置 | 吞吐 | 延迟 / TTFT | 说明 |
|---|---|---|---|---|
| `gpt-oss-20b` · NC H100 GPU VM | vLLM，2000 请求，C=256，`max_tokens=256` | 7645.2 tok/s（29.9 req/s） | p50 TTFT 2.271 s，p99 3.775 s | 总耗时 66.89 s |
| `gpt-oss-120b` · NC H100 GPU VM | vLLM，2000 请求，C=256，`max_tokens=128` | 4215.6 tok/s（32.9 req/s） | p50 TTFT 3.363 s，p99 4.800 s | 单卡 80GB+ H100 总耗时 60.73 s |
| `gpt-oss-20b` · NV A10 GPU VM | Ollama（MXFP4） | 45~55 tokens/s | TTFT < 1s | 另含 AKS Spot VM（KAITO）部署 |
| `gpt-oss-20b` · Azure CPU VM | CPU 推理 | < 10 tokens/s | 未记录 | 仅作功能回退验证 |

局限：LoRA 微调（`OAI-OSS-on-Azure/fine-tune-transfomers.ipynb`，1,000 条 `HuggingFaceH4/Multilingual-Thinking`、`r=8`、`lora_alpha=16`，单卡 H100 约 18 分钟）必须开启 `Mxfp4Config(dequantize=True)`；直接把 FP16 GGUF 量化为 MXFP4-MoE GGUF 会失败，反面与正面案例详见 [`OAI-OSS-on-Azure/`](OAI-OSS-on-Azure/)。

### 结果 7：Microsoft Fara-7B 视觉操作智能体部署与 HITL 验证

2025 年 11 月 27 日（部署与 6 个网页案例）与 2025 年 12 月 12 日（Magentic-UI HITL）在 Korea Central 的 Azure `NC40ads_H100_v5` 上验证，详情见 [`Fara-7B-Azure-Demo/`](Fara-7B-Azure-Demo/)：

| 指标或验证项 | 实测值 / 结果 | 条件 / 要求 |
|---|---|---|
| H100 94GB 显存占用 | 87GB / 95GB（91%） | `vllm serve` 配 `--max-model-len 32768 --gpu-memory-utilization 0.9`，端口 5000 |
| 推理耗时与 GPU 温度 | 单步 2–5 s，单任务 1–3 min；空闲 ~40°C，推理 ~55–65°C | 最低需 A100 40GB（`--max-model-len 8192`）；A10 24GB 显存不足 |
| 6 个网页自动化案例 | 6/6 成功（Tesla Model Y `$37,490`、Azure NC A100 v4 `$3.673/hr`、北京网签入口、表单自动填报、GitHub Fara 仓库、usa.gov） | Firefox + `Xvfb :99`，11 类 `computer_use` 动作 |
| Magentic-UI 交互式 HITL | 在 Microsoft `$483.47` 处调用 `pause_and_memorize_fact` 暂停，人工接管转向后查得 NVIDIA `$180.93` | 需修改 `_fara_web_surfer.py` 与 `connection.py` 共 3 处代码 |

局限：带强反爬策略的站点（Zillow、Realtor）会拦截访问，高频 Bing 搜索会触发验证码，`Fara-7B` 会拒绝涉及真实个人隐私的操作。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 第 1 步的离线测试 | 本机（Windows 上的 Python 3.13） | 不到 1 秒 | 不产生 Azure 费用 |
| 结果 1：`Qwen2.5-0.5B-Instruct` 的 Eager、批量扫描、CUDAGraph 与 3 次重复测试，2026 年 1 月 2–3 日 | 1 × A100 80GB PCIe、1 × H100 NVL 或 1 × RTX Pro 6000 Blackwell（开启 MIG）；Azure NC A100 v4、`NC40ads_H100_v5` 与 NC RTX Pro 6000V6 BSE 系列 | 未记录 | H100：每小时 6.98 美元（East US）；A100 与 RTX Pro 6000：未记录虚拟机规格 |
| 结果 1：`Qwen3-32B-FP8` 的 FA2 对比 FlashInfer 扫描，并发 1 到 512，2026 年 2 月 5 日 | Azure `Standard_NC40ads_H100_v5`，1 × H100 NVL 94 GB | 未记录 | 每小时 6.98 美元（East US） |
| 第 4 步：核函数微基准 `fair_benchmark.py` | 未记录 GPU 和虚拟机 | 未记录 | 未记录虚拟机规格 |
| 结果 2：vLLM 批量推理 LLaMA 3.1 70B，50 × 2k token 请求 | 8 块 GPU，未记录 GPU 型号和虚拟机 | 2 分 29 秒 | 未记录虚拟机规格 |
| 结果 3：`Qwen3-235B-A22B-FP8` 在 SGLang、vLLM V1 和 vLLM V0 上的测试，2026 年 2 月 5–11 日 | 2 × Azure `NC80adis_H100_v5`，4 × H100 NVL | 未记录 | 2 台虚拟机合计每小时 27.92 美元（East US） |
| 结果 3：客户工程团队在 SGLang 上做的负载测试，1,196 个请求，2026 年 2 月 11 日 | 同一组 2 × `NC80adis_H100_v5` | 11 分 22 秒 | 5.29 美元（East US） |
| 结果 3：`Qwen3.5-122B-A10B-FP8` 的 SGLang 测试 | 1 × Azure `NC80adis_H100_v5`，2 × H100 NVL | 未记录 | 每小时 13.96 美元（East US） |
| 结果 4：PD 分离验证脚本 `run_8b.sh` 与 `run_32b.sh`，2026 年 4 月 20 日 | Azure `NC80adis_H100_v5`，2 × H100 NVL | 未记录 | 每小时 13.96 美元（East US） |
| 结果 5：`Qwen3-Reranker-0.6B` 压测，2025 年 9 月 22 日 | Azure `NC40ads_H100_v5`，1 × H100 NVL 94 GB | 未记录 | 每小时 6.98 美元（East US） |
| 结果 6：`gpt-oss-20b` 的 vLLM 压测，2,000 个请求，C=256 | Azure NC H100 虚拟机，1 × H100 NVL | 66.89 秒 | 未记录虚拟机规格 |
| 结果 6：`gpt-oss-120b` 的 vLLM 压测，2,000 个请求，C=256 | Azure NC H100 虚拟机，1 × H100 NVL | 60.73 秒 | 未记录虚拟机规格 |
| 结果 6：用 Ollama 跑 `gpt-oss-20b` | Azure NV A10 虚拟机（2 × A10-24Q，测试只用了一块），以及 Azure `Standard_D16ls_v5`（CPU） | 未记录 | 未记录 A10 虚拟机规格；`Standard_D16ls_v5` 不在这里所用的 GPU 价格表里 |
| 结果 6：在 AKS 上用 KAITO 部署 `gpt-oss-20b` | 1 个 Spot GPU 节点 `Standard_NC24ads_A100_v4`，Southeast Asia（AKS 部署脚本的默认值） | 未记录 | 未记录 Spot 价格；按需目录价每小时 4.775 美元（Southeast Asia） |
| 结果 6：`gpt-oss-20b` 的 LoRA 微调，1,000 条样本，1 个 epoch | 1 块 GPU；笔记本按 1 × H100 80 GB 编写；未记录虚拟机规格 | 1,055.7 秒（17.6 分钟） | 未记录虚拟机规格 |
| 结果 7：部署 `Fara-7B` 并跑 6 个网页任务，2025 年 11 月 27 日 | Azure `NC40ads_H100_v5`，Korea Central | 每个任务 1 到 3 分钟（每步 2 到 5 秒） | 每个任务 0.16 到 0.47 美元（Korea Central） |
| 结果 7：Magentic-UI HITL 测试，2025 年 12 月 12 日 | Azure `NC40ads_H100_v5`，Korea Central | 未记录 | 每小时 9.423 美元（Korea Central） |

数据来源：离线测试的耗时是 2026 年 12 月 8 日实测的（`Ran 19 tests in 0.120s`，墙钟时间 0.25 秒）。其余耗时都来自本目录的记录：2 分 29 秒来自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 的基准表；11 分 22 秒来自 [`Qwen3-Inference-Benchmark/README-CN.md`](Qwen3-Inference-Benchmark/README-CN.md) 的客户负载测试；66.89 秒和 60.73 秒来自 [`OAI-OSS-on-Azure/readme.md`](OAI-OSS-on-Azure/readme.md) 的压测输出；1,055.7 秒来自 [`OAI-OSS-on-Azure/fine-tune-transfomers.ipynb`](OAI-OSS-on-Azure/fine-tune-transfomers.ipynb) 里的 `train_runtime`；每个任务和每一步的耗时来自 [`Fara-7B-Azure-Demo/README-CN.md`](Fara-7B-Azure-Demo/README-CN.md) 的性能数据。只有 Fara-7B 章节和 `OAI-OSS-on-Azure/readme.md` 里的 AKS 部署脚本写了区域，其余价格按 East US 计算。`results/*.json` 只记录每次运行的生成时间（0.85 到 12.36 秒），不含模型加载。`docs/EXPLANATION_CN.md` 里的示例日志显示，FA2 扫描在并发 512 这一步用了 2 分 22 秒，但日志里的请求数（512）与 `scripts/bench_0112.py` 在这个并发下实际发送的请求数（1,024）对不上，所以没有算作实测耗时。122B 章节说服务启动约需 10 分钟，`run_32b.sh` 最多等 720 秒让 32B 服务就绪，这两个都不是日志里记下的耗时。价格来自 Azure Retail Prices API（Linux，按需付费，2026 年 12 月 8 日读取）。以上费用不含存储、网络、虚拟机空闲时间和模型下载。

## 操作步骤

先在任意机器上运行离线单元测试，再按你手头的 Azure GPU 机型执行对应章节的实测步骤。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | sparse checkout 本目录并运行 19 项离线测试 | `git clone`，`python -m unittest discover -s tests -v` | < 10 秒 |
| 2 | Azure GPU 虚拟机（A100 / H100 / RTX Pro 6000） | 运行 FlashInfer 对比 FlashAttention 的 Eager、批量扫描、CUDAGraph 与稳健性脚本 | `python scripts/benchmark_vllm.py`、`scripts/benchmark_batch_sweep.py`、`scripts/benchmark_advanced.py`、`scripts/robust_test.py` | 未记录 |
| 3 | Azure `NC40ads_H100_v5`（1× H100 NVL） | 启动 `vllm/vllm-openai:v0.11.2` 容器部署 `Qwen3-32B-FP8` 并对比 FA2 与 FlashInfer | `docker run ... vllm/vllm-openai:v0.11.2`，`python3 scripts/bench_0112.py` | 约 30 秒预热 + 压测（总耗时未记录） |
| 4 | 已装 `flash-attn` 与 `flashinfer` 的 GPU 虚拟机 | 运行分页注意力核函数微基准（`page_size=256`） | `python fair_benchmark.py` | 未记录 |
| 5 | Azure `NC80adis_H100_v5`（2× H100 NVL） | 运行 8B 与 32B 的 SGLang / NVIDIA Dynamo PD 分离功能验证脚本 | `bash Disaggregated-LLM-Inference/scripts/run_8b.sh`，`bash Disaggregated-LLM-Inference/scripts/run_32b.sh` | 32B 冷启动约 10 分钟（全套件总耗时未记录） |
| 6 | 各章节对应的 Azure GPU 虚拟机 | 运行 Qwen3.5-122B SGLang 压测、Qwen-Reranker 服务端/客户端，或 Fara-7B vLLM | 见下方第 6 步命令 | 122B 启动约 10 分钟；Fara-7B 单任务 1–3 分钟 |

前置条件：

- **离线测试（第 1 步）。** 仅需 Python 3 标准库，在 Windows Python 3.13 下通过（[docs/TESTING_CN.md](docs/TESTING_CN.md#离线单元测试)）。无需 GPU、Azure 账号或第三方依赖。
- **注意力后端压测（第 2–4 步）。** NVIDIA A100 80GB（SM80）、H100 NVL 94GB（SM90）或 RTX PRO 6000 Blackwell 96GB（SM120）；Python 3.11+、CUDA 12.4/12.8；依赖见 [`requirements.txt`](requirements.txt)（`vllm>=0.10.2`、`torch>=2.5.0`、`flashinfer>=0.5.3`、`flash-attn>=2.8.0`）。在 vLLM 0.11.2 跑 `Qwen3-32B-FP8` 时请使用 Docker，不要 `pip install`。
- **各章节实测（第 5–6 步）。** `Disaggregated-LLM-Inference/` 需 2× H100 NVL（`NC80adis_H100_v5`）、SGLang `0.5.10.post1`、`ai-dynamo 1.0.1`、`nixl 1.0.1`、NATS、etcd；`Qwen3-Inference-Benchmark/` 235B 需 2 台 `NC80adis_H100_v5`（4× H100 NVL），122B 需 1 台 `NC80adis_H100_v5`；`Qwen-Reranker/` 与 `Fara-7B-Azure-Demo/` 需 1 台 `NC40ads_H100_v5`；`OAI-OSS-on-Azure/` 涉及 NV A10、CPU VM 与 NC H100。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/vLLM-Architecture-and-Inference-Engines
cd Deep-Learning/vLLM-Architecture-and-Inference-Engines

python -m unittest discover -s tests -v
```

预期输出：

```text
Ran 19 tests in <n>s

OK
```

### 2. 运行 FlashInfer 对比 FlashAttention 的 vLLM 基准脚本

按 [`requirements.txt`](requirements.txt) 安装依赖后，依次运行 [`scripts/benchmark_vllm.py`](scripts/benchmark_vllm.py)、[`scripts/benchmark_batch_sweep.py`](scripts/benchmark_batch_sweep.py)、[`scripts/benchmark_advanced.py`](scripts/benchmark_advanced.py) 和 [`scripts/robust_test.py`](scripts/robust_test.py)：

```bash
pip install -r requirements.txt

python scripts/benchmark_vllm.py --model Qwen/Qwen2.5-0.5B-Instruct --output results_eager.json
python scripts/benchmark_batch_sweep.py --quick --output batch_sweep.json
python scripts/benchmark_advanced.py --output advanced.json
python scripts/robust_test.py --output robust.json
```

`scripts/benchmark_vllm.py` 的预期输出格式：

```text
=== Summary ===
FlashInfer:     <n> tok/s
FlashAttention: <n> tok/s
Winner: FlashAttention (+<p>%)
```

### 3. 用 vLLM 0.11.2 Docker 在 H100 NVL 上压测 Qwen3-32B-FP8

在 8088 端口启动 `vllm/vllm-openai:v0.11.2` 容器（默认 `FLASH_ATTN`，测试 FlashInfer 时加 `-e VLLM_ATTENTION_BACKEND=FLASHINFER`），等待 30 秒预热后运行 [`scripts/bench_0112.py`](scripts/bench_0112.py)（需要单请求加并发扫测时改用 [`scripts/full_bench.py`](scripts/full_bench.py)）：

```bash
curl http://localhost:8088/v1/models
python3 scripts/bench_0112.py --url http://localhost:8088 --model /models/Qwen3-32B-FP8
```

预期输出节选（2026 年 2 月 5 日 FA2 实测日志）：

```text
[2026-02-05 10:17:45] Completed 512 requests
[2026-02-05 10:17:45] Results:
  - QPS: 6.22
  - TTFT: 1116.3 ms
  - Throughput: 4022.6 tokens/sec
  - Total tokens: 524288
```

### 4. 运行核函数级分页注意力微基准

运行 [`fair_benchmark.py`](fair_benchmark.py)（FlashAttention-2 与 FlashInfer 统一固定在 `BATCH_SIZE=32`、`SEQ_LEN=512`、`PAGE_SIZE=256`、`WARMUP_ITERS=10`、`BENCHMARK_ITERS=100`）：

```bash
python fair_benchmark.py
```

预期输出格式：

```text
============================================================
RESULTS SUMMARY
============================================================
FA2 Paged:       <n> ms, <m> GB
FlashInfer Paged: <n> ms, <m> GB
```

### 5. 运行 2× H100 NVL PD 分离功能验证脚本

按 [`Disaggregated-LLM-Inference/`](Disaggregated-LLM-Inference/) 完成环境准备后，执行 8B 与 32B 验证脚本：

```bash
bash Disaggregated-LLM-Inference/scripts/run_8b.sh
bash Disaggregated-LLM-Inference/scripts/run_32b.sh
```

预期结束标记：

```text
========== 8B All Done ==========
========== 32B All Done ==========
```

### 6. 运行各章节专项推理验证

先按对应章节 README 完成环境安装，再运行记录的入口命令：

```bash
# Qwen3.5-122B-A10B-FP8（2× H100 NVL，TP=2，SGLang 8000 端口）
python3 Qwen3-Inference-Benchmark/Qwen3.5-122B-Azure-vs-AWS-Benchmark/scripts/sglang_bench_122b.py --url http://localhost:8000 --mode all --max-concurrency 512 --runs 3

# Qwen3-Reranker-0.6B（1× H100 NVL，server.py 固定 VLLM_USE_V1=0）
python Qwen-Reranker/server.py
python Qwen-Reranker/client.py

# Fara-7B vLLM 服务（1× H100 NVL，5000 端口）
vllm serve ./model_checkpoints/fara-7b --port 5000 --dtype auto --max-model-len 32768 --gpu-memory-utilization 0.9 --served-model-name microsoft/Fara-7B --trust-remote-code
```

预期验收信号：`Qwen3.5-122B` 输出 `Function Calling: 5/5` 与 `Stability: 516/516`；`Qwen-Reranker/client.py` 输出约 `765-792 Docs/s` 并写入 `h100_reranker_test_results_<timestamp>.csv`；`Fara-7B` 对 `curl http://localhost:5000/v1/models` 返回 `microsoft/Fara-7B`。`gpt-oss-20b` / `gpt-oss-120b` 命令与 LoRA 笔记本见 [`OAI-OSS-on-Azure/`](OAI-OSS-on-Azure/)。

### 某一步停下来时

| 现象 | 处理方式 |
|---|---|
| `ERROR: Cannot install vllm==0.11.2 because: huggingface_hub 0.32.0 requires transformers>=4.45.0` | 改用官方预锁依赖镜像 `vllm/vllm-openai:v0.11.2`，不要直接 `pip install vllm==0.11.2` |
| `fair_benchmark.py` 输出 `flash-attn: NOT INSTALLED` 或 `flashinfer: NOT INSTALLED` | 按 `requirements.txt` 安装匹配 GPU 架构的包；Blackwell SM120 可能需要从源码编译 `flashinfer>=0.6.0rc2` |
| 吞吐比 CUDAGraph 数值低 2–2.5x | 生产压测移除 `enforce_eager=True`，Eager 模式会关闭 CUDAGraph 捕获 |
| `scripts/bench_0112.py` 报 `Warmup failed!` 或 `Concurrency=<n> failed` | 用 `curl http://localhost:8088/v1/models` 检查服务并确保 `--model` 与实际服务模型 ID 完全一致 |
| vLLM V1（`v0.11.2`）在 `PP>1` 并发 ≥128 时崩溃或卡死（`_accelerator_group` / Ray compiled DAG 报错） | 降级至 `vLLM v0.10.1` 并设 `VLLM_USE_V1=0`（v0.11+ 中该变量无效），或改用 SGLang |
| Azure 多节点启动卡死或吞吐低约 10% | 设置 `NCCL_SOCKET_IFNAME=eth0` 和 `NCCL_IB_DISABLE=1`，避免 NCCL 误选 `docker0` |
| SGLang `PP>1` 报 `AssertionError: not compatible with PP` 或 NCCL CUDA-graph 错误 | 保留 `--disable-radix-cache`，去掉 `--enable-mixed-chunk`、`--kv-cache-dtype fp8_e4m3`、`--num-continuous-decode-steps 2` 和 `NCCL_ALGO=Tree` |
| `Qwen3-Reranker-0.6B` 高并发下触发 `SIGABRT`（`assert(!_current_out)`）崩溃 | 保持 `VLLM_USE_V1=0`（如 `Qwen-Reranker/server.py`），单实例并发控制在 C=8–32，超出需横向多实例扩容 |
| `Disaggregated-LLM-Inference/scripts/run_8b.sh` 或 `run_32b.sh` 输出 `ERROR: not ready after <t>s` | 检查 `/tmp/sglang.log`、`/tmp/prefill.log` 和 `/tmp/decode.log`；32B 冷启动约需 10 分钟（`WAIT=720`） |
| `Fara-7B` 在 24GB 显卡 OOM，或 Magentic-UI 遇到 `pause_and_memorize_fact` 直接终止任务 | 改用 A100 40GB（`--max-model-len 8192`）或 H100 80GB+（`--max-model-len 32768`），并按 [`Fara-7B-Azure-Demo/`](Fara-7B-Azure-Demo/) 打齐 3 处代码补丁 |
