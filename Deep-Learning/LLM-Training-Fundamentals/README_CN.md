# 大模型训练基础：并行策略、混合精度、优化器、数据清洗与预训练

[![领域](https://img.shields.io/badge/%E9%A2%86%E5%9F%9F-Deep%20Learning-0078D4)](../README.MD)
[![章节](https://img.shields.io/badge/%E7%AB%A0%E8%8A%82-9%20%E7%AB%A0-0078D4)](#目的)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-A100%20%C2%B7%20H100%20%C2%B7%20H200-0078D4)](#实现效果)
[![日期](https://img.shields.io/badge/%E6%97%A5%E6%9C%9F-2024--08%20%E8%87%B3%202026--03-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-18%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

一次大语言模型训练能不能装进显存、能不能按时跑完，取决于 9 项彼此关联的工程选择：权重和数据怎么切到多张 GPU 上，MoE 模型的 token 怎么跨卡搬运，哪些算子保持 FP32、哪些降到低精度，优化器状态怎样放进单卡显存，变长序列怎样在不浪费填充算力的前提下拼批，预训练用哪种阶段与框架，原始网页归档怎样洗成训练语料，以及多节点 InfiniBand 集群怎样调度。本专题目录合并了 9 个章节，每项选择一章：

1. DP、TP、PP 与 ZeRO 分别怎样切分模型状态，NCCL 如何在节点内和跨节点协调 GPU 通信？见 [Distributed-Training-Parallelism-Guide](Distributed-Training-Parallelism-Guide/)。
2. MoE 模型做专家并行时，DeepSeek 的 DeepEP 如何在训练和解码阶段跨 GPU 搬运 token？见 [DeepEP](DeepEP/)。
3. 训练里哪些算子需要 FP32、哪些可以用 FP16、BF16 或 FP8，Microsoft MS-AMP 如何用动态 loss scaling 保持数值稳定？见 [Automatic-Mixed-Precision-in-AI](Automatic-Mixed-Precision-in-AI/)。
4. AdamW 优化器状态占多少显存，8-bit 量化与分页机制怎样让单卡完成微调？见 [Optimizers](Optimizers/)。
5. 无填充（padding-free）拼批怎样消除填充 token 计算开销又避免序列串扰，它和 padding、packing 相比如何？见 [Padding-Free](Padding-Free/)。
6. 从头预训练、继续预训练（CPT）和指令预训练在数据形态、参数更新和合成指令生成上有什么区别？见 [Pre-Training-Methods-Explained](Pre-Training-Methods-Explained/)。
7. 用 Megatron-DeepSpeed（GPT-2 345M）或 Hugging Face Nanotron（TinyLlama）怎样配置并跑通预训练任务？见 [Pretraining-Frameworks-Megatron-Nanotron](Pretraining-Frameworks-Megatron-Nanotron/)。
8. 怎样用 DataTrove 从 Common Crawl WARC 网页归档里过滤、去重并抽检高质量预训练语料？见 [Make-High-Quality-Dataset-From-WARC](Make-High-Quality-Dataset-From-WARC/)。
9. 多节点 InfiniBand AI 训练如何用 Azure CycleCloud 搭配 Slurm 编排，它与裸 GPU VM 和 Azure Machine Learning 各自适合什么场景？见 [Azure-CycleCloud-for-AI-Training](Azure-CycleCloud-for-AI-Training/)。

查看全部 9 章的核验数据请跳至 [实现效果](#实现效果)，拉取目录并运行离线测试和脚本请跳至 [操作步骤](#操作步骤)，离线测试覆盖范围见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。微调与对齐见 [LLM-Fine-Tuning-and-Alignment](../LLM-Fine-Tuning-and-Alignment/)；强化学习见 [LLM-RL-Training-and-Reasoning](../LLM-RL-Training-and-Reasoning/)。

<img src="Distributed-Training-Parallelism-Guide/images/parallelism_overview.png" width="900" alt="并行策略总览示意图，对比 4 层模型在 2 张 GPU 上采用 Data Parallelism (DP)、Tensor Parallelism (TP) 和 Pipeline Parallelism (PP) 的切分方式：DP 在每张卡保留全部 4 层并对梯度做 AllReduce；TP 在同一批数据上把每层权重切成左右两半并逐层 AllReduce；PP 把第 0、1 层放在 GPU 0、第 2、3 层放在 GPU 1，通过点对点传输传递激活值。">

图里画的是：4 层模型在 2 张 GPU 上采用 Data Parallelism（完整权重、切分数据批次、梯度 AllReduce）、Tensor Parallelism（逐层切分权重、输入同一批次、每层 AllReduce）和 Pipeline Parallelism（按层划分阶段、点对点传递激活）的对比。该图是作者通过 [Distributed-Training-Parallelism-Guide/generate_diagrams.py](Distributed-Training-Parallelism-Guide/generate_diagrams.py) 生成的原创解释图。

开始之前要知道 4 点：

- **合并方式与原始日期。** 9 个章节在 2026-12-07 之前都是独立仓库目录，并入此处时原文件未改动；Automatic-Mixed-Precision-in-AI 里有两处 2026-12-09 的更正，已在正文中标明。章节日志和页眉里明确记录的时间跨度为 2024-08 至 2026-03（WARC 清洗日志 2024-08-14 至 2024-08-15、Nanotron 日志 2024-08-31、MS-AMP 日志 2024-09-23、Azure CycleCloud 文档更新 2026-03-11）；其余 5 章正文未写实验日期（当前公开仓库历史中的首次提交日期为 2026-06-15）。
- **时点版本边界。** 章节里的库版本、容器镜像与产品说明均以写作当时为准（例如 `nvcr.io/nvidia/pytorch:21.10-py3`、`23.10-py3`、`msamp 0.4.0`、`transformers 4.44.2`、`cyclecloud-slurm 4.0.6`、`Slurm 25.05.5`，以及第 2 章写作当时关于 DeepSeek 公开仓库尚无 FP8 训练代码的说明）。复用命令前请对照上游最新文档。
- **证据类型边界。** 第 3、4、5、6、7、8 章包含在 Azure GPU VM（`Standard_NC24ads_A100_v4` 或 `NC40ads_H100_v5`）上的实测日志或训练截图；第 1、2、9 章以架构分析、显存公式、引用基准表与集群设计为主，目录内不含本地原始 GPU 日志。
- **离线测试与 Git LFS。** 运行 `python -m unittest discover -s tests -v` 会执行 18 项离线测试，在不依赖 GPU 和网络的条件下核对 9 个章节目录、汇总数字与章节原文的一致性、第 8 章样本 JSONL 统计以及 Python 脚本语法。章节图片与 `Make-High-Quality-Dataset-From-WARC/warc.paths.gz` 由 Git LFS 管理，使用二进制文件前需执行 `git lfs pull`。

## 实现效果

按章节顺序，9 个结果：

1. [并行策略显存与 NCCL 通信开销](#结果-1并行策略显存与-nccl-通信开销)：FP16 + Adam 标准 DP 每卡每参数占 16 bytes；4 卡场景下 ZeRO Stage 1、2、3 分别节省约 56%、66%、75% 显存（ZeRO-3 通信量为 3P，是经典 DP 的 1.5×）；94 层模型做 TP 单次前向需要 188 次 AllReduce，Llama-3 405B 在 16,384 张 H100 上采用 TP=8、PP=4、DP=512。
2. [DeepEP 专家并行吞吐与解码延迟](#结果-2deepep-专家并行吞吐与解码延迟)：章节对比表记录，Top-8 训练吞吐在 8 × 1 GPU 上由 NCCL 的 190 k 提升到 300 k train-tokens/s/GPU（1.58×），在 64 × 8 GPU 上由 1.46 M 提升到 2.33 M（1.60×）；batch=128 单 token 解码延迟在 8 专家 NVLink 上从 0.78 ms 降至 0.38 ms，256 专家 RDMA 上从 1.23 ms 降至 0.45 ms；8 卡空闲率从 39 % 降至 4 %。
3. [混合精度划分与 MS-AMP 0.4.0 实测日志](#结果-3混合精度划分与-ms-amp-040-实测日志)：2024-09-23 使用 `msamp 0.4.0` 实测，MNIST O2 跑 4 个 epoch 测试准确率达 9879/10000（99%，平均 loss 0.0343）；DeepSpeed CIFAR-10 三组 FP16/MS-AMP 配置测试准确率均为 55 %，O3 + Transformer Engine 配置为 50 %，溢出时动态 loss scale 从 32768 自动下调至 16384。
4. [AdamW 显存开销、8-bit 量化与分页机制](#结果-4adamw-显存开销8-bit-量化与分页机制)：Llama 3.1 8B（8.03B 参数）的 FP32 AdamW 需保存 16.06B 状态值，占 64.24 GB 显存；8-bit 量化把优化器状态从约 64 GB 压到 16 GB；在 40 GB 单卡上只有启用分页优化器能避免 OOM，章节共列举 30 种可指定优化器。
5. [H100 NVL 上的 padding-free 与 padding、packing 对比](#结果-5h100-nvl-上的-padding-free-与-paddingpacking-对比)：在 `NC40ads_H100_v5`（显存上限 93.115 GB、预留 17.074 GB）上用 Llama 3.1 8B 微调 120,000 条样本，`padding-free` 在 30/235 步耗时 22m41s、速度 0.02 it/s（预计剩余 2h46m7s），高于 `padding`（0.01 it/s，剩余 5h4m00s）和 `packing`（65,934 条拼接样本、129 步、0.01 it/s，剩余 4h2m20s）。
6. [从头预训练、CPT 与指令预训练对比](#结果-6从头预训练cpt-与指令预训练对比)：GPT-2 从头预训练在 `wikitext-2-raw-v1` 上跑 5 个 epoch 生成 `checkpoint-2870`；CPT 用无标注的 `HuggingFaceFW/fineweb-edu`（1.28B 行、`sample-10BT`）配 LoRA 秩 128 与可训练词嵌入；指令预训练用基于 Mistral-7B 的 synthesizer 从 RefinedWeb 的 200M 片段（200B tokens）生成 200M 条指令-回答对。
7. [Megatron-DeepSpeed GPT-2 与 Nanotron TinyLlama 实测](#结果-7megatron-deepspeed-gpt-2-与-nanotron-tinyllama-实测)：Megatron-DeepSpeed 4 卡（TP=4、ZeRO-3）预训练 GPT-2 345M 完成 5000 次迭代，验证 loss 5.667873E+00、测试 loss 5.806615E+00、吞吐 6.159 samples/s（4.94 TFLOPs）；Nanotron 于 2024-08-31 单卡跑 12.4K 参数 TinyLlama 15 步，lm loss 从 5.32 降至 5.22，最高 58.7K tokens/s/GPU。
8. [DataTrove WARC 清洗与 MinHash 去重漏斗](#结果-8datatrove-warc-清洗与-minhash-去重漏斗)：2024-08-14 清洗单个 `CC-MAIN-2023-23` WARC 分片用时 26 分钟 36 秒，将 34019 篇原始文档依次筛至 5728 篇（URL 33834、Trafilatura 27384、英文 10884、Gopher 重复 8161、Gopher 质量 5728）；64-bit MinHash 再去重 180 篇保留 5548 篇（token 数由 3989039 降至 3943328），`after.jsonl` 存有 4 条记录（10,228 个 token）。
9. [Azure CycleCloud + Slurm 集群规格与选型边界](#结果-9azure-cyclecloud--slurm-集群规格与选型边界)：截至 2026-03-11，CycleCloud Workspace for Slurm 可在 3 分钟内建好完整 Slurm 环境，覆盖 9 × `ND96isr_H200_v5`（72 GPUs，单卡 141GB HBM3e 与 400Gb/s IB，单节点聚合 3.2 Tb/s）等场景，文中记录版本为 `cyclecloud-slurm 4.0.6`、`Slurm 25.05.5`、`PMIx 4.2.9` 与 `CycleCloud 8.8+`。

数据来源：以上全部数字取自 2026-12-07 原样并入本目录的 9 个章节——[Distributed-Training-Parallelism-Guide](Distributed-Training-Parallelism-Guide/)、[DeepEP](DeepEP/)、[Automatic-Mixed-Precision-in-AI](Automatic-Mixed-Precision-in-AI/)、[Optimizers](Optimizers/)、[Padding-Free](Padding-Free/)、[Pre-Training-Methods-Explained](Pre-Training-Methods-Explained/)、[Pretraining-Frameworks-Megatron-Nanotron](Pretraining-Frameworks-Megatron-Nanotron/)、[Make-High-Quality-Dataset-From-WARC](Make-High-Quality-Dataset-From-WARC/)（含 [after.jsonl](Make-High-Quality-Dataset-From-WARC/after.jsonl)）与 [Azure-CycleCloud-for-AI-Training](Azure-CycleCloud-for-AI-Training/)——离线核验方式见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

### 结果 1：并行策略显存与 NCCL 通信开销

[Distributed-Training-Parallelism-Guide](Distributed-Training-Parallelism-Guide/) 拆解了 FP16 权重（2 bytes）、FP16 梯度（2 bytes）和 FP32 Adam 状态（12 bytes）组成的标准 DP 显存账（每参数 16 bytes），并对比了 N 张 GPU 上各阶段 ZeRO 分片：

| 并行阶段 | 每卡显存 | 4 卡相对 DP 节省 | 每步通信量 | 带宽要求 |
|---|---|---|---|---|
| 经典 DP | 16P | 0%（基线） | 2P（1×） | 中等（以太网 / IB） |
| ZeRO-1（优化器状态） | 4P + 12P/N | 约 56% | 2P（1×） | 中等 |
| ZeRO-2（优化器状态 + 梯度） | 2P + (2P + 12P)/N | 约 66% | 2P（1×） | 中等 |
| ZeRO-3（状态 + 梯度 + 参数） | 16P/N | 约 75% | 3P（1.5×） | 高（每层前向/反向 AllGather） |

在模型并行方面，94 层 Transformer 采用 TP 时每层需 2 次 AllReduce（单次前向 188 次），因此 TP 限于节点内 NVLink（300–900 GB/s）。章节引用 Meta Llama-3 405B 在 16,384 张 H100 上的 3D 并行配置：TP=8、PP=4（上下文扩展阶段 16）、DP=512（上下文扩展阶段 128）。范围边界：本章为显存公式与架构原理拆解，目录内不含本地多节点 NCCL 实测日志。

### 结果 2：DeepEP 专家并行吞吐与解码延迟

[DeepEP](DeepEP/) 围绕 DeepSeek-V3/R1 架构（61 层 Transformer：3 层 Dense + 58 层 MoE；每 MoE 层 256 个路由专家 + 1 个共享专家；Prefill 采用 EP32 / 32 GPU，Decode 采用 EP144 / 144 GPU），说明 DeepEP 如何用分桶、FP8 压缩和异步 NVLink/RDMA P2P 算子（训练与预填充用 `normal`，解码用 `low-latency`）替换阻塞式 NCCL All-to-All：

| 负载指标 | 规模 | NCCL 基线 | DeepEP 结果 | 对比变化 |
|---|---|---:|---:|---|
| 训练吞吐（top-8，train-tokens/s/GPU） | 8 × 1 GPU，8 专家 | 190 k | 300 k | 1.58× |
| 训练吞吐（top-8，train-tokens/s/GPU） | 64 × 8 GPU，64 专家 | 1.46 M | 2.33 M | 1.60× |
| 单 token 解码延迟（batch = 128） | 8 专家，节点内 NVLink | 0.78 ms | 0.38 ms（DeepEP-LL） | normal 为 0.52 ms |
| 单 token 解码延迟（batch = 128） | 256 专家，跨节点 RDMA | 1.23 ms | 0.45 ms（DeepEP-LL） | normal 为 0.74 ms |

8 卡火焰图对比中，GPU 空闲率由 39 % 降至 4 %。范围边界：章节以汇总表记录上述数据，未附原始集群日志或测试日期，且同章前半部分包含 DeepSeek-R1 GRPO、FlashMLA、DeepGEMM、DualPipe/EPLB 与 3FS 说明。

### 结果 3：混合精度划分与 MS-AMP 0.4.0 实测日志

[Automatic-Mixed-Precision-in-AI](Automatic-Mixed-Precision-in-AI/) 说明规约类算子（Sum、Mean、Softmax、Normalization、Variance、L1/L2 Norm）为何需保留 FP32（8 位指数、23 位尾数），而矩阵乘与卷积可用 FP16（5 位指数、10 位尾数）或 FP8。2024-09-23 在 `nvcr.io/nvidia/pytorch:23.10-py3` 容器中使用 `msamp 0.4.0` 实测的日志结果如下：

| 实验（2024-09-23，`msamp 0.4.0`） | 命令 / 配置 | 日志测试结果 | 动态缩放与备注 |
|---|---|---|---|
| MNIST（60,000 训练样本，4 个 epoch） | `python mnist.py --enable-msamp --opt-level=O2` | 9879/10000（99%），平均 loss 0.0343 | 第 1 个 epoch 为 9818/10000（98%，0.0538） |
| CIFAR-10 DeepSpeed 基线 | `ds_config.json` | 10,000 张测试图准确率 55 % | 溢出时 loss scale 32768 → 16384 |
| CIFAR-10 DeepSpeed + MS-AMP | `ds_config_msamp.json` | 10,000 张测试图准确率 55 % | 溢出时 loss scale 65536 → 32768 → 16384 |
| CIFAR-10 DeepSpeed ZeRO + MS-AMP | `ds_config_zero_msamp.json` | 10,000 张测试图准确率 55 % | 记录 2 个 epoch |
| CIFAR-10 ZeRO-2 + TE + MS-AMP O3 | `ds_config_zero_te_msamp.json` | 10,000 张测试图准确率 50 % | `FP8VisionTransformer`；scale 65536 → 32768 |

范围边界：仅包含单卡 MNIST 与 2 epoch CIFAR-10 验证日志；多卡 MSCCL 编译耗时（A100 约 40 分钟、H100 约 7 分钟）取自上游安装说明，未在多节点日志中复测。

### 结果 4：AdamW 显存开销、8-bit 量化与分页机制

[Optimizers](Optimizers/) 以 Llama 3.1 8B（8.03B 参数）为例推导 AdamW 显存：一阶矩与二阶矩共需 16.06B 个 FP32 状态值（每值 4 字节），仅优化器状态就占 64.24 GB。章节列出了 30 种可指定优化器（从 `adamw_hf` 到 `adalomo`），并在 Azure `Standard_NC24ads_A100_v4`（NVIDIA A100 80GB PCIe）上用 `timdettmers/openassistant-guanaco`（`bf16=True`、`max_seq_length=512`、单卡 batch 1、梯度累积 32）对比了 4 种配置：

| 优化器配置 | 状态精度与存储方式 | 章节正文结论 |
|---|---|---|
| `adamw_torch` | FP32（理论状态 64.24 GB） | 超过 40 GB，无法在 40 GB 单卡上完整微调 Llama 3.1 8B |
| `adamw_8bit` | INT8（状态由约 64 GB 降至 16 GB） | 学习曲线与 32-bit AdamW 基本一致 |
| `paged_adamw_32bit` | FP32 + CUDA 统一内存分页 | 可在 40 GB 单卡上完成训练且不发生 OOM |
| `paged_adamw_8bit` | INT8 + CUDA 统一内存分页 | 可在 40 GB 单卡上完成，训练速度高于 `paged_adamw_32bit` |

范围边界：具体峰值显存与耗时柱状数值仅存在于该章的两张 WebP 配图中，未转录为文本日志或 CSV；章节未记录实验日期。

### 结果 5：H100 NVL 上的 padding-free 与 padding、packing 对比

[Padding-Free](Padding-Free/) 在 Azure `NC40ads_H100_v5`（NVIDIA H100 NVL 94GB；日志显存上限 93.115 GB，预留 17.074 GB）上用 `meta-llama/Llama-3.1-8B`（LoRA `r=16`、`max_seq_length=1024`、`paged_adamw_8bit`）与 `allenai/tulu-3-sft-mixture`，对比了 3 种 TRL 批处理策略（`padding-free` 通过 `cu_seqlens` 配合 `flash_attention_2` 隔离边界）：

| 批处理方式 | 样本数 | 日志进度 | 已用时间 | 预计剩余 | 速度 | Epoch 进度 |
|---|---:|---|---:|---:|---:|---:|
| `packing` | 65,934 | 3 / 129 步 | 1m55s | 4h2m20s | 0.01 it/s | 约 2% |
| `padding` | 120,000 | 3 / 235 步 | 1m18s | 5h4m00s | 0.01 it/s | 约 1% |
| `padding-free` | 120,000 | 30 / 235 步 | 22m41s | 2h46m7s | 0.02 it/s | 约 12% |

范围边界：三组数据取自第 1 个 epoch 前 1%–12% 的进度条估算，未给出跑完整个 epoch 的实际总耗时；当 `batch_size = 1` 或输入为等长短文本时，padding-free 不产生收益。

### 结果 6：从头预训练、CPT 与指令预训练对比

[Pre-Training-Methods-Explained](Pre-Training-Methods-Explained/) 在 Azure `NC40ads_H100_v5`（NVIDIA H100 NVL 94GB）语境下，用三组代码对比 3 种预训练路线：

| 方法 | 权重起点 | 章节所用数据集 | 关键配置与产物 |
|---|---|---|---|
| 从头预训练（PT） | 随机初始化（`GPT2Config()`） | `wikitext-2-raw-v1` | `GPT2LMHeadModel`，5 个 epoch，batch size 64，lr `5e-4`，产出 `checkpoint-2870` |
| 继续预训练（CPT） | 预训练 4-bit Llama-3-8B | `HuggingFaceFW/fineweb-edu`（1.28B 行；`sample-10BT` 前 10%） | Unsloth rsLoRA 秩 `r = 128`，同时更新 `embed_tokens` 与 `lm_head`，`max_steps = 2000`，`embedding_learning_rate = 1e-6` |
| 指令预训练 | 预训练或原始语料 + 合成器 | RefinedWeb 200M 片段（200B tokens）与 `Yahoo-Finance-News-Sentences` 样例 | Microsoft `instruction-synthesizer`（Mistral-7B）生成 200M 条问答对（PT 用 `M = 2`，CPT 用 `M = 3`） |

范围边界：只有 GPT-2 预训练附有运行截图（`wx-61c27553cdef.webp`）；Unsloth CPT 与指令合成部分提供代码和样例输出，不含下游评测分数。

### 结果 7：Megatron-DeepSpeed GPT-2 与 Nanotron TinyLlama 实测

[Pretraining-Frameworks-Megatron-Nanotron](Pretraining-Frameworks-Megatron-Nanotron/) 记录了两套框架的预训练实操结果：Megatron-DeepSpeed 跑在 4 张 Tesla T4 上，每张 16384 MiB（2023-11-11 的 nvidia-smi 截图，而章节环境表写的是 `NC40ads_H100_v5`）；Nanotron 跑在 Azure `NC40ads_H100_v5` 的 1 张 H100 NVL 上：

| 框架运行 | 模型与数据集 | 日志训练结果 | 吞吐指标与日期 |
|---|---|---|---|
| Megatron-DeepSpeed（`nvcr.io/nvidia/pytorch:21.10-py3`，4 卡 TP=4 + ZeRO-3，FP16） | GPT-2 345M（24 层、hidden 1024、16 头），`oscar-1GB` | 5000 次迭代；末次训练 lm loss `5.879755E+00`，验证 `5.667873E+00`，测试 `5.806615E+00`，梯度范数 0.987 | 6.159 samples/s，4.94 TFLOPs，0 次 skipped/NaN（日志截图显示训练于 2023-11-11 17:19:45 结束） |
| Hugging Face Nanotron（单卡，`dp=1, pp=1, tp=1`，BF16） | TinyLlama 12.4K 参数（2 层、`hidden_size=16`），`stas/openwebtext-10k` | 15 步（Stable 1–9 + Annealing 10–15），消耗 7.68K tokens；lm loss 5.32 → 5.22；保存 `checkpoints/10` | 稳态 54.4K–58.7K tokens/s/GPU，日志日期 2024-08-31 |

范围边界：Megatron-DeepSpeed 运行前需注释 `megatron/model/fused_softmax.py` 第 191 行断言；Nanotron 运行采用 12.4K 参数调试配置与 `robot-test/dummy-tokenizer-wordlevel`。

### 结果 8：DataTrove WARC 清洗与 MinHash 去重漏斗

[Make-High-Quality-Dataset-From-WARC](Make-High-Quality-Dataset-From-WARC/) 记录了 2024-08-14 与 2024-08-15 对单个 Common Crawl 分片（`CC-MAIN-2023-23`、`00000.warc.gz`，8 本地任务）的完整 DataTrove 清洗日志：

| 清洗阶段 | 脚本 | 输入文档数 | 输出文档数 | 过滤数 | 日志耗时 |
|---|---|---:|---:|---:|---|
| WarcReader → URLFilter | `process_common_crawl_dump.py` | 34019 | 33834 | 186 | 合计 38 秒 |
| Trafilatura 正文抽取 | `process_common_crawl_dump.py` | 33834 | 27384 | 4168 | 20 分 12 秒（75.94%） |
| LanguageFilter（英文） | `process_common_crawl_dump.py` | 27384 | 10884 | 16500 | 14 秒 |
| GopherRepetitionFilter | `process_common_crawl_dump.py` | 10884 | 8161 | 2723 | 3 分 27 秒 |
| GopherQualityFilter | `process_common_crawl_dump.py` | 8161 | 5728 | 2433 | 2 分钟 |
| 64-bit MinHash（Stage 4） | `minhash_deduplication.py` | 5728 | 5548 | 180 | 9 秒（Task 0）；token 数 3989039 → 3943328 |

基础过滤总用时 26 分钟 36 秒。[Make-High-Quality-Dataset-From-WARC/after.jsonl](Make-High-Quality-Dataset-From-WARC/after.jsonl) 中保存的 4 条最终样本共 40,103 字符、10,228 个 token，与句子去重阶段输出日志一致。范围边界：`sentence_deduplication.py` 在目录中以 `sentence_deduplication.py.bak` 保存且其 `run()` 为占位实现；语料质量评估与合成问答 notebook 需要调用 Azure OpenAI `gpt-4o`。

### 结果 9：Azure CycleCloud + Slurm 集群规格与选型边界

[Azure-CycleCloud-for-AI-Training](Azure-CycleCloud-for-AI-Training/) 围绕 9 × `ND96isr_H200_v5`（72 GPUs）多节点 DeepSpeed 训练场景对比三种平台方案（文档更新于 2026-03-11）：

| 方案 | 部署与扩缩容 | 网络与容器运行时 | 章节结论中的适用场景 |
|---|---|---|---|
| 裸 GPU 虚拟机 | 手动 `az vmss create`、手写 hostfile、手动停机（存在空转计费风险） | 手动配置 VMSS Placement Group；Docker/Podman | 快速 PoC、单用户、1–2 节点 |
| Azure CycleCloud + Slurm（CCWS） | 不足 3 分钟部署全套环境；`azslurm` 8 步生命周期实现 0 → N → 0 扩缩 | 原生 IB 分区放置（ND 系列单卡 400Gb/s、单机聚合 3.2 Tb/s，对比 NC 系列 25Gbps）；无守护进程 Enroot + Pyxis | 多用户团队、4 节点以上、Slurm/HPC 工作流 |
| Azure Machine Learning（AML） | 托管算力自动扩缩 | 原生 IB；Docker 运行时；内置 MLflow 与 Pipelines | 重视实验追踪、模型注册表和 MLOps 的团队 |

文档记录截至 2026-03 的软件版本为：`cyclecloud-slurm 4.0.6`、`Slurm 25.05.5`、`PMIx 4.2.9`、`CycleCloud 8.8+`。`ND96isr_H200_v5` 单卡配备 141GB HBM3e 与 400Gb/s InfiniBand。范围边界：本章为基于官方文档与 GitHub 仓库的架构和选型分析，目录内不含实际部署的 CycleCloud 集群日志。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 第 1 步：离线测试（`python -m unittest discover -s tests`） | Windows 机器，Python 3.13 | 不到 1 秒（18 项测试，2026-12-08 跑了 3 次） | 无 Azure 费用 |
| 第 2 步：重新生成第 1 章的 4 张示意图 | 本地电脑 | 未记录 | 无 Azure 费用 |
| 第 3 步：下载并过滤一个 WARC 分片（第 8 章） | Azure 虚拟机（日志里是 `<your-vm>.cloudapp.azure.com`），8 个 DataTrove 本地任务 | 过滤用了 26 分 36 秒（2024-08-14 的日志）；下载未记录 | 未记录虚拟机规格 |
| 第 3 步：64-bit MinHash 去重第 4 阶段（第 8 章） | 同一台虚拟机 | 9 秒（Task 0，2024-08-14 的日志） | 未记录虚拟机规格 |
| 第 8 章：语料评估与问答生成 notebook | Azure OpenAI `gpt-4o` 部署 | 未记录 | 未记录 token 用量 |
| 第 4 步，第 3 章：MS-AMP 跑 MNIST 和 CIFAR-10 | GPU 虚拟机（日志里是 `YOUR-VM`），1 张 GPU，容器 `nvcr.io/nvidia/pytorch:23.10-py3`；未记录 GPU 型号 | CIFAR-10 从第一行到最后一行日志：56 秒（DeepSpeed 基线）、1 分 10 秒（DeepSpeed ZeRO + MS-AMP）、4 分 35 秒（ZeRO-2 + TE + MS-AMP O3）；MNIST 和 DeepSpeed + MS-AMP 未记录 | 未记录虚拟机规格 |
| 第 4 步，第 4 章：在 Llama 3.1 8B 上对比 4 种 AdamW 配置 | Azure `Standard_NC24ads_A100_v4`（1 张 NVIDIA A100 80GB PCIe） | 未记录具体数字（训练耗时图的柱子没有标数值） | 每小时 3.673 美元（East US） |
| 第 4 步，第 5 章：用 `packing`、`padding` 和 `padding-free` 对 Llama 3.1 8B 做 LoRA SFT | Azure `NC40ads_H100_v5`（1 张 NVIDIA H100 NVL 94GB） | 第 1 个 epoch 的前 2%、1%、12% 分别用了 1 分 55 秒、1 分 18 秒、22 分 41 秒（进度条） | 0.22、0.15、2.64 美元（East US） |
| 第 4 步，第 6 章：GPT-2 从头预训练，5 个 epoch | Azure `NC40ads_H100_v5`（2024-08-10 的 nvidia-smi 显示 1 张 NVIDIA H100 NVL） | 2870 步用了 40 分 33 秒（进度条） | 4.72 美元（East US） |
| 第 4 步，第 6 章：用 Unsloth 继续预训练，以及指令合成 | Azure `NC40ads_H100_v5` | 未记录 | 每小时 6.98 美元（East US） |
| 第 4 步，第 7 章：Megatron-DeepSpeed 训练 GPT-2 345M，5000 次迭代 | 4 张 Tesla T4，每张 16384 MiB（2023-11-11 的 nvidia-smi） | 未记录；训练于 2023-11-11 17:19:45 结束 | 未记录虚拟机规格 |
| 第 4 步，第 7 章：Nanotron 训练 TinyLlama，15 步 | Azure `NC40ads_H100_v5`（2024-08-31 的 nvidia-smi 显示 1 张 NVIDIA H100 NVL） | 5.5 秒（日志中 15 步耗时之和） | 0.01 美元（East US） |

数据来源：WARC 过滤和 MinHash 的耗时取自 [Make-High-Quality-Dataset-From-WARC/readme.md](Make-High-Quality-Dataset-From-WARC/readme.md) 里 DataTrove 日志的 `Total Runtime` 行。MS-AMP 的耗时是 [Automatic-Mixed-Precision-in-AI/readme.md](Automatic-Mixed-Precision-in-AI/readme.md) 里每次运行第一条和最后一条日志的时间差。padding-free 的耗时取自 [Padding-Free/readme.md](Padding-Free/readme.md) 的进度条，GPT-2 的耗时取自截图 [wx-61c27553cdef.webp](Pre-Training-Methods-Explained/images/wx-61c27553cdef.webp) 的进度条。Nanotron 的耗时是 [Pretraining-Frameworks-Megatron-Nanotron/README.MD](Pretraining-Frameworks-Megatron-Nanotron/README.MD) 日志里 15 个 `elapsed_time_per_iteration_ms` 之和。Megatron-DeepSpeed 的 GPU 和结束时间取自截图 [wx-de355bbb454d.webp](Pretraining-Frameworks-Megatron-Nanotron/images/wx-de355bbb454d.webp) 和 [wx-f6aee773848f.webp](Pretraining-Frameworks-Megatron-Nanotron/images/wx-f6aee773848f.webp)，开始时间没有记录。[Optimizers/readme.md](Optimizers/readme.md) 的训练耗时图只画了柱子，没有标数值。离线测试是 2026-12-08 在一台装 Python 3.13 的 Windows 机器上计时的，3 次运行每次用 0.19 到 0.22 秒。价格是 Azure Retail Prices API 的 Linux 按需目录价，读取于 2026 年 12 月 8 日；各章都没有写 Azure 区域，所以按 East US 计算。第 7 章写的是全部实验都在 `NC40ads_H100_v5` 上完成，但 Megatron-DeepSpeed 的截图显示的是 4 张 Tesla T4，所以这一行不给价格。以上数字不含存储、网络、虚拟机空闲时间、环境准备和 Azure OpenAI token 的费用，各章也没有记录账单。第 1、2、9 章没有记录运行耗时。

## 操作步骤

按以下步骤拉取本专题目录、运行离线校验测试，并按需执行第 1 章与第 8 章自带的独立 Python 脚本。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本地电脑 | 稀疏检出本目录、拉取 LFS 素材并运行离线测试 | `git clone --filter=blob:none --sparse ...`、`git lfs pull`、`python -m unittest discover -s tests -v` | 未记录 |
| 2 | 本地电脑 | 重新生成第 1 章的 4 张并行策略示意图 | `cd Distributed-Training-Parallelism-Guide && python generate_diagrams.py` | 未记录 |
| 3 | Linux 虚拟机（8+ vCPU） | 下载 WARC 分片、用 DataTrove 过滤并做 MinHash 去重 | `python download_warc_file.py`、`python3 process_common_crawl_dump.py CC-MAIN-2023-23`、`python minhash_deduplication.py` | 26 分钟 36 秒（过滤）+ 9 秒（MinHash Stage 4） |
| 4 | Azure GPU 虚拟机 | 按章节目录运行 GPU 训练示例（MS-AMP、Megatron-DeepSpeed、Nanotron、TRL） | 见各章节目录内命令 | MSCCL 编译约 40 分钟（A100）/ 7 分钟（H100）；有记录的训练耗时为 5.5 秒到 40 分 33 秒，见[耗时与费用](#耗时与费用) |

前提条件：

- **离线测试（第 1 步）。** 仅需 Python 3（标准库）与 Git。查看章节 PNG/WebP 图片或解压 `Make-High-Quality-Dataset-From-WARC/warc.paths.gz` 需安装并执行 Git LFS。
- **第 1 章示意图（第 2 步）。** 安装 `Pillow`（`pip install -r Distributed-Training-Parallelism-Guide/requirements.txt`）。
- **第 8 章 WARC 脚本（第 3 步）。** Linux 环境，Python 3.10，`wget` 及 `datatrove`、`trafilatura`、`nltk`、`warcio`、`fasttext`（见 `Make-High-Quality-Dataset-From-WARC/requirements.txt`）；仅运行可选合成问答 notebook 时需要 Azure OpenAI `gpt-4o` 凭据。
- **GPU 训练章节（第 4 步）。** 对应章节指定的 Azure GPU 虚拟机（第 4 章 `Standard_NC24ads_A100_v4`，第 5–7 章 `NC40ads_H100_v5`，第 1、2、9 章多节点场景需 ND 系列 InfiniBand 机型），并按章节要求准备 Docker 与 NVIDIA Container Toolkit。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/LLM-Training-Fundamentals
git lfs pull --include "Deep-Learning/LLM-Training-Fundamentals/**"
cd Deep-Learning/LLM-Training-Fundamentals
python -m unittest discover -s tests -v
```

离线测试套件的预期输出：

```text
Ran 18 tests in <n>s

OK
```

### 2. 重新生成第 1 章并行策略示意图

```bash
cd Distributed-Training-Parallelism-Guide
pip install -r requirements.txt
python generate_diagrams.py
```

`generate_diagrams.py` 的预期输出：

```text
Generated: images/parallelism_overview.png
Generated: images/zero_stages.png
Generated: images/tp_vs_zero.png
Generated: images/3d_parallelism.png

All diagrams generated successfully!
```

### 3. 运行第 8 章 WARC 清洗与 MinHash 去重脚本

```bash
cd Make-High-Quality-Dataset-From-WARC
python download_warc_file.py
python3 process_common_crawl_dump.py CC-MAIN-2023-23
python minhash_deduplication.py
```

2024-08-14 DataTrove 日志中的预期汇总行：

```text
Total Runtime: 26 minutes and 36 seconds
...
Stats: {XXXXX.jsonl.gz: 5728, total: 5728, ...}
...
Stats: {total: 5728, forwarded: 5548, dropped: 180}
```

### 4. 在各自章节目录中运行 GPU 训练示例

每个 GPU 章节均在其子目录内保留了完整的环境配置、容器镜像与启动命令：

```bash
# 第 3 章（在已安装 msamp 0.4.0 的 nvcr.io/nvidia/pytorch:23.10-py3 容器内）
python mnist.py --enable-msamp --opt-level=O2

# 第 7 章（Nanotron 单卡 TinyLlama）
CUDA_DEVICE_MAX_CONNECTIONS=1 torchrun --nproc_per_node=1 run_train.py --config-file examples/config_tiny_llama-david.yaml
```

### 某一步停下来时

| 看到的现象 | 处理方式 |
|---|---|
| `warc.paths.gz` 或章节 PNG/WebP 图片显示为极小的 `version https://git-lfs.github.com/spec/v1` 文本指针 | 运行 `git lfs pull --include "Deep-Learning/LLM-Training-Fundamentals/**"`。 |
| 运行 `process_common_crawl_dump.py` 提示 `Argument required: dump name` | 传入单个 Common Crawl dump 名称作为参数，例如 `python3 process_common_crawl_dump.py CC-MAIN-2023-23`。 |
| 运行 `process_common_crawl_dump.py` 提示 `No files found in ./data/<DUMP>/segments/` | 先把 `.warc.gz` 文件下载到 `./data/<DUMP>/segments/`（或将 `download_warc_file.py` 中的 `output_dir` 对齐为 `./data/CC-MAIN-2023-23/segments/`）。 |
| 第 2 章（DeepEP）报 `libnvshmem_host.so: cannot open shared object file` | 将 `$NVSHMEM_DIR/lib` 加入 `LD_LIBRARY_PATH` 并执行 `source ~/.bashrc`。 |
| 第 2 章（DeepEP）在 A100/Ampere 上报 `RuntimeError: FP8 tensor core not supported` | 设置 `export DEEP_EP_FORCE_FP16=1` 或改用 Hopper GPU（H100/H800）。 |
| 第 3 章（MS-AMP / DeepSpeed）日志出现 `Overflow detected. Skipping step. Attempted loss scale: 32768.0, reducing to 16384.0` | 属于正常的动态 loss scaling 自动降档恢复；除非持续连续跳过训练步，否则无需手动干预。 |
| 第 5 章（TRL）出现 `` `use_cache=True` is incompatible with gradient checkpointing. Setting `use_cache=False`. `` | 属于 Transformers 提示信息，开启梯度检查点时自动关闭 KV 缓存，训练照常进行。 |
| 第 7 章运行 Megatron-DeepSpeed 时在 `megatron/model/fused_softmax.py` 第 191 行触发断言 | 按 [Pretraining-Frameworks-Megatron-Nanotron](Pretraining-Frameworks-Megatron-Nanotron/) 的说明注释掉该断言后再运行 `pretrain_gpt2.sh`。 |
| 第 1 章多节点任务报 `ncclUnhandledCudaError` 或 `ncclSystemError` | 开启 `NCCL_DEBUG=WARN`，检查 `lsmod | grep nv_peer_mem`，关闭 PCI ACS，确认容器挂载了 `/sys`，并用 `NCCL_SOCKET_IFNAME` 与 `NCCL_IB_HCA` 指定网卡。 |

