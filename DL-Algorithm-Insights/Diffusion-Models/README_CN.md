# 扩散模型工程专题：步数蒸馏、LoRA 合并与图像质量指标

[![Area: DL Algorithm Insights](https://img.shields.io/badge/Area-DL%20Algorithm%20Insights-0078D4)](../README.md)
[![Topics: Distillation · LoRA · Metrics](https://img.shields.io/badge/Topics-Distillation%20%7C%20LoRA%20%7C%20Metrics-2E7D32)](#实现效果)
[![Chapters: 3](https://img.shields.io/badge/Chapters-3-8250DF)](#目的)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

作者：魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer · [English](README.md)

## 目的

将生产级扩散模型提速同时保持画质，需要连续解决三个工程问题：如何把几十步去噪压缩到个位数步数、推理时怎样加载蒸馏 LoRA 避免数值漂移、以及如何选用不会在像素空间与潜空间静默失效的图像相似度指标。本专题将这三章合并到同一目录：

1. 如何在单张 Azure H100 NVL（94 GB）上，通过轨迹蒸馏把 20B 扩散模型从 40–50 步去噪压缩到 8 步？见 [Diffusion-Distillation](Diffusion-Distillation/)。
2. 为什么蒸馏后的扩散模型用 `set_adapters` 会比 `fuse_lora` 损失 2–18% 画质，而大语言模型对话几乎不受影响？见 [LoRA-Merge-Quality-Impact](LoRA-Merge-Quality-Impact/)。
3. MSE、SSIM、LPIPS、FID 与 CLIP Score 各自度量什么，为什么 VGG/Inception/CLIP 类指标在 4 通道潜空间会直接报错，每种指标在什么场景下会误判？见 [Image-Similarity-Metrics](Image-Similarity-Metrics/)。

查看核心实测数据请跳至 [实现效果](#实现效果)，拉取素材与脚本请跳至 [操作步骤](#操作步骤)。

开始之前要知道 3 点：

- 三个子目录在 2026-12-07 之前是独立项目，移入时保留原有 README、配图、脚本与写作日期（2026-06 至 2026-11）。
- 第 1 章在单台 Azure `Standard_NC40ads_H100_v5` 虚拟机（1 × H100 NVL 94 GB，320 GiB 内存）上完成 20B 模型蒸馏与评测；第 2、3 章聚焦扩散模型的 BF16 舍入误差与跨空间评估指标。
- 本仓库不含私有训练权重与客户图片；第 3 章的评估脚本位于 `Image-Similarity-Metrics/scripts/`。

## 实现效果

按工程链路顺序，共 3 个核心结果：

1. [从 40–50 步到 8 步的轨迹蒸馏](#结果-1从-4050-步到-8-步的轨迹蒸馏)：在单张 H100 NVL（94 GB）上，轨迹蒸馏将去噪步数从 40–50 步（约 30–45 秒/图）压到约 8 步（相对耗时约 0.2×；10 样本 DiffSynth 抽检平均提速约 5× 且全部样本 SSIM > 0.86，随后完成 50 样本 diffusers CFG=4 生产参数评测）。
2. [LoRA 融合与动态挂载的画质差异](#结果-2lora-融合与动态挂载的画质差异)：在 8–16 步蒸馏扩散模型（CFG=4）上，`fuse_lora` 与离线合并完全一致（SSIM = 1.0，融合耗时约 11 秒），而 `set_adapters` 降至 SSIM = 0.88–0.91（跨步数/CFG 质量落差 2–18%；40 步时为 SSIM = 0.96）。
3. [五种图像指标与跨空间约束](#结果-3五种图像指标与跨空间约束)：对同一张扩散生成图，亮度 +30 使 MSE 升至 0.0138 但 LPIPS 仅 0.029（SSIM = 0.922），轻微模糊使 MSE 仅 0.0009 但 LPIPS 飙升至 0.329（SSIM = 0.853）；LPIPS、FID、CLIP 仅接受 3 通道 RGB 像素空间，无法直接输入 4 通道潜空间张量。

数据来源：所有数值与对比图均来自 2026-12-07 原样并入的三章原文——[Diffusion-Distillation/README-CN.md](Diffusion-Distillation/README-CN.md)、[LoRA-Merge-Quality-Impact/README-CN.md](LoRA-Merge-Quality-Impact/README-CN.md) 与 [Image-Similarity-Metrics/README-CN.md](Image-Similarity-Metrics/README-CN.md)。

### 结果 1：从 40–50 步到 8 步的轨迹蒸馏

[Diffusion-Distillation](Diffusion-Distillation/) 记录了在单台 `Standard_NC40ads_H100_v5` 上用轨迹蒸馏训练 LoRA 学生模型的实测对比：

| 模式 | 步数 | 相对耗时 | 画质表现 |
|---|---:|---:|---|
| 教师模型（未蒸馏） | 40–50 | 1.0×（基线） | 基线 |
| 端到端蒸馏 | 约 15 | 约 0.4× | 良好 |
| 轨迹蒸馏 | 约 8 | 约 0.2× | 更优 |

适用边界：实际单图耗时会随分辨率、CFG 系数与推理管线（DiffSynth 对比 diffusers）变化。

### 结果 2：LoRA 融合与动态挂载的画质差异

[LoRA-Merge-Quality-Impact](LoRA-Merge-Quality-Impact/) 对比了权重合并 `W' = W + B×A`（`fuse_lora`）与拆分计算 `x×W + x×(B×A)`（`set_adapters`）在 BF16 舍入路径上的差异：

| 指标 | `fuse_lora` | `set_adapters` |
|---|---|---|
| 蒸馏 8–16 步 + CFG=4 | SSIM = 1.0 | SSIM = 0.88–0.91 |
| 40 步 + CFG=4 | SSIM = 1.0 | SSIM = 0.96 |
| 融合耗时 | 约 11 秒 | < 0.01 秒 |

适用边界：对话类大语言模型的离散 token 输出会吸收 BF16 logit 噪声（KL 约 10⁻¹²），未观测到回答质量差异；而扩散模型在连续像素空间求解 ODE，步数越少对舍入扰动越敏感。

### 结果 3：五种图像指标与跨空间约束

[Image-Similarity-Metrics](Image-Similarity-Metrics/) 对比了 MSE、SSIM、LPIPS、FID、CLIP Score 在可控图像扰动下的表现，并给出像素空间 `[H×W×3]` 与潜空间/速度场 `[h×w×4]` 的适用矩阵：

| 扰动方式 | 人眼观感 | MSE | SSIM | LPIPS | 谁误判了 |
|---|---|---:|---:|---:|---|
| 亮度 +30 | 几乎看不出差别 | 0.0138 | 0.922 | 0.029 | MSE 过度敏感 |
| 轻微模糊 | 明显变糊 | 0.0009 | 0.853 | 0.329 | MSE 漏检 |

适用边界：FID 为批次分布指标，需要足够样本量；LPIPS/FID/CLIP 骨干网络只接受 3 通道 RGB 图像。

## 操作步骤

拉取本专题目录即可查看完整对比图并运行第 3 章的指标脚本。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本地电脑 | 稀疏检出本专题目录 | `git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git && cd david-share && git sparse-checkout set DL-Algorithm-Insights/Diffusion-Models` | 约 10 秒 |
| 2 | 本地电脑 | 运行专题离线校验 | `cd DL-Algorithm-Insights/Diffusion-Models && python -m unittest discover -s tests -v` | 约 1 秒 |
| 3 | 本地电脑 | 拉取三章的 LFS 对比图 | `git lfs pull --include "DL-Algorithm-Insights/Diffusion-Models/**"` | 约 20 秒 |
| 4 | 本地电脑 / GPU 虚拟机 | 查看并运行第 3 章指标脚本 | `cd DL-Algorithm-Insights/Diffusion-Models/Image-Similarity-Metrics && ls scripts/` | 取决于脚本 |

**前置条件：** Python 3.8+ 与 Git（及 Git LFS 用于拉取对比图）；仅当需要运行第 3 章指标计算或复现第 1–2 章 GPU 实验时，才需要 `torch`、`lpips`、`diffusers`。

### 1. 运行离线测试并按顺序阅读三章内容

```bash
cd DL-Algorithm-Insights/Diffusion-Models
python -m unittest discover -s tests -v
```

预期输出：6 项单元测试全部返回 `OK`。测试范围见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

1. [Diffusion-Distillation](Diffusion-Distillation/)：把 40–50 步压缩到 8 步。
2. [LoRA-Merge-Quality-Impact](LoRA-Merge-Quality-Impact/)：线上部署蒸馏 LoRA 时避免 BF16 画质漂移。
3. [Image-Similarity-Metrics](Image-Similarity-Metrics/)：在蒸馏训练和推理验收中正确选用 MSE、SSIM、LPIPS、FID 与 CLIP Score。

### 某一步停下来时

| 看到的现象 | 处理方式 |
|---|---|
| 对比图显示为极小文本指针而非图片 | 执行 `git lfs pull --include "DL-Algorithm-Insights/Diffusion-Models/**"`。 |
| 把 4 通道潜空间张量输入 LPIPS/FID/CLIP 时报通道数不匹配 | 先通过 VAE 解码为 3 通道 RGB 图像，或在潜空间仅使用 MSE（见第 3 章）。 |
| 8 步蒸馏模型用 `set_adapters` 热切换 LoRA 后画质下降 | 按第 2 章改用 `fuse_lora`（切换前执行 `unfuse_lora`）。 |
