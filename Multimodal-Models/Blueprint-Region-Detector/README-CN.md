# 工程图纸区域检测器：用 SAM 2.1 与自动调优连通域白区分支实现跨风格平面图检测

[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-SAM%202.1%20hiera__large%20%2B%20OpenCV%20CC-0078D4)](#目的)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-Azure%20Standard__NV36adms__A10__v5%20%C2%B7%2024%20GB-0078D4)](#结果-3单台-azure-a10-虚拟机上-v11-到-v13-的速度与资源对比)
[![首次提交](https://img.shields.io/badge/%E9%A6%96%E6%AC%A1%E6%8F%90%E4%BA%A4-2026--06--15-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-16%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md) · [MIT License](LICENSE)

## 目的

工程平面图在不同项目里风格差异很大，包括灰色填充结构图、黑白线条围合平面图和彩色建筑图纸。要把所有房间和结构实体的边界框与中心点提取出来导入 BIM、CAD 或空间数据库，人工标注每张图需要数小时；但单一算法往往无法跨风格工作——SAM 1 只能处理灰色填充图纸，纯 OpenCV 模板匹配换图就失效，单用 SAM 2.1 又切不出无纹理的白色围合房间。本仓库提供混合式命令行检测脚本 [`detect_v13.py`](detect_v13.py)（SAM 2.1 `hiera_large` 加自动调优 OpenCV 连通域白区分支），并保留早期 SAM 1 版本 [`detect_v11.py`](detect_v11.py)，回答四个问题：

1. 一套固定参数的 SAM 2.1 + 自动调优连通域白区流水线（`detect_v13.py`），在不按图手工调参的情况下，能否在灰填、线条围合和彩色图纸上检出房间与结构实体？
2. `detect_v13.py` 在三张公开 CubiCasa5K 平面图上的精度、召回率和综合评分是多少，主要在哪些地方漏检或误检？
3. 在单台 Azure A10 GPU 虚拟机上，从 `detect_v11.py`（SAM 1）升级到 `detect_v13.py`（SAM 2.1），处理耗时、显存占用和图纸风格覆盖有什么变化？
4. 为什么采用 SAM 2.1 加连通域白区分支的混合架构，而不直接用零样本基础模型或纯 OpenCV？

四个问题的答案见[实现效果](#实现效果)。要运行离线测试或在自己的图纸上复现推理，按[操作步骤](#操作步骤)执行。原有完整说明——包括 Mermaid 架构图、业务场景、行业应用和后续路线——完整保留在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)；离线测试覆盖和未覆盖的范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

<img src="images/v13_4in1_comparison.png" width="900" alt="标题为 Blueprint Entity Detector v13 — 3 Styles, Zero Config 的三栏对比图，绿色边界框和红色中心点标出检出结果：HQA 1579（Architectural）16 秒检出 31 个实体，HQA 3883（Two-Story）14 秒检出 22 个实体，HQ 8507（High Quality）20 秒检出 12 个实体。">

图里画的是 [`detect_v13.py`](detect_v13.py) 在三张 CubiCasa5K 平面图上的输出，由作者拼成一张图，标题为“Blueprint Entity Detector v13 — 3 Styles, Zero Config”：HQA 1579（Architectural，31 个实体，16 秒）、HQA 3883（Two-Story，22 个实体，14 秒）和 HQ 8507（High Quality，12 个实体，20 秒）。绿框标出检出区域，红点标出中心坐标。文件名里虽然有 `4in1`，图里只有三栏。

开始之前要知道四点：

- **日期与环境。** 原始笔记没有记录具体测试日期；本目录在仓库中的首次提交日期是 2026-06-15（2026-11-14 更新过文档格式）。测试运行在单台 Azure [Standard_NV36adms_A10_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nva10v5-series) 虚拟机上（NVIDIA A10 24 GB GDDR6，36 vCPUs，440 GB RAM，Ubuntu 22.04 LTS）；Azure 区域未记录。
- **仓库内证据边界。** 本目录保存了 [`detect_v13.py`](detect_v13.py)、[`detect_v11.py`](detect_v11.py)、`images/` 下的 7 张标注与对比 PNG 以及 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 中记录的指标。[CubiCasa5K](https://zenodo.org/record/2613548) 原始输入图、真值多边形标注、`*_v13.json` 输出文件与 GPT-4o 评分脚本未提交到仓库。
- **v13 与 v11 的依赖差异。** [`requirements.txt`](requirements.txt) 对应旧版 [`detect_v11.py`](detect_v11.py)（`torch>=2.0.0`、`torchvision>=0.15.0`、`opencv-python>=4.8.0`、`numpy>=1.24.0`、`segment-anything`、`pdf2image>=1.16.0`）。运行 [`detect_v13.py`](detect_v13.py) 需要 Python 3.10+、PyTorch 2.5.1+、OpenCV、NumPy 以及从源码安装的 [SAM 2.1](https://github.com/facebookresearch/sam2)。
- **`detect_v13.py` 中的 CUDA autocast。** 尽管 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 写过纯 CPU 可直接运行，但 [`detect_v13.py`](detect_v13.py) 的 `sam_detect` 无条件使用了 `torch.autocast("cuda", dtype=torch.bfloat16)`；如果不改动这一行，需要 CUDA GPU（推荐 16 GB+ 显存）。

## 实现效果

按工作的先后顺序，四个结果：

1. [一套流水线在三张不同风格图纸上的检出效果](#结果-1一套流水线在三张不同风格图纸上的检出效果)：固定 CLI 参数并在每张图上遍历 36 组形态学参数，`detect_v13.py` 在 HQA 1579 上 16 秒检出 31 个实体，HQA 3883 上 14 秒检出 22 个，HQ 8507 上 20 秒检出 12 个。
2. [CubiCasa5K 三图评估质量与误差边界](#结果-2cubicasa5k-三图评估质量与误差边界)：在三张 CubiCasa5K 平面图上，文档记录的鹰眼 GPT-4o 评估平均精度 ~83%、召回率 ~91%、综合评分 8.5/10（HQA 1579：~73% / ~94% / 8.5/10；HQA 3883：~85% / ~90% / 9/10；HQ 8507：~90% / ~90% / 8/10）。
3. [单台 Azure A10 虚拟机上 v11 到 v13 的速度与资源对比](#结果-3单台-azure-a10-虚拟机上-v11-到-v13-的速度与资源对比)：`detect_v13.py`（SAM 2.1 `hiera_large`，224M 参数）在 2000 px 下每张图耗时 12–20 秒、占 24 GB A10 显存约 12 GB，低于 `detect_v11.py`（SAM 1 ViT-H，636M 参数）的 70 秒/张，同时覆盖线条围合与彩色图纸。
4. [八种已评估检测方案的对比](#结果-4八种已评估检测方案的对比)：8 种已测方案中只有 2 种在工程图纸上可用（`detect_v11.py` 仅灰填图、`detect_v13.py` 跨风格）；其余 6 种失败或受限，包括 SAM 3（Hugging Face 门控申请被拒）、Grounded-SAM2（仅检出 4 个覆盖整图的大框）和 Florence-2（1000-bin 坐标量化过粗）。

数据来源：结果 1 到 4 来自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 记录的 Azure `Standard_NV36adms_A10_v5` 实测（首次提交于 2026-06-15，Azure 区域未记录），公开测试图取自 [CubiCasa5K](https://zenodo.org/record/2613548)，实现代码见 [`detect_v13.py`](detect_v13.py) 和 [`detect_v11.py`](detect_v11.py)，7 张 PNG 结果图由 [`docs/TESTING_CN.md`](docs/TESTING_CN.md) 的离线测试核验。

### 结果 1：一套流水线在三张不同风格图纸上的检出效果

[`detect_v13.py`](detect_v13.py) 按五个阶段自动处理每张图纸，无需逐图调参：Stage 0（`detect_style`）统计中灰像素（`80–185`）占比，大于 `0.05` 归为 `gray_fill`，否则归为 `line_enclosed`；Stage 1（`get_params`）加载对应的 9 项阈值；Stage 2（`find_building_outline`）以 200 阈值二值化并取最大闭轮廓作为建筑掩码；Stage 3a（`sam_detect`）运行 SAM 2.1（`points_per_side=64`、`points_per_batch=32`、`pred_iou_thresh=0.70`、`stability_score_thresh=0.85`）；Stage 3b（`cc_whitespace_detect`）遍历 36 组形态学参数（`dk` ∈ `[3, 5, 7]` × `di` ∈ `[1, 2, 3]` × `ci` ∈ `[2, 3, 4, 5]`），用 4 连通 `cv2.connectedComponentsWithStats` 提取白色房间（而非 `cv2.floodFill`）；Stage 4（`merge_and_nms`）按面积降序合并候选框，按 IoU（`0.30` / `0.25`）和包含率（`0.55` / `0.50`）去重，并滤除超出建筑框 20 px 边距的中心点。

| CubiCasa5K 图纸 | 图纸风格 | 原始分辨率（px） | 检出实体数 | 处理耗时（秒） |
|---|---|---:|---:|---:|
| HQA 1579 | 建筑单层平面图 | 4344×3266 | 31 | 16 |
| HQA 3883 | 建筑双层平面图 | 1592×1316 | 22 | 14 |
| HQ 8507 | 高质量黑白平面图 | 4000×3000 | 12 | 20 |

`images/v13_4in1_comparison.png` 就是[目的](#目的)一节的那张图，把这三张平面图并排放在一起，实体数和耗时与上表相同；本目录没有保存第四张图纸的图片或日志。仓库中三张原分辨率输出 PNG 的文件头尺寸与上表完全一致：[`images/HQA1579_v13.png`](images/HQA1579_v13.png)（`4344×3266`）、[`images/HQA3883_v13.png`](images/HQA3883_v13.png)（`1592×1316`）、[`images/HQ8507_v13.png`](images/HQ8507_v13.png)（`4000×3000`）。

<img src="images/HQA_1579_comparison.png" width="900" alt="CubiCasa5K HQA 1579 左右对比图：左侧为单层建筑平面图原图，右侧为 detect_v13.py 输出结果，16 秒检出 31 个实体，绿色框标边界、红点标中心。">

HQA 1579（`4344×3266`，单层）：16 秒检出 31 个实体，覆盖房间、走廊、卫浴洁具和厨房设施。

<img src="images/HQA_3883_comparison.png" width="900" alt="CubiCasa5K HQA 3883 左右对比图：左侧为双层建筑平面图原图，右侧为 detect_v13.py 输出结果，14 秒检出 22 个实体，绿色框标边界、红点标中心。">

HQA 3883（`1592×1316`，双层）：14 秒检出 22 个实体，覆盖上下两层房间与结构元素。

<img src="images/HQ_8507_comparison.png" width="900" alt="CubiCasa5K HQ 8507 左右对比图：左侧为高质量黑白粗墙线平面图原图，右侧为 detect_v13.py 输出结果，20 秒检出 12 个实体，绿色框标边界、红点标中心。">

HQ 8507（`4000×3000`，黑白粗墙线平面图）：20 秒检出 12 个实体，由连通域白区分支提取墙线围合的白色房间。

[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 中记录的一段控制台输出，展示了 `4344×3266` 缩放（`scale=0.46`）、NMS 前 SAM 2.1 与 CC 候选数以及输出文件路径：

```text
🚀 Blueprint Region Detector v13
   Device: cuda (NVIDIA A10-24Q)
   Input: floor_plan.png
   Size: 4344x3266 -> 2000x1503 (scale=0.46)
   [SAM 2.1] Segmenting...
   [SAM 2.1] 282 masks -> 100 entities
    [CC White-Space] Auto-tuning...
    [CC White-Space] 16 entities

📊 Total: 31 entities (SAM:100 + CC:16) in 16.1s
   ✅ Saved: output/floor_plan_v13.png
   ✅ Saved: output/floor_plan_v13.json
```

边界说明：各图纸的 `*_v13.json` 输出文件以及 HQA 3883、HQ 8507 的 SAM/CC 拆分候选数未提交到仓库，仓库仅保留 PNG 图像和上面这段示例日志。

### 结果 2：CubiCasa5K 三图评估质量与误差边界

[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 记录了作者用鹰眼 GPT-4o 对三张 CubiCasa5K 平面图进行的视觉评估结果：

| CubiCasa5K 图纸 | 精度（GPT-4o 评估） | 召回率（GPT-4o 评估） | 综合评分（满分 10 分） |
|---|---:|---:|---:|
| HQA 1579 | ~73% | ~94% | 8.5/10 |
| HQA 3883 | ~85% | ~90% | 9/10 |
| HQ 8507 | ~90% | ~90% | 8/10 |
| **三图平均** | **~83%** | **~91%** | **8.5/10** |

平均值与三行数值的算术均值一致：精度 `(73 + 85 + 90) / 3 = 82.67`（~83%），召回率 `(94 + 90 + 90) / 3 = 91.33`（~91%），综合评分 `(8.5 + 9 + 8) / 3 = 8.5`。

已知误差边界与局限：

- **评分来源。** 精度、召回率和 10 分制评分（三张图纸为 8–9/10；[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 里“不同风格 7-9/10”的说法没有对应的 7/10 结果）来自原文记录的 GPT-4o 视觉评估，不是基于 CubiCasa5K 多边形真值自动算出的 IoU 指标；仓库中不含真值标注和评分脚本。
- **小房间漏检与阈值口径差异。** 大面积无特征白房依赖墙线完整度，极小功能间可能漏检。[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 将实用局限写为图像面积 `<3%`，而 [`detect_v13.py`](detect_v13.py) 代码中 `flood_min_ratio` 实际设为 `0.003`（0.3%，`gray_fill`）和 `0.005`（0.5%，`line_enclosed`），`sam_min_ratio` 为 `0.0005` / `0.001`。
- **误检与重叠框。** 文字标注偶发被框为实体；当 SAM 2.1 与 CC 候选框的 IoU 和包含率都未超过 NMS 阈值时，同一区域会出现重叠框。

### 结果 3：单台 Azure A10 虚拟机上 v11 到 v13 的速度与资源对比

按 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 的记录，旧版 [`detect_v11.py`](detect_v11.py)（两阶段 SAM 1 + 灰填连通域）与 [`detect_v13.py`](detect_v13.py)（SAM 2.1 + 自动调优连通域白区分支）的对比如下：

| 对比维度 | `detect_v11.py`（v11） | `detect_v13.py`（v13） |
|---|---|---|
| 分割主干模型 | SAM 1 ViT-H（636M 参数） | SAM 2.1 `hiera_large`（224M 参数） |
| 端到端单图耗时 | 70 秒/张 | 12–20 秒/张（`--max-size 2000`） |
| 灰色填充图纸 | 支持 | 支持 |
| 线条围合平面图 | 不支持（检出 0 个实体） | 支持 |
| 彩色图纸 | 不支持 | 支持 |
| 自动形态学参数调优 | 不支持 | 支持（36 组形态学参数） |

在单台 Azure [Standard_NV36adms_A10_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nva10v5-series) 虚拟机（36 vCPUs、440 GB RAM、单块 NVIDIA A10 24 GB GDDR6、Ubuntu 22.04 LTS）上，`detect_v13.py` 占用约 12 GB 显存，单卡即可跑完完整流程，无需多卡分布式部署。

保留未改的代码与文档口径差异：[`detect_v11.py`](detect_v11.py) 命令行默认是 `--model sam_vit_b.pth --model-type vit_b`（`--max-size 4000`、`--sam-points 48`），复现上表 ViT-H 配置需显式传 `--model-type vit_h`。[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 的方案对比表里还写过“比 SAM 1 快 15 倍”但未标明分母；Meta 的 [SAM 2 论文](https://arxiv.org/abs/2408.00714)写的是图像分割比 SAM 快 6 倍（“6x faster than the Segment Anything Model (SAM)”）；端到端对比以上表记录的 70 秒对 12–20 秒为准。

### 结果 4：八种已评估检测方案的对比

[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 记录了定型 v13 之前评估过的 8 种方案：

| 评估方案 | 结果 | 文档记录的原因 |
|---|---|---|
| SAM 1 ViT-H（`detect_v11.py`） | 可用（仅灰填图） | 仅适用于灰色填充结构图；在线条围合平面图上检出 0 个实体 |
| SAM 2.1 + 连通域白区（`detect_v13.py`） | 可用（当前基线） | SAM 2.1 负责纹理分割，配合自动调优连通域白区分支实现跨风格检测 |
| SAM 3 文本提示（Meta，2025 年 11 月） | 受阻 | Hugging Face 门控模型；访问申请被 Meta 拒绝 |
| Grounded-SAM2（Grounding DINO + SAM 2.1） | 失败 | Grounding DINO 无法理解工程图纸，仅返回 4 个覆盖整张图的大框 |
| Florence-2 | 不适用 | 1000-bin 坐标量化粒度过粗，无法精确定位中心点 |
| OpenCV 模板匹配 | 失败 | 针对单张图调出的参数换图后完全失效 |
| GPT-4o Vision | 失败 | 自然图像训练的视觉语言模型无法解读工程图纸 |
| 预训练 YOLO | 失败 | 未在建筑工程图纸实体上训练 |

混合架构的分工很直接：SAM 2.1 分割有纹理对象（家具、洁具、小结构），OpenCV 连通域白区分支（`cv2.adaptiveThreshold` + 形态学 + `cv2.connectedComponentsWithStats`，不是 `cv2.floodFill`）负责检出墙线围合的无纹理白房。[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 中列出的后续方向——SAM 3 文本提示、在 5000 张 CubiCasa5K 标注图上微调 SAM 2.1、以及 VLM 预分析——尚未在本仓库实现或测试。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（第 1 步） | 你的电脑，只用 Python 标准库；实测环境为 Windows 和 Python 3.13.17 | 不到 1 秒：2026 年 12 月 8 日跑了 6 次，unittest 每次报告 16 项测试用时 0.061 到 0.064 秒 | 不产生 Azure 费用 |
| 安装 SAM 2.1 和 Python 依赖、下载权重（第 2、3 步） | Azure Standard_NV36adms_A10_v5（1 × NVIDIA A10 24 GB） | 未记录 | 每小时 4.52 美元（East US；区域未记录） |
| 用 `detect_v13.py` 检测三张 CubiCasa5K 平面图（结果 1） | Azure Standard_NV36adms_A10_v5（1 × NVIDIA A10 24 GB） | HQA 1579 16 秒（控制台日志为 16.1 秒），HQA 3883 14 秒，HQ 8507 20 秒，共 50 秒 | 这 50 秒共 0.06 美元（East US） |
| 用旧版 `detect_v11.py`（SAM 1 ViT-H）检测（结果 3） | Azure Standard_NV36adms_A10_v5（1 × NVIDIA A10 24 GB） | 每张图 70 秒；处理了几张图未记录 | 每张图 0.09 美元（East US） |
| GPT-4o 评估三张检测结果（结果 2） | GPT-4o；调用的端点未记录 | 未记录 | 未记录：没有记录 token 数和价格 |
| 结果 4 中失败或受阻方案的试验 | 未记录 | 未记录 | 未记录 |

数据来源：三张图的检测耗时取自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md#检测结果) 的检测结果和汇总表，对比图 [`images/HQA_1579_comparison.png`](images/HQA_1579_comparison.png)、[`images/HQA_3883_comparison.png`](images/HQA_3883_comparison.png) 和 [`images/HQ_8507_comparison.png`](images/HQ_8507_comparison.png) 上印的也是这几个数；同一页的控制台日志显示 4344×3266 的输入用了 16.1 秒。`detect_v13.py` 读完图片才开始计时，写出 PNG 和 JSON 之前停止计时，所以这个时间包含加载 SAM 2.1 权重，不包含启动 Python。`detect_v11.py` 的 70 秒取自同一页的 v11 → v13 对比表。离线测试的耗时是 2026 年 12 月 8 日为本节实测的：运行 6 次 `python -m unittest discover -s tests`（[`tests/test_offline.py`](tests/test_offline.py)），unittest 每次报告 0.061 到 0.064 秒，连同启动解释器不到 0.2 秒。本目录没有记录 Azure 区域，所以价格按 East US 计算，取自 Azure Retail Prices API 的 Standard_NV36adms_A10_v5 目录价（Linux，按需付费，2026 年 12 月 8 日读取）。未计入：安装期间和各次运行之间的 VM 时长、磁盘存储、网络、下载 CubiCasa5K 以及 GPT-4o token，本目录都没有记录。

## 操作步骤

按下面步骤先在本地跑完离线测试，再到 GPU 机器上用 [`detect_v13.py`](detect_v13.py) 处理你自己的平面图。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取代码并运行 16 项离线单元测试 | `git clone`、`python -m unittest discover -s tests` | 测试不足 1 秒 |
| 2 | GPU 机器 | 从源码安装 SAM 2.1 及 Python 依赖 | `git clone https://github.com/facebookresearch/sam2.git && cd sam2 && pip install -e .`、`pip install opencv-python numpy torch torchvision` | 未记录 |
| 3 | GPU 机器 | 下载 SAM 2.1 `hiera_large` 模型权重 | `wget https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_large.pt -O checkpoints/sam2.1_hiera_large.pt` | 未记录 |
| 4 | GPU 机器 | 运行跨风格图纸检测（`detect_v13.py`） | `python detect_v13.py input.png -o output/ -m checkpoints/sam2.1_hiera_large.pt` | 每张图 12–20 秒（A10 24 GB，2000 px） |
| 可选 | GPU 机器 | 运行旧版灰填检测器（`detect_v11.py`） | `python detect_v11.py input.png -o output/ -m sam_vit_h_4b8939.pth --model-type vit_h` | 每张图约 70 秒（ViT-H） |

前提条件：

- **硬件。** 第 1 步只需装有 Python 3.10+ 的任意机器。第 2–4 步需要 CUDA GPU（推荐 16 GB+ 显存；实测环境为 Azure [Standard_NV36adms_A10_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nva10v5-series)，单块 NVIDIA A10 24 GB，Ubuntu 22.04 LTS）。
- **`detect_v13.py` 软件依赖。** Python 3.10+、PyTorch 2.5.1+、`torchvision`、`opencv-python`、`numpy` 以及从源码安装的 [SAM 2.1](https://github.com/facebookresearch/sam2)。
- **旧版 `detect_v11.py` 软件依赖。** 按 [`requirements.txt`](requirements.txt) 安装（`torch>=2.0.0`、`torchvision>=0.15.0`、`opencv-python>=4.8.0`、`numpy>=1.24.0`、`segment-anything`、`pdf2image>=1.16.0`），并下载 SAM 1 权重（`sam_vit_b.pth` 或 `sam_vit_h_4b8939.pth`）。
- **输入图纸。** 自备 PNG 或 JPG 格式平面图（例如来自 [CubiCasa5K](https://zenodo.org/record/2613548)）；本目录不打包原始输入图纸。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/Blueprint-Region-Detector
cd Multimodal-Models/Blueprint-Region-Detector

python -m unittest discover -s tests
```

离线测试套件只用 Python 标准库，结束时输出：

```text
Ran 16 tests in <n>s

OK
```

### 2. 安装 SAM 2.1 与 Python 依赖

```bash
git clone https://github.com/facebookresearch/sam2.git && cd sam2
pip install -e .
pip install opencv-python numpy torch torchvision
```

预期结果：`pip install` 无报错完成，执行 `python -c "import sam2, cv2, torch"` 返回退出码 0。

### 3. 下载 SAM 2.1 模型权重

在 `Multimodal-Models/Blueprint-Region-Detector` 目录下新建 `checkpoints/` 并下载 `sam2.1_hiera_large.pt` 权重文件：

```bash
mkdir -p checkpoints
wget https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_large.pt -O checkpoints/sam2.1_hiera_large.pt
```

预期结果：磁盘上生成 `checkpoints/sam2.1_hiera_large.pt`（已被 `.gitignore` 忽略）。

### 4. 运行 `detect_v13.py` 执行检测

```bash
python detect_v13.py input.png -o output/ -m checkpoints/sam2.1_hiera_large.pt
```

[`detect_v13.py`](detect_v13.py) 支持的命令行参数：

| 命令行参数 | 默认值 | 用途 |
|---|---|---|
| `-m, --model` | `checkpoints/sam2.1_hiera_large.pt` | SAM 2.1 权重路径 |
| `--config` | `configs/sam2.1/sam2.1_hiera_l.yaml` | SAM 2.1 Hydra 配置文件路径 |
| `-o, --output` | `.` | 标注 PNG 与 JSON 的输出目录 |
| `--max-size` | `2000` | 推理阶段图像最长边上限（px） |
| `--sam-points` | `64` | SAM 2.1 `points_per_side` 采样网格密度 |
| `--show-style` | `False`（`store_true`） | 打印 JSON 格式的风格分析字典（`style`、`wall_thickness`、像素比例） |

预期结果：终端打印与[结果 1](#结果-1一套流水线在三张不同风格图纸上的检出效果)格式相同的汇总信息，并在 `output/` 下写出 `<input>_v13.png`（绿色边界框、红色中心点）和 `<input>_v13.json`（含 `style`、带 `x/y/w/h/cx/cy/area` 的 `entities` 列表以及带 `total/sam/cc/time_sec` 的 `stats`）。

如果需要运行旧版灰填检测器 [`detect_v11.py`](detect_v11.py)（默认 `--nms-thresh 0.3`、`--max-size 4000`、`--sam-points 48`）：

```bash
python detect_v11.py input.png -o output/ -m sam_vit_h_4b8939.pth --model-type vit_h
```

### 某一步停下来时

| 看到报错或现象 | 处理方法 |
|---|---|
| `FileNotFoundError: Cannot read: <input>` | 检查输入路径与文件格式。两个脚本都通过 `cv2.imread` 读图；PDF 图纸须先转为 PNG 或 JPG。 |
| `ModuleNotFoundError: No module named 'sam2'` | 按第 2 步从源码安装 SAM 2.1；`requirements.txt` 安装的是 `detect_v11.py` 用的 SAM 1（`segment-anything`），不是 `sam2`。 |
| `build_sam2` 报缺少权重或 Hydra 配置 | 确认第 3 步已下载 `checkpoints/sam2.1_hiera_large.pt`，并传入匹配的 `-m` 与 `--config` 路径。 |
| 纯 CPU 机器在 `torch.autocast("cuda", dtype=torch.bfloat16)` 报错或告警 | 改在支持 bfloat16 的 CUDA GPU（如 NVIDIA A10）上运行，或先修改 `detect_v13.py` 第 135 行再尝试 CPU 推理。 |
| `find_building_outline` 报 `ValueError: max() iterable argument is empty` | 检查输入图是否全白；`find_building_outline` 需要灰度值低于 200 的深色线条形成轮廓。 |
| 运行 `detect_v11.py` 报 `ModuleNotFoundError: No module named 'segment_anything'` | 执行 `pip install -r requirements.txt` 安装旧版 SAM 1 依赖。 |
| 小房间漏检、文字被误框或 SAM 与 CC 框重叠 | 检查 `<input>_v13.png` 与 `<input>_v13.json`；加 `--show-style` 核对所选预设（`gray_fill` 或 `line_enclosed`），或调整 `--max-size` / `--sam-points`（属 v13 已知局限）。 |
