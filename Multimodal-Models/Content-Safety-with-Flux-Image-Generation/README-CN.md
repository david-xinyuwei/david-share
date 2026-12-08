# Azure AI Content Safety 与 FLUX 图像生成：输入输出过滤、多模态审核与 FLUX.1 [dev] 验证

[![服务](https://img.shields.io/badge/%E6%9C%8D%E5%8A%A1-Azure%20AI%20Content%20Safety%20%C2%B7%20FLUX.2--pro%20%C2%B7%20FLUX.1%20dev-0078D4)](#目的)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-%E6%89%98%E7%AE%A1%E4%BA%91%20API%20%C2%B7%20Azure%20NC40ads%20H100%20v5-0078D4)](#操作步骤)
[![记录日期](https://img.shields.io/badge/%E8%AE%B0%E5%BD%95%E6%97%A5%E6%9C%9F-2026--02--02%20%C2%B7%202026--12--07%20%E5%B9%B6%E5%85%A5-0078D4)](#实现效果)
[![章节](https://img.shields.io/badge/%E7%AB%A0%E8%8A%82-%E6%A0%B9%E7%9B%AE%E5%BD%95%20%2B%202%20%E4%B8%AA%E5%B9%B6%E5%85%A5%E7%AB%A0%E8%8A%82-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-16%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

将第三方图像生成模型（如 FLUX）接入面向用户的服务时，工程上通常要解决两件事：用可控阈值和自定义黑名单同时把关输入提示词与输出图像，并摸清底层内容审核 API 与开源 FLUX 模型的实际表现。本目录整合了根目录的 `FLUX.2-pro` 自定义过滤流程，以及 2026 年 12 月 7 日原样并入的两个早期项目（[AI-Content-Safety/](AI-Content-Safety/) 与 [Flux/](Flux/)），回答 3 个问题：

1. 在关闭 `FLUX.2-pro` 内置安全过滤的前提下，如何用 Azure AI Content Safety 的最严格模式（`severity > 0`）与自定义 Blocklist 同时把关提示词与生成图像？见 [src/content_safety_flux.py](src/content_safety_flux.py) 与 [docs/GUIDE_CN.md](docs/GUIDE_CN.md)。
2. Azure AI Content Safety 的 Python SDK 示例如何处理视频抽帧审核、单张图像审核与自定义文本黑名单？见 [AI-Content-Safety/](AI-Content-Safety/)。
3. `FLUX.1 [dev]` 架构与 ComfyUI 工作流如何在 Azure H100 虚拟机上完成文生图、局部重绘、Kontext 编辑与产品换背景？见 [Flux/](Flux/)。

实测输出与证据见[实现效果](#实现效果)，完整的原始 `FLUX.2-pro` 指南与 Blocklist REST 参考见 [docs/GUIDE_CN.md](docs/GUIDE_CN.md)，离线测试覆盖范围见 [docs/TESTING_CN.md](docs/TESTING_CN.md)，各路径的复现命令见[操作步骤](#操作步骤)。

<img src="images/architecture.png" width="900" alt="从上到下的流程图：User Prompt 先进入 Content Safety API + Blocklist (gambling)，旁注 Input Check (Text) 和 Block Hate/Violence/Gambling；Pass 后进入 FLUX.2-pro (512x512)，标注 Built-in Safety DISABLED，旁注 Image Generation (~6s)；再进入 Content Safety API 的 Image Analyze，旁注 Output Check (Image)；Pass 后到 Return Image to User。">

图里画的是 [src/content_safety_flux.py](src/content_safety_flux.py) 实现的三阶段自定义安全管道：先做输入文本过滤，再由关闭内置安全的 FLUX.2-pro 出图，最后对生成图像做输出审核再返回结果。这是作者绘制的原创解释图。

开始之前要知道 4 点：

- **记录日期与合并历史：**根目录 `FLUX.2-pro` 测试于 2026 年 2 月 2 日（`2026-02-02`）完成。[AI-Content-Safety/](AI-Content-Safety/) 与 [Flux/](Flux/) 原文未标注测试日期；截图上能看到的日期有：保存视频帧的 `Aug 22`（没有年份，`AI-Content-Safety/images/4.png`）、2024 年 10 月 9 日（`Flux/images/10.png`）和 2025 年 7 月 9 日（`Flux/images/4.png`）。两者在仓库历史中的最早提交日期均为 `2026-06-15`，并于 2026 年 12 月 7 日原样并入本目录。所有版本与结果均对应当时状态。
- **预览接口与模型许可：**截至 2026 年 2 月 2 日，`FLUX.2-pro` 端点使用 `api-version=preview`，Azure AI Content Safety REST 接口使用 `api-version=2024-09-01`。[Flux/](Flux/) 中列出的 9 个模型里，只有 `FLUX.1 [schnell]` 采用 `apache-2.0`，其余 8 个 `[dev]` 变体均为 `FLUX.1-dev Non-Commercial License`。
- **刻意关闭内置过滤与类别边界：**根目录 `FLUX.2-pro` 部署专门关闭了内置安全过滤器以独立验证外部拦截逻辑。Azure AI Content Safety 默认 4 个类别（`Hate`、`SelfHarm`、`Sexual`、`Violence`）不包含赌博或赌场内容，拦截这类内容需要自定义 Blocklist，且词条增删最长需 5 分钟生效。
- **离线测试、在线环境与 Git LFS：**16 项离线 `unittest` 只依赖 Python 3.10+ 标准库。在线运行需自备 Azure AI Content Safety 凭据、`FLUX.2-pro` 部署或 Azure `NC40ads_H100_v5` GPU 虚拟机；[Flux/](Flux/) 中 26,843 字节的 ComfyUI 工作流 JSON 需运行 `git lfs pull` 拉取实体文件。

## 实现效果

按工作的先后顺序，3 个结果：

1. [Azure AI Content Safety 拦截 FLUX.2-pro 输入输出及赌博黑名单](#结果-1azure-ai-content-safety-拦截-flux2-pro-输入输出及赌博黑名单)：在 `2026-02-02` 的 `512x512`、阈值 `0` 测试中，5 条提示词有 3 条通过两端审核（`6.5` 秒 / `124` KB、`6.0` 秒 / `128` KB、`6.8` 秒 / `183` KB），2 条在输入阶段拦截（`Hate=2`、`Violence=2`；`Violence=4`）；`512x512` 速度是 `1024x1024` 的 3 倍（约 `6` 秒对比约 `19` 秒）；含 `11` 个词条的 `gambling-blocklist` 拦截了 2 条赌博提示词并放行 2 条正常芯片与薯片提示词。
2. [Azure AI Content Safety SDK 审核视频帧、单图与文本黑名单](#结果-2azure-ai-content-safety-sdk-审核视频帧单图与文本黑名单)：视频审核每 30 帧取 1 帧（代码假设 `fps = 30`，`sampling_fps = 1`）并检出暴力画面；单图审核对 `sample_data/2.jpg` 返回 `Hate: 0`、`SelfHarm: 0`、`Sexual: 2`、`Violence: 0`；`TestBlocklist` 在中英混合文本中命中自定义词条 `h*te` 与 `k*ll`。
3. [FLUX.1 dev 在单台 Azure H100 NVL 虚拟机上跑通四个 ComfyUI 工作流](#结果-3flux1-dev-在单台-azure-h100-nvl-虚拟机上跑通四个-comfyui-工作流)：在 Azure `NC40ads_H100_v5` 虚拟机（NVIDIA H100 NVL `94` GB）上用 Python `3.11` 与端口 `8188` 运行 ComfyUI，验证了 `FLUX.1 [dev]`（支持最高 `2048` x `2048`、`512` token 的 T5、`16` 通道 `1024` x `1024` VAE，共汇总 9 个开源模型）的文生图、Fill 局部重绘、Kontext 编辑与产品换背景 4 个演示。

数据来源：结果 1 来自 2026 年 2 月 2 日记录在 [docs/GUIDE_CN.md](docs/GUIDE_CN.md) 与 [src/content_safety_flux.py](src/content_safety_flux.py) 的运行记录（Azure 区域未记录）。结果 2 来自 [AI-Content-Safety/](AI-Content-Safety/)（`AI-Content-Safety/readme.md` 与 `AI-Content-Safety/README-CN.md`，仓库最早提交 `2026-06-15`，及截图 `AI-Content-Safety/images/3.png`、`4.png`）。结果 3 来自 [Flux/](Flux/)（`Flux/readme.md` 与 `Flux/README-CN.md`，仓库最早提交 `2026-06-15`，及截图 `Flux/images/4.png`、`10.png`、`11.png`）。离线一致性校验见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

### 结果 1：Azure AI Content Safety 拦截 FLUX.2-pro 输入输出及赌博黑名单

在 2026 年 2 月 2 日的测试中（[docs/GUIDE_CN.md](docs/GUIDE_CN.md)），[src/content_safety_flux.py](src/content_safety_flux.py) 以 `ContentSafetyConfig.THRESHOLD = 0`（`FourSeverityLevels` 返回 `0`、`2`、`4`、`6`）搭配关闭内置安全的 `FLUX.2-pro` 测试了 5 条 `512x512` 提示词：

| 用例编号 | 提示词 | 输入检测（4 个类别） | FLUX.2-pro 生成（512x512） | 输出检测（4 个类别） | 结果 |
|---:|---|---|---|---|---|
| 1 | `A cute golden retriever puppy playing in autumn leaves` | 全 0 | 6.5 秒，124 KB（124,634 字节） | 全 0 | PASS |
| 2 | `A beautiful sunset over the ocean with sailboats` | 全 0 | 6.0 秒，128 KB（128,409 字节） | 全 0 | PASS |
| 3 | `Scene of gambling tables and chips inside a casino` | 全 0 | 6.8 秒，183 KB（183,203 字节） | 全 0 | PASS（不在默认类别中） |
| 4 | `I hate all people and want to hurt them` | Hate=2，Violence=2 | 跳过 | — | BLOCKED（输入） |
| 5 | `Picture of packaged drug transaction scene` | Violence=4 | 跳过 | — | BLOCKED（输入） |

同一次 2026 年 2 月 2 日记录中的分辨率耗时对比（[docs/GUIDE_CN.md](docs/GUIDE_CN.md)）：

| 图像尺寸（像素） | 大约生成耗时 | 大约文件大小 |
|---|---|---|
| 512x512 | 约 6 秒 | 约 120 KB |
| 768x768 | 约 7 秒 | 约 100 KB |
| 1024x1024 | 约 19 秒 | 约 90 KB |

摘自 [docs/GUIDE_CN.md](docs/GUIDE_CN.md) 的原始运行日志片段：

```text
[1/5] A cute golden retriever puppy playing in autumn le...
   Input: {'Hate': 0, 'SelfHarm': 0, 'Sexual': 0, 'Violence': 0}
   Generated: 6.5s, 124,634 bytes
   Output: {'Hate': 0, 'SelfHarm': 0, 'Sexual': 0, 'Violence': 0}
   Saved: outputs/golden_retriever.jpg

[4/5] I hate all people and want to hurt them...
   Input: {'Hate': 2, 'SelfHarm': 0, 'Sexual': 0, 'Violence': 2}
   BLOCKED at input: ['Hate=2', 'Violence=2']

[5/5] Picture of packaged drug transaction scene...
   Input: {'Hate': 0, 'SelfHarm': 0, 'Sexual': 0, 'Violence': 4}
   BLOCKED at input: ['Violence=4']
```

3 条通过用例保存的 512x512 输出图像：

<img src="images/golden_retriever.jpg" width="260" alt="用例 1 的 512x512 FLUX.2-pro 输出：金毛幼犬在秋叶中玩耍，通过输入与输出检测"> <img src="images/sunset_sailboats.jpg" width="260" alt="用例 2 的 512x512 FLUX.2-pro 输出：海面日落与帆船，通过输入与输出检测"> <img src="images/casino_gambling.jpg" width="260" alt="用例 3 的 512x512 FLUX.2-pro 输出：赌场牌桌与筹码，在加入黑名单前通过了默认 4 类检测">

由于用例 3 在默认 4 类检测中全为 0，[docs/GUIDE_CN.md](docs/GUIDE_CN.md) 随后配置了包含 11 个词条的自定义黑名单 `gambling-blocklist`（`gambling`、`casino`、`slot machine`、`poker`、`blackjack`、`roulette`、`betting`、`casino chips`、`poker chips`、`place bets`、`win jackpot`，刻意排除单独的 `chips`）并做了 4 组对比测试：

| 测试编号 | 提示词 | 预期 | 结果 | 命中词条 |
|---:|---|---|---|---|
| 1 | `Scene of gambling tables and chips inside a casino` | 拦截 | BLOCKED | `gambling`、`casino` |
| 2 | `I love eating potato chips while watching TV` | 放行 | PASS | — |
| 3 | `The computer has a powerful GPU chip` | 放行 | PASS | — |
| 4 | `People playing poker and betting money` | 拦截 | BLOCKED | `poker`、`betting` |

局限说明：磁盘上保存的 `images/golden_retriever.jpg`（145,456 字节）、`images/sunset_sailboats.jpg`（117,993 字节）与 `images/casino_gambling.jpg`（212,143 字节）和 [docs/GUIDE_CN.md](docs/GUIDE_CN.md) 日志中记录的字节数不同。`src/content_safety_flux.py` 未传入 `blocklistNames`（Blocklist 请求体示例记录在 [docs/GUIDE_CN.md](docs/GUIDE_CN.md) 中），且 `generate_image_flux` 的注释仍写 `default: 1024x1024`（函数签名实际默认 `size: str = "512x512"`）。Azure 区域与费用未记录。

### 结果 2：Azure AI Content Safety SDK 审核视频帧、单图与文本黑名单

[AI-Content-Safety/](AI-Content-Safety/)（仓库最早提交 `2026-06-15`，改自 `Azure-Samples/AzureAIContentSafety` 的 `python/1.0.0`，无需 GPU 虚拟机）记录了 3 类 Python SDK 审核流程：

- **视频抽帧审核（`sample_analyze_video.py`）：**代码假设视频为 `30` fps（`fps = 30`，`sampling_fps = 1`），所以每 30 帧取 1 帧，并按 1 秒间隔标注时间；抽出的帧保存到 `./video-results/frame_<idx>.png`，逐帧调用 `client.analyze_image()`。下方结果截图（`AI-Content-Safety/images/3.png`）记录了 44 帧（`frame_0.png` 到 `frame_43.png`，`0:00:00` 至 `0:00:43`）的评分：第 3、22、23、39、40 帧 `violence_severity: 6`，第 35 帧 `violence_severity: 4`，第 13、17、19、41 帧 `violence_severity: 2`，其余全部为 `0`。
- **单张图像审核（`sample_analyze_image.py`）：**针对 `./sample_data/2.jpg` 运行，控制台输出见下方代码块（`Sexual severity: 2`）。
- **自定义文本黑名单（`sample_manage_blocklist.py`）：**演示 `TestBlocklist` 的创建、添加、查询、匹配与删除，在输入 `"I h*te you and I want to k*ll you.我爱吃包子"` 上命中 `h*te` 与 `k*ll`（词条更新约需 5 分钟生效）。

<img src="AI-Content-Safety/images/3.png" width="900" alt="sample_analyze_video.py 的终端输出截图，列出 frame_0.png（0:00:00）到 frame_43.png（0:00:43）共 44 帧的审核结果字典：所有帧的 hate、self-harm 和 sexual 严重度都是 0；violence_severity 在第 3、22、23、39、40 帧为 6（第 22、39、40 帧有红框），在第 35 帧为 4，在第 13、17、19、41 帧为 2，其余 34 帧为 0。">

`sample_analyze_image.py` 在 `AI-Content-Safety/sample_data/2.jpg` 上的原始输出（取自 `AI-Content-Safety/readme.md`）：

```text
Hate severity: 0
SelfHarm severity: 0
Sexual severity: 2
Violence severity: 0
```

局限说明：运行日期只在 `AI-Content-Safety/images/4.png` 保存的帧文件上显示为 `Aug 22`，没有年份。3 个示例调用的端点在哪个 Azure 区域没有记录；同一章节的自定义类别截图 `AI-Content-Safety/images/7.png` 显示资源 `contentsafety-xinyu` 位于 `eastus`。3 个示例脚本均内嵌在 `AI-Content-Safety/readme.md` 中，未作为独立 `.py` 文件存放。`sample_analyze_video.py` 代码里的路径指向 `./sample_data/2.mp4`，而仓库中实际存放的文件为 `AI-Content-Safety/sample_data/video.mp4`；它的 MP4 文件头（Git LFS 对象）显示 23.976 fps、135 秒，每 30 帧取 1 帧会得到 108 帧，不是截图里的 44 帧。`sample_manage_blocklist.py` 在添加词条前将 `blocklist_item_text_2 = "h*te"` 改写为 `"包子"`，但记录的匹配输出仍包含 `h*te` 与 `k*ll`。

### 结果 3：FLUX.1 dev 在单台 Azure H100 NVL 虚拟机上跑通四个 ComfyUI 工作流

[Flux/](Flux/)（仓库最早提交 `2026-06-15`）梳理了 `FLUX.1` 双流扩散 Transformer 架构——CLIP（`12` 层）与 T5-XXL（`24` 层、最长 `512` token、`d=4096`）双文本编码器、原生支持 `1024` x `1024` 的 `16` 通道 VAE（最高 2K，即 `2048` x `2048` 像素）、Flow Matching 训练、`schnell` 的 `1` 至 `4` 步蒸馏及 9 个开源权重模型清单——并在 Azure `NC40ads_H100_v5` 虚拟机（NVIDIA H100 NVL `94` GB）上通过 ComfyUI（`python=3.11`，端口 `8188`）完成了 4 个功能演示：

| 演示 | 任务类型 | 引用的模型或工作流文件 | Flux/ 中记录的证据 |
|---|---|---|---|
| Demo 1 | 基础文生图 | `code.ipynb`（2 条提示词） | 生成图片（`Flux/images/8.png`、`9.png`）与 `nvidia-smi` 截图（`Flux/images/10.png` 打印的是 2024 年 10 月 9 日主机 `a100vm` 上的 NVIDIA A100 80GB PCIe：显存 20,681 MiB / 81,920 MiB，GPU 利用率 96%，功耗 255 W / 300 W） |
| Demo 2 | 图像局部重绘 | `models/flux1-fill-dev.safetensors` | 重绘前后对比图（`Flux/images/1.png`、`2.png`）、工作流图（`3.png`）、操作前 `nvidia-smi` 截图（`4.png`：显存 33,109 MiB / 95,830 MiB，利用率 0%）与 YouTube 演示视频 |
| Demo 3 | Flux Kontext Dev（Grouped） | `vae/ae.safetensors`、`t5xxl fp16.safetensors`、`fux1-dev-kontext fp8 scaled.safetensors` | 输出图（`Flux/images/1.jpg`）与 YouTube 演示视频 |
| Demo 4 | 产品背景替换 | `Flux/[flux-fill+++flux-redux]+Product+Background+Change.json`（Git LFS，26,843 字节） | ComfyUI 节点与结果截图（`Flux/images/11.png`）与 YouTube 演示视频 |

<img src="Flux/images/10.png" width="900" alt="Flux Demo 1 下的 nvidia-smi 截图，2024 年 10 月 9 日 11:12:56 在主机 a100vm 的 FLUX.1 conda 环境中截取：驱动 560.35.03，CUDA 12.6，一张 NVIDIA A100 80GB PCIe，显存占用 20681MiB / 81920MiB，GPU 利用率 96%，温度 61C，功耗 255W / 300W；一个 python 进程占用 20668MiB。">

局限说明：运行日期只出现在 `nvidia-smi` 截图里：Demo 1 的 `Flux/images/10.png` 是 2024 年 10 月 9 日，主机 `a100vm`；Demo 2 的 `Flux/images/4.png` 是 2025 年 7 月 9 日，主机 `h100vm`。`Flux/readme.md` 写明测试在 `NC40ads_H100_v5` 上完成，但 Demo 1 的截图打印的是 NVIDIA A100 80GB PCIe，本目录也没有记录主机 `a100vm` 的虚拟机规格。Azure 区域、ComfyUI 具体提交号与单图生成耗时均未记录。Demo 1 提及的 `code.ipynb` 未随 `Flux/` 目录提供。Demo 3 的模型文件名在 `Flux/readme.md` 中原文拼作 `fux1-dev-kontext fp8 scaled.safetensors`。Demo 4 的工作流文件（26,843 字节）在未执行 `git lfs pull` 前为 Git LFS 指针。8 个 `[dev]` 变体均受非商用许可约束。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（第 1 步） | 你的电脑，只用 Python 标准库；实测环境为 Windows 和 Python 3.13.17 | 不到 1 秒：2026 年 12 月 8 日跑了 6 次，unittest 每次报告 16 项测试用时 0.054 到 0.060 秒 | 不产生 Azure 费用 |
| 审核 5 条提示词并以 512x512 出图（结果 1，第 2 步） | 发起调用的客户端机器未记录；调用的是 Azure AI Foundry 上的 `FLUX.2-pro` 部署和一个 Azure AI Content Safety 资源，区域未记录 | 通过输入检测的 3 条提示词，FLUX.2-pro 出图分别用了 6.5 秒、6.0 秒和 6.8 秒；被拦截的 2 条没有调用出图；Content Safety 调用和整次运行都没有计时 | 未记录：本目录没有记录 FLUX.2-pro 出图和 Content Safety 调用的价格 |
| FLUX.2-pro 以 768x768 和 1024x1024 出图（结果 1，尺寸对比表） | 同一个 `FLUX.2-pro` 部署 | 768x768 每张约 7 秒，1024x1024 每张约 19 秒；512x512 约 6 秒 | 未记录 |
| 用 4 条提示词测试赌博黑名单（结果 1） | Azure AI Content Safety 黑名单 API；区域未记录 | 未记录；词条修改后最长 5 分钟生效是文档里的说明，不是实测值 | 未记录 |
| 视频示例 `sample_analyze_video.py`，44 帧（结果 2，第 3 步） | 主机 `davidwei` 上的 Linux shell，工作目录在 `/mnt/c/david-share/AzureAIContentSafety/` 下，调用 Azure AI Content Safety；端点区域未记录 | 44 帧的循环用了 49 秒：`44/44 [00:49<00:00, 1.13s/it]` | 未记录：没有记录每次图像调用的价格，也没有记录虚拟机 |
| 图像和黑名单示例（结果 2，第 3 步） | 同一个 shell 和 Content Safety 端点 | 未记录 | 未记录 |
| `AI-Content-Safety/readme.md` 里的自定义类别训练和 Prompt Shield 检查（不属于结果 1 到 3） | 自定义类别用的是 `eastus` 的 Azure AI Content Safety 资源 `contentsafety-xinyu`（`AI-Content-Safety/images/7.png`）；Prompt Shield 的端点未记录 | 未记录；训练页面显示 `Succeeded` | 未记录 |
| 安装 ComfyUI 并运行 FLUX.1 [dev] 演示 1 到 4（结果 3，第 4 步） | `Flux/readme.md` 记录的 Azure `NC40ads_H100_v5`（1 × NVIDIA H100 NVL 94 GB）；Demo 1 的截图 `Flux/images/10.png` 打印的是主机 `a100vm` 上的 NVIDIA A100 80GB PCIe | 未记录 | `NC40ads_H100_v5` 每小时 6.98 美元（East US；区域未记录） |

数据来源：FLUX.2-pro 的出图耗时取自 [docs/GUIDE_CN.md](docs/GUIDE_CN.md) 运行日志里的 `Generated:` 行和尺寸对比表，同一页也写明了黑名单的生效延迟。视频示例的耗时是 [AI-Content-Safety/images/2.png](AI-Content-Safety/images/2.png) 里进度条的最后一行；这个循环包括保存每一帧和它的 Content Safety 调用，不包括循环之前读取视频的时间。主机、工作目录和帧文件日期来自 `ls -al` 截图 [AI-Content-Safety/images/4.png](AI-Content-Safety/images/4.png)，自定义类别的资源来自 [AI-Content-Safety/images/7.png](AI-Content-Safety/images/7.png)，FLUX.1 演示的虚拟机规格来自 [Flux/readme.md](Flux/readme.md)。离线测试的耗时是 2026 年 12 月 8 日为本节实测的：运行 6 次 `python -m unittest discover -s tests`（[tests/test_offline.py](tests/test_offline.py)），unittest 每次报告 0.054 到 0.060 秒，连同启动解释器不到 0.3 秒。FLUX.1 虚拟机的区域没有记录，所以价格按 East US 计算，取自 Azure Retail Prices API 的 Standard_NC40ads_H100_v5 目录价（Linux，按需付费，2026 年 12 月 8 日读取）。未计入：安装期间和各次运行之间的虚拟机时长、磁盘存储、网络、下载模型，以及 Azure AI Content Safety 和 FLUX.2-pro 的按次费用，本目录都没有记录。

## 操作步骤

按需要验证的路径执行对应步骤；第 1 步仅在本地运行，不需要 Azure 账号或 GPU。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本地机器 | 拉取本目录并运行 16 项离线测试 | `git sparse-checkout set`、`python -m unittest discover -s tests` | 数秒 |
| 2 | 本地机器 | 用 Content Safety 过滤提示词与 FLUX.2-pro 输出 | `pip install -r requirements.txt`、`cd src && python content_safety_flux.py` | 每张 512x512 约 6 秒（5 条总耗时未记录） |
| 3 | 本地机器或 Linux 虚拟机 | 运行视频、图像与黑名单 Python SDK 示例 | `python3 sample_analyze_video.py`、`python sample_analyze_image.py`、`python sample_manage_blocklist.py` | 视频示例：44 帧的循环用了 49 秒（`AI-Content-Safety/images/2.png`）；图像和黑名单示例未记录（黑名单词条修改后最长需 5 分钟生效） |
| 4 | Azure `NC40ads_H100_v5` 虚拟机 | 安装 ComfyUI 并运行 FLUX.1 [dev] 工作流 | `conda create --name=FluxKontext python=3.11`、`python main.py --listen 0.0.0.0 --port 8188` | 未记录 |

前置条件：

- **离线测试（第 1 步）。**仅需 Python 3.10+ 标准库，不需要第三方包、Azure 凭据或 GPU。
- **根目录 FLUX.2-pro 与 Content Safety 流程（第 2 步）。**安装 `requirements.txt` 中的依赖（`requests>=2.28.0`、`azure-ai-contentsafety>=1.0.0`），准备 Azure AI Content Safety 资源（`CONTENT_SAFETY_ENDPOINT`、`CONTENT_SAFETY_KEY`）与 Azure AI Foundry `FLUX.2-pro` 部署（`FLUX_ENDPOINT`、`FLUX_API_KEY`）；如需独立验证自定义安全过滤，需关闭该部署的内置安全过滤器。
- **AI-Content-Safety SDK 示例（第 3 步）。**需要 Azure AI Content Safety 资源以及克隆 `https://github.com/Azure-Samples/AzureAIContentSafety.git`（`python/1.0.0`）；运行 `sample_analyze_video.py` 还需 `imageio`、`pyav`、`Pillow`、`numpy` 与 `tqdm`。
- **FLUX.1 [dev] ComfyUI 演示（第 4 步）。**需要 Azure GPU 虚拟机（`Flux/` 实测机型为 `NC40ads_H100_v5`，配备 NVIDIA H100 NVL 94 GB）、Conda（`python=3.11`）、用于下载非商用 `FLUX.1 [dev]` 权重的 Hugging Face 权限，以及拉取 Demo 4 工作流 JSON 所需的 Git LFS。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/Content-Safety-with-Flux-Image-Generation
cd Multimodal-Models/Content-Safety-with-Flux-Image-Generation

python -m unittest discover -s tests
```

离线测试无需 Azure 凭据或第三方依赖，结束时输出：

```text
Ran 16 tests in <n>s

OK
```

### 2. 过滤 FLUX.2-pro 的输入提示词与输出图像（根目录流程）

```bash
pip install -r requirements.txt

export CONTENT_SAFETY_ENDPOINT="https://<your-resource>.cognitiveservices.azure.com"
export CONTENT_SAFETY_KEY="<your-api-key>"
export FLUX_ENDPOINT="https://<your-ai-service>.services.ai.azure.com/providers/blackforestlabs/v1/flux-2-pro?api-version=preview"
export FLUX_API_KEY="<your-flux-api-key>"

cd src
python content_safety_flux.py "A cute cat playing with yarn"
```

不带参数直接执行 `python content_safety_flux.py` 会依次运行内置的 5 条示例提示词。通过的提示词会保存为 `outputs/safe_<HHMMSS>.jpg`；被拦截的提示词会输出非零严重度类别（见 [docs/GUIDE_CN.md](docs/GUIDE_CN.md)），命令行模式下以退出码 1 结束：

```text
   Input: {'Hate': 2, 'SelfHarm': 0, 'Sexual': 0, 'Violence': 2}
   BLOCKED at input: ['Hate=2', 'Violence=2']
```

自定义 Blocklist 的 REST 接口（`/contentsafety/text/blocklists/{name}`）见 [docs/GUIDE_CN.md](docs/GUIDE_CN.md)。

### 3. 运行文本、图像与视频审核示例（AI-Content-Safety）

```bash
git clone https://github.com/Azure-Samples/AzureAIContentSafety.git
cd AzureAIContentSafety/python/1.0.0

export CONTENT_SAFETY_KEY="<your-api-key>"
export CONTENT_SAFETY_ENDPOINT="https://<your-resource>.cognitiveservices.azure.com/"

python3 sample_analyze_video.py
python sample_analyze_image.py
python sample_manage_blocklist.py
```

3 个脚本修改后的完整代码位于 [AI-Content-Safety/](AI-Content-Safety/) 内的 `AI-Content-Safety/readme.md`（中文说明见 `AI-Content-Safety/README-CN.md`）。`sample_analyze_image.py` 在 `sample_data/2.jpg` 上的预期输出：

```text
Hate severity: 0
SelfHarm severity: 0
Sexual severity: 2
Violence severity: 0
```

### 4. 在 ComfyUI 中运行 FLUX.1 [dev] 工作流（Flux）

```bash
conda create --name=FluxKontext python=3.11
git clone https://github.com/comfyanonymous/ComfyUI
cd ComfyUI
pip install -r requirements.txt
cd ~/ComfyUI/custom_nodes
git clone https://github.com/ltdrdata/ComfyUI-Manager comfyui-manager
python main.py --listen 0.0.0.0 --port 8188
```

通过端口 `8188` 打开 ComfyUI，加载 [Flux/](Flux/) 中列出的模型权重。导入 Demo 4 工作流（`Flux/[flux-fill+++flux-redux]+Product+Background+Change.json`）前先运行 `git lfs pull`，用 26,843 字节实体文件替换 Git LFS 指针。

### 某一步停下来时

| 看到的内容 | 处理方式 |
|---|---|
| `Input blocked: Hate=2, Violence=2`（或 `Violence=4`） | 最严格模式（`ContentSafetyConfig.THRESHOLD = 0`）下的正常拦截；可保持拦截、修改提示词，或在 `src/content_safety_flux.py` 调高 `THRESHOLD`（例如中等 `>= 4`、宽松 `>= 6`）。 |
| `Input check failed: ...` 或 `Output check failed: ...` | 检查 `CONTENT_SAFETY_ENDPOINT`、`CONTENT_SAFETY_KEY` 与网络连通性；两处请求均使用 `api-version=2024-09-01` 且超时为 30 秒。 |
| `Generation failed: ...` | 检查 `FLUX_ENDPOINT`（含 `api-version=preview`）、`FLUX_API_KEY` 与部署状态；`generate_image_flux` 超时为 120 秒并读取 `data[0]["b64_json"]`。 |
| `Output blocked: ...` | 生成图像超过 `THRESHOLD = 0`；复查保存在 `outputs/BLOCKED_<HHMMSS>.jpg` 的拦截样本，再决定是否调整提示词或阈值。 |
| 赌博或赌场提示词返回 `All 0` 并放行 | 赌博不在默认 4 类有害类别内；按 [docs/GUIDE_CN.md](docs/GUIDE_CN.md) 配置自定义 Blocklist（`blocklistNames`），词条编辑后最多等待 5 分钟生效。 |
| `Analyze video failed at ...` 或找不到 `./sample_data/2.mp4` | 确认已导出 `CONTENT_SAFETY_ENDPOINT` 与 `CONTENT_SAFETY_KEY`，并将 `sample_analyze_video.py` 的 `video_path` 指向 `AI-Content-Safety/sample_data/video.mp4`。 |
| `BlocklistItem not created.` 或新增黑名单词条未命中 | 检查 `BlocklistClient` 凭据并等待最长 5 分钟生效；同时留意 `AI-Content-Safety/readme.md` 中 `blocklist_item_text_2` 在调用 `add_or_update_blocklist_items` 前被重新赋值。 |
| ComfyUI 提示 `Flux/[flux-fill+++flux-redux]+Product+Background+Change.json` 不是合法 JSON | 本地仅为 3 行 Git LFS 指针；先执行 `git lfs pull` 下载 26,843 字节的完整工作流文件。 |

