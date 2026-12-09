# Qwen-Image-Edit-2511 虚拟试穿推理基准测试（H100 与 A100）：vLLM-Omni、注意力后端、CFG 与 torch.compile

[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Qwen--Image--Edit--2511%20(20B%20MMDiT)-0078D4)](#目的)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-H100%20NVL%2096GB%20%C2%B7%20A100%2080GB-0078D4)](#实现效果)
[![引擎](https://img.shields.io/badge/%E5%BC%95%E6%93%8E-vLLM--Omni%20%C2%B7%20SGLang%20%C2%B7%20Diffusers%20%C2%B7%20torch.compile-0078D4)](#实现效果)
[![测试日期](https://img.shields.io/badge/%E6%B5%8B%E8%AF%95%E6%97%A5%E6%9C%9F-2026--02%20%E8%87%B3%202026--03-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-20%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

在单张 NVIDIA H100 NVL GPU 上，用原生 Eager 模式的 Hugging Face `diffusers` 运行 [Qwen/Qwen-Image-Edit-2511](https://huggingface.co/Qwen/Qwen-Image-Edit-2511)（20B 参数的多模态扩散 Transformer，配合 Qwen2.5-VL 与 VAE）做 40 步虚拟试穿，单图耗时达 70.31 s 至 88.67 s。本仓库在 H100 NVL 上对比推理引擎（`diffusers`、`torch.compile`、`SGLang`、`vLLM-Omni`、`Cache-DiT` 与 `ComfyUI-GGUF`）、注意力后端（`FlashInfer`、`FlashAttention 2`、`FA3` 与 `TORCH_SDPA`）、双卡张量并行（`TP=2`）、Classifier-Free Guidance（CFG）步数与质量权衡，以及提示词细节保留。2026 年 12 月 7 日，原先独立的 A100 `torch.compile` 专题目录 [`torch-compile-tryon/`](torch-compile-tryon/)（Azure [`Standard_NC24ads_A100_v4`](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-a100-v4-series)，NVIDIA A100 80 GB PCIe）并入本主题目录，原有 README 与脚本保持不动。

1. 在单张 NVIDIA H100 NVL GPU 上，`diffusers`、`torch.compile`、`SGLang`、`vLLM-Omni`、`Cache-DiT`、`ComfyUI-GGUF` 与 FP8 量化的速度如何，哪些方案会损伤输出画质？
2. 切换注意力后端（`FlashInfer`、`FlashAttention 2`、`FA3`、`TORCH_SDPA`）以及在 2 张 H100 NVL 上启用张量并行（`TP=2`）能额外带来多少加速？
3. `Qwen-Image-Edit-2511` 如何真正启用 CFG，在同等算力预算下启用 CFG 与增加去噪步数谁收益更高，`diffusers` 批处理能否提升吞吐？
4. 在不损失 `vLLM-Omni` 加速的前提下，提示词设计能否保住模特脚部、鞋子和服装小细节（肩带蝴蝶结、纽扣），以及应选用哪个 `diffusers` 版本避开已知回退？
5. 在并入的 [`torch-compile-tryon/`](torch-compile-tryon/) A100 80 GB 章节中，哪种 `torch.compile` 模式能在不触发 NaN 损坏或 CUDA Graphs 报错的前提下加速，分辨率切换对耗时有何影响，以及提示词优化能否完整保留 8 颗服装纽扣？

五个问题的答案见[实现效果](#实现效果)。完整的归档基准指南、Mermaid 原理图与原始日志已移至 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)；离线测试覆盖范围与脚本差异说明见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)；并入的 A100 章节全文保留在 [`torch-compile-tryon/README-CN.md`](torch-compile-tryon/README-CN.md)。运行离线检查或复现 GPU 脚本请按[操作步骤](#操作步骤)执行。

<img src="images/full_comparison.png" width="900" alt="五栏可视化对比图：模特输入、黑色吊带服装输入、diffusers 基线 88.05 s（1.0x）、torch.compile 72.83 s（1.21x）以及 vLLM-Omni 优化提示词 28.22 s（3.12x，保持原姿势与鞋子）。">

图里展示的是 H100 NVL 虚拟试穿基准测试的五栏对比。从左到右依次为模特输入、服装输入、`diffusers` 基线（`88.05 s`，`1.0x`）、`torch.compile`（`72.83 s`，`1.21x`），以及使用优化正向提示词的 `vLLM-Omni`（`28.22 s`，在 `3.12x` 加速下保持原有站姿与鞋子）。此图为作者基准测试实测输出，测试原图来自 [VITON-HD 数据集](https://github.com/shadow2496/VITON-HD)（CC BY-NC 4.0）。

开始之前要知道 5 点：

- **测试日期与软件快照。** [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) 中明确标注了日期的 H100 实验为 2026 年 2 月 3 日（`FA3` 对比 `TORCH_SDPA` 及 `vLLM V1` 默认启用 `torch.compile`）与 2026 年 3 月 1 日（Stage-12 4/8/20/40 步 × CFG 矩阵与 `diffusers` 批处理）。更早的单卡引擎测试与 [`torch-compile-tryon/`](torch-compile-tryon/) 原文未标注运行日期；工作树最早提交日期为 2026 年 6 月 15 日，[`LICENSE`](LICENSE) 标注年份为 2025。硬件为 NVIDIA H100 NVL 96 GB（归档中文页的 Azure 机器表同时列出 [`NC40ads_H100_v5`](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) H100 80 GB）、CUDA 12.4、驱动 560.x、`vllm-omni 0.14.0rc1`、`FlashInfer 0.5.3`、`FlashAttention 2.8.3`；并入的 A100 章节使用 `PyTorch 2.5.0+cu124` 与 `diffusers 0.37.0.dev0`。Azure 区域未记录。
- **[`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) 中存在两套 H100 基线。** 归档结果表在同一张表里混用了两组不同 `diffusers` 基线算出的加速比：`88.67 s` 组（576x1024 竖版、`seed=42`，对应 `torch.compile 73.74 s`、`SGLang 67.81 s`、`vLLM-Omni 28.96 s` 的 `3.1x`、`Cache-DiT 12.99 s` 的 `6.8x` 及 `ComfyUI-GGUF 115.11 s`）与 `70.31 s` 无 CFG / `142.47 s` 有 CFG 组（1340x1785 输入、`seed=1`，对应 `vLLM-Omni FlashInfer 28.98 s` 的 `2.43x`、`FlashAttn 2 28.89 s`、`TP=2` 无 CFG `17.85 s` 的 `3.94x` 及 `TP=2` 有 CFG `35.59 s` 的 `4.00x`）。下文结果表已将两组基线明确拆列。
- **已提交脚本的覆盖边界。** 根目录 `benchmarks/` 下实际只有 4 个脚本（[`diffusers_baseline.py`](benchmarks/diffusers_baseline.py)、[`diffusers_compile.py`](benchmarks/diffusers_compile.py)、[`sglang_test.py`](benchmarks/sglang_test.py)、[`vllm_omni_baseline.py`](benchmarks/vllm_omni_baseline.py)），外加 [`torch-compile-tryon/`](torch-compile-tryon/) 下的 3 个 A100 脚本。归档快速开始里提到的 `run_all.sh` 并不存在于仓库中；`Cache-DiT`、`FA3` 对比 `TORCH_SDPA`、`TP=2` 与 Stage-12 没有独立脚本入库。
- **原样保留的脚本与依赖缺口。** [`requirements.txt`](requirements.txt) 锁定了 `diffusers==0.32.2`，该版本尚无 `QwenImageEditPlusPipeline`，运行脚本需安装 `diffusers` [PR #12987](https://github.com/huggingface/diffusers/pull/12987)。`benchmarks/` 中有两个脚本读取 `../images/model.jpg`，另两个读取 `../images/garment_input.jpg`，而 `images/` 实际文件名为 `model_input.jpg`、`garment.jpg` 与 `00736_00.jpg`；[`benchmarks/diffusers_compile.py`](benchmarks/diffusers_compile.py) 导入的是 `FluxFillPipeline` 而非 `QwenImageEditPlusPipeline`。`benchmarks/` 与 `torch-compile-tryon/` 内所有文件均未修改，详情见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。
- **离线测试不依赖 GPU。** [`tests/test_offline.py`](tests/test_offline.py) 中的 20 项 `unittest` 仅依赖 Python 标准库，用于语法解析全部 7 个 Python 脚本、校验图片文件与 Markdown 链接，并核对报告数字与归档证据的一致性。

## 实现效果

按工作的先后顺序，5 个结果：

1. [单卡 H100 NVL 各推理引擎速度与画质](#结果-1单卡-h100-nvl-各推理引擎速度与画质)：`vLLM-Omni` 耗时 `28.96 s`（相对 `88.67 s` `diffusers` 基线快 `3.06x` / `3.1x`），对齐无 CFG 组为 `28.98 s`（相对 `70.31 s` 基线快 `2.43x`）且保持或提升画质；`Cache-DiT` 降至 `12.99 s`（`6.83x` / `6.8x`）但出现可见画质下降；`ComfyUI-GGUF Q4` 慢至 `115.11 s`（`0.8x`）。
2. [注意力后端（FA3 对比 SDPA）与双卡 H100 张量并行](#结果-2注意力后端fa3-对比-sdpa与双卡-h100-张量并行)：`FlashInfer 0.5.3`（`28.98 s`）与 `FlashAttention 2.8.3`（`28.89 s`）性能差距小于 `0.5%`；`FA3`（`29.68 s`）比 `TORCH_SDPA`（`37.65 s`）快 `27%` 且 `PSNR 45.38 dB`；双卡 `vLLM-Omni TP=2` 无 CFG 达 `17.85 s`（比 `TP=1` 快 `1.62x`，比 `70.31 s` 快 `3.94x`），有 CFG 达 `35.59 s`（比 `TP=1` CFG `58.90 s` 快 `1.65x`，比 `142.47 s` 快 `4.00x`）。
3. [CFG 参数陷阱、步数与 CFG 矩阵以及批处理吞吐](#结果-3cfg-参数陷阱步数与-cfg-矩阵以及批处理吞吐)：`guidance_scale=4.0` 会被静默忽略，只有同时传 `negative_prompt=" "` 与 `true_cfg_scale=4.0` 才真正生效并使耗时翻倍（`70.31 s` 升至 `142.47 s`）；低步数下 CFG 在 `4` 步仅增 `+0.008` SSIM（`4.28 s` 至 `8.08 s`）、`8` 步仅增 `+0.016`（`7.97 s` 至 `15.44 s`），把步数从 `4` 提到 `8`（`+0.126` SSIM）的收益是开 CFG 的 `15.75x`；`diffusers` batch `1`/`2`/`4` 吞吐恒为 `0.1254`–`0.1256 img/s`。
4. [提示词细节保留与 diffusers 版本稳定性](#结果-4提示词细节保留与-diffusers-版本稳定性)：在正向提示词内写入 `Requirements` 与 `Avoid` 约束，无需启用 CFG 即可保住脚部和鞋子（优化提示词 `28.22 s` 对比简单提示词 `28.34 s`）及肩带蝴蝶结（`28.96 s`）；`diffusers` [PR #12987](https://github.com/huggingface/diffusers/pull/12987) 同时解决 `0.36.0` 人脸美颜滤镜缺陷与 `0.37.0.dev0` 慢 `55%` 的性能回退。
5. [A100 torch.compile 模式、分辨率缓存与 8 颗扣子提示词实验](#结果-5a100-torchcompile-模式分辨率缓存与-8-颗扣子提示词实验)：在 A100 80 GB（`768x1024`、`40` 步、`BF16 Eager 65.61 s`）上，`torch.compile(mode="default", dynamic=None)` 配合 `suppress_errors=True` 耗时 `55.48 s`（`1.18x`，快 `15.4%`）且无画质损坏，而 `dynamic=True`（`50.00 s`、`1.32x`）导致 NaN 损坏、`reduce-overhead` 因 `@lru_cache` 报错；V3 英文显式提示词以 `142 s`（快 `16.2%`）完整保留 `8/8`（`100%`）颗纽扣。

数据来源：结果 1 至 4 来自 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) 记录的 H100 NVL 实测（含 2026 年 2 月 3 日 `FA3` 对比 `TORCH_SDPA` 实验与 2026 年 3 月 1 日 Stage-12 矩阵）、`benchmarks/` 下的 4 个脚本及 `images/` 下的输出图像。结果 5 来自并入的 A100 章节 [`torch-compile-tryon/README-CN.md`](torch-compile-tryon/README-CN.md) 及其 3 个脚本（[`torch-compile-tryon/`](torch-compile-tryon/)）。离线验证说明见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：单卡 H100 NVL 各推理引擎速度与画质

在两组单卡 H100 基准测试（`40` 步去噪、`bfloat16`）中，`vLLM-Omni` 结合 `vLLM V1` 默认开启的 `torch.compile`（`optimization_level=O2`）、CUDA Graphs、PagedAttention 与异步调度，给出了最好的速度与画质平衡。

| 引擎与配置（40 步，H100 NVL） | 所属基线组 | 平均耗时（s） | 相对同组基线变化 | 相对同组基线加速比 | 画质与状态 |
|---|---|---|---|---|---|
| `diffusers` 基线 | 576x1024、`seed=42`（`88.67 s`） | 88.67 | 0.0% | 1.0x | 参考基线 |
| `diffusers` + `torch.compile`（`default`、`dynamic=None`） | 576x1024、`seed=42`（`88.67 s`） | 73.74 | -16.8% | 1.2x | 与基线一致；稳定 |
| `SGLang`（关闭 CPU offload） | 576x1024、`seed=42`（`88.67 s`） | 67.81 | -23.5% | 1.3x | 画质良好；稳定 |
| `vLLM-Omni`（Cache Backend: none） | 576x1024、`seed=42`（`88.67 s`） | 28.96 | -67.3% | 3.1x（`3.06x`） | 保持或更好；推荐 |
| `vLLM-Omni` + `Cache-DiT`（`max_warmup_steps=4`、`residual_diff_threshold=0.24`） | 576x1024、`seed=42`（`88.67 s`） | 12.99 | -85.3% | 6.8x（`6.83x`） | 细节模糊并有边缘伪影；有损 |
| `ComfyUI-GGUF`（`Q4_K_M`，约 12 GB 显存对比 BF16 约 32 GB） | 576x1024、`seed=42`（`88.67 s`） | 115.11 | +29.8% | 0.8x | 画质良好；比 vLLM-Omni 慢 4x |
| `diffusers` 基线（无 CFG） | 1340x1785、`seed=1`（`70.31 s`） | 70.31 | 0.0% | 1.0x | 对齐单次前向参考基线 |
| `diffusers` 基线（有 CFG，`true_cfg_scale=4.0`） | 1340x1785、`seed=1`（`70.31 s`） | 142.47 | +102.6% | 0.49x | 对齐双前向 CFG 参考基线 |
| `vLLM-Omni` 无 CFG（`FlashInfer 0.5.3`） | 1340x1785、`seed=1`（`70.31 s`） | 28.98 | -58.8% | 2.4x（`2.43x`） | 保持或更好；推荐 |
| `vLLM-Omni` 无 CFG（`FlashAttention 2.8.3`） | 1340x1785、`seed=1`（`70.31 s`） | 28.89 | -58.9% | 2.4x | 保持或更好；推荐 |
| `vLLM-Omni` + CFG（`FlashInfer 0.5.3`） | 1340x1785、`seed=1`（`70.31 s`） | 58.90 | 相对无 CFG -16.2% | 相对 `142.47 s` CFG 2.42x | 启用 CFG；相对 `70.31 s` 1.2x |
| `vLLM-Omni` + CFG（`FlashAttention 2.8.3`） | 1340x1785、`seed=1`（`70.31 s`） | 58.66 | 相对无 CFG -16.5% | 相对 `142.47 s` CFG 2.43x | 启用 CFG；相对 `70.31 s` 1.2x |

摘自 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) 保存的 `vLLM-Omni` H100 NVL 运行日志：

```text
Device: cuda (NVIDIA H100 NVL)
Model: Qwen/Qwen-Image-Edit-2511
Cache Backend: none
Steps: 40, CFG: 4.0, Seed: 42
Benchmark (5 runs)...
  Run 1/5: 28.96s (0.7240s/step)
  Run 2/5: 28.94s (0.7235s/step)
  Run 3/5: 28.97s (0.7243s/step)
  Run 4/5: 28.95s (0.7238s/step)
  Run 5/5: 28.96s (0.7240s/step)
Results: 28.96s ± 0.01s
Speedup vs Baseline: 3.06x
```

在 H100 上实测未产生加速或失败的尝试：

| 尝试的优化方案 | H100 实测影响 | 记录的原因 |
|---|---|---|
| `torchao float8_weight_only` / `float8_dynamic` | 慢 `+69%` / 慢 `+7%` | `diffusers` 下量化与动态 scale 开销大于算力节省 |
| `transformer_engine fp8_autocast` | 无加速 | 仅对 Transformer Engine 原生层生效 |
| `SGLang` 默认配置 | 比基线慢 `+14.8%` | 默认开启 CPU offload，在 H100 上需关闭 |
| `ComfyUI-GGUF`（`Q4_K_M`） | `115.11 s`（比 `vLLM-Omni` 慢 `4x`） | 高带宽 H100 上反量化开销过大，仅适用于显存受限的边缘设备 |

局限：[`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) 归档页的可视化对比 HTML 表在 `torch.compile` 与 `vLLM-Omni` 两格中都引用了 `images/output_compile.png`（尽管 `images/output_vllm_omni.png` 实际存在）。H100 各次运行的原始计时 JSON 未存入仓库，保留下来的证据为日志、汇总表与输出图片。

### 结果 2：注意力后端（FA3 对比 SDPA）与双卡 H100 张量并行

2026 年 2 月 3 日在 H100 上对比 `vLLM-Omni` 注意力后端：`FlashInfer 0.5.3` 与 `FlashAttention 2.8.3` 耗时一致（差距小于 `0.5%`），而 `FA3` 比 `TORCH_SDPA` 快 `27%` 且输出图像视觉一致（`PSNR 45.38 dB`）。

| 注意力后端（H100，2026 年 2 月 3 日） | 平均耗时（s） | 相对 FA3 耗时变化 | 图像一致性 |
|---|---|---|---|
| `FA3`（默认） | 29.68 | 基线 | 参考输出（[`images/output_fa3.png`](images/output_fa3.png)） |
| `TORCH_SDPA`（PyTorch 原生） | 37.65 | 慢 +27% | `PSNR 45.38 dB`，视觉一致（[`images/output_sdpa.png`](images/output_sdpa.png)） |

在 2 张 H100 NVL 上启用张量并行（`TP=2`、`vllm-omni 0.14.0rc1`、输入 `1340x1785`、输出 `896x1184`、`40` 步、`seed=1`、`2` 次预热 + `5` 次计时去极值），在单卡 `vLLM-Omni` 基础上再提速 `1.62x` 至 `1.65x`：

| vLLM-Omni 多卡配置（40 步，1340x1785 输入） | 平均耗时（s） | 相对 TP=1 加速比 | 相对对齐 diffusers 加速比 | 硬件 |
|---|---|---|---|---|
| `vLLM-Omni TP=1` 无 CFG | 28.98 | 1.00x | 2.43x（对比 `70.31 s`） | 1x H100 NVL |
| `vLLM-Omni TP=2` 无 CFG | 17.85（`± 0.100 s`） | 1.62x | 3.94x（对比 `70.31 s`） | 2x H100 NVL |
| `vLLM-Omni TP=1` 有 CFG | 58.90 | 1.00x | 2.42x（对比 `142.47 s`） | 1x H100 NVL |
| `vLLM-Omni TP=2` 有 CFG | 35.59 | 1.65x | 4.00x（对比 `142.47 s`） | 2x H100 NVL |

摘自 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) 的 `vLLM-Omni TP=2` 无 CFG 日志（模型加载耗时 `45.2 s`）：

```text
vllm-omni: 0.14.0rc1
GPU 0: NVIDIA H100 NVL
GPU 1: NVIDIA H100 NVL
Model: Qwen/Qwen-Image-Edit-2511
Steps: 40, Seed: 1, TP: 2, CFG: DISABLED
All runs: [17.63, 17.74, 17.82, 17.98, 18.11]
Trimmed (drop min/max): [17.74, 17.82, 17.98]
RESULT (TP=2, NO CFG): 17.85s ± 0.100s
Speedup vs TP=1 (28.98s): 1.62x
Speedup vs diffusers (70.31s): 3.94x
```

局限：`TP=2` 与 `FA3` 对比 `TORCH_SDPA` 的驱动脚本未提交至 `benchmarks/` 目录。

### 结果 3：CFG 参数陷阱、步数与 CFG 矩阵以及批处理吞吐

`Qwen-Image-Edit-2511` 不是 guidance-distilled 模型。只传 `guidance_scale=4.0` 会被 `QwenImageEditPlusPipeline` 静默忽略，只传 `true_cfg_scale=4.0` 而不传 `negative_prompt` 同样不生效（只打印警告）。必须同时传 `negative_prompt=" "` 与 `true_cfg_scale=4.0` 才会触发双前向 CFG，在 `1340x1785`、40 步下耗时从 `70.31 s` 翻倍至 `142.47 s`。

2026 年 3 月 1 日（Stage-12）在 H100 上用 LoRA 融合模型跑了 `4/8/20/40` 步 × `CFG=1/4` 完整矩阵，以 40 步 `CFG=4` 输出为参考基准（`SSIM = 1.000`）：

| 去噪步数 | CFG=1 SSIM（对比 40 步 CFG=4） | CFG=4 SSIM（对比 40 步 CFG=4） | CFG SSIM 增益 | CFG=1 耗时（s） | CFG=4 耗时（s） | CFG 耗时倍数 |
|---|---|---|---|---|---|---|
| 4 | 0.662 | 0.670 | +0.008 | 4.28 | 8.08 | 1.89x |
| 8 | 0.788 | 0.804 | +0.016 | 7.97 | 15.44 | 1.94x |
| 20 | 0.859 | 0.913 | +0.054 | 19.01 | 37.58 | 1.98x |
| 40 | 0.902 | 1.000 | +0.098 | 37.46 | 74.47 | 1.99x |

在相近耗时（约 8 s）预算下，把步数从 `4` 增至 `8`（无 CFG）带来 `+0.126` SSIM（`0.662` 升至 `0.788`），是 `4` 步开 CFG（`8.08 s`，仅增 `+0.008`）的 `15.75x`。CFG 的质量收益在 `20` 步（`+0.054`）与 `40` 步（`+0.098`）才可感知。

<img src="images/cfg_batch_comparison_grid.png" width="900" alt="H100 上 Qwen-Image-Edit-2509 加 LoRA 模型在 4、8、20、40 步下的 CFG=1.0 与 CFG=4.0 二乘四对比网格图，标注耗时 4.3 s 至 74.5 s 与 SSIM 0.662 至 1.000。">


同日（2026 年 3 月 1 日、`8` 步）实测 `diffusers` 管线级批处理呈纯串行执行，吞吐量完全扁平：

| Diffusers 批大小（8 步，H100） | 总耗时（s） | 吞吐量（img/s） | 相对 batch=1 吞吐倍率 |
|---|---|---|---|
| 1 | 7.97 | 0.1254 | 1.00x |
| 2 | 15.93 | 0.1256 | 1.00x |
| 4 | 31.90 | 0.1254 | 1.00x |

局限：Stage-12 使用的 LoRA 融合权重与驱动脚本未入库；SSIM 是以 40 步 `CFG=4` 输出为参考计算，而非真实拍摄真值图。

### 结果 4：提示词细节保留与 diffusers 版本稳定性

在 `vLLM-Omni` 加速推理下，模特脚部站姿、鞋子或服装小装饰（肩带蝴蝶结、金属扣、纽扣数量）容易发生偏移或丢失。把显式保留要求和 `Avoid:` 约束直接写入正向提示词，可在保持无 CFG 单前向速度（`28.22 s` 至 `28.96 s`）的同时保留细节：

| vLLM-Omni 提示词策略（无 CFG，40 步） | 耗时（s） | 实测细节保留效果 |
|---|---|---|
| 简单提示词 | 28.34 | 脚部位置与鞋子发生变化（[`images/full_comparison.png`](images/full_comparison.png)） |
| 带显式 `Requirements:` 与 `Avoid:` 约束的正向提示词 | 28.22 | 模特站姿、脚部位置与鞋子保持一致 |
| 明确写出蝴蝶结、纯黑肩带与纽扣数量的正向提示词 | 28.96 | 在 `3.1x` 加速下完整保留肩带蝴蝶结（[`images/bow_preserved_vllm_omni.png`](images/bow_preserved_vllm_omni.png)） |

<img src="images/bow_preserved_vllm_omni.png" width="900" alt="vLLM-Omni 输出的单张图：模特穿着深色碎花层叠连衣裙，肩带上的蝴蝶结保留了下来。">


选用正确的 `diffusers` 版本同样直接影响 `Qwen-Image-Edit-2511` 的速度与画质：

| diffusers 版本 | 速度表现 | 人脸与输出质量 | 使用建议 |
|---|---|---|---|
| `0.35.2` | 报错 | 不适用（token 不匹配） | 不要使用 |
| `0.36.0` | 快 | 存在人脸美颜滤镜缺陷 | 不要使用 |
| `0.37.0.dev0`（原版） | 慢 55%（注意力掩码回退） | 正常 | 不要使用 |
| [PR #12987](https://github.com/huggingface/diffusers/pull/12987)（`kashif/diffusers@fix-reg`） | 快 | 正常 | 推荐使用 |

局限：硬编码具体服装特征（如肩带蝴蝶结或纽扣数量）的提示词模板需要按具体服装调整。

### 结果 5：A100 torch.compile 模式、分辨率缓存与 8 颗扣子提示词实验

并入章节 [`torch-compile-tryon/`](torch-compile-tryon/) 在 Azure [`Standard_NC24ads_A100_v4`](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-a100-v4-series)（NVIDIA A100 80 GB PCIe、`PyTorch 2.5.0+cu124`、`diffusers 0.37.0.dev0`、VITON-HD `768x1024`、`40` 步）上评估了 `Qwen/Qwen-Image-Edit-2511` 的 `torch.compile` 加速行为。

| A100 80 GB 配置（40 步，768x1024） | 耗时（s） | 相对 BF16 Eager 加速比 | 图像质量 | 生产可用性 |
|---|---|---|---|---|
| `BF16 Eager` 基线 | 65.61 | 1.00x | 参考基准 | 安全基线 |
| `torch.compile(mode="default", dynamic=None)` + `suppress_errors=True` | 55.48 | 1.18x（快 `15.4%`） | 与 Eager 视觉一致 | 推荐（MSRoPE 回退 Eager，其余编译） |
| `torch.compile(mode="default", dynamic=True)` | 50.00 | 1.32x（原文记 `24.5%`） | 输出出现 NaN 损坏 | 禁止使用（TorchInductor `complex64` 缺陷） |
| `torch.compile(mode="reduce-overhead")` | 运行失败 | 不适用 | 不适用 | 失败：CUDA Graphs 与 MSRoPE 的 `@lru_cache` 冲突 |
| A100 上 `TensorRT` / `FlashAttention 2`（对比 `75.36 s` 基线） | 75.08 / 75.60 | 0% 加速 | 不适用 | TensorRT 回退（`Unsupported numpy dtype bfloat16`）；FA2 非瓶颈 |

<img src="torch-compile-tryon/images/comparison1_result.png" width="900" alt="A100 80 GB 40 步、768x1024 四栏对比图：模特输入、服装输入、BF16 Eager 输出 67.63 s 与 torch.compile 输出 56.58 s（快 16%），两者视觉一致。">


[`torch-compile-tryon/README-CN.md`](torch-compile-tryon/README-CN.md) 还记录了分辨率切换重编译与 8 颗扣子提示词实验（Test3）：

| `torch-compile-tryon/` 专项实验 | 测试条件 | 实测结果 | 工程结论 |
|---|---|---|---|
| 分辨率缓存测试（第 1 次调用） | `768x1024`（冷编译） | 11.58 s | 触发完整编译 |
| 分辨率缓存测试（第 2 次调用） | `512x768`（新尺寸） | 12.86 s | 触发重编译；生产上线前需预热全部常用分辨率 |
| 分辨率缓存测试（第 3 次调用） | `768x1024`（已缓存） | 7.08 s | 命中编译图缓存 |
| 8 颗扣子提示词实验（Test3） | V1 基础中文 / V2 中文强调 / V4 泛化提示 / V3 英文显式 `EXACTLY 8 BUTTONS` + 负向提示词 | 分别保留 6/8、7/8、7/8 与 `8/8`（`100%`），`142 s`（比基线快 `16.2%`） | 显式计数加负向提示可保住 `8/8`，但需按每件服装硬编码 |

局限：[`torch-compile-tryon/README-CN.md`](torch-compile-tryon/README-CN.md) 示例日志列出 3 次运行 `56.18 s`、`55.48 s`、`56.35 s` 并报告平均 `55.48 s`（三者算术均值为 `56.00 s`，`55.48 s` 为第 2 次最小值）；`dynamic=True` 记为 `24.5%`（`1.32x`），按 `(65.61 - 50.00) / 65.61` 算为 `23.8%`（`1.31x`）。子章节原始数字保持不变。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 第 1 步的离线测试（`python -m unittest discover -s tests -v`） | 本机（CPU） | 1 秒内：20 项测试用时 0.098 秒，2026 年 12 月 8 日实测 | 不产生 Azure 费用 |
| `diffusers` 基线，576x1024 组（结果 1） | 1 × NVIDIA H100 NVL | 14 分 59 秒（899.38 秒）：加载 pipeline 12.45 秒，5 次预热各 88.54 到 89.12 秒，5 次计时各 88.63 到 88.71 秒 | 1.74 美元，按 `NC40ads_H100_v5` 每小时 6.98 美元计（East US） |
| `vLLM-Omni`，576x1024 组（结果 1） | 1 × NVIDIA H100 NVL | 5 次预热加 5 次计时共 4 分 50 秒（289.66 秒），每次 28.89 到 29.21 秒；服务启动没有计时 | 0.56 美元，每小时 6.98 美元（East US） |
| `vLLM-Omni` + `Cache-DiT`，576x1024 组（结果 1） | 1 × NVIDIA H100 NVL | 5 次预热加 5 次计时共 2 分 10 秒（130.02 秒），每次 12.97 到 13.12 秒；服务启动没有计时 | 0.25 美元，每小时 6.98 美元（East US） |
| `diffusers` + `torch.compile`、`SGLang` 和 `ComfyUI-GGUF`（结果 1），以及对齐的 1340x1785 组里有无 CFG 的 `diffusers` 和单卡 `vLLM-Omni`（结果 1 和 3） | H100 NVL 96 GB | 未记录；单图 28.89 秒到 142.47 秒 | 每小时 6.98 美元（East US） |
| `FA3` 对比 `TORCH_SDPA`，2026 年 2 月 3 日（结果 2） | H100 NVL 96 GB | 未记录；单图 29.68 秒和 37.65 秒 | 每小时 6.98 美元（East US） |
| `vLLM-Omni TP=2`，无 CFG 和有 CFG（结果 2） | 2 × NVIDIA H100 NVL | 无 CFG：2 分 50 秒（170.49 秒），含加载模型 45.2 秒、2 次预热和 5 次计时；有 CFG：未记录，单图 35.59 秒 | 不计价：没有记录双卡运行所用 VM 的规格 |
| Stage-12 步数与 CFG 矩阵，以及 `diffusers` 批处理，2026 年 3 月 1 日（结果 3） | H100 NVL，写在 [`images/cfg_batch_comparison_grid.png`](images/cfg_batch_comparison_grid.png) 的页脚 | 未记录；单图 4.28 秒到 74.47 秒，每批 7.97 秒到 31.90 秒 | 每小时 6.98 美元（East US） |
| 提示词与 `diffusers` 版本测试（结果 4） | H100 NVL 96 GB | 未记录；单图 28.22 秒到 28.96 秒 | 每小时 6.98 美元（East US） |
| `torch.compile`，`mode=default`、`dynamic=None`（结果 5） | Azure `Standard_NC24ads_A100_v4`（1 × NVIDIA A100 80GB PCIe） | 5 分 3 秒（302.51 秒）：加载 pipeline 45.2 秒，首次推理含编译 89.3 秒，3 次运行各 55.48 到 56.35 秒 | 0.31 美元，每小时 3.673 美元（East US） |
| BF16 Eager、`dynamic=True`、`reduce-overhead`、TensorRT 和 FlashAttention 2（结果 5） | 同一 A100 VM 规格 | 未记录；单图 65.61 秒和 50.00 秒，TensorRT 75.08 秒、FlashAttention 2 75.60 秒，对比基线 75.36 秒；`reduce-overhead` 在加载 45.2 秒之后失败 | 每小时 3.673 美元（East US） |
| 分辨率缓存测试，3 次调用（结果 5） | 同一 A100 VM 规格 | 3 次调用共 31.52 秒（11.58 秒、12.86 秒、7.08 秒）；不含加载模型 | 0.03 美元，每小时 3.673 美元（East US） |
| 8 颗扣子的提示词实验，4 个提示词版本（结果 5） | A100 80GB，写在 [`torch-compile-tryon/images/tryon_comparison_v3_8buttons.png`](torch-compile-tryon/images/tryon_comparison_v3_8buttons.png) 中 | 未记录；V3 单图 142 秒 | 每小时 3.673 美元（East US） |

数据来源：H100 的耗时取自 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) 的运行日志示例（`diffusers` 基线、`vLLM-Omni`、`vLLM-Omni` + `Cache-DiT`、`vLLM-Omni TP=2`）和表格；没有日志的行，写的是该页为所有测试写明的 GPU：H100 NVL 96 GB。A100 的耗时取自 [`torch-compile-tryon/README-CN.md`](torch-compile-tryon/README-CN.md) 的运行日志示例、分辨率表和 Test3 表，VM 规格 `Standard_NC24ads_A100_v4` 也取自这一页；[`tests/test_offline.py`](tests/test_offline.py) 于 2026 年 12 月 8 日计时。H100 部分只有 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) 写了 Azure VM 规格：所有实验都在 `NC40ads_H100_v5` 上，GPU 写作 H100 80GB。单卡日志显示的是 H100 NVL，正是这个规格的 GPU，所以单卡各行按它计价；`TP=2` 用了 2 张卡，而这个规格只有 1 张，所以那一行不计价。没有文件写明 Azure 区域，所以全部按 East US 计价。价格是 Azure Retail Prices API 的目录价（Linux，按需付费），2026 年 12 月 8 日读取。这些数字不含存储、网络、模型下载、VM 空闲时间和服务启动，也不含日志没有计时的步骤。

## 操作步骤

以下步骤先在任意机器上运行离线测试套件，再在 NVIDIA H100 或 A100 GPU 上复现仓库中已提交的基准测试脚本。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机（CPU） | 稀疏检出本目录并运行 20 项离线测试 | `git sparse-checkout set Deep-Learning/Qwen-Virtual-TryOn-Inference-Benchmark`、`python -m unittest discover -s tests -v` | 5 秒内 |
| 2 | H100 GPU 虚拟机 | 创建环境并安装 `diffusers` PR #12987 与推理引擎 | `pip install git+https://github.com/kashif/diffusers.git@fix-reg` | 未记录 |
| 3 | H100 GPU 虚拟机 | 运行根目录已提交的基准测试脚本（`diffusers`、`vLLM-Omni`、`SGLang`） | `cd benchmarks && python diffusers_baseline.py`（或 `vllm_omni_baseline.py`） | 单卡[运行日志示例](docs/RESULTS_CN.md#运行日志示例)中每个基准 2 至 15 分钟（5 次预热加 5 次计时，每次 13–89 秒；`vLLM-Omni` 服务启动未计时） |
| 4 | A100 GPU 虚拟机 | 运行 `torch-compile-tryon/` 中的 Eager、Compile 与 Dynamic 脚本 | `cd torch-compile-tryon && python benchmark_compile.py --model_image images/model_input.jpg --garment_image images/garment_input.jpg` | `benchmark_compile.py` 在[运行日志示例](torch-compile-tryon/README-CN.md#成功测试日志-dynamicnone)中用时 5 分 3 秒（加载 45.2 秒，首次推理含编译 89.3 秒，3 次计时 55.48–56.35 秒）；Eager 与 Dynamic 脚本未记录 |

前置条件：

- **离线测试（第 1 步）。** Python 3.10+（仅用标准库，无需 GPU、CUDA、Hugging Face 模型下载或网络）。
- **根目录 H100 基准测试（第 2–3 步）。** NVIDIA H100/A100 GPU，80 GB+ 显存（`TP=2` 需 2 张 H100 NVL）、CUDA 12.4+、Python 3.10+、`torch>=2.5.0`、[PR #12987](https://github.com/huggingface/diffusers/pull/12987) 的 `diffusers`、`transformers`、`accelerate`、`Pillow`；运行 `vllm_omni_baseline.py` 需安装 `vllm-omni`（实测 `0.14.0rc1`），运行 `sglang_test.py` 需先在 `http://localhost:30000` 启动 SGLang 服务。
- **A100 `torch.compile` 章节（第 4 步）。** 24 GB+ 显存的 NVIDIA GPU（实测 Azure `Standard_NC24ads_A100_v4`，A100 80 GB PCIe）、Python 3.10+、`torch==2.5.0`、`diffusers>=0.36.0`（实测 `0.37.0.dev0`）及可访问 `Qwen/Qwen-Image-Edit-2511` 模型权重。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Qwen-Virtual-TryOn-Inference-Benchmark
cd Deep-Learning/Qwen-Virtual-TryOn-Inference-Benchmark

python -m unittest discover -s tests -v
```

离线测试无需 GPU 或网络，结束输出如下：

```text
Ran 20 tests in <n>s

OK
```

### 2. 安装 H100 引擎基准测试的 GPU 依赖

```bash
conda create -n tryon-bench python=3.10 -y
conda activate tryon-bench

# 安装 diffusers PR #12987（运行 QwenImageEditPlusPipeline 时不要用 requirements.txt 中的 diffusers==0.32.2）
pip install git+https://github.com/kashif/diffusers.git@fix-reg
pip install "torch>=2.5.0" transformers accelerate Pillow
```

运行 [`benchmarks/vllm_omni_baseline.py`](benchmarks/vllm_omni_baseline.py) 前需安装 `vllm-omni`（实测 `0.14.0rc1`）；运行 [`benchmarks/sglang_test.py`](benchmarks/sglang_test.py) 前需先在 `http://localhost:30000` 启动 SGLang 服务。

### 3. 运行根目录 H100 基准测试脚本

由于保留原样的 `benchmarks/` 脚本中，`diffusers_baseline.py` 与 `vllm_omni_baseline.py` 读取 `../images/model.jpg`，`diffusers_compile.py` 与 `sglang_test.py` 读取 `../images/garment_input.jpg`，先从 `images/` 复制对应图片（不覆盖原文件），再逐个运行脚本（仓库中不包含 `benchmarks/run_all.sh`）：

```bash
cp images/model_input.jpg images/model.jpg
cp images/garment.jpg images/garment_input.jpg

cd benchmarks
python diffusers_baseline.py
python vllm_omni_baseline.py
```

[`benchmarks/vllm_omni_baseline.py`](benchmarks/vllm_omni_baseline.py) 的预期输出格式（参考 H100 NVL 无 CFG 实测）：

```text
============================================================
vLLM-Omni Benchmark - NO CFG
============================================================
Model: Qwen/Qwen-Image-Edit-2511
Steps: 40, Seed: 1, CFG: DISABLED
------------------------------------------------------------
RESULT (NO CFG): 28.98s
============================================================
```

### 4. 运行 torch-compile-tryon/ 中的 A100 torch.compile 脚本

```bash
cd torch-compile-tryon
pip install -r requirements.txt

# BF16 Eager 基线
python benchmark_eager.py \
    --model_path Qwen/Qwen-Image-Edit-2511 \
    --model_image images/model_input.jpg \
    --garment_image images/garment_input.jpg \
    --output_dir ./outputs

# torch.compile 推荐配置（mode=default, dynamic=None, suppress_errors=True）
python benchmark_compile.py \
    --model_path Qwen/Qwen-Image-Edit-2511 \
    --model_image images/model_input.jpg \
    --garment_image images/garment_input.jpg \
    --output_dir ./outputs

# dynamic 参数对比（Eager vs dynamic=None vs dynamic=True）
python benchmark_dynamic_test.py \
    --model_path Qwen/Qwen-Image-Edit-2511 \
    --model_image images/model_input.jpg \
    --garment_image images/garment_input.jpg \
    --output_dir ./outputs_dynamic_test
```

[`torch-compile-tryon/README-CN.md`](torch-compile-tryon/README-CN.md) 中 A100 80 GB（`mode=default`、`dynamic=None`）的预期输出摘要：

```text
[Loading] Pipeline loaded in 45.2s
[Compiling] First inference (warmup): 89.3s
[Benchmark] Run 1/3: 56.18s (1.40s/step)
[Benchmark] Run 2/3: 55.48s (1.41s/step)
[Benchmark] Run 3/3: 56.35s (1.41s/step)
Average: 55.48s (1.41s/step)
Speedup vs Eager: 1.18x (15.4% faster)
```

### 某一步停下来时

| 看到的问题 | 处理方式 |
|---|---|
| 提示 `FileNotFoundError` 找不到 `../images/model.jpg` 或 `../images/garment_input.jpg` | 按第 3 步复制 `images/model_input.jpg` 为 `images/model.jpg`、`images/garment.jpg` 为 `images/garment_input.jpg`，或改用带显式路径参数的 `torch-compile-tryon/` 脚本 |
| 提示 `bash: run_all.sh: No such file or directory` | 仓库中没有 `benchmarks/run_all.sh`，改为分别运行 `diffusers_baseline.py`、`vllm_omni_baseline.py`、`diffusers_compile.py` 或 `sglang_test.py` |
| 提示 `ImportError: cannot import name 'QwenImageEditPlusPipeline' from 'diffusers'` | 不要安装 `requirements.txt` 中的 `diffusers==0.32.2`，改为安装 `git+https://github.com/kashif/diffusers.git@fix-reg`（PR #12987） |
| 报错 `RuntimeError: Encountered autograd state manager op while running graph, but CUDA Graphs cannot access tensors that have been overwritten` | 将 `mode="reduce-overhead"` 改为 `mode="default"`（MSRoPE `_compute_video_freqs` 中的 `@lru_cache` 与 CUDA Graphs 冲突） |
| 报错 `torch._dynamo.exc.InternalTorchDynamoError: AttributeError: 'int' object has no attribute 'pos_freqs'` | 在 `dynamic=None` 下设置 `torch._dynamo.config.suppress_errors = True`，让 MSRoPE 回退 Eager、Attention 与 FFN 保持编译 |
| 开启 `torch.compile` 后输出图像全黑、花屏或含 NaN | 将 `dynamic=True` 改为 `dynamic=None`，避开 TorchInductor 的 `complex64` RoPE 缺陷 |
| CFG=4.0 与 CFG=1.0 耗时几乎一致 | 同时传入 `negative_prompt=" "` 与 `true_cfg_scale=4.0`；`Qwen-Image-Edit-2511` 会静默忽略 `guidance_scale` |
| 遇到人脸美颜滤镜（`0.36.0`）、速度慢 `55%`（`0.37.0.dev0`）或 token 不匹配（`0.35.2`） | 升级或切换至 `diffusers` [PR #12987](https://github.com/huggingface/diffusers/pull/12987) |
| `SGLang` 比 `diffusers` 基线慢 `14.8%`，或 `sglang_test.py` 报 `ConnectionError` | 先在 `http://localhost:30000` 启动 SGLang 服务，并在 H100 上关闭默认的 CPU offload |
| 使用 TensorRT 时报 `TypeError: Unsupported numpy dtype (bfloat16)` 或大量 `WON'T CONVERT` | 不要对 `Qwen-Image-Edit-2511` 的复数 RoPE 模块使用 TensorRT；H100 改用 `vLLM-Omni`，A100 改用 `torch.compile(mode="default", dynamic=None)` |
