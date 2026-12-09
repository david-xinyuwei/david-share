# Attention、KV Cache 布局与并行策略：5D 布局、CSA/HCA、Gated DeltaNet 与 TP/DP/EP

[![主题](https://img.shields.io/badge/%E4%B8%BB%E9%A2%98-Attention%20%C2%B7%20KV%20Cache%20%C2%B7%20Parallelism-0078D4)](#目的)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-Azure%20H100%20NVL%2095%20GB%20%C2%B7%20SGLang%20ROCm-0078D4)](#实现效果)
[![日期](https://img.shields.io/badge/%E5%B7%A5%E4%BD%9C%E6%97%A5%E6%9C%9F-2026--03%20%E8%87%B3%202026--08-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-20%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

大模型推理团队经常把数值精度、内存分页、页内物理布局、Attention 计算核、序列长度压缩、线性注意力替换以及 Tensor / Data / Expert Parallelism（TP / DP / EP）混成一件事。边界一旦混淆，轻则走慢路径，重则出现静默读错布局、启动校验失败或长上下文选型失误。本主题目录整合了五篇源稿合并而成的架构解析，以及 2026 年 12 月 7 日从独立项目并入的 3 个配套章节目录（[`KV-Cache-5D-Layout/`](KV-Cache-5D-Layout/)、[`Long-Context-Efficient-Attention/`](Long-Context-Efficient-Attention/) 与 [`Gated-DeltaNet-Linear-Attention/`](Gated-DeltaNet-Linear-Attention/)），回答 4 个问题：

1. KV Cache 精度、PagedAttention、页内物理布局、FlashAttention、布局 DSL 以及 TP / DP / EP 并行如何在 32 卡拓扑下组合且互不冲突？
2. SGLang 的 `SHUFFLE 5D` KV Cache 物理上重排了什么，为什么 Target worker 用 5D 而推测解码的 Draft worker 仍保持 NHD？
3. DeepSeek-V4 的 Compressed Sparse Attention（CSA）与 Heavily Compressed Attention（HCA）在 H100 长上下文下节省多少 KV Cache 与前向耗时？
4. Gated DeltaNet 的 $O(n)$ 线性注意力在 H100 上从多长序列开始快过 FlashAttention，它在显存和算子层面有哪些边界？

4 个问题的结论在[实现效果](#实现效果)。五篇源稿的完整技术正文（全部 6 张总览图、49 张细节原图、表格与推导）保存在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)；3 个并入章节保持原文件不变，分别位于 [`KV-Cache-5D-Layout/`](KV-Cache-5D-Layout/)、[`Long-Context-Efficient-Attention/`](Long-Context-Efficient-Attention/) 和 [`Gated-DeltaNet-Linear-Attention/`](Gated-DeltaNet-Linear-Attention/)。运行离线校验或复现各章节脚本，按[操作步骤](#操作步骤)和 [`docs/TESTING_CN.md`](docs/TESTING_CN.md) 执行。

<img src="images/m02_fig1_five_axes.png" width="900" alt="Attention 优化的五条正交轴：1. 精度（FP8 / BF16）、2. 分页（PagedAttention）、3. 页内布局（NHD 与 SHUFFLE 5D）、4. 计算核（FlashAttention / AITER / FlyDSL）、5. 并行策略（TP / DP / EP）。五条轴彼此独立组合。">

图里画的是 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 拆开的五条正交设计轴。精度决定单个元素的字节数，PagedAttention 管理逻辑页到物理页的映射表，页内布局决定单页内字节的物理顺序，计算核按这份布局契约读取并计算，TP / DP / EP 在多卡上分别切分单请求计算、并发请求集合和 MoE 专家权重。这是作者原创解释图。

开始之前要知道 4 点：原始工作跨度为 2026 年 3 月至 8 月（Gated DeltaNet H100 实测在 2026 年 3 月 1 日，CSA / HCA H100 实测在 2026 年 5 月，`KV-Cache-5D-Layout` 首次提交于 2026 年 8 月 14 日，五篇源稿合集首次提交于 2026 年 8 月 28 日），3 个子章节于 2026 年 12 月 7 日并入本目录且原文件未改动；[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 与 [`KV-Cache-5D-Layout/`](KV-Cache-5D-Layout/) 记录的是确定性算术和公开源码溯源（SGLang commit `878fff156`、MiMo-V2.5-Pro `config.json`、SGLang PR `#23808`），不新增端到端基准测试；CSA / HCA 与 Gated DeltaNet 的 H100 脚本使用随机张量验证扩展性与核耗时，不代表模型精度；两个 GPU 基准章节的原始结果 JSON 通过 Git LFS 存储（轻量检出时为指针文件，完整数据表见各章节 README）。

## 实现效果

按工作的先后顺序，4 个结果：

1. [五条正交轴、MiMo-V2.5-Pro 补零算术与 TP8 DP4 EP32 拓扑](#结果-1五条正交轴mimo-v25-pro-补零算术与-tp8-dp4-ep32-拓扑)：32 层 128K 示例中，FP8 将 KV Cache 从 16 GiB 减半到 8 GiB；MiMo-V2.5-Pro 的 `K=192 / V=128` 去掉 V 补零后，K+V 合并宽度减少 16.67%；TP8 每卡产生 3,392 行 fused-QKV，FP8 scale 为 `[216, 48]` 而扁平化错误得到 `[212, 48]`，因此 32 卡需按 4 组 TP8 Attention 加 1 个 EP32 域部署 384 个专家（每卡 12 个）。
2. [SGLang SHUFFLE 5D 布局与 Target 和 Draft 契约](#结果-2sglang-shuffle-5d-布局与-target-和-draft-契约)：`X = 16 / bytes per element` 在 FP8 下为 16、在 BF16 下为 8；`page_size=64`、`head_dim=192` 的 FP8 缓存中 K 为 `[B, H, 12, 64, 16]`（`192 / 16 = 12`），V 为 `[B, H, 4, 192, 16]`（`64 / 16 = 4`）。若按 NHD 语义直接读取 5D 缓冲区，程序不会报错，但会静默破坏 Attention 计算：
3. [DeepSeek-V4 CSA 与 HCA 在 Azure H100 上的基准测试](#结果-3deepseek-v4-csa-与-hca-在-azure-h100-上的基准测试)：在 H100 NVL 95 GB 上测到 128K 长度时，原生 PyTorch CSA（`m=4`、`top-k=64`）前向耗时 0.93 ms，标准 MHA 为 73.4 ms（快 78.9×，KV Cache 压缩 64×），HCA（`m'=64`）为 2.67 ms（快 27.5×，KV Cache 压缩 1024×），CSA 在约 8K 长度跨过 MHA，HCA 在 1K 至 4K 之间跨过；论文整模型部署数据报告相对 V3.2 节省约 93%（V4-Flash）和约 90%（V4-Pro）KV Cache。
4. [Gated DeltaNet 对比 FlashAttention 的 Azure H100 核基准](#结果-4gated-deltanet-对比-flashattention-的-azure-h100-核基准)：在 H100 NVL 95 GB（`heads=16`、`head_dim=128`、BF16）上，GDN Chunk 在 8K 至 16K 区间超过 FlashAttention，16,384 长度下 3.357 ms 对比 7.133 ms（快 2.1x），32,768 长度下 6.786 ms 对比 35.656 ms（快 5.3x），但前向峰值显存高 4x（2,115.0 MB 对比 514.0 MB），且 `fla 0.4.1` 在 65,536 及以上报 `Triton Error`。

数据来源：结果 1 来自 2026 年 8 月 28 日首次提交的五源稿完整解析 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)（溯源 SGLang commit `878fff156`、MiMo-V2.5-Pro `config.json` 与 SGLang PR `#23808`）。结果 2 来自 2026 年 8 月 14 日首次提交的 [`KV-Cache-5D-Layout/README-CN.md`](KV-Cache-5D-Layout/README-CN.md) 及脚本 [`KV-Cache-5D-Layout/scripts/make_figures.py`](KV-Cache-5D-Layout/scripts/make_figures.py)。结果 3 来自 2026 年 5 月在 Azure Korea Central `Standard_NC40ads_H100_v5` 上执行的独立测试，记录在 [`Long-Context-Efficient-Attention/README-CN.md`](Long-Context-Efficient-Attention/README-CN.md) 与 [`Long-Context-Efficient-Attention/scripts/standalone_csa_benchmark.py`](Long-Context-Efficient-Attention/scripts/standalone_csa_benchmark.py)。结果 4 来自 2026 年 3 月 1 日在 Azure `Standard_NC40ads_H100_v5` 上执行的独立核测试，记录在 [`Gated-DeltaNet-Linear-Attention/README-CN.md`](Gated-DeltaNet-Linear-Attention/README-CN.md) 与 [`Gated-DeltaNet-Linear-Attention/scripts/gdn_kernel_benchmark.py`](Gated-DeltaNet-Linear-Attention/scripts/gdn_kernel_benchmark.py)。离线验证清单见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：五条正交轴、MiMo-V2.5-Pro 补零算术与 TP8 DP4 EP32 拓扑

<img src="images/m02_fig5_tp8_dp4_ep32.png" width="900" alt="32 张 GPU 上重叠的 TP8、DP4 与 EP32 通信组：4 个 DP 组（DP0 至 DP3）各自在 8 张卡上运行完整 TP8 Attention，同时全部 32 张卡组成 1 个 EP32 专家域保存 384 个路由专家（每卡 12 个）。">

来自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 的 32 卡重叠通信组图：4 个 DP 组各自保持完整的 TP8 Attention（每卡 16 个 Q head、1 个 K head 和 1 个 V head），全部 32 张卡共享 1 个 EP32 域保存 384 个路由专家（每卡 12 个专家）。

| 设计轴与推导项（`docs/EXPLANATION_CN.md`） | 关键输入 | 推导值或契约 | 适用范围与边界 |
|---|---|---|---|
| KV Cache 精度（原稿 #1） | 32 层、128K token、8 个 KV head、`head_dim=128` | BF16：16 GiB；FP8：8 GiB | 示例算术；减半显存的是 FP8，不是 5D 布局 |
| PagedAttention + FlashAttention（原稿 #4） | AITER `pa_decode_gluon` 与 FlashInfer | 页表寻址与分块在线 Softmax 可融合在同一个 kernel 内 | AITER（ROCm）与 FlashInfer（NVIDIA）是算子库，不是独立注意力算法 |
| TP 与 EP 教学通信模型（原稿 #5） | Ring AllReduce `2A(P-1)/P`；5 假设单层模型 `EP/TP = k/2` | 每卡 AllReduce：1.75 A（P=8）、1.875 A（P=16）；交点 `k = 2` | 仅作教学模型；实际耗时受重叠、FP8 dispatch 与热点卡影响 |
| 非对称 K/V 补零（原稿 #13，MiMo-V2.5-Pro） | `K = 192`、`V = 128` 补零到 `192 / 192` | 补零后 V 为原生 1.5×（占 192 的 33.33%）；K+V 384 对比 320 减少 16.67% 宽度 | 确定性形状算术，不是端到端提速结论，也不宣称已完成 CuTe DSL 实测 |
| MiMo-V2.5-Pro `TP8 / DP4 / EP32`（原稿 #14） | 70 层（10 Global + 60 SWA）、128 Q / 8 KV、384 专家、top-8 | TP8 每卡 3,392 行 fused-QKV；FP8 scale `[216, 48]` 对扁平化 `[212, 48]`；EP32 每卡 12 专家 | 限定于公开 FP8 fused-QKV checkpoint 与 SGLang PR `#23808`；直接 `--tp 16` 启动失败 |

### 结果 2：SGLang SHUFFLE 5D 布局与 Target 和 Draft 契约

<img src="KV-Cache-5D-Layout/images/fig2-nhd-vs-5d.png" width="900" alt="4 个 token、head_dim=4、向量宽度 X=2 共 16 个元素的 NHD 与 5D 地址对照：NHD 连续存放 t0d0 t0d1 t0d2 t0d3，5D 将所有 token 的 d0 和 d1 放在地址 0 到 7，d2 和 d3 放在地址 8 到 15。">

来自 [`KV-Cache-5D-Layout/README-CN.md`](KV-Cache-5D-Layout/README-CN.md) 的最小地址算例（`T=4`、`D=4`、`X=2`，共 16 个元素）。在 SGLang commit `878fff156`（`SGLANG_AITER_KV_CACHE_LAYOUT=vectorized_5d`）中，`X = 16 / bytes per element` 在 FP8 下等于 16、在 BF16 / FP16 下等于 8。当 `page_size=64`、`head_dim=192` 且为 FP8 时，K 为 `[B, H, 12, 64, 16]`（`192 / 16 = 12`），V 为 `[B, H, 4, 192, 16]`（`64 / 16 = 4`）。若按 NHD 语义直接读取 5D 缓冲区，程序不会报错，但会静默破坏 Attention 计算：

```text
5D addresses 0..3:        t0d0  t0d1  t1d0  t1d1
NHD reader expects 0..3:  t0d0  t0d1  t0d2  t0d3
```

由于 Multi-layer EAGLE Draft Extend 路径按 NHD 读取，SGLang 让 Target worker 走 AITER `SHUFFLE 5D`，同时把推测解码 Draft worker 单独覆写为 NHD。该结论限定于 SGLang commit `878fff156` 的 ROCm / AITER 路径，不推广为跨框架标准。

### 结果 3：DeepSeek-V4 CSA 与 HCA 在 Azure H100 上的基准测试

<img src="Long-Context-Efficient-Attention/images/benchmark_forward_time.png" width="900" alt="Azure H100 NVL 上 1K 到 128K 序列长度的前向耗时（毫秒）：标准 MHA 从 0.12 ms 升至 73.4 ms，CSA 保持在 0.28 ms 至 0.93 ms，HCA 保持在 0.18 ms 至 2.67 ms。">

2026 年 5 月在 Azure `Standard_NC40ads_H100_v5`（1 × NVIDIA H100 NVL 95 GB，Korea Central，PyTorch 2.7，BF16，`dim=512`，`heads=8`，CSA `m=4`、`top-k=64`，HCA `m'=64`，预热 3 次取 10 次中位数，基线 `F.scaled_dot_product_attention` 走 FlashAttention 2）上的独立 PyTorch 实测（完整章节见 [`Long-Context-Efficient-Attention/README-CN.md`](Long-Context-Efficient-Attention/README-CN.md)）：

| 序列长度 | 标准 MHA KV | CSA KV（`m=4`、`k=64`） | HCA KV（`m'=64`） | 标准 MHA 耗时 | CSA 耗时 | HCA 耗时 | CSA 提速 | HCA 提速 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1K | 2.1 MB | 0.03 MB | 0.00 MB | 0.12 ms | 0.28 ms | 0.18 ms | 0.4× | 0.7× |
| 4K | 8.4 MB | 0.13 MB | 0.01 MB | 0.22 ms | 0.28 ms | 0.18 ms | 0.8× | 1.2× |
| 16K | 33.6 MB | 0.52 MB | 0.03 MB | 1.37 ms | 0.28 ms | 0.20 ms | 4.9× | 6.9× |
| 32K | 67.1 MB | 1.05 MB | 0.07 MB | 4.61 ms | 0.36 ms | 0.34 ms | 12.8× | 13.6× |
| 64K | 134 MB | 2.10 MB | 0.13 MB | 18.5 ms | 0.58 ms | 0.87 ms | 32.0× | 21.3× |
| 128K | 268 MB | 4.19 MB | 0.26 MB | 73.4 ms | 0.93 ms | 2.67 ms | 78.9× | 27.5× |

边界说明：独立测试中 CSA 的 64× KV 压缩由 4× 块压缩（CSA 独有）、8× MQA 共享和 2× K+V 合并存储组成；随机权重只验证扩展趋势，不包含 DeepSeek-V4 生产版的滑动窗口分支与重叠压缩器。1M token 下理论 KV 条目数从 1,000,000（MHA）降为 250,000（CSA，`m=4`）和 15,625（HCA，`m'=64`）。DeepSeek-V4 技术报告 Figure 1 给出的是整模型部署对比：相对 V3.2，V4-Flash 节省约 93% KV Cache、FLOPs 为 10%，V4-Pro 节省约 90% KV Cache、FLOPs 为 27%；公开 `inference/model.py` 默认参数（`window_size=128`、`index_topk=512`、`compress_ratios=(0, 0, 4, 128, 4, 128, 4, 0)`）与本独立探针不同。

### 结果 4：Gated DeltaNet 对比 FlashAttention 的 Azure H100 核基准

2026 年 3 月 1 日在 Azure `Standard_NC40ads_H100_v5`（NVIDIA H100 NVL 95 GB，PyTorch `2.9.1+cu128`、`flash-attn 2.8.3`、`fla 0.4.1`、`triton 3.5.1`，`batch=1`、`heads=16`、`head_dim=128`、BF16，5 次预热加 20 次计时取中位数）上的独立核实测（完整章节见 [`Gated-DeltaNet-Linear-Attention/README-CN.md`](Gated-DeltaNet-Linear-Attention/README-CN.md)）：

| 序列长度 | FlashAttention 延迟（ms） | GDN Chunk 延迟（ms） | GDN FusedRecurrent 延迟（ms） | GDN Chunk / FA 比值 | FlashAttention 峰值显存（MB） | GDN Chunk 峰值显存（MB） | GDN FusedRecurrent 峰值显存（MB） |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,024 | 0.078 | 0.306 | 0.279 | 3.92x | 16.1 | 66.1 | 20.1 |
| 4,096 | 0.388 | 0.515 | 0.976 | 1.33x | 64.3 | 264.4 | 80.2 |
| 16,384 | 7.133 | 3.357 | 7.705 | 0.47x（快 2.1x） | 257.0 | 1,057.5 | 321.0 |
| 32,768 | 35.656 | 6.786 | 15.571 | 0.19x（快 5.3x） | 514.0 | 2,115.0 | 642.0 |
| 65,536 | 148.629 | Triton Error | Triton Error | — | 1,028.0 | — | — |
| 131,072 | 623.789 | Triton Error | Triton Error | — | 2,056.0 | — | — |

边界说明：GDN Chunk 在前向计算阶段需保存分块中间状态，峰值显存约为 FlashAttention 的 4x，换取推理阶段常数级 $O(1)$ 状态体积；在 `head_dim=128` 下，`fla 0.4.1` 的 Triton 核在 65,536 及以上长度报错。章节引用的外部基准归属原作者：ICLR 2025 论文（1.3B 参数、100B token）报告平均零样本精度比 Mamba 高 +3.5%（GDN + SWA 混合为 +5.8%）；Qwen3.5 官方博客报告在 48 层 GDN 加 16 层 Attention 混合架构下，256K 吞吐比 Qwen3-Max 快 19.0x、KV Cache 减少约 75%。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（第 1 步） | 本机；实测环境为 Windows、Python 3.13.17 | 不到 1 秒：2026 年 12 月 8 日跑了 3 次，每次 0.19 到 0.21 秒 | 不产生 Azure 费用 |
| 重绘 `KV-Cache-5D-Layout/` 里的 5 张图（第 2 步） | 本机 | 未记录 | 不产生 Azure 费用 |
| CSA + HCA 独立基准（第 3 步），2026 年 5 月 | Azure `Standard_NC40ads_H100_v5`（1 × NVIDIA H100 NVL 95 GB），Korea Central | 未记录 | 每小时 9.423 美元（Korea Central） |
| Gated DeltaNet 对比 FlashAttention 核基准（第 4 步），2026 年 3 月 1 日 | Azure `Standard_NC40ads_H100_v5`（1 × NVIDIA H100 NVL 95 GB），区域未记录 | 未记录 | 每小时 6.98 美元（按 East US 计算，因为这次运行的区域未记录） |

数据来源：离线测试的耗时是 2026 年 12 月 8 日实测的，`python -m unittest discover -s tests` 跑了 3 次，unittest 报告 20 项测试用时 0.050 到 0.059 秒，表里的时间包含 Python 启动。两个基准章节都没有记录运行时长。[`Long-Context-Efficient-Attention/README-CN.md`](Long-Context-Efficient-Attention/README-CN.md) 记录了日期、VM 规格和区域，原始结果 [`csa_benchmark_results.json`](Long-Context-Efficient-Attention/data/csa_benchmark_results.json) 没有时间戳。[`Gated-DeltaNet-Linear-Attention/README-CN.md`](Gated-DeltaNet-Linear-Attention/README-CN.md) 记录了日期和 VM 规格，没有记录区域；[`benchmark_results.json`](Gated-DeltaNet-Linear-Attention/results/benchmark_results.json) 只有保存结果时写入的一个时间戳（`2026-03-01T11:49:28`），没有开始时间。该章节还写了 East US 每小时约 3.37 美元（未注明日期），并估算 benchmark 需要 8 小时；这 8 小时是估算，不是实测。价格是 Azure Retail Prices API 的 Linux 按需目录价，2026 年 12 月 8 日读取，只含 VM 本身，不含 OS 磁盘、网络、安装和空闲时间。结果 1 和结果 2 来自算术推导和源码阅读，没有运行环节，所以表里没有这两行。

## 操作步骤

按以下步骤在本地运行离线检查，并按需重绘配图或在 CUDA GPU 上复现章节基准脚本。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本目录并运行离线测试 | `git sparse-checkout`、`python -m unittest discover -s tests -v` | 测试：不到 1 秒（[实测](docs/TESTING_CN.md#离线测试)）；拉取：未记录 |
| 2 | 本机（可选） | 重绘 `KV-Cache-5D-Layout/` 里的 5 张图 | `python scripts/make_figures.py` | 未记录 |
| 3 | CUDA GPU 虚拟机（可选） | 复现 CSA + HCA 独立基准并生成流程图 | `python3 -u scripts/standalone_csa_benchmark.py --output data/csa_benchmark_results.json` | 未记录 |
| 4 | CUDA GPU 虚拟机（可选） | 复现 Gated DeltaNet 对比 FlashAttention 核基准 | `python3 scripts/gdn_kernel_benchmark.py --output results/benchmark_results.json` | 未记录 |

前置条件：

- **离线检查（第 1 步）。** 仅需 Python 3 标准库，不需要 GPU、网络或第三方依赖。已在 Windows Python 3.13 验证（[docs/TESTING_CN.md](docs/TESTING_CN.md#离线测试)）。
- **5D 配图重绘（第 2 步）。** 需安装 [`KV-Cache-5D-Layout/requirements.txt`](KV-Cache-5D-Layout/requirements.txt) 中的 `matplotlib>=3.7`。
- **CSA + HCA 基准（第 3 步）。** 需 CUDA GPU（原测使用 Azure `Standard_NC40ads_H100_v5`，1 × NVIDIA H100 NVL 95 GB）以及 [`Long-Context-Efficient-Attention/requirements.txt`](Long-Context-Efficient-Attention/requirements.txt) 中的 `torch==2.7.0` 和 `pillow>=10.4.0`。
- **Gated DeltaNet 基准（第 4 步）。** 需 CUDA GPU（原测使用 Azure `Standard_NC40ads_H100_v5`，1 × NVIDIA H100 NVL 95 GB）以及 [`Gated-DeltaNet-Linear-Attention/requirements.txt`](Gated-DeltaNet-Linear-Attention/requirements.txt) 中的 `torch`、`flash-attn`、`fla` 和 `triton`（原测版本 PyTorch `2.9.1+cu128`、`flash-attn 2.8.3`、`fla 0.4.1`、`triton 3.5.1`）。
- **Git LFS（可选）。** 如需读取 `Long-Context-Efficient-Attention/data/csa_benchmark_results.json` 和 `Gated-DeltaNet-Linear-Attention/results/benchmark_results.json` 的原始 JSON 内容而非章节 README 表格，请先执行 `git lfs pull`。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/Attention-Memory-And-Parallelism
cd DL-Algorithm-Insights/Attention-Memory-And-Parallelism

python -m unittest discover -s tests -v
```

最后一条命令不需要 GPU 或外部依赖，结束输出如下：

```text
Ran 20 tests in <n>s

OK
```

### 2. 重绘 5D KV Cache 配图（可选）

```bash
cd KV-Cache-5D-Layout
pip install -r requirements.txt
python scripts/make_figures.py
```

脚本会在 `KV-Cache-5D-Layout/images/` 下生成 5 张 PNG 并打印文件大小，以 `done` 结束。

### 3. 在 CUDA GPU 上运行 CSA + HCA 独立基准（可选）

```bash
cd Long-Context-Efficient-Attention
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -u scripts/standalone_csa_benchmark.py --output data/csa_benchmark_results.json
python3 scripts/generate_csa_diagrams.py
```

脚本依次记录 `1,024` 到 `131,072` 的耗时与压缩比，打印对比标准 MHA 的加速倍数，最后输出 `Results saved to data/csa_benchmark_results.json`。

### 4. 在 CUDA GPU 上运行 Gated DeltaNet 对比 FlashAttention 核基准（可选）

```bash
cd Gated-DeltaNet-Linear-Attention
pip install -r requirements.txt
python3 scripts/gdn_kernel_benchmark.py --output results/benchmark_results.json
```

脚本内置默认输出路径是 `/root/gdn-benchmark/results/benchmark_results.json`，运行时需显式传入 `--output results/benchmark_results.json`。运行后会打印 `BENCHMARK SUMMARY` 与 `MEMORY COMPARISON (Peak MB)` 两张表并写入 JSON。

### 某一步停下来时

| 看到报错 | 怎么处理 |
|---|---|
| `RuntimeError: This benchmark requires a CUDA GPU. CPU execution is not supported` | `Long-Context-Efficient-Attention/scripts/standalone_csa_benchmark.py` 必须在 CUDA GPU 机器上运行，不支持 CPU |
| `standalone_csa_benchmark.py` 输出 `OOM at seq_len=<seq_len>` | 用 `--seq-lens 1024 4096 16384 32768` 缩小最大长度，或换用显存更大的 GPU；记录中 1K 至 128K 全部 6 个长度的那次运行用的是 H100 NVL 95 GB（[Long-Context-Efficient-Attention/README-CN.md](Long-Context-Efficient-Attention/README-CN.md)） |
| `[SKIP] flash-attn not installed` 或 `[SKIP] fla library not installed or API changed` | 在当前 CUDA Python 环境中安装 `flash-attn`、`fla` 和 `triton` 后重跑 `gdn_kernel_benchmark.py` |
| `seq_len` 65,536 或 131,072 出现 `[ERROR] GDN kernel call failed:` 或 `Triton Error` | `fla 0.4.1` 在 `head_dim=128` 下的已知限制；改用 `--seq-lens 1024 4096 16384 32768`，或验证新版 `fla` / `triton` |
| 保存 `/root/gdn-benchmark/results/benchmark_results.json` 时报 `FileNotFoundError` | 命令行显式加上 `--output results/benchmark_results.json` |
| 基准 JSON 文件里只看到 `version https://git-lfs.github.com/spec/v1` | 执行 `git lfs pull` 拉取 LFS 对象，或直接查阅各章节 README 中的完整实测表 |
