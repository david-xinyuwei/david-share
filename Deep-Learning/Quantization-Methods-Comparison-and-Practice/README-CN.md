# 大模型量化方法对比与实践：AutoRound、GPTQ、AWQ、NVFP4、BitNet 与 VPTQ

[![方法](https://img.shields.io/badge/%E6%96%B9%E6%B3%95-4--bit%20%C2%B7%20NVFP4%20%C2%B7%202--bit%20%C2%B7%201.58--bit-0078D4)](#目的)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-H100%20NVL%2094GB%20%C2%B7%20A100%2080GB-0078D4)](#实现效果)
[![日期](https://img.shields.io/badge/%E6%97%A5%E6%9C%9F-2024--08%20%E8%87%B3%202026--01-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-16%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](readme.md)

## 目的

给开放权重的大语言模型挑选量化方案时，需要在权重显存、推理吞吐、精度保持、校准集敏感度与 GPU 硬件支持之间权衡。本专题目录汇总了 3 组量化对比与实测资料——原根目录的 AutoRound/GPTQ/AWQ/bitsandbytes 长文移至 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)，并入的 [`NVFP4/`](NVFP4/) 与 [`Ultra-Low-Bit-Quantization-Experiments/`](Ultra-Low-Bit-Quantization-Experiments/) 目录保持原样（2026-12-09 增加了两处说明：2-bit 结果表最后一列改标为未量化模型领先的百分点，质心说明注明示例用了 65,536 个质心）——用来回答 3 个问题：

1. 4-bit 量化方法（AutoRound、GPTQ、AWQ、bitsandbytes）以及 2-bit AQLM 在 `Meta-Llama-3.1-8B-Instruct` 上的权重显存、Open LLM Leaderboard 精度和 vLLM 吞吐表现如何？AutoRound 在单卡 H100 NVL 94 GB 上量化 `Qwen2.5-72B-Instruct` 耗时和速度怎样？各方法对校准数据集的依赖程度有多大？详见 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)。
2. NVIDIA NVFP4（FP4 E2M1 + 每 16 元素 FP8 E4M3 局部缩放 + 张量级 FP32 全局缩放）相比 MXFP4 和 INT4 在量化误差、模型体积与吞吐上有什么差别？在 Blackwell 与 H100 上分别能拿到多少加速？详见 [`NVFP4/`](NVFP4/)
3. 1.58-bit BitNet 与 2-bit VPTQ 的显存和 MMLU 精度代价各是多少？在 `Qwen2.5-Instruct`（0.5B 到 32B）上，4-bit bitsandbytes NF4 量化从多大参数量开始在 `mmlu_abstract_algebra` 上精度损失可忽略？详见 [`Ultra-Low-Bit-Quantization-Experiments/`](Ultra-Low-Bit-Quantization-Experiments/)。

答案见[实现效果](#实现效果)，本地校验与 GPU 复现命令见[操作步骤](#操作步骤)。原根目录长文的原理拆解与完整代码片段保留在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)，离线测试覆盖范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。如果需要查阅 550B–975B 大型 MoE 模型的组件级 BF16、FP8、NVFP4 与 MXFP4 精度分析，参见 [`../Large-MoE-Precision-and-Deployment-Guide/`](../Large-MoE-Precision-and-Deployment-Guide/)。

<img src="images/wx-6d47a4934ba1.webp" width="900" alt="柱状图对比 Meta-Llama-3.1-8B-Instruct 在 vLLM 0.5.4 上 7 种量化配置的推理吞吐（tokens/s）：Original 16-bit 为 4681.85 tokens/s，AutoRound 4-bit 对称量化为 4571.29 tokens/s，GPTQ 4-bit 为 4564.59 tokens/s，AWQ 4-bit 为 4509.58 tokens/s，AutoRound 4-bit 非对称量化为 3869.90 tokens/s，bitsandbytes 4-bit 为 2774.51 tokens/s，AQLM 2-bit 为 2625.73 tokens/s。">

图里画的是 `Meta-Llama-3.1-8B-Instruct` 在 vLLM 0.5.4 上（1000 条请求，输入 100 token，输出 250 token）7 种精度配置的推理吞吐（tokens/s）。对称 4-bit AutoRound、GPTQ 与 AWQ 通过 Marlin 内核跑到接近 BF16 的速度（4509.58 到 4571.29 tokens/s 对比 4681.85 tokens/s），而非对称 AutoRound、bitsandbytes 4-bit 和 2-bit AQLM 因缺少 Marlin 优化速度偏慢。图源：[The Kaitchup](https://kaitchup.substack.com/p/the-best-quantization-methods-to)；完整 vLLM 0.5.4 运行日志收录在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)。

开始之前要知道 4 点：

- **合并来源与日期。** 2026-12-07 之前，[`NVFP4/`](NVFP4/) 与 [`Ultra-Low-Bit-Quantization-Experiments/`](Ultra-Low-Bit-Quantization-Experiments/) 是独立目录，并入后各自保留原始 README 与脚本。记录的工作跨越 2024-08 至 2026-01：8B vLLM 吞吐日志为 2024-08-09，本地 4-bit 量化为 2024-08-17，`Qwen2.5-72B-Instruct` AutoRound 量化为 2024-12-11，校准集对比提交于 2024-11-11，NVFP4 分析始于 2025-09-03、H100 端到端实测于 2025-10-31，4-bit 阈值实验为 2026-01-05 与 2026-01-17。这些日期由早期历史中的提交记录，保留在 tag `audio-assets-v1` 下：`1cad21e6`（2024-08-17）加入了含 `08-09` vLLM 日志和 `Aug 17` 文件列表的指南，`3f7ddec1`（2024-11-11）加入了校准集对比，`dd27565e`（2025-09-03）加入了含 Blackwell 数字的 NVFP4 分析，`aa666043`（2025-10-31）加入了 `end_to_end_nvfp4.py` 及其 H100 结果。
- **时点版本。** 文中所有数字对应实验当时的库版本：2024-08 的 `vLLM 0.5.4`，2025-09 的 `vLLM 0.10.0`（2025-10-31 的 H100 实测没有固定版本，[`NVFP4/requirements.txt`](NVFP4/requirements.txt) 只写了 `vllm`），以及 2026-01 的 `lm-eval 0.4.9.2`、`transformers 4.47.1` / `4.57.3`、`bitsandbytes 0.45.0` / `0.49.0`。在新版环境复用命令前，先核对上游文档。
- **证据边界。** 作者在 Azure GPU 实测的部分包括：`NC40ads_H100_v5`（H100 NVL 94 GB）上的 `Qwen2.5-72B-Instruct` AutoRound 量化与推理、H100 NVL 94 GB 上的 `Llama-3.1-8B-Instruct` NVFP4 W4A16/W4A4 端到端测试，以及 `Standard_NC24ads_A100_v4`（A100 80 GB）上的 2-bit VPTQ 与 4-bit `Qwen2.5` 阈值测试。8B 多方法对比图与 Blackwell RTX 6000 Pro 70B 吞吐数据引用 Benjamin Marie（The Kaitchup）。[`Ultra-Low-Bit-Quantization-Experiments/`](Ultra-Low-Bit-Quantization-Experiments/) 引用的原始日志（`logs/phase2_*.log`）未提交至仓库，该章节中的 `images/threshold_curve.png` 是缺失 `results/raw/*.json` 时生成的示例图，不是 100 题 MMLU Abstract Algebra 实测图。
- **离线测试与 Git LFS。** 运行 `python -m unittest discover -s tests -v` 执行 16 项纯标准库离线检查，无需 GPU 或网络。`Ultra-Low-Bit-Quantization-Experiments/results/fidelity_data.json` 由 Git LFS 管理，需要 `git lfs pull` 才能展开 JSON 本体。

## 实现效果

按工作的先后顺序，3 个结果：

1. [AutoRound、GPTQ、AWQ、bitsandbytes 与校准集依赖](#结果-1autoroundgptqawqbitsandbytes-与校准集依赖)：在 `Meta-Llama-3.1-8B-Instruct` 与 `vLLM 0.5.4` 上，对称 4-bit AutoRound（`4571.29` tokens/s，权重 `5.3494` GB）、GPTQ（`4564.59` tokens/s）和 AWQ（`4509.58` tokens/s）吞吐接近 BF16（`4681.85` tokens/s，权重 `14.9888` GB）；在单卡 H100 NVL 94 GB 上，AutoRound 耗时 `5037.20` 秒完成 `Qwen2.5-72B-Instruct` 量化（`560/561` 个模块，vLLM 加载 `297.20` 秒，batch 1 到 128 速度 `39.9` 至 `1642.26` tokens/s），且 AutoRound 与 AWQ 对校准集变化的敏感度低于 GPTQ。
2. [NVFP4 在 Blackwell 与 H100 上的表现](#结果-2nvfp4-在-blackwell-与-h100-上的表现)：NVFP4（约 `4.5` bits/值，每 16 值 1 个 FP8 局部缩放 + 张量级 FP32 缩放）在 Blackwell RTX 6000 Pro 上跑 `Llama-3.3-70B-Instruct` 达到 `3358` tok/s（约为 INT4 `1431` tok/s 的 `2.35×`，磁盘体积 `44` GB 对比 INT4 `37` GB）；在 H100 NVL 94 GB 上跑 `Llama-3.1-8B-Instruct`，纯模型显存压缩 `2.66×`（`14.96` GB 降至 `5.62` GB），但因 H100 无原生 FP4 Tensor Core，W4A16（`223.0` tok/s，`1.49×`）与 W4A4（`231.1` tok/s，`1.54×`）相对 BF16（`149.6` tok/s）仅相差 `3.6%`。
3. [超低比特量化与 4-bit 精度损失阈值](#结果-3超低比特量化与-4-bit-精度损失阈值)：2-bit VPTQ 把 `Llama-3.1-8B-Instruct` 显存降至 16-bit 的 `17%`，0-shot MMLU 总体准确率从 `68.09%` 降至 `63.88%`（`-4.21` 个百分点）；在 `Qwen2.5-Instruct`（`0.5B` 至 `32B`）的 100 题 `mmlu_abstract_algebra` 测试中，4-bit bitsandbytes NF4 精度损失从 `≤7B` 的 `3%–8%`（含可复现的非单调 `7B` 掉点 `7%`：`0.58` 降至 `0.51`，大于 `3B` 的 `3%`）收窄到 `≥14B` 的 `≤1%`（`14B` 为 `0.66` 至 `0.65`，`32B` 为 `0.65` 至 `0.66`）。

数据来源：结果 1 来自 2024-08-09 的 vLLM 0.5.4 日志、2024-08-17 本地 4-bit 量化、2024-12-11 在 Azure `NC40ads_H100_v5` 上的 `Qwen2.5-72B-Instruct` AutoRound 实测以及 2024-11-11 的校准集对比，全文归档于 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)。结果 2 来自 2025-09-03 的 NVFP4 分析（引用 NVIDIA [NVFP4 官方博客](https://developer.nvidia.com/blog/introducing-nvfp4-for-efficient-and-accurate-low-precision-inference/) 与 Benjamin Marie 的 [Blackwell 实测](https://kaitchup.substack.com/p/nvfp4-same-accuracy-with-23-higher)）以及 2025-10-31 在 H100 上运行 [`NVFP4/end_to_end_nvfp4.py`](NVFP4/end_to_end_nvfp4.py) 的记录，见 [`NVFP4/`](NVFP4/)。结果 3 来自 Azure `Standard_NC24ads_A100_v4` 上的 BitNet、2-bit VPTQ 及 2026-01-05 / 2026-01-17 的 4-bit 阈值实测，见 [`Ultra-Low-Bit-Quantization-Experiments/`](Ultra-Low-Bit-Quantization-Experiments/)，离线核对逻辑见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

本目录 2026 年 12 月 21 日新增 [`INT4-vs-NVFP4-on-B300/`](INT4-vs-NVFP4-on-B300/README_CN.md)：在 CPU 上把一个 Triton 矩阵乘编给 B300 的指令集（`sm_103a`），并读四个千问3-8B 的 4 位版本。INT4（W4A16）版按 BF16 来乘，kernel 里 LOP3 1,340 条、PRMT 1,154 条，纯 BF16 是 581 条和 448 条；Blackwell 的张量核指令 `tcgen05.mma` 有 FP4 的 kind、没有 INT4 的（`Unknown modifier '.kind::i4'`），NVFP4 编成 `UTCOMMA.BLOCK16`。

### 结果 1：AutoRound、GPTQ、AWQ、bitsandbytes 与校准集依赖

在 `Meta-Llama-3.1-8B-Instruct` 上（`vLLM 0.5.4`，1000 条请求，输入 100 token，输出 250 token，`max_model_len=512`，2024-08-09 日志见 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)），走 Marlin 内核的对称 4-bit 方案把加载权重显存压低 64%，吞吐仍在 BF16 的 4% 以内：

| 模型与量化方法（`Meta-Llama-3.1-8B-Instruct`） | vLLM 运行时内核 | 加载权重显存（GB） | 请求吞吐（req/s） | Token 吞吐（tokens/s） |
|---|---|---:|---:|---:|
| Original BF16 | default | 14.9888 | 13.38 | 4681.85 |
| AutoRound GPTQ 4-bit 对称 | `gptq_marlin` | 5.3494 | 13.06 | 4571.29 |
| GPTQ 4-bit | `gptq_marlin` | 5.3494 | 13.04 | 4564.59 |
| AWQ 4-bit | `awq_marlin` | 5.3748 | 12.88 | 4509.58 |
| AutoRound GPTQ 4-bit 非对称 | `gptq`（非 Marlin） | 5.3767 | 11.06 | 3869.90 |
| bitsandbytes 4-bit（`--enforce_eager`） | `bitsandbytes` | 5.3421 | 7.93 | 2774.51 |
| AQLM PV 2-bit（`1x16`） | `aqlm` | 3.8458 | 7.50 | 2625.73 |

配套的精度图（[`images/wx-12f258d063a7.webp`](images/wx-12f258d063a7.webp)，Arc Challenge `acc_norm` 与 MMLU `acc` 堆叠）和显存图（[`images/wx-fa3053f2dda2.webp`](images/wx-fa3053f2dda2.webp)，单位 GB）对比同样 7 种配置，图上没有标数值：精度上 4-bit 各柱接近 16-bit，GPTQ 4-bit 略低，AQLM 2-bit 明显更低；显存上 5 个 4-bit 柱高度相同，远低于 16-bit，AQLM 2-bit 最低。各方法的分数和显存大小未记录。

2024-12-11 在单台 Azure `NC40ads_H100_v5`（H100 NVL 94 GB、40 CPU 核、320 GB 内存）上用 AutoRound（`bits=4, group_size=128, sym=True, nsamples=128, iters=512, low_gpu_mem_usage=True`）逐层量化 `Qwen/Qwen2.5-72B-Instruct`，80 层共耗时 83 分 57 秒：

```text
Quantizing model.layers.79: 100%|██████████| 80/80 [1:23:37<00:00, 63.50s/it]
2024-12-11 09:48:59 INFO autoround.py L340: quantization tuning time 5037.20
2024-12-11 09:48:59 INFO autoround.py L356: Summary: quantized 560/561 in the model,  ['lm_head'] have not been quantized
```

<img src="images/autoround_72b_inference.png" width="900" alt="Qwen2.5-72B-Instruct-AutoRound-GPTQ-4bit 在 H100 NVL 94 GB 上用 vLLM 推理（max_tokens=1000）的终端截图：模型加载耗时 297.20 秒，吞吐从 batch size 1 的 39.9 tokens/s 增长到 batch size 128 的 1642.26 tokens/s。">


2024-11-11 以 `3f7ddec1` 提交的 `Qwen2.5-7B` 校准数据集对比（默认英文校准集对比法语维基 `wikipedia-20220301-fr-sample-10k`，详见 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)）区分了 4 种方法对校准集的敏感度：

| 量化方法 | 对校准数据集的依赖 | 工程选型建议 |
|---|---|---|
| GPTQ | 高（需用校准集算 Hessian，易过拟合单一领域） | 使用与目标任务和语种匹配的校准集 |
| AWQ | 低（按激活敏感度缩放，跨校准集稳定） | 默认校准集通常已足够 |
| AutoRound | 最低（英文与法文校准集下波动最小） | 默认校准集适用于多数任务；非英文场景可加入目标语种数据 |
| bitsandbytes（NF4） | 无（免校准量化） | 无需校准集，但 vLLM 吞吐低于 Marlin INT4 |

结论边界：8B vLLM 吞吐对应 2024-08 的 `vLLM 0.5.4`；72B 推理只测了单一重复提示词（`max_tokens=1000`）的吞吐，未对 72B 量化权重做基准精度评测。

### 结果 2：NVFP4 在 Blackwell 与 H100 上的表现

[`NVFP4/`](NVFP4/) 对比了 NVIDIA NVFP4 微块浮点格式与 OCP MXFP4、常规 INT4。NVFP4 采用 FP4 E2M1 元素 + 每 16 个值 1 个 FP8 E4M3 局部缩放 + 张量级 FP32 全局缩放（约 `4.5` bits/值，相比 FP16 约压缩 `3.5×`）。由于 FP8 E4M3 支持非二次幂分数缩放，报告的量化均方误差相比 MXFP4 的 E8M0 降低约 9 倍（`0.08` 对比 `0.72`），DeepSeek-R1-0528 在 7 个基准上从 FP8 降到 NVFP4 的精度损失 `≤1%`。

| 量化格式 | 微块大小 | 缩放编码 | 硬件加速路径 |
|---|---|---|---|
| FP4（E2M1） | 软件定义 | 软件缩放 | 无原生微块 Tensor Core |
| MXFP4（OCP） | 32 个值 | FP8 E8M0（2 的幂次），无全局缩放 | 跨厂商 OCP 标准；H100/MI300X 上模拟执行 |
| NVFP4（NVIDIA） | 16 个值 | FP8 E4M3 局部 + FP32 全局（约 4.5 bits/值） | 第 5 代 Blackwell Tensor Core 原生支持；H100 需解包模拟 |
| INT4（AWQ / AutoRound） | 128 个值（常见） | FP16 缩放（可选零点） | Ampere/Hopper/Blackwell 均有成熟 Marlin 内核 |

| 硬件与模型 | 量化方案 | 输出吞吐（tok/s） | 相对基线加速 | 模型体积 / 纯模型显存 | 来源与日期 |
|---|---|---:|---:|---|---|
| Blackwell RTX 6000 Pro · `Llama-3.3-70B-Instruct` | INT4 AutoRound 基线（`vLLM 0.10.0`） | 1431 | 1.00× | 磁盘 37 GB | Benjamin Marie（2025-09） |
| Blackwell RTX 6000 Pro · `Llama-3.3-70B-Instruct` | NVFP4 W4A4（`llmcompressor` / NVIDIA FP4） | 3358（NVIDIA：3342） | ~2.35× | 磁盘 44 GB（多 7 GB 元数据） | Benjamin Marie（2025-09） |
| H100 NVL 94 GB · `Llama-3.1-8B-Instruct` | BF16 基线（`end_to_end_nvfp4.py`） | 149.6 | 1.00× | 14.96 GB（`transformers`） | 作者实测（2025-10-31） |
| H100 NVL 94 GB · `Llama-3.1-8B-Instruct` | NVFP4A16 W4A16（免校准） | 223.0 | 1.49× | 5.62 GB（2.66× 压缩） | 作者实测（2025-10-31） |
| H100 NVL 94 GB · `Llama-3.1-8B-Instruct` | NVFP4 W4A4（16 条校准样本） | 231.1 | 1.54× | 5.62 GB（2.66× 压缩） | 作者实测（2025-10-31） |

2025-10-31（提交 `aa666043`）在 H100 NVL 94 GB（CUDA 12.8、Python 3.11）上运行 [`NVFP4/end_to_end_nvfp4.py`](NVFP4/end_to_end_nvfp4.py) 记录的汇总输出：

```text
Config      Memory(GB)    Time(s)       Throughput(tok/s) Speedup
----------------------------------------------------------------------
BF16       71.55        1.34          149.6           1.00×
W4A16      71.19        0.90          223.0           1.49×
W4A4       71.19        0.87          231.1           1.54×
```

结论边界：H100 没有原生 FP4 Tensor Core，因此 W4A4 仅比 W4A16 快 3.6%（`231.1` 对比 `223.0` tok/s），且 vLLM 总显存几乎不变（`71.55` 到 `71.19` GB，KV cache 占主导）。Hopper GPU 上建议用 W4A16 或成熟 INT4，Blackwell 上再用全 4-bit W4A4 NVFP4。550B–975B 大型 MoE 模型的组件级 NVFP4/FP8/MXFP4 验证见 [`../Large-MoE-Precision-and-Deployment-Guide/`](../Large-MoE-Precision-and-Deployment-Guide/)。

### 结果 3：超低比特量化与 4-bit 精度损失阈值

[`Ultra-Low-Bit-Quantization-Experiments/`](Ultra-Low-Bit-Quantization-Experiments/) 包含 Azure `Standard_NC24ads_A100_v4`（A100 80 GB，West Europe）上的 3 项子实验：

- **1-bit（1.58-bit 三值）BitNet：** 将权重约束在 `{-1, 0, 1}`（信息熵约 `1.58` bits/权重），配合 8-bit 激活与 `bitnet.cpp` 的 CPU 内核（`I2_S`、`TL1`、`TL2`）。章节记录了缩放与 `RoundClip` 算例（2×2 矩阵 `gamma=0.4`）以及 `HF1BitLLM/Llama3-8B-1.58-100B-tokens` 转换与推理命令；未记录本地准确率评测表。
- **2-bit VPTQ（`VPTQ-community/Meta-Llama-3.1-8B-Instruct-v8-k65536-256-woft` 对比 16-bit `meta-llama/Llama-3.1-8B-Instruct`）：** 在 A100 80 GB 上显存降至 16-bit 模型的 `17%`，`lm_eval` 0-shot MMLU 总体准确率下降 `4.21` 个百分点：

| MMLU 领域（0-shot，`Llama-3.1-8B-Instruct`） | 2-bit VPTQ 准确率 | 16-bit 基线准确率 | 准确率变化（VPTQ 对比 16-bit） |
|---|---:|---:|---:|
| 总体 MMLU | 63.88% | 68.09% | -4.21 pp |
| 人文学科（Humanities） | 58.34% | 64.51% | -6.17 pp |
| 理工学科（STEM） | 56.52% | 58.71% | -2.19 pp |
| 社会科学（Social Sciences） | 73.19% | 76.93% | -3.74 pp |
| 其他（Other） | 70.52% | 74.28% | -3.76 pp |

- **4-bit 精度损失阈值（2026-01-05 Runs 1–3；2026-01-17 Run 4）：** 用 `Qwen2.5-Instruct`（`0.5B` 至 `32B`）原版 FP16 对比 `unsloth/Qwen2.5-*-Instruct-bnb-4bit`（bitsandbytes NF4），评测 `mmlu_abstract_algebra` 0-shot 顺序前 100 题（`lm-eval 0.4.9.2`、`transformers 4.47.1`、`bitsandbytes 0.45.0`；`seed=0, 0, 42` 3 次运行结果 100% 一致，Run 4 升级至 `transformers 4.57.3` + `bitsandbytes 0.49.0` 仍复现 3B `-3%`、7B `-7%`）：

| 模型（`Qwen2.5-Instruct`） | 参数量 | 原版 FP16 准确率 | 4-bit NF4 准确率 | 准确率变化 | 标准误 |
|---|---:|---:|---:|---:|---:|
| `Qwen2.5-0.5B-Instruct` | 0.5B | 0.32 | 0.24 | -8% | ±4.7% |
| `Qwen2.5-1.5B-Instruct` | 1.5B | 0.37 | 0.30 | -7% | ±4.9% |
| `Qwen2.5-3B-Instruct` | 3B | 0.48 | 0.45 | -3% | ±5.0% |
| `Qwen2.5-7B-Instruct` | 7B | 0.58 | 0.51 | -7% | ±5.0% |
| `Qwen2.5-14B-Instruct` | 14B | 0.66 | 0.65 | -1% | ±4.8% |
| `Qwen2.5-32B-Instruct` | 32B | 0.65 | 0.66 | +1%（~0%） | ±4.8% |

结论边界：在该单任务（100 题）与模型系列上，低损失阈值落在 `7B` 与 `14B` 之间（`7B` 出现可复现的非单调 `7%` 掉点，大于 `3B` 的 `3%`；`32B` 的 `+1%` 处于 `±4.8%` 标准误差内）。Qwen2.5 在 7B 与 14B 之间无官方档位，本表只覆盖 bitsandbytes NF4，且原始 `logs/phase2_*.log` 未存入本仓库。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 第 1 步的离线测试（`python -m unittest discover -s tests`） | 本机 | 1 秒内：16 项测试用时 0.049 秒，2026 年 12 月 8 日实测 | 不产生 Azure 费用 |
| `Meta-Llama-3.1-8B-Instruct` 7 种配置的 vLLM 吞吐测试（结果 1） | 日志没有写 GPU | 7 次运行各处理 1000 条请求，共 10 分 51 秒，每次 1 分 14 秒到 2 分 13 秒；不含模型加载 | 不计价：没有记录这些运行的 VM 规格 |
| 用 AutoRound、GPTQ、bitsandbytes 和 AWQ 对 `Meta-Llama-3.1-8B-Instruct` 做 4-bit 量化（结果 1） | 输出没有写 GPU | 未记录 | 不计价：没有记录这些运行的 VM 规格 |
| 用 AutoRound 对 `Qwen2.5-72B-Instruct` 做 4-bit 量化（结果 1） | Azure `NC40ads_H100_v5`（1 × H100 NVL 94 GB、40 个 CPU 核、320 GB 内存），Korea Central | 量化调优 5037.20 秒（83 分 57 秒）；不含加载和保存模型 | 13.18 美元，每小时 9.423 美元（Korea Central） |
| 4-bit `Qwen2.5-72B-Instruct` 的 vLLM 推理测试，batch size 1 到 128（结果 1） | 同一台 VM | 加载模型 297.20 秒，之后 8 个 batch size 共 4 分 40 秒，batch size 1 用 23 秒，batch size 128 用 1 分 08 秒 | 9 分 37 秒共 1.51 美元，每小时 9.423 美元（Korea Central） |
| `Qwen2.5-7B` 上 AutoRound 与 AWQ 的校准集对比（结果 1） | AutoRound 那次运行的 nvidia-smi 输出显示 1 × A100 80GB PCIe；没有记录 Azure VM 规格 | AWQ 用法语维基校准集：28 层共 10 分 31 秒；AutoRound 各次运行：未记录 | 不计价：没有记录 VM 规格 |
| NVFP4 端到端脚本跑 `Llama-3.1-8B-Instruct`：W4A16 与 W4A4 量化、vLLM 与显存测试（结果 2） | 1 × H100 NVL 94 GB，CUDA 12.8，Python 3.11；没有记录 Azure VM 规格 | vLLM 生成：BF16 1.34 秒，W4A16 0.90 秒，W4A4 0.87 秒；量化和整个脚本：未记录 | 不计价：没有记录 VM 规格 |
| 1.58-bit BitNet，用 `bitnet.cpp`（结果 3） | CPU 内核；章节只给了命令，没有运行输出 | 未记录 | 不计价：没有运行记录 |
| 2-bit VPTQ：量化、显存对比和 `lm_eval` 0-shot MMLU（结果 3） | Azure `Standard_NC24ads_A100_v4`（1 × A100 80GB PCIe） | 未记录 | 每小时 3.673 美元（East US；章节没有写这部分的区域） |
| 4-bit 阈值实验 Run 1 到 Run 4，`Qwen2.5-Instruct` 0.5B 到 32B（结果 3） | Azure `Standard_NC24ads_A100_v4`（1 × A100 80GB PCIe），West Europe | 未记录 | 每小时 4.775 美元（West Europe） |

数据来源：8B 的耗时取自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 中日志的 vLLM 进度条，72B 的量化耗时取自同一页 `quantization tuning time 5037.20` 这一行。72B 推理的耗时读自 [`images/autoround_72b_inference.png`](images/autoround_72b_inference.png)；Korea Central 取自同一 72B 章节 CPU 截图 [`images/wx-aa53b8321683.webp`](images/wx-aa53b8321683.webp) 中的主机名 `h100vm.koreacentral.cloudapp.azure.com`。校准集对比用的 A100 取自 [`images/dataset_quant_process.png`](images/dataset_quant_process.png) 中的 nvidia-smi 输出，AWQ 的耗时取自 [`images/dataset_quant_awq.png`](images/dataset_quant_awq.png) 中的进度条。NVFP4 的耗时取自 [`NVFP4/readme.md`](NVFP4/readme.md) 的汇总输出；A100 VM 规格和 West Europe 取自 [`Ultra-Low-Bit-Quantization-Experiments/readme.md`](Ultra-Low-Bit-Quantization-Experiments/readme.md)；[`tests/test_offline.py`](tests/test_offline.py) 中的离线测试于 2026 年 12 月 8 日计时。[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 写明本项目所有实验都在 `NC40ads_H100_v5` 上完成，但 8B 的日志和输出没有写 GPU，校准集截图显示的是 A100，所以这几行不计价。价格是 Azure Retail Prices API 的目录价（Linux，按需付费），2026 年 12 月 8 日读取。这些数字不含存储、网络、模型下载、VM 空闲时间，也不含日志没有计时的模型加载和保存步骤。结果 2 中 Blackwell RTX 6000 Pro 的数字和结果 1 中的 8B 对比图来自 Benjamin Marie，这里不计耗时和费用。

## 操作步骤

按以下步骤先在本地做离线校验，再在 GPU 虚拟机上复现对应章节实验。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本目录并运行 16 项离线测试 | `git clone`，`python -m unittest discover -s tests -v` | 1 分钟内 |
| 2 | GPU 虚拟机（H100 NVL 94 GB） | 复现 4-bit AutoRound / GPTQ / AWQ / bitsandbytes 与 vLLM 吞吐对比 | `python benchmark_throughput.py ...` 及 `docs/EXPLANATION_CN.md` 中脚本 | Qwen2.5-72B AutoRound 约 84 分钟；8B 未记录 |
| 3 | GPU 虚拟机（H100 或 Blackwell） | 运行端到端 NVFP4 W4A16/W4A4 量化与 vLLM 吞吐测试 | `python3 end_to_end_nvfp4.py`（在 `NVFP4/` 中） | 30 到 45 分钟（首次含下载） |
| 4 | GPU 虚拟机（A100 80 GB） | 检查环境并运行 4-bit 精度损失阈值评测 | `bash scripts/00_check_environment.sh`，`bash scripts/phase2_100samples.sh` | 未记录 |

第 2 步中 Qwen2.5-72B 的耗时来自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 中的量化日志；其余时间是首次运行的估计，不是实测。

前置条件：

- **离线检查（第 1 步）。** 只需要 Python 3 标准库，无需 GPU、Azure 订阅或联网。
- **GPU 硬件（第 2–4 步）。** 第 2 步实测环境为 Azure `NC40ads_H100_v5`（NVIDIA H100 NVL 94 GB、40 CPU 核、320 GB 内存）；第 3 步在 H100 NVL 94 GB（CUDA 12.8、Python 3.11）上验证，要获得原生 FP4 Tensor Core 加速需 Blackwell GPU；第 4 步实测环境为 Azure `Standard_NC24ads_A100_v4`（A100 80 GB，14B 至少 40 GB 显存，32B 至少 70 GB 显存）且磁盘剩余 ≥100 GB。
- **依赖包与 Hugging Face 权限。** 第 2、3 步需具有 `meta-llama/Meta-Llama-3.1-8B-Instruct` 或 `meta-llama/Llama-3.1-8B-Instruct` 下载权限；第 3 步依赖 `NVFP4/requirements.txt`（`datasets`、`llmcompressor`、`torch`、`transformers`、`vllm`）；第 4 步依赖 `lm-eval`、`transformers`、`bitsandbytes`、`torch`、`accelerate`。
- **Git LFS。** 如需读取 `Ultra-Low-Bit-Quantization-Experiments/results/fidelity_data.json` 的展开内容，先运行 `git lfs pull`。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Quantization-Methods-Comparison-and-Practice
cd Deep-Learning/Quantization-Methods-Comparison-and-Practice

python -m unittest discover -s tests -v
```

离线测试结束时输出：

```text
Ran 16 tests in <n>s

OK
```

### 2. 运行 4-bit 量化与 vLLM 吞吐对比

AutoRound、GPTQ、AWQ、bitsandbytes、Qwen2.5-72B 以及自定义校准数据集的完整 Python 代码片段在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)。在克隆好的 `vllm/benchmarks/` 目录中运行 vLLM 吞吐基准：

```bash
python benchmark_throughput.py --input-len 100 --output-len 250 --max-model-len 512 --device cuda --model kaitchup/Meta-Llama-3.1-8B-Instruct-autoround-gptq-4bit-sym
```

2024-08-09 `vLLM 0.5.4` 实测日志的末尾输出：

```text
Throughput: 13.06 requests/s, 4571.29 tokens/s
```

### 3. 运行 NVFP4 端到端脚本

```bash
cd NVFP4
pip install -r requirements.txt
python3 end_to_end_nvfp4.py
```

脚本依次完成 W4A16 量化（5–8 分钟）、W4A4 量化（12–15 分钟，取 `HuggingFaceH4/ultrachat_200k` 16 条样本）、自动复制缓存中的 `tokenizer.model`、vLLM 对比 BF16 / W4A16 / W4A4 吞吐，以及 `transformers` 纯模型显存测量。预期汇总格式见[结果 2](#结果-2nvfp4-在-blackwell-与-h100-上的表现)中的 H100 输出块。

### 4. 运行超低比特与 4-bit 阈值脚本

```bash
cd Ultra-Low-Bit-Quantization-Experiments
bash scripts/00_check_environment.sh
bash scripts/phase2_100samples.sh
```

`00_check_environment.sh` 会检查 `nvidia-smi`、显存、Python 3.10+、磁盘空间（≥100 GB）和核心包；`phase2_100samples.sh` 在 `mmlu_abstract_algebra`（`--limit 100`）上依次评测 `Qwen/Qwen2.5-*-Instruct` 与 `unsloth/Qwen2.5-*-Instruct-bnb-4bit`（`0.5B` 到 `32B`）。每个模型评测输出如下格式的 `lm_eval` 表格：

```text
|      Tasks       |Version|Filter|n-shot| Metric  |   |Value |   |Stderr|
|------------------|------:|------|-----:|---------|---|-----:|---|-----:|
|mmlu_abstract_alge|      1|none  |     0|acc_norm |↑  |0.5800|±  |0.0500|
```

1-bit `bitnet.cpp` 与 2-bit VPTQ 的命令行步骤见 [`Ultra-Low-Bit-Quantization-Experiments/`](Ultra-Low-Bit-Quantization-Experiments/)。

### 某一步停下来时

| 看到的报错或现象 | 处理方法 |
|---|---|
| `NVFP4/end_to_end_nvfp4.py` 打印 `❌ 失败: ...` 并退出码 1 | 检查 `meta-llama/Llama-3.1-8B-Instruct` 的 Hugging Face 访问权限，并确认已安装 `llmcompressor`、`torch`、`transformers`、`vllm` |
| `NVFP4/end_to_end_nvfp4.py` 打印 `⚠️  W4A4 失败 (继续测试): ...` | W4A4 校准阶段失败（常见原因是 `HuggingFaceH4/ultrachat_200k` 下载失败或显存不足）；脚本仍会继续测试 BF16 与 W4A16，或调小 `CALIBRATION_SAMPLES` 后重试 |
| `00_check_environment.sh` 报 `显存检查: FAIL (<40GB, 显存不足)` 或 `FAIL nvidia-smi 不可用` | 换用至少 40 GB 显存（测到 14B）或 70 GB 显存（测到 32B）且 NVIDIA 驱动正常的 GPU 虚拟机 |
| `00_check_environment.sh` 报 `空间检查: FAIL (至少需要 100GB)` 或 `版本检查: FAIL (需要 Python 3.10+)` | 清理出至少 100 GB 磁盘空间存放模型权重，并切换到 Python 3.10+ 环境 |
| `scripts/01_quantize_models.py` 报 `有 <n> 个模型量化失败，请检查日志` | 查看 `quantized_models/quantization_log.json` 与 `logs/quantization.log`；`autoawq`/`auto-gptq` 与 `transformers 4.57+` 存在兼容问题，可改用预量化的 `unsloth/*-bnb-4bit` 或回退 `transformers==4.47.1` |
| `scripts/03_analyze_results.py` 报 `❌ 未找到评估结果文件，请先运行 02_evaluate_models.sh` | 先运行 `02_evaluate_models.sh` 生成 `results/raw/*.json`，否则脚本会回退到合成演示数据 |
| VPTQ 量化过程报 CUDA 非法内存访问 | 将 `--num_centroids` 与 `--num_res_centroids` 控制在 `4096` 以内，除非所用 CUDA 内核支持更大码本 |
| 安装 `Ultra-Low-Bit-Quantization-Experiments/requirements.txt` 发生版本冲突 | 只安装文件前半段的锁定版本（`torch==2.6.0`、`transformers==4.57.3`、`bitsandbytes==0.49.0`、`lm-eval==0.4.9.2`）或 2026-01-05 组合（`transformers==4.47.1`、`bitsandbytes==0.45.0`、`lm-eval==0.4.9.2`），不要重复安装后半段冲突行 |
