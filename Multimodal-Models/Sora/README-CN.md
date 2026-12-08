# Azure 上的 Sora：用 Sora-2 生成和改编视频，以及 Sora 的工作原理

[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Sora--2%20%C2%B7%20Azure%20OpenAI-0078D4)](#目的)
[![接口](https://img.shields.io/badge/%E6%8E%A5%E5%8F%A3-v1%20videos%20%2B%20remix-0078D4)](#结果-1通过-4-个-v1-接口完成视频生成轮询下载与改编)
[![首次提交](https://img.shields.io/badge/%E9%A6%96%E6%AC%A1%E6%8F%90%E4%BA%A4-2026--06--15-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-19%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

在 Azure OpenAI 上调用 `sora-2` 生成视频，需要按异步模式依次完成创建、轮询、流式下载与改编（remix）；而在技术评估时，也需要明确 Sora 的潜空间时空 patch 和 Diffusion Transformer（DiT）机制如何工作。本目录通过两个章节子目录回答两个问题：

1. 在 Azure OpenAI 上，如何用 Python 调用 `sora-2` 创建视频、轮询状态、下载 MP4，并对已有视频做改编（remix）？
2. Sora 如何生成长时一致且可变分辨率的视频，它的 Diffusion Transformer（DiT）与 ViT 有什么区别？

两个问题的答案在[实现效果](#实现效果)，细则见两章原文 [azure-api/README.md](azure-api/README.md) 与 [theory/readme.md](theory/readme.md)，离线测试说明见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。要在本地跑离线检查或在自己的 Azure OpenAI 资源中调用 `sora-2`，按[操作步骤](#操作步骤)执行。

<img src="theory/images/2.png" width="900" alt="theory/images/2.png 中的配图：左侧是作者画的 Sora 训练中文流程图（原始视频、序列帧图片、时空潜空间特征 latent、spacetime patches、可训练时空向量 transformer token；GPT-4V 生成的视频描述转成文本描述向量；两路一起输入 Diffusion Transformers Training），右侧是 OpenAI Sora 技术报告“Language understanding”一节的原文，以及论文 Scalable Diffusion Models with Transformers 的 DiT 结构图。">

图里画的是 Sora 的训练流程，由作者整理在 `theory/images/2.png` 中。左侧流程图：原始视频先拆成序列帧图片，再转为时空潜空间特征（latent），然后转为 spacetime patches 和可训练的时空向量（transformer token）；GPT-4V 根据序列帧为视频生成规范化的描述，描述再转成文本描述向量；两路一起输入 Diffusion Transformer 训练。右侧是两段摘录：一段是 OpenAI 技术报告 [Video generation models as world simulators](https://openai.com/index/video-generation-models-as-world-simulators/) 中“Language understanding”一节，讲的是给训练视频重新生成字幕；另一段是论文 [Scalable Diffusion Models with Transformers](https://arxiv.org/abs/2212.09748) 的 DiT 结构图，图下是作者的标注“Stable Diffusion + 替换Unet 为 Dit”。流程图是作者画的，两段摘录出自上述来源。

开始之前要知道三点：两章文件首次提交于 2026-06-15，仓库未记录实测日期、Azure 区域和生成耗时，[azure-api/README.md](azure-api/README.md) 中的 4 个示例视频链接为 `<resource-id>` 占位符；Python 客户端依赖 `requests>=2.31.0`，面向 Azure OpenAI `/openai/v1` 的 `sora-2` 视频接口（最新支持范围见官方 [Azure OpenAI 视频生成文档](https://learn.microsoft.com/azure/ai-foundry/openai/concepts/video-generation) 与 [OpenAI 视频生成指南](https://platform.openai.com/docs/guides/video-generation)）；[theory/readme.md](theory/readme.md) 仅提供中文全文，[tests/test_offline.py](tests/test_offline.py) 中的 19 项测试可在无 Azure 凭据环境下离线运行。

## 实现效果

按章节顺序，两个结果：

1. [通过 4 个 v1 接口完成视频生成、轮询、下载与改编](#结果-1通过-4-个-v1-接口完成视频生成轮询下载与改编)：[azure-api/sora_client.py](azure-api/sora_client.py) 中的 `SoraVideoClient` 调用 `sora-2`（分辨率 `720x1280` 或 `1280x720`，时长 4、8 或 12 秒），每 20 秒轮询一次，按 8192 字节分块流式下载；文档记录的限制为最多 2 个并发任务、成片保留 24 小时可下载。
2. [潜空间时空 Patch 与 DiT 去噪机制](#结果-2潜空间时空-patch-与-dit-去噪机制)：[theory/readme.md](theory/readme.md) 将 1 到 4 秒短视频生成模型与 Sora 对比，说明 Video-VAE 潜空间压缩、3D 时空 patch（例如 `8x8` 或 `16x16` 空间区域跨 2 到 4 帧）、约 20 到 30 次去噪步，以及原生多分辨率输出（`1920×1080`、`1080×1920`、`2048×858`；演示 1080p、15 s 长镜头）。

数据来源：两章于 2026-06-15 首次提交的文件（未记录实时运行日期或 Azure 区域）。结果 1 来自 [azure-api/sora_client.py](azure-api/sora_client.py)、[azure-api/demo.py](azure-api/demo.py)、[azure-api/requirements.txt](azure-api/requirements.txt) 与 [azure-api/README.md](azure-api/README.md)，客户端接口契约已通过 [tests/test_offline.py](tests/test_offline.py) 离线验证（见 [docs/TESTING_CN.md](docs/TESTING_CN.md)）。结果 2 来自中文原理章 [theory/readme.md](theory/readme.md) 及三张配图（[theory/images/1.png](theory/images/1.png)、[theory/images/2.png](theory/images/2.png)、[theory/images/3.png](theory/images/3.png)）。

### 结果 1：通过 4 个 v1 接口完成视频生成、轮询、下载与改编

`SoraVideoClient` 使用 `api-key` 请求头访问 `https://<your-resource>.openai.azure.com/openai/v1`，封装了 4 个 v1 视频接口与轮询辅助方法：

| `SoraVideoClient` 方法 | HTTP 路由 | 请求参数与默认值 | 返回值或副作用 | 出处 |
|---|---|---|---|---|
| `create_video` | `POST /videos` | `model="sora-2"`、`prompt`、`size="720x1280"`（`"720x1280"` 或 `"1280x720"`）、`seconds="4"`（`"4"`、`"8"` 或 `"12"`） | 返回包含 `"id"` 的 JSON；HTTP 报错时先打印状态码和响应体再抛出 `HTTPError` | [azure-api/sora_client.py](azure-api/sora_client.py) |
| `get_status` | `GET /videos/{video_id}` | 路径参数 `video_id` | 返回包含 `"status"` 和 `"progress"` 的 JSON | [azure-api/sora_client.py](azure-api/sora_client.py) |
| `wait_until_complete` | 轮询 `GET /videos/{video_id}` | `check_interval=20` 秒 | 状态为 `completed` 时返回响应字典；`failed` 或 `cancelled` 时返回 `None` | [azure-api/sora_client.py](azure-api/sora_client.py) |
| `download_video` | `GET /videos/{video_id}/content` | `stream=True`，`chunk_size=8192` 字节 | 将二进制 MP4 分块写入 `filename` 并返回 `True` | [azure-api/sora_client.py](azure-api/sora_client.py) |
| `remix_video` | `POST /videos/{video_id}/remix` | `{"prompt": prompt}`；自动继承原视频分辨率和时长 | 返回含新 `"id"` 和 `"remixed_from_video_id"` 的 JSON | [azure-api/sora_client.py](azure-api/sora_client.py) |

交互脚本 [azure-api/demo.py](azure-api/demo.py) 依次提示输入凭据、视频提示词和时长选项（`1` -> 4 秒、`2` -> 8 秒、`3` -> 12 秒，默认 4 秒），以 `size="720x1280"` 调用 `create_video` 并保存 `original_video.mp4`，随后按需对已完成的视频做 remix 并保存 `remixed_video.mp4`。两步完成后打印：

```text
Generated Files:
  1. original_video.mp4 - Original video
  2. remixed_video.mp4 - Remixed video
```

[azure-api/README.md](azure-api/README.md) 记录的任务状态与限制包括：5 种状态值（`queued`、`in_progress`、`completed`、`failed`、`cancelled`）、最多 2 个并发生成任务、视频生成后保留 24 小时可下载，以及 remix 要求原视频处于 `completed` 状态。证据边界：目录中未保存真实 API 调用日志或生成耗时，[azure-api/README.md](azure-api/README.md) 中的 4 个示例视频链接均为 `<resource-id>` 占位符。

### 结果 2：潜空间时空 Patch 与 DiT 去噪机制

[theory/readme.md](theory/readme.md) 对比了三类文生视频路线：逐帧扩展（代表：AnimateDiff，仅依据紧邻前一帧预测，长序列易漂移）、整段短视频生成（代表：Runway、Pika，按 1 到 4 秒片段训练，更长视频需要拼接），以及 Sora 的潜空间全局去噪与 Diffusion Transformer（DiT）架构。

<img src="theory/images/1.png" width="900" alt="theory/images/1.png 截取的 OpenAI Sora 技术报告原图：7 帧视频叠在一起，经视觉编码器（Visual encoder）变成三维的时空 patch 块，再展平为一维序列；图下是报告原文，说先把视频压缩到低维潜空间，再把这个表示分解为时空 patch。">

<img src="theory/images/3.png" width="900" alt="来自 theory/images/3.png 的作者中文流程图，Sora 推理共 6 个环节：输入文本、AI 扩展成标准描述、Sora 从噪点生成初始图像时空单元、基于现有时空图像单元推测下一单元、还原序列帧、输出视频；旁边是一段视频的 patch 和帧示例，画面是华丽大厅里涌起的巨浪。">

[theory/readme.md](theory/readme.md) 给出的核心架构要点：

- **潜空间时空 Patch**：先由 Video-VAE 把视频压缩至低维潜空间，再切分为 3D 时空 patch（举例 `8x8` 或 `16x16` 空间块跨 2 到 4 帧），并附加 `(x, y, t)` 三维位置编码与扩散步长嵌入（timestep embedding）。
- **隐藏显影阶段与原生多分辨率**：不同于 Progressive GAN 或 StyleGAN 从 `8×8` 逐级可视化上采样，Sora 在潜空间内完成约 20 到 30 次迭代去噪后一次性解码为 RGB 帧，支持原生长宽比混训（`1920×1080`、`1080×1920`、`2048×858`）及 `720p`、`1080p`、`4K` 解码，演示 1080p、15 s 长镜头。
- **ViT 与 DiT 对比**：

| 架构维度 | ViT（Vision Transformer，2020） | Sora 中的 DiT（Diffusion Transformer） |
|---|---|---|
| 核心任务 | 判别式理解（图像分类、目标检测、语义分割） | 生成式去噪（从随机噪声还原视频） |
| 输入表示 | 静态图像原始像素块（通常 `16×16`） | 含噪压缩潜空间 / 3D 时空 patch |
| 位置与步长编码 | 二维空间位置编码 | 三维时空位置编码加扩散步长嵌入 |
| 输出与损失函数 | CLS token + MLP 分类预测；交叉熵损失 | 噪声残差或潜空间更新方向；均方误差损失（MSE） |

证据边界：[theory/readme.md](theory/readme.md) 为概念性架构解读，不含本地训练或推理实测数据；文中转述华尔街日报报道的 >20,000（原文写 >2 万）块 H100 算力规模未附原始链接。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（第 1 步） | 本机，只需要 Python 标准库；实测环境为 Windows 和 Python 3.13.17 | 不到 1 秒：2026 年 12 月 9 日跑了 6 次，unittest 每次报告 19 项测试用时 0.027 到 0.030 秒 | 不产生 Azure 费用 |
| 安装 `requests`（第 2 步） | 本机 | 未记录 | 不产生 Azure 费用 |
| 用 `demo.py` 创建视频、轮询状态并下载 MP4（结果 1，第 3 步） | 本机，调用 Azure OpenAI 上的 `sora-2` 部署；资源和区域未记录 | 未记录：本目录没有保存 API 调用日志或生成耗时 | 未记录：本目录没有记录 `sora-2` 的价格 |
| 用 `demo.py` 改编生成好的视频（remix，结果 1，第 3 步） | 同一台机器和同一个 `sora-2` 部署 | 未记录 | 未记录 |
| 在自己的脚本里调用 `SoraVideoClient`（第 4 步） | 本机，调用 Azure OpenAI 上的 `sora-2` 部署 | 未记录 | 未记录 |

数据来源：离线测试的耗时是 2026 年 12 月 9 日为本节实测的：运行 6 次 `python -m unittest discover -s tests`（[tests/test_offline.py](tests/test_offline.py)），unittest 每次报告 0.027 到 0.030 秒，连同启动解释器为 0.41 到 0.49 秒。视频相关的阶段没有耗时：[azure-api/sora_client.py](azure-api/sora_client.py) 和 [azure-api/demo.py](azure-api/demo.py) 只打印进度，不保存日志；[azure-api/README.md](azure-api/README.md) 里的 4 个示例视频链接都是 `<resource-id>` 占位符。没有哪一步跑在 Azure 虚拟机上，所以 Azure Retail Prices API 的虚拟机目录价（Linux，按需付费，2026 年 12 月 8 日读取）不适用；本目录也没有记录 Azure OpenAI 资源、区域和 `sora-2` 的价格。结果 2（[theory/readme.md](theory/readme.md)）是概念性的原理章节，没有实际运行，所以表里没有这一行。未计入：创建和改编视频产生的 Azure OpenAI 费用、下载的 MP4 文件的存储，以及网络；本目录都没有记录。

## 操作步骤

先在本地运行离线测试，再安装 `requests` 并在你自己的 Azure OpenAI `sora-2` 部署上运行演示。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本目录并运行离线测试 | `git clone`, `python -m unittest discover -s tests -v` | 1 秒以内（离线） |
| 2 | 本机 | 安装 HTTP 客户端依赖 | `cd azure-api && pip install -r requirements.txt` | 未记录 |
| 3 | 本机 | 运行交互式视频生成与改编演示 | `python demo.py` | 未记录 |
| 4 | 本机 | 在自己的 Python 脚本里调用 `SoraVideoClient` | `python -c "from sora_client import SoraVideoClient"` | 未记录 |

前置条件：

- **Azure 资源。** 一个已部署 `sora-2` 的 Azure OpenAI 资源，以及对应的 API Key 与 v1 Base URL `https://<your-resource>.openai.azure.com/openai/v1`（本目录未记录区域与费用）。
- **Python 与依赖。** Python 3（离线测试在 Python 3.13 验证通过；第 1 步无需安装第三方包）。第 2 到 4 步从 [azure-api/requirements.txt](azure-api/requirements.txt) 安装 `requests>=2.31.0`。
- **服务限制。** 并发任务不超过 2 个，视频生成后 24 小时内下载，调用 remix 前需等待原视频达到 `completed` 状态。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/Sora
cd Multimodal-Models/Sora

python -m unittest discover -s tests -v
```

最后一条命令只依赖 Python 标准库，结束时输出：

```text
Ran 19 tests in <n>s

OK
```

### 2. 安装依赖并运行交互式演示

```bash
cd azure-api
pip install -r requirements.txt
python demo.py
```

按提示输入 API Key、v1 Base URL、原始视频提示词、时长选项（`1` 对应 4 秒、`2` 对应 8 秒、`3` 对应 12 秒）以及可选的 remix 提示词。完成后会在 `azure-api/` 下生成 `original_video.mp4` 与 `remixed_video.mp4`，并打印：

```text
Generated Files:
  1. original_video.mp4 - Original video
  2. remixed_video.mp4 - Remixed video
```

### 3. 在 Python 代码中调用 `SoraVideoClient`

以下最小工作流摘自 [azure-api/README.md](azure-api/README.md)（完整示例 `example_create_video`、`example_remix_video`、`example_complete_workflow` 见 [azure-api/sora_client.py](azure-api/sora_client.py)）：

```python
from sora_client import SoraVideoClient

client = SoraVideoClient(
    api_key="YOUR_API_KEY",
    base_url="https://<your-resource>.openai.azure.com/openai/v1",
)

original = client.create_video(
    prompt="A robot walking in a futuristic city at night",
    size="1280x720",
    seconds="8",
)
client.wait_until_complete(original["id"])
client.download_video(original["id"], "robot_night.mp4")

remixed = client.remix_video(
    video_id=original["id"],
    prompt="Change to bright daytime with blue sky and sunshine",
)
client.wait_until_complete(remixed["id"])
client.download_video(remixed["id"], "robot_day.mp4")
```

### 某一步停下来时

以下报错与限制均来自 [azure-api/sora_client.py](azure-api/sora_client.py)、[azure-api/demo.py](azure-api/demo.py) 与 [azure-api/README.md](azure-api/README.md)：

| 看到什么 | 怎么办 |
|---|---|
| `ModuleNotFoundError: No module named 'requests'` | 运行 `pip install -r azure-api/requirements.txt`（安装 `requests>=2.31.0`） |
| `API Error Details:` 及 `Status Code:`、`Response:`（`HTTPError`） | 核对 API Key、`base_url` 是否以 `/openai/v1` 结尾、`sora-2` 是否已部署，以及 `size`（`720x1280` 或 `1280x720`）和 `seconds`（`"4"`、`"8"`、`"12"`）取值是否正确 |
| `生成失败: failed` 或 `生成失败: cancelled`，随后出现 `Failed to create video. Exiting.` | 检查提示词是否触发内容策略或服务临时异常，修改提示词后重试 |
| `No remix prompt provided. Skipping remix.` | 如需改编视频，在提示处输入非空的修改指令 |
| 并行提交多个任务被拒绝 | 保持并发生成任务不超过 2 个，等当前任务完成后再提交 |
| 下载较早生成的视频 ID 失败 | 在视频生成后 24 小时内完成下载；超时需重新生成 |
| 对刚提交的视频 ID 调用 remix 失败 | 先调用 `wait_until_complete(video_id)` 确认原视频已达到 `completed` 状态 |
