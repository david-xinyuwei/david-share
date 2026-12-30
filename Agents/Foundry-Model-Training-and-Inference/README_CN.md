# Qwen3.8-27B LoRA 在 Microsoft Foundry 上：用 Managed Training 或 Programmed Training 训练适配器，用 Managed compute 部署推理

[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Qwen3.8--27B%EF%BC%88%E9%A2%84%E8%A7%88%EF%BC%89-0078D4)](#目的)
[![训练](https://img.shields.io/badge/%E8%AE%AD%E7%BB%83-Managed%20Training%20%2B%20Programmed%20Training%20%C2%B7%20SFT-0078D4)](#managed-training-和-programmed-training)
[![推理](https://img.shields.io/badge/%E6%8E%A8%E7%90%86-Managed%20compute%20%C2%B7%20LoRA%20%E9%80%82%E9%85%8D%E5%99%A8%EF%BC%88%E9%A2%84%E8%A7%88%EF%BC%89-0078D4)](#实现效果)
[![部署](https://img.shields.io/badge/%E9%83%A8%E7%BD%B2-Bicep%20%2B%20Python-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-61%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

**先看 Microsoft 怎么介绍这三项服务。** Microsoft Learn 的定义是：[Managed Training](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/overview#choose-your-training-approach)（托管训练）按你的数据和设置运行训练任务，[Programmed Training](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/programmed-training/overview)（预览）让你用 Python 控制每一步训练，两者都不用你准备训练 GPU；[Managed compute](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview)（托管计算）在专用 GPU 容量上运行开源模型，GPU 拓扑、运行时、容器镜像和安全补丁由 Microsoft 负责。下面两张 Microsoft Ignite 2026 的幻灯片说明三者怎么衔接。

<img src="images/ignite-brk252-s39-from-trained-to-deployed.png" width="900" alt="Microsoft Ignite 2026 场次 BRK252 公开演示文稿第 39 页，标题 From Trained to Deployed（英文）。名为 From training to production 的框里，Managed training 和 Programmatic training 都得到 Trained model（训练好的模型）；在 Microsoft Foundry 下，训练好的模型要么进 Dedicated Foundry deployment（OpenAI 和 MAI 模型），要么进 Foundry managed compute（OSS 开源模型）。">

[BRK252](https://ignite.microsoft.com/en-US/sessions/BRK252) 第 39 页：两种训练方式都产出训练好的模型，开放权重（OSS）模型由 Foundry 部署到 managed compute。本仓库用 Qwen3.8-27B 走的就是这条路。图里的 “Programmatic training” 就是 Programmed Training。

<img src="images/ignite-brk246-s19-multi-lora.png" width="900" alt="Microsoft Ignite 2026 场次 BRK246 公开演示文稿第 19 页，标题 Multi-LoRA: distinct adapters, one shared base（英文）。Base target：兼容的基础模型，受支持的基础模型版本和启用 LoRA 的模板提供共享的推理容量。Adapter A 和 Adapter B：各自是一个独立名称的部署，各有自己的专长。Shared capacity：要实测合并后的负载，多挂一个适配器不增加 GPU，继续监控利用率、延迟、吞吐和质量。Takeaway：Multi-LoRA 改变的是专长化的推理架构，不能免去容量规划和评估。">

[BRK246](https://ignite.microsoft.com/en-US/sessions/BRK246) 第 19 页：多个 LoRA 适配器共用 Managed compute 上的一个基础模型。每个适配器都是一个有自己名称的部署，跑在基础模型的 GPU 上，所以多挂一个不增加 GPU。[结果 3](#结果-3适配器部署在同一组-gpu-上) 用两个适配器实测了这一点。

**这次测试要验证什么。** 想让开放权重的模型按自己的格式作答，团队通常要准备两次 GPU：一次微调，一次部署。这次用 **Qwen3.8-27B**（预览）测试 Microsoft Foundry 能不能把两件事都接过去：用 **Managed Training**（托管训练）或 **Programmed Training**（预览）训练 LoRA 适配器，再部署到 **Managed compute**（托管计算）上调用。之后又测了部署模板和提速手段、自己 GPU 上训练的适配器，以及 Foundry 训练出的适配器能不能下载。

八个问题和答案在[实现效果](#实现效果)开头的表里；两种训练方式的区别、支持的模型、价格和区域在 [Managed Training 和 Programmed Training](#managed-training-和-programmed-training)；要自己复现，按[操作步骤](#操作步骤)做。

开始之前要知道三点：

1. Qwen3.8-27B 的微调、[Managed compute 上的 LoRA 适配器](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-lora-managed-compute)和 [Bring your own weights](https://learn.microsoft.com/en-us/azure/foundry/concepts/custom-weights-managed-compute) 都是预览功能，没有服务级别协议，Microsoft 不建议用于生产负载。
2. Managed compute [没有内置内容过滤](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview)。
3. 目标部署从建好到删除，每小时都按 GPU 计费，有没有请求都一样。

<img src="images/architecture-zh.png" width="900" alt="架构图，从左到右的流程，编号是操作步骤的序号。2 你的数据：由你提供 JSONL 格式的对话样例，例如 GSM8K 示例，由 infra/up.py 上传到 Microsoft Foundry。3 训练，两种方式任选其一：A，Managed Training，你在 Foundry 门户提交一个任务，由 Foundry 运行整个任务；B，Programmed Training（预览），由 Python 循环 programmed_training_sft.py 发出每一步。训练用的 GPU 由 Microsoft 提供，按训练 token 计费。两种方式的产出都是列在项目里的 LoRA 适配器。4 用 infra/up.py --deploy 部署到 Managed compute：目标部署在一个实例的 2 块 H100 80 GB GPU 上运行基础模型 Qwen3.8-27B，适配器部署挂在同一组 GPU 上，最多 8 个，不增加 GPU；目标部署存在期间按 GPU 小时计费，目录价每小时 15.82 美元。6 你的应用把请求发到同一个端点，model 字段选择基础模型或适配器；examples/chat.py 是一个最小的客户端。7 infra/down.py 先删适配器部署，再删目标部署，GPU 计费随即停止。">

圆圈里的数字是[操作步骤](#操作步骤)的序号。第 2 步上传训练数据；第 3 步训练 LoRA 适配器，GPU 由 Microsoft 提供，按训练 token 计费；第 4 步把基础模型和适配器部署到同一组 GPU 上；第 6 步用 `model` 字段选择由谁回答；第 7 步删除部署，GPU 计费停止。这是原创解释图。

## 实现效果

八个问题和答案，按工作的先后顺序：

| 序号 | 问题 | 答案 | 测试日期和完整数据 |
|---|---|---|---|
| 1 | Qwen3.8-27B 能不能部署到 Managed compute？ | [能](#结果-1qwen38-27b-部署到-managed-compute)：一个实例、2 × H100 80 GB，请求发出 21 分钟后 `Succeeded` | 2026 年 11 月 22、23 日：[测试环境](docs/RESULTS_CN.md#测试环境) |
| 2 | 两种训练方式能不能训练出适配器？ | [都能](#结果-2两种训练方式都训练出了适配器损失在下降)：验证损失用 Managed Training 从 0.91 降到 0.52，用 Programmed Training 从 0.91 降到 0.41 | 同上：[适配器 A](docs/RESULTS_CN.md#适配器-a用-managed-training-训练第一次测试)、[适配器 B](docs/RESULTS_CN.md#适配器-b用-programmed-training-训练第二次测试) |
| 3 | 适配器能不能挂到同一组 GPU 上？ | [能](#结果-3适配器部署在同一组-gpu-上)：两次测试里用了 64 秒和 78 秒，不增加 GPU | 同上 |
| 4 | 适配器改变了模型回答的什么？ | [回答方式，不是答对率](#结果-4适配器改变的是回答方式不是答对率)：回答变短，换成训练数据的格式 | 同上 |
| 5 | 能不能打开推测解码（MTP）？有多快？ | [只能靠选部署模板](#结果-5推测解码mtp由部署模板决定)：带 MTP 的 H200 模板每秒 139 个 token，是 H100 模板的 2.8 倍 | 2026 年 12 月 3、4 日：[部署模板与推测解码](docs/RESULTS_CN.md#部署模板与推测解码) |
| 6 | 在负载下，什么能让部署更快？ | [部署模板和请求负载](#结果-6推理速度取决于部署模板和请求负载)：128 路并发的总吞吐是 1 路的 57 倍；两块 GPU 张量并行让每个回答快 1.7 倍；已缓存的提示词开头让首 token 快 2.9 倍；FP8 权重快 1.7 倍 | 2026 年 12 月 4 日：[提速手段](docs/RESULTS_CN.md#提速手段) |
| 7 | 自己 GPU 上训练的适配器能不能部署？ | [合并成完整权重后能](#结果-7自己-gpu-上训练的适配器合并后能部署)：请求发出 26.4 分钟后 `Succeeded`，50 个验证回答都是训练数据的格式 | 2026 年 12 月 18 日：[在 Foundry 之外训练的适配器](docs/RESULTS_CN.md#在-foundry-之外训练的适配器bring-your-own-weights) |
| 8 | Foundry 训练出的适配器能不能下载？ | [不能](#结果-8foundry-训练出的适配器下载不了)：8 个适配器的 24 个读取凭据请求，全部返回 HTTP 400 | 2026 年 12 月 22 日：[Foundry 训练出的适配器能不能下载](docs/RESULTS_CN.md#foundry-训练出的适配器能不能下载) |

测试在 East US 2 做，只有结果 7 的训练和合并在 Spain Central 的一台虚拟机上。2026 年 11 月 24 日又在新资源组里把[操作步骤](#操作步骤)从头到尾执行了一遍（下文叫“端到端运行”，[记录](docs/RESULTS_CN.md#按操作步骤完整运行一遍)），结果 1 和结果 3 的门户截图来自那次运行，裁剪过，订阅名和 Created by 一列已遮盖。示例数据、图标和截图的来源见 [`NOTICE.md`](NOTICE.md)。

### 结果 1：Qwen3.8-27B 部署到 Managed compute

<img src="images/portal-target-succeeded.png" width="900" alt="Foundry 门户，Models，Deployments，Managed-compute 标签页：qwen--qwen3.8-27b 的部署 qwen38-lora，状态 Succeeded，部署类型 Global Managed Compute，算力 H100_80GB。">

<img src="images/portal-playground.png" width="900" alt="Foundry 门户里目标部署 qwen38-lora 的 Playground：问 Tom 有几个苹果，回答 8。">

目标部署 `qwen38-lora` 的状态是 Succeeded；在 Playground 里，基础模型答对了 `infra/verify.py` 用的那道测试题，答案是 8。

`infra/up.py --deploy` 用支持 LoRA 的部署模板，把目录里的 Qwen3.8-27B 原样部署在一个实例、2 × H100 80 GB 上，适配器都挂在这个目标部署上。第一次测试在请求发出 21 分钟后 `Succeeded`，8 秒后第一次调用成功；第二次测试等了 553 秒。按小时计费的只有目标部署，目录价每小时 15.82 美元，有没有请求都一样。

### 结果 2：两种训练方式都训练出了适配器，损失在下降

<img src="images/training-loss-zh.png" width="900" alt="两栏折线图，损失轴相同，从 0.2 到 1.0，越低越好。左边 A，第一次测试的 Managed Training 任务，batch size 128，6 个优化步：训练损失从 0.85 降到 0.48；50 行验证数据上的验证损失，第 1 步 0.91，第 3 步（第 1 个 epoch 结束）0.62，第 6 步 0.52。右边 B，第二次测试的 Programmed Training 会话，batch size 16，56 个优化步：训练损失从 0.90 降下来后逐步起伏；验证损失训练前 0.91，第 1 个 epoch 结束（第 28 步）0.42，第 56 步之后 0.41。">

要比较的是橙色的验证损失，越低越好。蓝色是每一步所训练那批数据上的损失，B 每批只有 16 行，所以逐步起伏。

| GSM8K 示例的 449 行，2 个 epoch，LoRA rank 32 | 适配器 A：Managed Training（第一次测试） | 适配器 B：Programmed Training（第二次测试） |
|---|---|---|
| batch size 和优化步数 | 128，服务默认值；6 步 | 16，在循环里设定；56 步 |
| 50 行验证数据上的验证损失，第一个值 → 最后一个值 | 0.91 → 0.52 | 0.91 → 0.41 |
| 训练 token 及其按目录价的费用 | 计费 213,000 个，0.64 美元 | 循环自己统计 219,652 个，约 0.90 美元 |
| 用时 | 从创建到结束 5.3 分钟 | 从启动脚本到退出 9 分钟 |

- **训练起了作用。** 验证数据不参与训练，两次的验证损失都降了。它在实际回答里改变了什么，见[结果 4](#结果-4适配器改变的是回答方式不是答对率)。
- **B 降得更低是因为步数多，不说明这种方式更好。** 两次训练只有 batch size 不同，优化步数也就不同，56 对 6。用 batch size 16 的 Managed Training 没有跑过，门户向导里只能选 32 到 256。

### 结果 3：适配器部署在同一组 GPU 上

<img src="images/portal-two-adapters.png" width="900" alt="Foundry 门户，Models，Deployments，Adapter deployments 标签页：两个适配器部署 qwen38-lora-gsm8k-pt 和 qwen38-lora-gsm8k，都挂在类型为 Managed compute 的目标部署 qwen38-lora 上，部署状态都是 Succeeded。">

端到端运行里，用 Managed Training 训练的 `qwen38-lora-gsm8k` 和用 Programmed Training 训练的 `qwen38-lora-gsm8k-pt` 挂在同一个目标部署 `qwen38-lora` 上，都是 `Succeeded`。

部署一个适配器，第一次测试用了 64 秒，第二次 78 秒，端到端运行是 68 秒和 338 秒。适配器不增加 GPU（[原因](#managed-training-和-programmed-training)），[不单独计价](https://learn.microsoft.com/en-us/azure/foundry/concepts/adapter-deployment-overview)，一个目标部署最多挂 8 个。应用在同一个端点上，用 `model` 字段选择基础模型或某个适配器。

### 结果 4：适配器改变的是回答方式，不是答对率

同一道题分别发给基础模型和两个适配器，请求里只有 `model` 字段不同（[动画](#能部署哪些适配器)）。题目是验证文件的第 7 行，问三个女生两小时一共做了多少道题；system 消息用这一行自带的 `Reply user's question as accurately as possible.`：

> Fiona completed 36 math questions in an hour. Shirley was able to complete twice as many math questions within that same time, and Kiana completed half of the sum of Fiona and Shirley's math questions. If they each did the same number of questions the following hour, how many math questions did all three girls complete in 2 hours?

三个回答都是 324，都对，写法不同。**基础模型**用了 385 个 completion tokens，开头和结尾是：

```text
Here is the step-by-step solution:
[...]
**Answer:**
All three girls completed **324** math questions in 2 hours.
```

**适配器 A**（Managed Training）用了 65 个，全文是：

```text
36*2=72
72+36=108
108/2=54
54+72+36=162
162*2=324
#### 324
The answer is: 324
```

**适配器 B**（Programmed Training）用了 149 个，全文是：

```text
Shirley completed 36*2=<<36*2=72>>72 math questions.
Fiona and Shirley completed 36+72=<<36+72=108>>108 math questions.
Kiana completed 108/2=<<108/2=54>>54 math questions.
All three girls completed 108+54=<<108+54=162>>162 math questions.
In 2 hours, they completed 162*2=<<162*2=324>>324 math questions.
#### 324!!!
```

全部 50 行验证数据，`temperature` 为 0，每行发给每一边各一次：

| 50 行验证数据上的指标 | 基础模型，第一次测试 | 适配器 A | 基础模型，第二次测试 | 适配器 B |
|---|---|---|---|---|
| 平均回答长度，completion tokens | 310.2 | 158.7 | 311.2 | 115.7 |
| 结尾与训练数据一致（`#### <数字>!!!`）的行数 | 0 | 0 | 0 | 50 |
| 带训练数据 `####` 标记的行数 | 0 | 6 | 0 | 50 |
| 在 800 token 上限处被截断的行数 | 2 | 0 | 2 | 0 |
| 答对的行数，人工读过自动判错的回答之后 | 44 | 46 | 44 | 43 |

- **步数越多，格式学得越全。** 适配器 A（6 步）的回答短了约一半，只有 6 个带标记；适配器 B（56 步）的 50 个回答全部按训练数据的方式结尾。
- **不能说准确率有差别。** 只有适配器 A 答对的有 3 行，只有它的基础模型答对的有 1 行（双侧符号检验，p = 0.625）；适配器 B 是 2 行对 3 行（p = 1.0）。
- **适配器会降低速度。** 同一组 GPU 上，适配器 A 每秒流式生成 53.4 个 token，基础模型 72.5 个，少约 26%。端到端运行里两个适配器的代价一样。

局限：每种方式一个适配器、一个种子、50 行、每行一次请求，A 和 B 在不同账户的目标部署上测。端到端运行重新训练了两个适配器，挂在同一个目标部署上再测，格式上的规律重现了。

### 结果 5：推测解码（MTP）由部署模板决定

推测解码（speculative decoding）让推理服务一步提出几个 token，再由模型逐个确认，所以一步可能产出不止一个 token。多 token 预测（MTP）是其中一种，多出来的 token 由模型自己预测，不用另外部署草稿模型（[vLLM 文档](https://docs.vllm.ai/en/latest/features/speculative_decoding/mtp/)）。

在 Managed compute 上，请求和部署都没有这个开关，它写在部署模板里，想用就选一个设置了它的模板。Learn 的说法是 “Choosing a template is the only knob you turn for how a model runs”（[Managed compute in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview#deployment-template)）。Qwen3.8-27B 版本 7 有 10 个模板（[列表](docs/RESULTS_CN.md#部署模板与推测解码)），其中三个单 GPU 模板各测了两次，下表按“第 1 次 · 第 2 次”列出：

| 部署模板，一个实例；推测解码 | Global 目录价，美元/小时 | 一次一个请求：每秒 token 数，9 个请求的中位数 | 8 个请求同时发：每个请求每秒 token 数，中位数 | 8 路并发时按目录价的成本，美元/百万输出 token |
|---|---|---|---|---|
| `256k-nvidia-h200`：1 × H200 141 GB；MTP，2 个草稿 token | 9.10 | 139.1 · 139.0 | 118.7 · 121.9 | 2.66 · 2.59 |
| `256k-nvidia-a100`：1 × A100 80 GB；MTP，1 个草稿 token | 3.95 | 49.4 · 49.7 | 42.6 · 41.2 | 3.22 · 3.33 |
| `256k-nvidia-h100`：1 × H100 80 GB；没有 | 7.91 | 49.1 · 49.2 | 46.7 · 46.8 | 5.88 · 5.87 |

- **带 MTP 的 H200 模板最快，按 token 算也最便宜。** 单个请求的速度是 H100 模板的 2.8 倍，每小时价格是它的 1.15 倍。带 MTP 的 A100 模板和 H100 模板一样快，价格只有一半。
- **挂适配器和用 MTP 只能二选一。** 10 个模板里有 3 个设置了 MTP：两个 A100 模板和单卡 H200 模板；唯一支持 LoRA 的模板没有。全目录 449 个模板里有 49 个设置了它，属于 154 个模型中的 22 个（[清单](docs/RESULTS_CN.md#目录里各模型的推测解码)）。
- **用了 MTP，速度随提示词变化，也不如 H100 模板平稳。** H200 模板上，中文提示词每秒 126.8 和 125.6 个 token，英文代码提示词 143.6 和 143.4 个；两个 MTP 模板的 99 个请求里，有 4 个等第一个 token 超过 3 秒，原因没有查。请用自己的提示词测。

局限：比较的是模板，不单是 MTP，三个模板的 GPU 和其他服务端设置也不同；一个测试客户端、三条提示词，最多 8 路并发。结果 1 到 4 的目标部署用的是另一个模板和更旧的运行时镜像，它的每秒 72.5 个 token 不能和这张表比。

### 结果 6：推理速度取决于部署模板和请求负载

2026 年 12 月 4 日又做了两轮负载测试，每组对比只改一项，其余不变。模型是 Qwen3.8-27B 版本 7；它没有 FP8 模板，所以 FP8 这组用 Qwen3.6-27B。表里的行对应 Ignite 2026 的 [BRK246](https://ignite.microsoft.com/en-US/sessions/BRK246) 第 16 页列出的七个提速手段。每个手段属于三层之一（[动画](#部署到-managed-compute)）：服务端默认值；模板设置，要改只能换一个模板部署；你的客户端代码，也就是部署时选的模型、模板和实例数，以及请求里的 `prompt_cache_key`。

| 提速手段 | 改了什么 | 结果 | 属于哪一层 |
|---|---|---|---|
| 更多并发请求（批处理） | H100 模板，1 路 → 128 路并发 | 总吞吐每秒 46 → 2,622 个 token（57 倍）；单个回答 49.1 → 30.2（慢 1.6 倍） | 服务端默认 |
| 张量并行 2（TP2） | 1 × H100 → 2 × H100 模板，一份模型分在两块 GPU 上 | 单个回答每秒 49.1 → 85.5 个 token（1.7 倍）；128 路时总吞吐 2,622 → 5,299（2.0 倍），每小时价格也是 2 倍 | 模板 |
| 第二个实例 | H100 模板，1 → 2 个实例，32 路并发 | 总吞吐每秒 1,198 → 1,308 个 token，只多 9%：32 路时一块 H100 还没满（首 token 0.9 秒）；单个回答 40.3 → 44.3 | 客户端：实例数 |
| 前缀缓存 | 同样 33K token 开头，第一个请求 → 后三个 | 首 token 4.6 → 1.6 秒（快 2.9 倍） | 服务端默认，开着 |
| `prompt_cache_key` | 后续请求不带 → 带这个键；2 个实例，16 个后台请求 | 命中缓存的后续请求 10 → 25，共 25 个 | 客户端：请求里的字段 |
| FP8 权重 | Qwen3.6-27B，一块 H100，BF16 → FP8 模板 | 单个回答每秒 49.1 → 82.6 个 token（1.7 倍）；128 路时首 token p90 20.7 → 1.4 秒 | 客户端：选 FP8 版本的模型 |
| TP2 处理长提示词 | 1 × H100 → 2 × H100；16 个回答正在输出时来了 105K token 的提示词 | 它的首 token 13.9 → 8.7 秒；正在输出的回答最长停顿 1.89 → 0.76 秒 | 模板 |
| 负载下的 MTP | H100 模板 → 带 MTP 的 H200 模板 | 单个回答，1 路时快 2.8 倍（49.1 → 138.4），128 路时快 1.3 倍（30.2 → 39.0） | 模板 |
| 分块预填充 | 只测了开着的情况，H100 模板 | 读 105K token 的提示词用了 13.9 秒，其间其他回答一直在输出 | 服务端默认，开着 |
| KV 缓存量化（FP8） | 没有测：没有只差这一项的两个模板 | 预期：KV 缓存能放下两倍的 token | 模板 |
| 硬件优化的算子（AMD AITER） | 没有测：没有 MI300X 部署 | 预期：AMD 给出 2.7 到 4.4 倍，Qwen3.8-27B 的提升应该更小 | 模板 |

- **比较模板要用你预计的并发量。** 带 MTP 的 H200 模板从 8 路并发起，按目录价每百万输出 token 最便宜：128 路时 0.56 美元，H100 模板 0.84 美元，A100 模板 0.91 美元。
- **要每个回答更快，用 TP2；要接住更多请求，加实例。** 同样两块 H100、32 路并发，TP2 的总吞吐是每秒 1,965 个 token，两个实例是 1,308。一个实例满载后，两个实例预计能服务两倍的请求，这一点没有测。
- **前缀缓存只在存着它的那个实例上有效**（[Learn](https://learn.microsoft.com/en-us/azure/foundry/concepts/scale-managed-compute)），所以多实例部署要带上 `prompt_cache_key`。
- **换 FP8 之前，用你自己的评测集测。** 50 道 GSM8K 题，FP8 答对 40 道，BF16 答对 39 道，样本太小。

局限：每组对比只跑了一次，一个测试客户端，被比较的模板之间不只差那一项。没有测的项目、预期值的推算，以及模板卡片上看不出来的限制（超时、不支持的参数、采样设置的影响），见[提速手段](docs/RESULTS_CN.md#提速手段)。脚本和结果文件在 [`levers/`](levers/)。

### 结果 7：自己 GPU 上训练的适配器，合并后能部署

从 2026 年 12 月 16 日起，Bring your own weights（预览）可以把在 Foundry 之外训练的权重部署到 Managed compute，但只接受完整权重，适配器要先合并进基础模型。2026 年 12 月 18 日，在一台带一块 H100 的 Azure 虚拟机上，用适配器 B 的数据和设置训练并合并，再注册、部署到基础模型的 1 × H100 模板上：

| 步骤 | 实测 |
|---|---|
| 训练 | 56 个优化步，7.4 分钟；验证损失 0.86 → 0.41 |
| 合并并检查 | 77 秒；合并后模型的验证损失 0.409，适配器 0.408 |
| 上传 | 55.6 GB，14 秒 |
| 注册为完整权重 | 17.6 秒后可见；文件包、权重结构和分词器通过比对，配置有一条警告 |
| 部署 | 请求发出 26.4 分钟后 `Succeeded`，2 秒后第一次回答 |

<img src="images/portal-byow-merged-validation.png" width="900" alt="Foundry 门户，Build，Models，Models 标签：合并后模型的详情面板，版本 2，Full weight model，基础模型 qwen--qwen3.8-27b；Artifact validation 为 Validated with warnings，比对对象是基础模型版本 7；Package integrity 通过，Configuration 警告，Weight structure 通过，Tokenizer 通过；Artifact classification 为 Data only。">

合并后的模型在项目里登记为 Full weight model。警告说的是 Foundry 还没有针对这种架构的检查规则，不是权重有问题：`config.json` 和基础模型的逐字节相同。

| 50 行验证数据上的指标，两边都用 1 × H100 模板 | 目录模型，版本 7 | 合并后的模型 |
|---|---|---|
| 平均回答长度，completion tokens | 311.2 | 121.1 |
| 结尾与训练数据一致（`#### <数字>!!!`）的行数 | 0 | 50 |
| 答对的行数，自动判分 | 39 | 44 |

- **回答来自训练过的权重，效果和适配器 B 一样。** 适配器 B 的 50 个回答也都这样结尾，平均 115.7 个 completion tokens。答对的行数不能说有差别（双侧符号检验，p = 0.18）。两边返回的 `model` 字段都是基础模型的名字，要靠回答来区分。
- **每个合并后的模型各占一个部署**，一块 H100 每小时 7.91 美元；适配器则最多 8 个共用一个目标部署。不合并就挂到 LoRA 目标部署上会被拒绝：HTTP 400，`Base model not found.`。
- **两件要避免的事**（[详情](docs/TESTING_CN.md#与文档不一致或原因不明的现象)）。不要用 `azure-ai-projects` 2.12.1 的 Python 调用注册，那样的版本没有基础模型，部署会被拒绝；要用 `azd ai models create` 的请求体。注册后等大约 10 分钟再部署，注册后 23 秒发出的请求失败了。

脚本和结果文件在 [`byow/`](byow/)，步骤见[重做结果 7](docs/TESTING_CN.md#重做结果-7部署自己训练的适配器)。

### 结果 8：Foundry 训练出的适配器下载不了

要在 Foundry 之外运行微调后的模型，比如放到自己的设备上，先要拿到权重。项目的 [Get model asset credentials](https://learn.microsoft.com/en-us/azure/foundry/reference/rest/models-get-credentials) 请求（预览）会返回模型存储的临时读取凭据。2026 年 12 月 22 日，[`download/check_download.py`](download/check_download.py) 为第二次测试的项目里、由 Foundry 训练注册的 8 个适配器发了这个请求，每个用三种地址写法。24 个请求全部返回 HTTP 400 `UserError`：“BlobUri is invalid for the asset in request.”

- **文件由训练服务保管。** 每条记录都写着 `managedBy` `FineTuning`、`systemManaged` `true`：项目能列出、能部署这个适配器，文件留在服务那里。[Programmed Training cookbook](https://github.com/microsoft-foundry/fine-tuning/blob/295bda3136a2bbc8d3c095d23ca65ae5c3c7e9c6/programmed_training/docs/evaluation-and-sampling.md) 写着 “These workflows keep checkpoints in the service”，SDK 里也没有返回检查点文件的接口。
- **权重要拿出 Foundry 的，就在 Foundry 之外训练**，再像结果 7 那样导入；模型就在 Foundry 里运行的，才在 Foundry 里训练。

局限：一个项目、一个基础模型、一天，用的是一个只有订阅 Contributor 角色的托管标识。其他基础模型的适配器和其他角色没有测。

### 耗时与费用

| 项目 | 怎么计费 | 实测用时 | 费用，按目录价，美元 |
|---|---|---|---|
| Managed Training，示例数据 | 训练 token | 5.3 分钟 | 213,000 个 token，0.64（取自账单） |
| Programmed Training，示例数据 | 预填充、采样和训练 token | 9 分钟 | 219,652 个训练 token，约 0.90 |
| 目标部署，2 × H100 | GPU 小时，从建好到删除 | 21 分钟到 `Succeeded`，删除 5 分钟 | 每小时 15.82 |
| 适配器部署 | 不单独计价 | 64 秒和 78 秒 | 0 |
| 把[操作步骤](#操作步骤)从头到尾走一遍 | 以上各项合计 | 目标部署存在 46.6 分钟，含创建和删除 | 7.21 到 13.83 |
| 重做结果 5 | GPU 小时 | 约 26 分钟 | 每次最多 8.56 |
| 重做结果 6 | GPU 小时 | 两轮，41 和 102 分钟 | 最多 28.03 和 68.98 |
| 重做结果 7 | 虚拟机小时，加 GPU 小时 | 虚拟机上 10.2 分钟，部署 26.4 分钟 | 虚拟机最多 16.32，部署最多 18.34 |
| 重做结果 8 | 不启动计算 | 33 秒 | 0 |

除了取自账单的那一项，费用都按目录价计算；“最多”从创建请求被接受算到删完，没有核对账单。每次运行的分段用时见[各次运行的用时和费用](docs/RESULTS_CN.md#各次运行的用时和费用)，计费公式和其他模型的价格见[支持的模型、价格和计费公式](docs/MODELS_AND_PRICES_CN.md#怎么计费)。

在 Managed compute 上 token 不单独计价，并发越高，每个 token 越便宜：结果 6 的 H200 模板，一次一个请求时每百万输出 token 25.28 美元，128 路并发时 0.56 美元。不再调用的部署要删掉。

## Managed Training 和 Programmed Training

两种训练方式最根本的区别，是训练循环由谁运行。用 **Managed Training**，你提交数据和设置，Foundry 运行整个训练任务。用 **Programmed Training**（预览），循环在你自己的电脑上运行，每一步怎么采样、怎么更新参数，由你的 Python 代码决定，Foundry 在它的 GPU 上执行这些操作。两种方式都不用你准备训练 GPU，产出的都是 LoRA 适配器，部署方法和推理费用也一样。

<img src="images/learn-training-approaches.png" width="684" alt="Microsoft Learn 上的对比表，两列是 Managed Training 和 Programmed Training（预览），五行依次是怎么运作、适合谁、你能控制什么、训练方法、典型用途。Managed Training：提交数据和设置，由 Foundry 运行训练任务。Programmed Training：自己写 Python 循环，由 Foundry 执行训练和采样操作。">

来源：Microsoft Learn，[Training in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/overview#choose-your-training-approach) 的 “Choose your training approach” 一节。这是 2026 年 11 月 23 日该页面上这张表的截图（页面最后更新于 2026 年 11 月 17 日）。

**Managed Training：你填一张表。** 录屏按[第 3 步选项 A](#3-训练适配器)填门户里的向导：选监督微调、`qwen3.8-27b`、训练和验证文件，seed 填 42，点 **Submit**。剩下的由 Foundry 来做：约 5 分钟后任务变成 Completed，训练损失和验证损失都在下降。

https://github.com/user-attachments/assets/06db3fcd-6bab-4a18-9a5e-4baf47d0dd1f

**Programmed Training：循环由你来跑。** 录屏先看项目的端点，再看[第 3 步选项 B](#3-训练适配器)的脚本：设置基础模型和 LoRA rank，创建会话，调用 cookbook 的训练循环，每一步先发前向和反向计算，再发优化器更新。回到门户，日志列出 Foundry 执行过的操作，最后会话的两个检查点都列为 LoRA 适配器。

https://github.com/user-attachments/assets/0542bb2e-cd15-406a-be65-3f0a1a3a90d4

两段录屏拍的是 2026 年 12 月 4 日和 5 日的训练，数据和设置与结果 2 相同，所以损失略有出入（Managed Training 那次最后是 0.49 和 0.53，结果 2 里是 0.48 和 0.52）。等待的时间剪掉了，没有加速，订阅和资源的名称已遮盖（见 [`NOTICE.md`](NOTICE.md)）。

**产出的是 LoRA 适配器，不是又一份完整的模型。** 全量微调会改动每一个权重，每个任务都要多一份完整的模型、多一个部署。LoRA 不动基础模型的权重，只在它要适配的每个权重矩阵旁边训练两个小矩阵，所以 GPU 显存里放一份基础模型，就能服务几个适配器。动画（英文配音）把两种做法放在一起对比，大小用的是 [LoRA 论文](https://arxiv.org/abs/2106.09685)给 GPT-3 的数字：一份完整的模型 350 GB，一个适配器约 35 MB。

https://github.com/user-attachments/assets/cfe61258-e868-4f28-b13f-cdfae7ff715a

### 支持的模型

| 训练或部署方式 | 支持的模型（2026 年 12 月 19 日核对） | 模型部署到哪里 | 最新名单（持续更新） |
|---|---|---|---|
| Managed Training | 18 个，包括 `Qwen3.8-27B`、`gpt-oss-120b`、`Llama-3.3-70B-Instruct`、`gpt-4.1` 和 `gpt-5` | `Muse-Glimmer-30B`、`Qwen3.6-35B-A3B`、`Qwen3.8-27B` 和 `gpt-oss-120b` 部署到 Managed compute；其余用 Serverless | Microsoft Learn，[Supported models 表](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/overview#supported-models) |
| Programmed Training（预览） | 5 个：上面部署到 Managed compute 的 4 个，加上 `gpt-oss-20b`（两处来源[说法不一](docs/MODELS_AND_PRICES_CN.md#每种方式支持的模型)） | 除 `gpt-oss-20b` 外都部署到 Managed compute | 同一张表；示例仓库的 [supported_models.md](https://github.com/microsoft-foundry/fine-tuning/blob/main/programmed_training/docs/supported_models.md) |
| Managed compute（只部署，不训练） | 157 个开放模型，都来自模型目录里的 Hugging Face 集合 | Managed compute | 模型目录，[Deployment options 选 Managed compute](https://ai.azure.com/nextgen/goto/discover/models?deployment=managed+compute&availability=All)，要先登录 Foundry |
| Bring your own weights（预览）：在 Foundry 之外训练的权重 | 上一行里的 128 个能作基础模型；只接受完整权重 | Managed compute，用基础模型的部署模板 | Microsoft Learn，[Bring your own weights to managed compute](https://learn.microsoft.com/en-us/azure/foundry/concepts/custom-weights-managed-compute) |

157 个模型的完整清单、哪些能作基础模型，见[支持的模型、价格和计费公式](docs/MODELS_AND_PRICES_CN.md)；18 个可训练模型各自支持的方法和训练类型，见 [`docs/FOUNDRY_TRAINING_CN.md`](docs/FOUNDRY_TRAINING_CN.md#支持的模型)。

### 训练的价格和区域

Qwen3.8-27B 的目录价，2026 年 11 月 24 日读取，单位是美元；其他模型的价格见[四个模型的价格](docs/MODELS_AND_PRICES_CN.md#四个模型的价格)。

| 比较项，针对 Qwen3.8-27B（预览） | Managed Training | Programmed Training（预览） |
|---|---|---|
| 训练方法 | SFT 和 RFT | 循环由你自己写；[示例仓库](https://github.com/microsoft-foundry/fine-tuning/tree/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training)里有 SFT、强化学习、偏好学习、蒸馏和自定义损失的配方 |
| 使用条件 | 不需要申请 | 订阅要先[申请访问权限](https://aka.ms/foundry-interactive-training-signup) |
| 训练类型 | Global 或 Developer | 目前只有 Global |
| Foundry 项目可以建在哪些区域 | 10 个：Australia East、East US、East US 2、Korea Central、North Central US、Sweden Central、Switzerland North、UAE North、UK South、West US 3 | 左边这 10 个，加上 Canada East |
| 目录价 | SFT：每百万训练 token 3.00（Global）或 1.50（Developer）。RFT：每训练小时 80（Global） | 每百万 token：训练 4.10，采样 5.60，预填充 1.86，命中缓存的预填充 0.37 |

训练出的适配器只能部署到 Managed compute，不能用 Serverless。

### 部署到 Managed compute

Managed compute 在 2026 年 11 月正式发布（GA），在上面部署 LoRA 适配器仍是预览功能。下表是选型要看的几项，目录价在 2026 年 11 月 24 日读取，单位是美元；来源、Data Zone 价格和完整条目见 [Managed compute 的范围、价格和限制](docs/MODELS_AND_PRICES_CN.md#managed-compute-的范围价格和限制)。

| 比较项 | Managed compute |
|---|---|
| 部署范围 | Global，GPU 容量最广；或 Data Zone，流量留在美国或欧盟的数据驻留边界内。用哪一种由 Foundry 账户所在区域决定 |
| Global 目录价，每块 GPU 每小时 | A100 80 GB 3.95，H100 80 GB 7.91，H200 141 GB 9.10，MI300X 192 GB 7.91 |
| 怎么计费 | 每个实例的 GPU 数 × 实例数 × 运行小时数 × 单价；部署存在就计费，适配器和请求都不单独计价 |
| 折扣 | 目前没有预留（Azure Reservations）和节省计划（savings plans）；企业协议折扣是否适用，公开文档没有写，请向你的 Microsoft 客户团队确认 |
| 配额 | 按订阅、GPU 型号和部署范围计算，单位是 GPU，和虚拟机配额分开 |
| 提速设置 | 分三层。服务端默认值：批处理、前缀缓存、分块预填充。部署模板：张量并行、推测解码、批处理上限、KV 缓存量化。你的客户端代码：模型、模板、实例数，以及请求里的 `prompt_cache_key` |

目前做不到从训练到部署都留在一个数据区域内：Qwen3.8-27B 只有 Global 和 Developer 两种训练类型，Learn 写明两种都不提供数据驻留；Learn 也没有写 Data Zone 的目标部署能不能挂 LoRA 适配器，本仓库没有测。选区域时先看训练，适配器在训练它的那个账户里部署，跨账户没有测过。

表里的三层提速设置，跟着一个请求走一遍最容易看明白：请求从你的代码发出，端点的路由选一个实例，再由这个实例的 vLLM 引擎来回答。动画每到一个提速手段停一下，讲它做什么、由谁来定。图里的值取自这个模型的模板，以及我们两个实例的那次部署；实测快了多少，见[结果 6](#结果-6推理速度取决于部署模板和请求负载)。

https://github.com/user-attachments/assets/53c53626-fbd4-410d-89db-19ec7e548603

### 能部署哪些适配器

| 适配器从哪里来 | 能不能部署到 Managed compute |
|---|---|
| 同一个项目里，Managed Training 任务训练出的 LoRA 适配器 | 能，见[结果 3](#结果-3适配器部署在同一组-gpu-上) |
| 同一个项目里，Programmed Training 会话保存的 LoRA 检查点 | 能，见[结果 3](#结果-3适配器部署在同一组-gpu-上) |
| 在 Foundry 之外训练的 LoRA 适配器 | 合并进基础模型后能，作为完整权重导入，见[结果 7](#结果-7自己-gpu-上训练的适配器合并后能部署) |
| 完整的模型权重 | 能，用 Bring your own weights（预览），基础模型必须是上面统计的 128 个之一 |

适配器还要满足三个条件：基础模型和版本与训练时一致；目标部署用支持 LoRA 的部署模板；个数、LoRA rank 和显存都在模板的上限之内（[Deploy fine-tuned LoRA adapters to managed compute](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-lora-managed-compute)）。

最多 8 个适配器共用一个目标部署和它的 GPU；用完整权重导入的模型，每个都是单独的部署，按自己的 GPU 计费。动画（英文配音）演示前一种，用的是本仓库的两个适配器：请求都发给同一个端点，`model` 字段写的是谁，就由谁来答。最后出现的三个回答就是[结果 4](#结果-4适配器改变的是回答方式不是答对率)里的那三个，只截取了一部分。

https://github.com/user-attachments/assets/7af5dcf0-654a-4594-94a5-80d770dbe549

## 操作步骤

按下面的步骤，可以在你自己的订阅里复现上面的测试。命令里的 `<name>` 换成你的资源组名称；`<cookbook python>` 指第 3 步选项 B 安装的那个环境里的 Python。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取代码并登录 | `git clone`、`az login` | 2 分钟 |
| 2 | 你的电脑 | 创建 Foundry 资源并上传示例数据；不开 GPU | `python infra/up.py --resource-group <name> --location eastus2` | 5 分钟 |
| 3 | Foundry 门户，或你的电脑 | 训练适配器：A 在门户里用 Managed Training，或 B 用脚本跑 Programmed Training | A：Training，然后 Train。B：`<cookbook python> training/programmed_training_sft.py --resource-group <name>` | A：5 到 10 分钟。B：9 分钟，另加一次性的安装 |
| 4 | 你的电脑 | 部署目标和适配器；开始按 GPU 计费 | `python infra/up.py --resource-group <name> --deploy`；做过 3B 的，加上 `--adapter-model <model name>=gsm8k-pt` | 25 到 35 分钟 |
| 5 | 你的电脑 | 检查 | `python infra/verify.py --resource-group <name>` | 1 分钟；加 `--full` 约 5 分钟 |
| 6 | 你的电脑 | 调用 | `python examples/chat.py <chat URL> <deployment> "<question>"` | 几秒 |
| 7 | 你的电脑 | 删除；GPU 计费停止 | `python infra/down.py --resource-group <name>` | 5 分钟 |

前提条件：

- **角色。** 订阅或资源组上的 Owner，或者 Contributor 加 Role Based Access Control Administrator：第 2 步要创建资源，还要给你分配账户上的 Foundry User。本仓库是以订阅 Owner 的身份测试的。
- **配额。** 2 块 `H100_80GB` 的 Global managed compute 配额。第 2 步会打印已用和总量，不够时见 [Request more quota](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-models-managed#request-more-quota)。
- **区域。** [上面列出的 10 个区域](#训练的价格和区域)之一。本仓库只在 East US 2 测试过部署。
- **工具。** Python 和 Azure CLI，除了第 3 步的选项 B，不需要安装 Python 包。测试环境是 Windows 11、Python 3.13.15、Azure CLI 2.93.0 和 Bicep CLI 0.49.2（Azure CLI 首次使用时自动安装）；Linux 和 macOS 没有测试。
- **只有第 3 步的选项 B 需要。** 订阅获批的[访问权限](https://aka.ms/foundry-interactive-training-signup)，以及第二个 Python 环境，里面装着 [Programmed Training cookbook](https://github.com/microsoft-foundry/fine-tuning/tree/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training)（要求 Python 3.11 或更新版本、Git，并且能访问 PyPI 和 Hugging Face）。

### 1. 获取代码并登录

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Model-Training-and-Inference
cd Agents/Foundry-Model-Training-and-Inference

az login
az account set --subscription "<subscription name or ID>"
python -m unittest discover -s tests
```

最后一条命令运行离线测试，不需要访问 Azure，结尾是：

```text
Ran 61 tests in <n>s

OK
```

### 2. 创建 Foundry 资源（不开 GPU）

```powershell
python infra/up.py --resource-group <name> --location eastus2
```

你会看到类似下面的输出。尖括号里的值每次部署都不同：

```text
<time> [PASS] 1/7 Preflight: subscription <your subscription>; region eastus2; Global H100_80GB quota: <used> used of <limit> GPUs (the target needs 2); target list price 15.82 USD per hour (2 x 7.91)
<time> deploying infra/main.bicep into resource group <name> (eastus2) ...
<time> [PASS] 2/7 Azure resources (infra/main.bicep): account ftlora-<hash>, project lora-demo, endpoint https://ftlora-<hash>.services.ai.azure.com
<time> [PASS] 3/7 Sample data: gsm8k-train.jsonl 449 rows (file-<id>); gsm8k-validation.jsonl 50 rows (file-<id>)
<time> [INFO] 4/7 Trained adapter: no registered LoRA adapter: no training job yet

NEXT: train the adapter on the portal's Training page (about 5 to 10 minutes; list price about 0.64 USD).
  [six numbered portal steps, the same as in step 3 below]
Then run:  python infra/up.py --resource-group <name> --deploy
Or train it with Programmed Training (preview): training/programmed_training_sft.py, step 3 of the README.

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/up-receipt.json
```

它创建资源组、Foundry 账户和项目 `lora-demo`，给你分配账户上的 Foundry User，并上传 449 行训练数据和 50 行验证数据。这些都没有按小时的价格。角色刚分配时，2/7 之前可能有几分钟反复出现 `waiting for the Foundry User role to take effect`。再次运行同一条命令会接着做，已经到位的不会改动。全部参数见[部署和删除脚本](docs/TESTING_CN.md#部署和删除脚本)。

### 3. 训练适配器

选一种，或者两种都做，一个目标部署最多能挂 8 个适配器。两种方式的区别和录屏见 [Managed Training 和 Programmed Training](#managed-training-和-programmed-training)。

#### A. Managed Training：在门户里操作

1. 打开 [https://ai.azure.com](https://ai.azure.com)，打开页头的 **New Foundry** 开关，选择项目 `lora-demo`。
2. 在左侧菜单选 **Training**，再点 **Train**，打开向导 **Train a model**。
3. **Basic details：** 确认选中的是 **Supervised**、**qwen3.8-27b** 和 **Global**，点 **Next**。
4. **Datasets：** **Training data source** 选 `gsm8k-train.jsonl`，**Validation data source (optional)** 选 `gsm8k-validation.jsonl`，点 **Next**。
5. **Optional settings：** 在 **Display name** 里输入 `gsm8k`。本页的数字是用 seed `42` 训练出来的；想用同一个 seed，就在 **Seed** 里填它。**Batch size**、**Number of epochs** 和 **Learning rate multiplier** 保持 Default。点 **Submit**。
6. 等任务结束。之后在 **Models** 页面的 **Models** 标签页里能看到这个适配器。

录屏走的就是第 2 到第 5 项，只是数据文件名和显示名不同。向导显示的预计训练费用是 0.33 美元，示例任务实际计费 0.64 美元（按目录价）。显示名会成为适配器部署名称的后半段：`gsm8k` 对应 `qwen38-lora-gsm8k`。想确认适配器已经登记，再运行一次第 2 步的命令：

```text
<time> [PASS] 4/7 Trained adapter: qwen38-lora-gsm8k <- model_<id>-final/versions/1
```

第一次训练请在门户里提交。项目里从未有过门户任务时，我们通过 API 提交的任务虽然显示成功，却没有登记适配器，也就没有东西可部署；有过门户任务之后，通过 API 提交的也会登记。原因不明。`up.py --train-api` 用于后一种情况。

#### B. Programmed Training：运行脚本

先装一次 Programmed Training cookbook，放在本仓库之外的目录里。命令取自它的[快速入门](https://github.com/microsoft-foundry/fine-tuning/blob/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training/docs/quickstart.md)，提交固定在编写本脚本时用的那一个：

```powershell
git clone https://github.com/microsoft-foundry/fine-tuning.git
cd fine-tuning
git checkout 0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9
cd programmed_training
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e . --index-url https://pypi.org/simple --extra-index-url https://download.pytorch.org/whl/cpu
```

命令按 Windows 的 PowerShell 写；在 Linux 或 macOS 上，这个环境的 Python 是 `.venv/bin/python`。回到本仓库的目录，先做本地准备：下载模型的分词器，渲染每一行数据，给出训练计划。这一步不登录 Azure，也不开会话：

```powershell
$py = "<cookbook folder>\programmed_training\.venv\Scripts\python.exe"
& $py training/programmed_training_sft.py --resource-group <name> --prepare
```

```text
<time> [PASS] 1/5 Sample data: gsm8k-train.jsonl 449 rows; gsm8k-validation.jsonl 50 rows; pinned SHA-256 checked
<time> [PASS] 2/5 Local preparation: 28 batches x 16 rows = 448 of 449 rows per epoch, 2 epochs, 56 optimizer steps; about 219768 training tokens, at the list price of 4.10 USD per million training tokens about 0.90 USD; validation: 50 rows, 12014 tokens per pass; longest row 592 tokens

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/train-receipt.json

Nothing was sent to Azure. To train, run the same command without --prepare (billed per training token).
```

接下来开始训练。脚本先重复 1/5 和 2/5，约 2 分钟，然后开一个会话，在关闭之前按训练 token 计费：

```powershell
& $py training/programmed_training_sft.py --resource-group <name>
```

```text
<time> [PASS] 3/5 Project: account ftlora-<hash>, project lora-demo, endpoint https://ftlora-<hash>.services.ai.azure.com/api/projects/lora-demo
<time> starting ONE Programmed Training session on Qwen/Qwen3.8-27B (LoRA rank 32); billed per training token until the session is closed
Session ready: session_id=session_<id>
[progress lines of the cookbook's training loop]
Session closed: session_id=session_<id>
<time> [PASS] 4/5 Training session: session_<id>: 56 of 56 optimizer steps, <n> training tokens; training loss <n> -> <n>; validation loss <n> -> <n>; session closed; run folder <run folder>
<time> [PASS] 5/5 Saved adapter: model_<id>-final (LoRA rank 32) on qwen--qwen3.8-27b/versions/<version>

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/train-receipt.json

Adapter : model_<id>-final  (a LoRA model of project lora-demo)
Deploy  : python infra/up.py --resource-group <name> --deploy --adapter-model model_<id>-final=gsm8k-pt
```

成功的标志是 `56 of 56 optimizer steps` 和下降的验证损失（我们的两次会话都是从 0.91 降到 0.41）。把 `Deploy` 那一行复制下来，它就是第 4 步要运行的命令。

循环的设置是脚本开头的 `SETTINGS` 常量，改完先用 `--prepare` 看新的训练计划和目录价。会话不能续跑，再运行一次会开新会话，再计一次费。

### 4. 部署目标和适配器（开始按 GPU 计费）

```powershell
python infra/up.py --resource-group <name> --deploy
```

```text
<time> [PASS] 4/7 Trained adapter: qwen38-lora-gsm8k <- model_<id>-final/versions/1
<time> creating target deployment qwen38-lora: 2 x H100_80GB, 15.82 USD per hour at list price, until you run down.py
<time> target deployment qwen38-lora: Creating (<n> min)
<time> target deployment qwen38-lora: Succeeded (<n> min)
<time> [PASS] 5/7 Target deployment: qwen38-lora: base qwen--qwen3.8-27b/versions/<version>, 2 x H100_80GB, Succeeded
<time> adapter deployment qwen38-lora-gsm8k: Succeeded (<n> s)
<time> [PASS] 6/7 Adapter deployments: 1 on qwen38-lora: qwen38-lora-gsm8k
<time> [PASS] 7/7 First calls: qwen38-lora -> '8' (served model qwen--qwen3.8-27b, <n> s); qwen38-lora-gsm8k -> '<answer>' (served model rp-<hash>-1, <n> s)

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/up-receipt.json

Endpoint : https://ftlora-<hash>.services.ai.azure.com/openai/v1/chat/completions
Models   : "qwen38-lora" (base model) and "qwen38-lora-gsm8k" (base model + adapter)
Charge   : 15.82 USD per hour at list price for as long as "qwen38-lora" exists. Adapter deployments add nothing.
Check    : python infra/verify.py --resource-group <name>
Stop     : python infra/down.py --resource-group <name>
```

有三种情况不会启动 GPU：没有已登记的适配器；空闲配额不足 2 块 GPU；`down.py` 删除这个资源组里的目标部署还不到 60 分钟（预防措施，`--ignore-recent-teardown` 可以跳过）。目标部署刚建好时，7/7 可能连续几分钟打印 `first call to qwen38-lora: HTTP 404; retrying in 30 s`：三次运行里，第一个回答分别在 `Succeeded` 之后 8 秒、553 秒和 68 秒。

做过选项 B 的，运行训练脚本在 `Deploy` 那一行打印的命令。两个选项都做过的，这一条命令会把两个适配器部署到同一个目标部署上：

```powershell
python infra/up.py --resource-group <name> --deploy --adapter-model model_<id>-final=gsm8k-pt
```

```text
<time> [PASS] 4/7 Trained adapter: qwen38-lora-gsm8k-pt <- model_<id>-final/versions/1; qwen38-lora-gsm8k <- model_<id>-final/versions/1
<time> [PASS] 6/7 Adapter deployments: 2 on qwen38-lora: qwen38-lora-gsm8k-pt, qwen38-lora-gsm8k
```

计费持续到第 7 步。

### 5. 检查

```powershell
python infra/verify.py --resource-group <name>
```

```text
<time> [PASS] Target deployment is Succeeded: qwen38-lora: Succeeded, model qwen--qwen3.8-27b/versions/<version>, 2 x H100_80GB
<time> [PASS] Adapter deployments are Succeeded: qwen38-lora-gsm8k: Succeeded
<time> [PASS] The base model answers under the target's name: HTTP 200, <n> s, answer '8', served model qwen--qwen3.8-27b
<time> [PASS] Adapter qwen38-lora-gsm8k answers under its own name: HTTP 200, <n> s, served model rp-<hash>-1 (base: qwen--qwen3.8-27b)
<time> [PASS] An unknown deployment name is rejected: HTTP 404 {"error": {"type": "invalid_request_error", "code": "DeploymentNotFound", [...]

RESULT: PASS   report: <home>/.foundry-lora/<name>/verify-report.json
```

加 `--full` 会在你的部署上重做[结果 4](#结果-4适配器改变的是回答方式不是答对率)里的对比，约 5 分钟；默认比较 Managed Training 的适配器，加 `--adapter qwen38-lora-gsm8k-pt` 改为 Programmed Training 的。全部检查通过时退出码为 0。每项检查证明了什么，见[部署检查](docs/TESTING_CN.md#部署检查)。

### 6. 在你的代码里调用

```powershell
python examples/chat.py https://ftlora-<hash>.services.ai.azure.com/openai/v1/chat/completions qwen38-lora-gsm8k "A shop sells 12 pens for 3 dollars. How much do 48 pens cost?"
```

脚本打印回答、实际提供服务的模型和 completion tokens 数。你的应用发出同样的请求即可：

```http
POST https://<account>.services.ai.azure.com/openai/v1/chat/completions
Authorization: Bearer <Microsoft Entra token for https://ai.azure.com>
Content-Type: application/json

{"model": "qwen38-lora-gsm8k", "messages": [{"role": "user", "content": "..."}], "max_tokens": 800, "temperature": 0, "reasoning_effort": "none"}
```

- `model` 填部署名：基础模型是 `qwen38-lora`，适配器是 `qwen38-lora-<显示名>`。不需要 `api-version`，也不需要密钥。
- `"reasoning_effort": "none"` 让模型直接作答。不加的话模型会先思考，思考也占用 `max_tokens`。
- 应用要用它自己的身份登录。重新运行第 2 步并加上 `--principal-id <对象 ID> --principal-type ServicePrincipal`，就能给这个身份分配 Foundry User。
- 想部署用自己数据训练的适配器，用你的文件（[格式](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/fine-tuning)）和另一个显示名重做第 3 步，再运行一次第 4 步。

### 7. 删除

```powershell
python infra/down.py --resource-group <name>
```

```text
<time> to delete: adapter deployments ['qwen38-lora-gsm8k'], managed compute deployments ['qwen38-lora']
<time> adapter deployment qwen38-lora-gsm8k: deletion accepted (HTTP <code>)
<time> adapter deployment qwen38-lora-gsm8k: gone (<n> s)
<time> managed compute deployment qwen38-lora: deletion accepted (HTTP <code>)
<time> managed compute deployment qwen38-lora: gone (<n> s)
<time> [PASS] GPU deployments removed: deleted 1 adapter deployment(s) and 1 managed compute deployment(s); still present: none

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/down-receipt.json
The hourly GPU charge has stopped. Account ftlora-<hash> and its trained adapters are kept; `python infra/down.py --resource-group <name> --all` removes them too.
```

账户、项目、文件和训练好的适配器都会保留，它们没有按小时的价格，之后可以再用第 4 步部署。要全部删除：

```powershell
python infra/down.py --resource-group <name> --all
```

`--all` 还会删除项目和账户，清除软删除的账户；资源组如果是 `up.py` 创建的、里面又没有别的资源，也会一并删除。什么都没剩下时，退出码才是 0。

### 可选：重做结果 5 到 8

这四项都不影响上面的七步。前三项会另外创建按 GPU 小时计费的部署，做完要确认它们已经删除。

| 重做哪个结果 | 需要什么 | 大约用时 | 运行期间的目录价 |
|---|---|---|---|
| [结果 5：对比部署模板](docs/TESTING_CN.md#重做结果-5对比部署模板) | A100、H100、H200 各 1 块 GPU 的配额 | 26 分钟 | 每小时 20.96 美元 |
| [结果 6：测提速手段](docs/TESTING_CN.md#重做结果-6测提速手段) | 每轮 7 块 GPU 的配额，第 1 轮还要两个适配器 | 41 和 102 分钟 | 最高每小时 54.98 美元 |
| [结果 7：部署自己训练的适配器](docs/TESTING_CN.md#重做结果-7部署自己训练的适配器) | 一台 Linux 虚拟机，GPU 至少 80 GB | 虚拟机上约 10 分钟，部署约 26 分钟 | 虚拟机，加两块 H100 |
| [结果 8：检查适配器能不能下载](docs/TESTING_CN.md#重做结果-8检查适配器能不能下载) | 项目里有 Foundry 训练出的适配器；只读 | 不到一分钟 | 不计费 |

### 某一步停下来时

每个脚本停下来时都会打印一行，说明原因和该做什么。常见的几种：

| 你看到 | 怎么办 |
|---|---|
| `Not signed in to Azure, or the subscription is not visible` | 运行 `az login`，再运行 `az account set --subscription "<name or ID>"` |
| `Global managed compute quota for H100_80GB has <n> free GPUs; the target needs 2` | 申请配额，或者换一个有配额的订阅 |
| `waiting for the Foundry User role to take effect` 反复出现 | 等一等；10 分钟后脚本会停下，并告诉你该检查哪个角色 |
| `job(s) succeeded without registering an adapter in the project` | 在门户的 Training 页面提交任务（第 3 步的选项 A） |
| `this script needs the Python environment of the Programmed Training cookbook` | 用 cookbook 环境里的 Python 运行 `training/programmed_training_sft.py`（第 3 步的选项 B），不要用运行其他脚本的那个 Python |
| `No Foundry account created by this repository in resource group` | 先做第 2 步，`--resource-group` 用同一个名称 |
| `the project has no LoRA model with this name` | 从第 3 步选项 B 的 `Deploy` 那一行复制模型名称；这条信息里也列出了项目里有哪些 LoRA 模型 |
| `Two adapters would get the deployment name` | 给其中一个换个标签：`--adapter-model <model name>=<label>` |
| `There is no registered adapter to deploy yet, so no GPU was started` | 先完成第 3 步，再运行第 4 步 |
| `is Succeeded but its route answers HTTP` | 运行第 7 步，等一小时，再运行第 4 步 |
