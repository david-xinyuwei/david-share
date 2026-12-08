# UniAD FlashAttention-2 训练优化与 VAD 向量化感知

[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-UniAD%20%C2%B7%20VAD-0078D4)](#目的)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-Azure%20NC40ads__H100__v5%20%C2%B7%20H100%20NVL%2094%20GB-0078D4)](#实现效果)
[![日期](https://img.shields.io/badge/%E5%B7%A5%E4%BD%9C%E6%97%A5%E6%9C%9F-2025%E5%B9%B45%E6%9C%88%E4%B8%8E11%E6%9C%88%20%C2%B7%202026%E5%B9%B412%E6%9C%88%E5%B9%B6%E5%85%A5-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-14%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

训练 UniAD 这类端到端自动驾驶感知模型时，显存占用高、单轮训练耗时长；规划阶段如果继续沿用稠密鸟瞰图（BEV）栅格，也会增加推理开销。本目录整合了 UniAD Stage 1 的 FlashAttention-2 优化代码、训练配置与 6 个 epoch 原始日志，并纳入了 2026 年 12 月 7 日并入的早期章节 [VAD-Training/](VAD-Training/)（保留原 README 与图片），回答 4 个问题：

1. UniAD 中哪些注意力层替换为 FlashAttention-2，为什么 BEV 编码器和交叉注意力保持原样？
2. 在单卡 Azure `NC40ads_H100_v5`（NVIDIA H100 NVL 94 GB）上跑完 6 个 epoch，FP16 + FlashAttention-2 相对 FP32 和 FP16 基线能提速多少、节省多少显存？
3. FP16 + FlashAttention-2 在 6 个 epoch 下的训练 loss、梯度稳定性与多卡扩展表现如何，有哪些边界条件？
4. VAD（[VAD-Training/](VAD-Training/)）如何用折线向量化表征和可微规划约束替代稠密 BEV 栅格？

4 个问题的答案在[实现效果](#实现效果)。原版完整部署指南保留在 [docs/RESULTS_CN.md](docs/RESULTS_CN.md)；完整分析报告与架构说明见 [06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md](06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md)、[06_Documentation/UniAD_Architecture_Complete.md](06_Documentation/UniAD_Architecture_Complete.md) 和 [06_Documentation/DEPLOYMENT_GUIDE.md](06_Documentation/DEPLOYMENT_GUIDE.md)。运行离线检查或在 GPU 上复现训练，按[操作步骤](#操作步骤)执行；离线测试覆盖范围见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

<img src="VAD-Training/images/5.png" width="900" alt="来自 arXiv:2303.12077 的 VAD 总体架构与三条向量化安全约束图：左侧多视角相机图像经 Backbone 与 BEV 编码器生成 BEV 特征；中间 Map Queries 进入 Vectorized Map Transformer 输出地图折线 Map Vectors，Agent Queries 进入 Vectorized Motion Transformer 输出动态目标运动折线 Motion Vectors；右侧 Planning Transformer 将 Ego Query 与更新后的 Agent/Map Queries、高层驾驶指令及 Ego Status 结合，解码自车规划折线 Ego Vector；最右侧仅在训练期启用三条约束，分别惩罚自车与他车碰撞、越过车道边界与车道方向偏离。">

图里画的是 [arXiv:2303.12077](https://arxiv.org/pdf/2303.12077) 提出的 VAD 两阶段架构（存放在 [VAD-Training/](VAD-Training/) 中的 `VAD-Training/images/5.png`），从多传感器 BEV 特征生成 Map、Motion 和 Ego 折线向量，并在训练阶段施加三条可微安全约束。

开始之前要知道 4 点：

- **日期与实际软件版本。** 3 份 6-epoch UniAD 日志于 2025 年 11 月 12–13 日录制在 Azure [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) 虚拟机上（NVIDIA H100 NVL 94 GB，Azure 区域为 Korea Central，取自日志打印的主机名 `h100vm.koreacentral.cloudapp.azure.com`）。原始日志记录的环境为 `Python 3.9.25`、`PyTorch 2.0.1+cu118`、`TorchVision 0.15.2+cu118`、`MMCV 1.6.1`、`MMDetection 2.26.0`、`MMDetection3D 1.0.0rc6+609ee08`、`NVCC 12.6`（`fp16_test.log` 为 `11.8`），分析报告记录 `FlashAttention 2.4.2`。早期安装说明（[docs/RESULTS_CN.md](docs/RESULTS_CN.md)）中写的是 `python=3.8`、`mmcv-full==1.6.0` 与 `mmdet==2.28.2`。[VAD-Training/](VAD-Training/) 章节在仓库中的最早提交日期为 2025 年 5 月 18 日，于 2026 年 12 月 7 日按原貌并入本目录。
- **验证阶段限制与数据集规模。** 3 组 UniAD 实验均完成 6 个 epoch × 每轮 323 次迭代（共 1,938 步，`samples_per_gpu=1`，加载预训练权重 `ckpts/bevformer_r101_dcn_24ep.pth`）并保存了第 6 个 epoch 的 checkpoint，但随后在进入验证步 `0/81` 时均因 `torch._dynamo.exc.InternalTorchDynamoError`（`TypeError: cannot create weak reference to 'Box3DMode' object`）中止，因此日志中不包含验证集 mAP 或 NDS 指标。分析报告把数据集标为「NuScenes v1.0-trainval」，但 batch size 为 1 时每轮 323 步训练与 81 帧验证集与 NuScenes v1.0-mini 的规模一致。多 GPU（8 卡 / 16 卡）数值属于文档估算，未经多卡实测；[VAD-Training/](VAD-Training/) 为原理与数据说明章节，不含训练脚本或 GPU 日志。
- **既有代码与脚本保留原样。** `01_Code/`、`02_Configs/` 和 `04_Analysis_Scripts/` 中的文件均未改动：[01_Code/__init__.py](01_Code/__init__.py) 未导入 `FlashMultiheadAttention`（部署到上游 UniAD 后需自行补一行 `from .flash_attention import FlashMultiheadAttention, FlashCrossAttention`）；[02_Configs/base_track_map_flashattn.py](02_Configs/base_track_map_flashattn.py) 继承 `./base_track_map.py`；[04_Analysis_Scripts/generate_6epochs_comparison.py](04_Analysis_Scripts/generate_6epochs_comparison.py) 硬编码读取 `training_logs/` 目录而非 `03_Logs/`。
- **Git LFS 结果文件。** [05_Results/comparison_6epochs_15iter.csv](05_Results/comparison_6epochs_15iter.csv) 与 [05_Results/comparison_with_speedup.csv](05_Results/comparison_with_speedup.csv) 使用 Git LFS 存储；未执行 `git lfs pull` 的克隆只能看到 129 字节指针文件，完整原始日志保存在 `03_Logs/`，离线测试会直接从日志复算全部 50 个对齐采样点。

## 实现效果

按工作的先后顺序，4 个结果：

1. [UniAD 解码器自注意力集成](#结果-1uniad-解码器自注意力集成)：FlashAttention-2 仅替换 `DetectionTransformerDecoder` 的 6 层自注意力（`embed_dims=256`、`num_heads=8`、`loss_scale=512`），6 层 BEV 编码器与解码器交叉注意力保留稀疏可变形注意力。
2. [单卡 H100 上 6 个 epoch 的训练速度与显存](#结果-2单卡-h100-上-6-个-epoch-的训练速度与显存)：在 6 个 epoch（每轮 323 次迭代）的 50 个每 15 iter 对齐采样点上，`FP16 + FlashAttention-2` 平均每次迭代 3.1907 秒（相对 FP32 的 4.1169 秒加速 `1.290x`，相对 FP16 的 3.2740 秒加速 `1.026x`），全部 192 次日志迭代的平均显存从 48.32 GB 降至 39.91 GB（降低 17.4%，节省 8.41 GB），逐轮加速比保持在 1.287x–1.295x。
3. [训练收敛、梯度稳定性与多卡扩展边界](#结果-3训练收敛梯度稳定性与多卡扩展边界)：50 个采样点的平均 loss 从 115.67（FP32）和 97.78（FP16）降至 93.69（FP16 + FA2）且无 `loss: nan`；FP16/FA2 的梯度范数升至 236.99 / 231.14（FP32 为 83.05）；单卡下标准注意力只占 15–20% 算力，多卡估算加速比为 8 GPU ~1.38x、16 GPU ~1.45x。
4. [VAD 向量化场景表征与规划安全约束](#结果-4vad-向量化场景表征与规划安全约束)：把 `256×200×200` 融合 BEV 栅格压缩为显式折线（100 条地图线、15 条目标轨迹、6 个自车路点）后，表征体积降至 <25 KB、推理提速 2–9×（感知与向量化约 50 ms，规划 3 ms），并引入 3 条可微安全约束（防碰撞 1.5 m / 3 m、防越界 <1 m、车道方向一致）。

数据来源：结果 1–3 来自 2025 年 11 月 12–13 日在 Azure [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) 上的训练日志 [03_Logs/fp32_test.log](03_Logs/fp32_test.log)、[03_Logs/fp16_test.log](03_Logs/fp16_test.log) 和 [03_Logs/flashattn_test_6epochs.log](03_Logs/flashattn_test_6epochs.log)，由 [04_Analysis_Scripts/generate_6epochs_comparison.py](04_Analysis_Scripts/generate_6epochs_comparison.py) 汇总为 [05_Results/comparison_6epochs_15iter.csv](05_Results/comparison_6epochs_15iter.csv)，详述于 [docs/RESULTS_CN.md](docs/RESULTS_CN.md)、[06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md](06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md)、[06_Documentation/UniAD_Architecture_Complete.md](06_Documentation/UniAD_Architecture_Complete.md) 和 [06_Documentation/DEPLOYMENT_GUIDE.md](06_Documentation/DEPLOYMENT_GUIDE.md)。结果 4 来自并入章节 [VAD-Training/](VAD-Training/)（最早提交 2025 年 5 月 18 日，2026 年 12 月 7 日并入），整理自 VAD 论文 [arXiv:2303.12077](https://arxiv.org/pdf/2303.12077)。

### 结果 1：UniAD 解码器自注意力集成

[01_Code/flash_attention.py](01_Code/flash_attention.py) 通过 `@ATTENTION.register_module()` 实现了 `FlashMultiheadAttention`（调用 `flash_attn_qkvpacked_func`）与 `FlashCrossAttention`（调用 `flash_attn_func`）。[02_Configs/base_track_map_flashattn.py](02_Configs/base_track_map_flashattn.py) 开启 FP16（`loss_scale=512.`），仅把 `DetectionTransformerDecoder` 的 6 层自注意力替换为 `FlashMultiheadAttention`（`embed_dims=256`、`num_heads=8`、`attn_drop=0.1`、`proj_drop=0.1`）。

| UniAD 组件 | 原始实现 | 优化后实现 | 原因 |
|---|---|---|---|
| BEV 编码器（`BEVFormerEncoder`，6 层） | `TemporalSelfAttention` + `SpatialCrossAttention`（`MSDeformableAttention3D`） | 保持不变 | 稀疏可变形注意力与稠密 FlashAttention-2 不兼容 |
| 解码器自注意力（`DetectionTransformerDecoder`，6 层） | `MultiheadAttention` | `FlashMultiheadAttention` | 900 个 Query 间的稠密自注意力（256 维、8 头）适配 `flash_attn_qkvpacked_func` |
| 解码器交叉注意力（6 层） | `CustomMSDeformableAttention` | 保持不变 | 稀疏 BEV 采样模式（`num_levels=1`） |
| 骨干网络与颈部 | ResNet-101（DCNv2）+ FPN | 保持不变 | 卷积特征提取，非注意力算子 |

局限：[01_Code/flash_attention.py](01_Code/flash_attention.py) 在 `batch_first=False` 初始化时会发出警告并自动切换为 `batch_first=True`；且 [01_Code/__init__.py](01_Code/__init__.py) 实际并未导入 `FlashMultiheadAttention`（与 [06_Documentation/DEPLOYMENT_GUIDE.md](06_Documentation/DEPLOYMENT_GUIDE.md) 的描述不同），见[某一步停下来时](#某一步停下来时)。

### 结果 2：单卡 H100 上 6 个 epoch 的训练速度与显存

3 组配置均于 2025 年 11 月 12–13 日在单块 NVIDIA H100 NVL（94 GB）上跑完 6 个 epoch（每轮 323 次迭代，共 1,938 步）。下表为 [04_Analysis_Scripts/generate_6epochs_comparison.py](04_Analysis_Scripts/generate_6epochs_comparison.py) 采样并由 `tests/test_offline.py` 从原始日志独立复算的 50 个每 15 iter 对齐采样点均值；显存一列与原分析报告一致，取每次运行全部 192 次日志迭代的均值（50 个采样点的均值为 48.33 GB、41.20 GB 和 39.91 GB）：

| 配置 | 平均迭代耗时 | 平均 Loss | 显存占用 | 相对 FP32 加速比 |
|---|---:|---:|---:|---:|
| FP32 基线（`base_track_map_fp32.py`） | 4.1169 s | 115.67 | 48.32 GB | 1.000x |
| FP16 基线（`base_track_map_fp16.py`） | 3.2740 s | 97.78 | 41.20 GB | 1.257x |
| FP16 + FlashAttention-2（`base_track_map_flashattn.py`） | 3.1907 s | 93.69 | 39.91 GB | 1.290x |

同 50 个对齐采样点的逐 epoch 速度稳定性：

| Epoch | FP32 平均耗时 (s) | FP16 平均耗时 (s) | FP16 + FA2 平均耗时 (s) | FA2 相对 FP32 加速比 |
|---:|---:|---:|---:|---:|
| 1 | 4.1000 | 3.2508 | 3.1670 | 1.295x |
| 2 | 4.1157 | 3.2709 | 3.1876 | 1.291x |
| 3 | 4.1080 | 3.2788 | 3.1890 | 1.288x |
| 4 | 4.1272 | 3.2833 | 3.1967 | 1.291x |
| 5 | 4.1273 | 3.2811 | 3.2005 | 1.290x |
| 6 | 4.1313 | 3.2877 | 3.2112 | 1.287x |

摘自 [03_Logs/fp32_test.log](03_Logs/fp32_test.log)、[03_Logs/fp16_test.log](03_Logs/fp16_test.log) 和 [03_Logs/flashattn_test_6epochs.log](03_Logs/flashattn_test_6epochs.log) 的原始记录（Epoch 1 iter 30 与 Epoch 6 iter 320，省略各任务头分项 loss）：

```text
2025-11-12 13:14:55,497 - mmdet - INFO - Epoch [1][30/323] lr: 7.440e-05, time: 4.081, data_time: 0.101, memory: 49478, ..., loss: 181.5931, grad_norm: 116.2406
2025-11-12 15:52:53,976 - mmdet - INFO - Epoch [1][30/323] lr: 7.440e-05, time: 3.242, data_time: 0.093, memory: 42172, ..., loss: 150.8363, grad_norm: 149.3243
2025-11-13 01:40:12,789 - mmdet - INFO - Epoch [1][30/323] lr: 7.440e-05, time: 3.159, data_time: 0.027, memory: 40862, ..., loss: 135.8908, grad_norm: 136.2294
2025-11-13 03:22:18,208 - mmdet - INFO - Epoch [6][320/323] lr: 1.358e-05, time: 3.182, data_time: 0.031, memory: 40870, ..., loss: 74.0285, grad_norm: 231.5983
```

从首个日志迭代到 Epoch 6 iter 320 的实际墙钟耗时从 133.0 分钟（FP32）和 106.0 分钟（FP16）降至 103.1 分钟（FP16 + FA2）。MMCV 日志中的 `memory` 字段为峰值分配显存 MiB（FP32 `49,492` MiB = 48.33 GiB、FP16 `42,206` MiB = 41.22 GiB、FA2 `40,870` MiB = 39.91 GiB）；原分析报告的 48.32 GB、41.20 GB 和 39.91 GB（相对 FP32 节省 8.41 GB / 17.4%）是每次运行全部 192 次日志迭代的均值（MiB / 1024）。按全部非 NaN 日志行统计（FP32 192 行、FP16 173 行、FA2 149 行），平均迭代耗时分别为 4.1442 s、3.3018 s 与 3.2244 s。

### 结果 3：训练收敛、梯度稳定性与多卡扩展边界

在 50 个对齐采样点上，平均训练 loss 从 115.67（FP32）和 97.78（FP16）降至 93.69（FP16 + FA2；比 FP32 低 21.98，比 FP16 低 4.09）。Epoch 6 iter 320 的最终训练 loss 为 96.09（FP32）、83.79（FP16）和 74.03（FA2），3 份日志的全部 192 条迭代行均无 `loss: nan`。

需要同时注意两项训练现象与两项测试边界：

- **FP16 梯度范数放大与溢出跳过。** 50 个采样点的平均梯度范数为 83.05（FP32）、236.99（FP16）和 231.14（FA2）。在每份日志的全部 192 条记录行中，FP32 出现 0 次 `grad_norm: nan`，FP16（`loss_scale='dynamic'`）出现 19 次，FA2（`loss_scale=512.0`）出现 43 次。`generate_6epochs_comparison.py` 仅匹配数值型 `grad_norm` 行，因此在每 15 iter 对齐采样后恰好得到 50 条三方共有的记录。
- **日志无验证集精度指标。** 3 组运行均打印了 `Saving checkpoint at 6 epochs`，但随后在验证步 `0/81` 处因 `torch._dynamo.exc.InternalTorchDynamoError`（`TypeError: cannot create weak reference to 'Box3DMode' object`）中止，因此未记录验证集 mAP 和 NDS。
- **单卡下 FA2 相比 FP16 仅快 2.6%（`1.026x`）的原因。** 据 [06_Documentation/DEPLOYMENT_GUIDE.md](06_Documentation/DEPLOYMENT_GUIDE.md)，ResNet-101 骨干占总计算量 40–50%，可变形注意力占 20–30%，标准密集注意力仅占 15–20%。
- **多 GPU 扩展预期（估算，非实测）。** [docs/RESULTS_CN.md](docs/RESULTS_CN.md) 与 [06_Documentation/DEPLOYMENT_GUIDE.md](06_Documentation/DEPLOYMENT_GUIDE.md) 给出的多卡数据如下（8 卡与 16 卡行为估算值，未在多卡硬件实测）：

| GPU 数量 | FP16 相对 FP32 加速比 | FP16 + FA2 相对 FP32 加速比 | FA2 相对 FP16 额外增益 |
|---|---:|---:|---:|
| 1 卡（H100 NVL 实测） | 1.257x | 1.290x | +2.6% |
| 8 卡（估算） | 1.257x | ~1.38x | +10% |
| 16 卡（估算） | 1.257x | ~1.45x | +15% |

### 结果 4：VAD 向量化场景表征与规划安全约束

并入章节 [VAD-Training/](VAD-Training/) 解析了 VAD（[arXiv:2303.12077](https://arxiv.org/pdf/2303.12077)）的两阶段设计：先用 6 路相机（ResNet-50 + FPN + DepthHead）与 LiDAR 体素（SparseConv，0.1 m）融合为 `256×200×200` 密集 BEV 栅格，并经 4 帧 ConvGRU 融合时序记忆，再由向量化头压缩成显式折线用于规划：

| 向量化要素 | 来源模块 | 折线表示形式 | 安全约束与训练权重 |
|---|---|---|---|
| 静态道路地图 | BEV 栅格 + Map Query（`100×256`） | 100 条线 × 20 点 × 2 坐标 | `L_map`（Manhattan + Focal，`λ = 1.0`） |
| 动态周边目标轨迹 | BEV 栅格 + Agent Query（300） | 15 辆车 × 6 点 × 2 坐标（3 s） | `L_motion`（`l1` + Focal，`λ = 1.0`） |
| 自车规划轨迹 | Planning Transformer + Ego Query | 6 个路点 × 2 坐标（3 s） | `L_imi`（模仿损失，`λ = 1.0`） |
| 向量化安全边界 | 上述折线间距离与航向角 | 防碰撞、防越界、方向一致 | `L_col`（横向 `1.5 m` / 纵向 `3 m`，`λ = 5.0`）、`L_bd`（`< 1 m`，`λ = 5.0`）、`L_dir`（`> 10°` / `> 20°`，`λ = 2.0`） |

[VAD-Training/](VAD-Training/) 中给出的效率指标：场景表征从数十 MB 的稠密 BEV 栅格压缩至 `<25 KB`，推理提速 `2–9×`，感知与向量化耗时约 `50 ms`，Planning Transformer 耗时 `3 ms`（训练配置：AdamW `lr=2e-4`、`wd=0.01`，60 epoch Cosine Annealing，预热 1,000 iter）。注：该章节概览段将车道方向约束阈值写为 `> 10°`，第 5.1 节写为 `> 20°`，本文按 [VAD-Training/](VAD-Training/) 原文一并保留。

<img src="VAD-Training/images/6.png" width="900" alt="VAD 论文（arXiv:2303.12077）的 Figure 3「Illustration of Vectorized Planning Constraints」：三幅俯视道路示意图，蓝色为自车，红色为他车；左图 Ego-Agent Collision Constraint 标出纵向和横向安全距离；中图 Ego-Boundary Overstepping Constraint 标出自车到车道边界的安全距离；右图 Ego-Lane Directional Constraint 以车道方向作为引导。">

图里画的是 [arXiv:2303.12077](https://arxiv.org/pdf/2303.12077) 的 Figure 3（`VAD-Training/images/6.png`），即上表中 `L_col`、`L_bd`、`L_dir` 三条向量化规划约束的示意：与他车保持纵向和横向距离，远离车道边界，沿最近车道的方向行驶。局限：[VAD-Training/](VAD-Training/) 为架构拆解、10 个可学习子模块与多数据集坐标系转换（nuScenes、Lyft-Level5、KITTI、Waymo）说明章节，未附带可运行训练脚本或本机 GPU 日志。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试，共 14 项（第 1 步） | 本机，只用 Python 3 标准库 | 不到 1 秒，2026 年 12 月 8 日实测 | 不产生 Azure 费用 |
| 搭建环境、准备 NuScenes 数据、把模块和配置复制进 UniAD（第 2–3 步） | 下面的训练虚拟机；训练日志从 `/root/anaconda3` 加载 conda 环境 `uniad` | 未记录 | 每小时 9.423 美元（Korea Central） |
| FP32 基线训练，6 个 epoch（第 4 步） | 单块 H100 NVL 94 GB，Azure `NC40ads_H100_v5`，Korea Central | 134.1 分钟（2025 年 11 月 12 日 13:12:38 至 15:26:45） | 21.06 美元 |
| FP16 基线训练，6 个 epoch（第 4 步） | 同一台虚拟机 | 106.9 分钟（2025 年 11 月 12 日 15:51:01 至 17:37:57） | 16.79 美元 |
| FP16 + FlashAttention-2 训练，6 个 epoch（第 4 步） | 同一台虚拟机 | 104.3 分钟（2025 年 11 月 13 日 01:38:10 至 03:22:27） | 16.38 美元 |
| 用 `generate_6epochs_comparison.py` 重新生成对比 CSV（第 6 步） | 本机，需要装有 `pandas` 的 Python | 未记录 | 不产生 Azure 费用 |

数据来源：每次训练的耗时，从 [03_Logs/fp32_test.log](03_Logs/fp32_test.log)、[03_Logs/fp16_test.log](03_Logs/fp16_test.log) 和 [03_Logs/flashattn_test_6epochs.log](03_Logs/flashattn_test_6epochs.log) 第一行带时间戳的日志算到 `Saving checkpoint at 6 epochs` 这一行；随后验证在 `0/81` 处中止，日志记录 `elapsed: 0s`。3 份日志都打印了主机名 `h100vm.koreacentral.cloudapp.azure.com`，区域由此得出；虚拟机规格见 [docs/RESULTS_CN.md](docs/RESULTS_CN.md)。费用等于小时数乘以 9.423 美元，这是 Azure Retail Prices API 给出的 `Standard_NC40ads_H100_v5` 在 Korea Central 的目录价（Linux，按需付费，2026 年 12 月 8 日读取）；3 次训练合计 5.76 小时、54.23 美元。[06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md](06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md) 的费用一节按 H100 每小时 2.50 美元估算，用的不是这个目录价。[03_Logs/flashattn_test.log](03_Logs/flashattn_test.log) 和 [03_Logs/flashattn_test_latest.log](03_Logs/flashattn_test_latest.log) 是同一份 FP16 + FlashAttention-2 日志的早期副本，分别截止在第 2 和第 4 个 epoch，不另计时间。以上数字不含存储（系统盘和 NuScenes 数据）、网络、两次训练之间虚拟机的空闲时间，也不含没有日志记录的多卡训练（第 5 步）。离线测试在一台 Windows 虚拟机上用 Python 3.13.17 计时：`unittest` 报告 14 项测试用时 0.223 秒。

## 操作步骤

以下步骤用于离线校验本目录，并在 NVIDIA GPU 机器上复现 UniAD FlashAttention-2 部署与 6-epoch 训练对比。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 稀疏拉取本目录并运行 14 项离线测试 | `git sparse-checkout set Deep-Learning/UniAD`、`python -m unittest discover -s tests` | 几秒 |
| 2 | GPU 机器（Linux） | 创建 conda 环境、克隆上游 UniAD、安装 MMDet3D 与 FlashAttention-2 | `conda create -n uniad_fa2`、`pip install flash-attn>=2.4.2 --no-build-isolation` | FlashAttention-2 编译约 5–10 分钟（总环境搭建未记录） |
| 3 | GPU 机器（或 Windows） | 将 FlashAttention 代码与 3 份配置部署到 `$UNIAD_ROOT` | `./deploy.sh $UNIAD_ROOT`（或 `.\deploy.ps1 -UniadRoot <path>`） | 未记录 |
| 4 | GPU 机器 | 运行单卡 Stage 1 训练（FP32、FP16、FP16 + FA2） | `python tools/train.py projects/configs/stage1_track_map/base_track_map_flashattn.py` | 单卡 H100 NVL 每轮 6-epoch 约 103–133 分钟 |
| 5 | GPU 机器（可选） | 运行多卡分布式训练（2 卡或 8 卡） | `bash tools/uniad_dist_train.sh projects/configs/stage1_track_map/base_track_map_flashattn.py 8` | 未记录 |
| 6 | 本机 | 从训练日志重新生成 6-epoch 对比表与 CSV | `python 04_Analysis_Scripts/generate_6epochs_comparison.py` | 未记录 |

前置条件：

- **离线检查（第 1 步）。** 仅需 Python 3 标准库，不需要 GPU、PyTorch、MMCV、pandas 或网络。
- **GPU 硬件（第 2–5 步）。** Linux（Ubuntu 20.04/22.04）或 Windows + WSL2，配备 ≥ 40 GB 显存的 NVIDIA GPU（`sm_80` 及以上，如 A100 或 H100；实测环境为 Azure `NC40ads_H100_v5`，单块 H100 NVL 94 GB）。
- **软件栈（第 2–5 步）。** CUDA 11.8 或 12.x、PyTorch `2.0.1`、TorchVision `0.15.2`、`mmcv-full==1.6.0`（日志实测为 `1.6.1`）、`mmdet==2.28.2`（日志实测为 `2.26.0`）、`mmsegmentation==0.30.0`、`mmdetection3d v1.0.0rc6` 与 `flash-attn>=2.4.2`。
- **上游仓库与数据集。** 官方 [OpenDriveLab/UniAD](https://github.com/OpenDriveLab/UniAD)（`v2.0`），以及准备在 `$UNIAD_ROOT/data/nuscenes` 下的 NuScenes 数据集（mini 约 5 GB，完整 v1.0-trainval 约 300 GB）和预训练权重 `ckpts/bevformer_r101_dcn_24ep.pth`。
- **日志分析（第 6 步）。** 已安装 `pandas` 的 Python 环境，并把 3 份 6-epoch 日志放入当前工作目录的 `training_logs/` 下。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/UniAD
cd Deep-Learning/UniAD

python -m unittest discover -s tests
```

预期输出（无需 GPU 或网络）：

```text
..............
----------------------------------------------------------------------
Ran 14 tests in <n>s

OK
```

### 2. 搭建上游 UniAD 环境并安装 FlashAttention-2

完整分步安装命令（含 CUDA 12.1 选项和 NuScenes 数据准备）见 [docs/RESULTS_CN.md](docs/RESULTS_CN.md)。核心环境搭建命令来自本包指南：

```bash
conda create -n uniad_fa2 python=3.8 -y
conda activate uniad_fa2
pip install torch==2.0.1 torchvision==0.15.2 --index-url https://download.pytorch.org/whl/cu118

git clone https://github.com/OpenDriveLab/UniAD.git
cd UniAD
git checkout v2.0
export UNIAD_ROOT=$(pwd)

pip install mmcv-full==1.6.0 -f https://download.openmmlab.com/mmcv/dist/cu118/torch2.0/index.html
pip install mmdet==2.28.2 mmsegmentation==0.30.0
git clone https://github.com/open-mmlab/mmdetection3d.git && cd mmdetection3d && git checkout v1.0.0rc6 && pip install -e . && cd ..
pip install yapf==0.40.1 einops lyft_dataset_sdk networkx==2.2 numba==0.53.0 numpy pandas plyfile scikit-image tensorboard trimesh==2.35.39
pip install flash-attn>=2.4.2 --no-build-isolation
```

### 3. 把 FlashAttention 模块和配置部署到 UniAD

在 `Deep-Learning/UniAD` 目录下，Linux 运行 [deploy.sh](deploy.sh)，Windows PowerShell 运行 [deploy.ps1](deploy.ps1)：

```bash
./deploy.sh $UNIAD_ROOT
# On Windows PowerShell:
# .\deploy.ps1 -UniadRoot "C:\path\to\UniAD"
```

`deploy.sh` 预期输出摘录：

```text
✓ Found UniAD directory: <UNIAD_ROOT>
✓ Validated UniAD directory structure
✓ FlashAttention module deployed
✓ Configuration files deployed
Deployment Complete!
```

启动训练前请确认两点：`$UNIAD_ROOT/projects/mmdet3d_plugin/uniad/modules/__init__.py` 已导出 `FlashMultiheadAttention`（见[某一步停下来时](#某一步停下来时)），以及 `$UNIAD_ROOT/projects/configs/stage1_track_map/base_track_map.py` 存在（[02_Configs/base_track_map_flashattn.py](02_Configs/base_track_map_flashattn.py) 继承了该文件）。

### 4. 运行单卡 Stage 1 训练

```bash
cd $UNIAD_ROOT

# FP32 baseline
python tools/train.py projects/configs/stage1_track_map/base_track_map_fp32.py --work-dir work_dirs/stage1_fp32

# FP16 baseline
python tools/train.py projects/configs/stage1_track_map/base_track_map_fp16.py --work-dir work_dirs/stage1_fp16

# FP16 + FlashAttention-2
python tools/train.py projects/configs/stage1_track_map/base_track_map_flashattn.py --work-dir work_dirs/stage1_flashattn
```

[03_Logs/flashattn_test_6epochs.log](03_Logs/flashattn_test_6epochs.log) 中的预期日志格式：

```text
2025-11-13 01:40:12,789 - mmdet - INFO - Epoch [1][30/323] lr: 7.440e-05, eta: 2:00:09, time: 3.159, data_time: 0.027, memory: 40862, ..., loss: 135.8908, grad_norm: 136.2294
2025-11-13 03:22:27,870 - mmdet - INFO - Saving checkpoint at 6 epochs
```

### 5. 运行多卡训练（可选）

```bash
cd $UNIAD_ROOT

bash tools/uniad_dist_train.sh projects/configs/stage1_track_map/base_track_map_flashattn.py 2 --work-dir work_dirs/stage1_flashattn_2gpu
bash tools/uniad_dist_train.sh projects/configs/stage1_track_map/base_track_map_flashattn.py 8 --work-dir work_dirs/stage1_flashattn_8gpu
```

### 6. 运行 6-epoch 日志对比脚本

[04_Analysis_Scripts/generate_6epochs_comparison.py](04_Analysis_Scripts/generate_6epochs_comparison.py) 读取 `training_logs/fp32_test.log`、`training_logs/fp16_test.log` 与 `training_logs/flashattn_test_6epochs.log`，并写出 `training_logs/comparison_6epochs_15iter.csv`。运行前先将 `03_Logs/` 复制或链接到 `training_logs/`：

```bash
mkdir -p training_logs
cp 03_Logs/fp32_test.log 03_Logs/fp16_test.log 03_Logs/flashattn_test_6epochs.log training_logs/
python 04_Analysis_Scripts/generate_6epochs_comparison.py
```

### 某一步停下来时

| 看到的现象 | 处理方法 |
|---|---|
| `ModuleNotFoundError: No module named 'flash_attn'` 或 `01_Code/flash_attention.py` 抛出 `ImportError`（`FLASH_ATTN_AVAILABLE=False`） | 在 CUDA `sm_80+` GPU 上运行 `pip install flash-attn>=2.4.2 --no-build-isolation`，或改用 [02_Configs/base_track_map_fp16.py](02_Configs/base_track_map_fp16.py) |
| `Error: UniAD directory not found` / `Error: Module directory not found` / `Error: Config directory not found` | 传入包含 `projects/mmdet3d_plugin/uniad/modules` 和 `projects/configs/stage1_track_map` 的上游 `OpenDriveLab/UniAD`（`v2.0`）根目录 |
| 从 `projects.mmdet3d_plugin.uniad.modules` 导入 `FlashMultiheadAttention` 失败 | [01_Code/__init__.py](01_Code/__init__.py) 未包含该导入；执行 `deploy.sh` 后在 `__init__.py` 中补充 `from .flash_attention import FlashMultiheadAttention, FlashCrossAttention` |
| 启动 `base_track_map_flashattn.py` 报找不到 `base_track_map.py` | 确认 `projects/configs/stage1_track_map/` 下存在上游 UniAD 的 `base_track_map.py`，或将已部署副本中的 `_base_` 改为 `./base_track_map_fp32.py` |
| `RuntimeError: CUDA out of memory` | 保持 `samples_per_gpu=1`，从 FP32（[02_Configs/base_track_map_fp32.py](02_Configs/base_track_map_fp32.py)）切换为 FP16 或 FA2，或在解码器开启梯度检查点（`with_cp=True`） |
| 验证阶段 `0/81` 报 `TypeError: cannot create weak reference to 'Box3DMode' object` / `torch._dynamo.exc.InternalTorchDynamoError` | 训练与第 6 个 epoch 的 checkpoint 保存在验证前已完成；评估时关闭 `torch.compile`，或按堆栈提示设置 `torch._dynamo.config.suppress_errors = True` |
| FP16 下出现 `grad_norm: nan` 或 loss 发散 | 原始日志中 FP16（19/192）与 FA2（43/192）偶发 `grad_norm: nan` 但无 `loss: nan`；若 loss 发散，将 `fp16` 改为 `loss_scale='dynamic'` 或把 `optimizer.lr` 从 `2e-4` 降至 `1e-4` |
| 运行 `generate_6epochs_comparison.py` 报找不到 `training_logs/fp32_test.log` | 先把 `03_Logs/*.log` 复制或软链到 `training_logs/` 再运行 [04_Analysis_Scripts/generate_6epochs_comparison.py](04_Analysis_Scripts/generate_6epochs_comparison.py)，或运行 `python -m unittest discover -s tests` 直接解析 `03_Logs/` |

