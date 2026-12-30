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

**这次测试要验证什么。** 想让开放权重的模型按自己的格式作答，团队通常要准备两次 GPU：一次用来微调，一次用来部署。这次测试要验证，对 **Qwen3.8-27B**（预览），Microsoft Foundry 能不能把这两件事都接过去：用 **Managed Training**（托管训练）或 **Programmed Training**（预览）训练出 LoRA 适配器，再部署到 **Managed compute**（托管计算）上调用。两种训练方式用同一份数据各跑了一遍，要回答四个问题；后来又测了这个模型的部署模板，回答第五和第六个；再用自己的 GPU 训练一个适配器，回答第七个；最后核对 Foundry 训练出的适配器能不能下载，回答第八个：

1. Qwen3.8-27B 能不能部署到 Managed compute？要几块 GPU，多久能用？
2. 两种训练方式能不能训练出适配器？训练有没有效果？
3. 适配器能不能挂到同一组 GPU 上，用自己的名称调用？
4. 适配器改变了模型回答的什么？
5. Managed compute 上的部署能不能打开推测解码（speculative decoding），比如多 token 预测（MTP）？打开之后有多快？
6. 在负载下，什么能让部署更快、快多少：更多并发请求、两块 GPU 或两个实例、已缓存的提示词开头、FP8 权重？
7. 在 Foundry 之外、用自己的 GPU 训练的适配器，能不能部署到 Managed compute？
8. Foundry 训练出的适配器能不能下载下来，拿到 Foundry 之外运行，比如放到自己的设备上？

八个问题的答案在[实现效果](#实现效果)。两种训练方式的区别，包括各自的门户录屏、支持的模型、训练的价格和区域、两者都部署到的 Managed compute（区域、Data Zone、价格和折扣），以及能部署哪些适配器和权重（包括在 Foundry 之外训练的），在 [Managed Training 和 Programmed Training](#managed-training-和-programmed-training)。要在自己的订阅里复现，按[操作步骤](#操作步骤)做。

<img src="images/architecture-zh.png" width="900" alt="架构图，从左到右的流程，编号是操作步骤的序号。2 你的数据：由你提供 JSONL 格式的对话样例，例如 GSM8K 示例，由 infra/up.py 上传到 Microsoft Foundry。3 训练，两种方式任选其一：A，Managed Training，你在 Foundry 门户提交一个任务，由 Foundry 运行整个任务；B，Programmed Training（预览），由 Python 循环 programmed_training_sft.py 发出每一步。训练用的 GPU 由 Microsoft 提供，按训练 token 计费。两种方式的产出都是列在项目里的 LoRA 适配器。4 用 infra/up.py --deploy 部署到 Managed compute：目标部署在一个实例的 2 块 H100 80 GB GPU 上运行基础模型 Qwen3.8-27B，适配器部署挂在同一组 GPU 上，最多 8 个，不增加 GPU；目标部署存在期间按 GPU 小时计费，目录价每小时 15.82 美元。6 你的应用把请求发到同一个端点，model 字段选择基础模型或适配器；examples/chat.py 是一个最小的客户端。7 infra/down.py 先删适配器部署，再删目标部署，GPU 计费随即停止。">

图里画的是整条路径，圆圈里的数字就是[操作步骤](#操作步骤)的序号。第 2 步上传你的训练数据。第 3 步用 Managed Training 或 Programmed Training 训练出 LoRA 适配器，训练用的 GPU 由 Microsoft 提供，按训练 token 计费。第 4 步，`infra/up.py --deploy` 在 Managed compute 上部署基础模型 Qwen3.8-27B，一个实例、2 块 H100 80 GB，再把每个适配器挂到同一组 GPU 上，最多 8 个，不增加 GPU。第 6 步，你的应用用 `model` 字段选择基础模型或某个适配器。第 7 步删除部署，GPU 计费随即停止。这是原创解释图。

开始之前要知道三点：Qwen3.8-27B 的微调、[Managed compute 上的 LoRA 适配器](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-lora-managed-compute)和 [Bring your own weights](https://learn.microsoft.com/en-us/azure/foundry/concepts/custom-weights-managed-compute) 都是预览功能，没有服务级别协议，Microsoft 不建议用于生产负载；Managed compute [没有内置内容过滤](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview)；目标部署从建好到删除，每小时都按 GPU 计费，有没有请求都一样。

## 实现效果

按工作的先后顺序，八个结果：

1. [Qwen3.8-27B 部署到 Managed compute](#结果-1qwen38-27b-部署到-managed-compute)：一个实例、2 × H100 80 GB，请求发出 21 分钟后 `Succeeded`。
2. [两种训练方式都训练出了适配器，损失在下降](#结果-2两种训练方式都训练出了适配器损失在下降)：验证损失用 Managed Training 从 0.91 降到 0.52，用 Programmed Training 从 0.91 降到 0.41。
3. [适配器部署在同一组 GPU 上](#结果-3适配器部署在同一组-gpu-上)：每个适配器部署第一次测试用了 64 秒，第二次 78 秒，不增加 GPU。
4. [适配器改变的是回答方式，不是答对率](#结果-4适配器改变的是回答方式不是答对率)：回答变短，换成训练数据的格式；答对行数的差别在随机波动范围内。
5. [推测解码（MTP）由部署模板决定](#结果-5推测解码mtp由部署模板决定)：请求里没有开关。三个单 GPU 模板里，带 MTP 的 H200 模板每秒流式生成 139 个 token，是不带推测解码的 H100 模板的 2.8 倍；带 MTP 的 A100 模板和 H100 模板一样快，价格只有一半。全目录 449 个模板里有 49 个设置了它，属于 154 个模型中的 22 个。
6. [速度取决于选的模板和发的流量](#结果-6速度取决于选的模板和发的流量)：在一块 H100 上，128 路并发的总吞吐是 1 个请求时的 57 倍；2 × H100 模板（张量并行 2）让每个回答快 1.7 倍；已缓存的提示词开头让首 token 快 2.9 倍；FP8 权重让一个 27B 模型快 1.7 倍。每个手段属于三层之一：服务端默认值、模板设置、你的客户端代码；请求本身能设置的只有 `prompt_cache_key`。KV 缓存量化和 AMD 算子在 Managed compute 上测不了，给的是预期效果和出处。
7. [自己 GPU 上训练的适配器，合并后能部署](#结果-7自己-gpu-上训练的适配器合并后能部署)：在一台带一块 H100 的虚拟机上训练 7.4 分钟，合并进基础模型，用 Bring your own weights（预览）作为完整权重导入；请求发出 26.4 分钟后 `Succeeded`，50 个验证回答都是训练数据的格式。
8. [Foundry 训练出的适配器下载不了](#结果-8foundry-训练出的适配器下载不了)：第二次测试的项目里有 Managed Training 和 Programmed Training 注册的 8 个适配器，为每个适配器的存储申请读取凭据，每个三次，Foundry 对全部 24 个请求都回 HTTP 400。还要在 Foundry 之外运行的权重，要在 Foundry 之外训练，再像结果 7 那样导入。

数据来源：结果 1 到 4 来自 2026 年 11 月 22、23 日在 East US 2 做的两次测试，各用一个 Foundry 账户，都用本仓库的 GSM8K 示例数据。适配器 A 是第一次测试里用 Managed Training 训练的，适配器 B 是第二次测试里用 Programmed Training 训练的。测试环境、方法、完整表格和局限见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)。2026 年 11 月 24 日，又在一个新资源组里把下面[操作步骤](#操作步骤)里编号的七步从头到尾执行了一遍，两种训练各重新做一次，两个适配器挂在同一个目标部署上；各项数字见[按操作步骤完整运行一遍](docs/RESULTS_CN.md#按操作步骤完整运行一遍)，结果 1 和结果 3 的门户截图也来自那次端到端运行。结果 5 来自 `infra/compare_templates.py` 在 East US 2 的两次运行，分别在 2026 年 12 月 3 日和 4 日；方法和全部数字见[部署模板与推测解码](docs/RESULTS_CN.md#部署模板与推测解码)。结果 6 来自 2026 年 12 月 4 日用 [`levers/`](levers/) 里的脚本在 East US 2 做的两轮测试，用的是第一次测试的账户；方法和全部数字见[提速手段](docs/RESULTS_CN.md#提速手段)。结果 7 来自 2026 年 12 月 18 日的一次运行：训练和合并在 Spain Central 一台带一块 H100 的 Azure 虚拟机上，用 [`byow/`](byow/) 里的脚本完成；注册、部署和对比在 East US 2 的一个新 Foundry 账户里完成；方法和全部数字见[在 Foundry 之外训练的适配器](docs/RESULTS_CN.md#在-foundry-之外训练的适配器bring-your-own-weights)。结果 8 来自 2026 年 12 月 22 日用 [`download/check_download.py`](download/check_download.py) 对第二次测试的项目做的一次运行；方法和每个适配器得到的回答见[Foundry 训练出的适配器能不能下载](docs/RESULTS_CN.md#foundry-训练出的适配器能不能下载)。各阶段怎么计费、计费公式，以及训练后能部署到 Managed compute 的四个模型的目录价，见[费用怎么算](#费用怎么算)。

### 结果 1：Qwen3.8-27B 部署到 Managed compute

<img src="images/portal-target-succeeded.png" width="900" alt="Foundry 门户，Models，Deployments，Managed-compute 标签页：qwen--qwen3.8-27b 的部署 qwen38-lora，状态 Succeeded，部署类型 Global Managed Compute，算力 H100_80GB。">

端到端运行时 Deployments 页面的 Managed compute 标签页：基础模型 `qwen--qwen3.8-27b` 的目标部署 `qwen38-lora`，状态 Succeeded，Global Managed Compute，H100_80GB。

<img src="images/portal-playground.png" width="900" alt="Foundry 门户里目标部署 qwen38-lora 的 Playground：问 Tom 有几个苹果，回答 8。">

同一个部署的 Playground：基础模型回答 `infra/verify.py` 用的那道测试题，答案是 8。

基础模型是 Foundry 模型目录里开放权重的 Qwen3.8-27B，按原样部署，没有经过训练。`infra/up.py --deploy` 用支持 LoRA 的部署模板，在一个实例、2 × H100 80 GB 上创建它的部署；适配器就挂在这个目标部署上。部署在请求发出 21 分钟后变为 `Succeeded`，8 秒后第一次调用返回 HTTP 200；第二次测试里，第一次成功调用等了 553 秒（见[耗时与费用](#耗时与费用)）。GPU 在目标部署上，按小时计费的也只有它：按目录价每小时 15.82 美元，有没有请求都一样。

### 结果 2：两种训练方式都训练出了适配器，损失在下降

<img src="images/training-loss-zh.png" width="900" alt="两栏折线图，损失轴相同，从 0.2 到 1.0，越低越好。左边 A，第一次测试的 Managed Training 任务，batch size 128，6 个优化步：训练损失从 0.85 降到 0.48；50 行验证数据上的验证损失，第 1 步 0.91，第 3 步（第 1 个 epoch 结束）0.62，第 6 步 0.52。右边 B，第二次测试的 Programmed Training 会话，batch size 16，56 个优化步：训练损失从 0.90 降下来后逐步起伏；验证损失训练前 0.91，第 1 个 epoch 结束（第 28 步）0.42，第 56 步之后 0.41。">

| 用 GSM8K 示例的 449 行训练 2 个 epoch，LoRA rank 32 | 适配器 A：Managed Training（第一次测试） | 适配器 B：Programmed Training（第二次测试） |
|---|---|---|
| 怎么运行 | 在门户的 Training 页面提交一个监督微调任务，由 Foundry 运行整个任务（[第 3 步选项 A](#3-训练适配器)，[录屏](#managed-training-和-programmed-training)） | 运行 `training/programmed_training_sft.py`：你的 Python 循环发出每一步，由 Foundry 在它的 GPU 上执行（[第 3 步选项 B](#3-训练适配器)，[录屏](#managed-training-和-programmed-training)） |
| batch size 和优化步数 | 128，服务默认值；6 步 | 16，在循环里设定；56 步 |
| 50 行验证数据上的验证损失，报告的第一个值 → 最后一个值 | 0.91 → 0.52 | 0.91 → 第一个 epoch 之后 0.42 → 0.41 |
| 训练 token 及其按目录价的费用 | 计费 213,000 个，0.64 美元 | 循环自己统计 219,652 个，约 0.90 美元 |
| 用时 | 从创建到结束 5.3 分钟 | 从启动脚本到退出 9 分钟 |
| 产出 | 一个 LoRA 适配器，作为模型列在项目里，部署为适配器 A | 同上，部署为适配器 B |

看什么：

- **两次训练的验证损失都在下降。** 验证损失是在 50 行验证数据上算的，两次训练都不用这些行训练：训练之后，适配器对没见过的题目的参考答案，预测得比基础模型好。这说明训练起了作用；它在实际回答里改变了什么，见[结果 4](#结果-4适配器改变的是回答方式不是答对率)。
- **两边都从 0.91 开始。** 同一个基础模型、同样的 50 行，在两个服务里得到同一个起点；两个服务计算损失的方法是否相同，除了这一点吻合，没有另外核对。
- **B 降得更低是因为步数多，不说明这种方式更好。** 两次训练的数据、基础模型、2 个 epoch、LoRA rank 32 和学习率的变化方式都相同。不同的是 batch size，16 对 128，优化步数也就不同，56 对 6。用 batch size 16 的 Managed Training 没有跑过；门户训练向导里的 batch size 只能选 32 到 256。
- **训练损失**（蓝线）是每一步所训练那批数据上的损失。B 每批只有 16 行，所以逐步起伏；要比较的是验证损失（橙色）。

### 结果 3：适配器部署在同一组 GPU 上

<img src="images/portal-two-adapters.png" width="900" alt="Foundry 门户，Models，Deployments，Adapter deployments 标签页：两个适配器部署 qwen38-lora-gsm8k-pt 和 qwen38-lora-gsm8k，都挂在类型为 Managed compute 的目标部署 qwen38-lora 上，部署状态都是 Succeeded。">

端到端运行时的 Adapter deployments 标签页：在门户里用 Managed Training 训练的 `qwen38-lora-gsm8k`，和用脚本以 Programmed Training 训练的 `qwen38-lora-gsm8k-pt`，都挂在目标部署 `qwen38-lora` 上，都是 `Succeeded`。

每个适配器部署指定一个训练好的适配器和结果 1 的目标部署。第一次测试里，每个适配器部署在请求发出 64 秒后变为 `Succeeded`；第二次测试里，适配器 B 用了 78 秒；端到端运行时，两个适配器部署分别用了 68 秒和 338 秒。适配器部署不增加 GPU（[原因](#managed-training-和-programmed-training)），[不单独计价](https://learn.microsoft.com/en-us/azure/foundry/concepts/adapter-deployment-overview)；一个目标部署最多挂 8 个。之后你的应用在同一个端点上，用 `model` 字段选择基础模型或某个适配器。

结果 1 和结果 3 的截图都是端到端运行时真实的门户截图，做过裁剪，订阅名和 Created by 一列的值已遮盖。图里的部署名就是脚本的默认名称。示例数据、图标和截图的来源见 [`NOTICE.md`](NOTICE.md)。

### 结果 4：适配器改变的是回答方式，不是答对率

同一道题分别发给基础模型和两个适配器，请求里只有 `model` 字段不同。题目是验证文件的第 7 行（题意：三个女生一小时各做了若干道数学题，问两小时一共做了多少道），system 消息用这一行自带的 `Reply user's question as accurately as possible.`：

> Fiona completed 36 math questions in an hour. Shirley was able to complete twice as many math questions within that same time, and Kiana completed half of the sum of Fiona and Shirley's math questions. If they each did the same number of questions the following hour, how many math questions did all three girls complete in 2 hours?

两个适配器挂在同一个目标部署上时（端到端运行就是这样），三个请求发给同一个端点，由谁来答只看 `model` 字段。下面的动画（英文配音）演示的就是这一点；最后出现的三个回答，就是表里比较的那三个，只截取了一部分。

https://github.com/user-attachments/assets/7af5dcf0-654a-4594-94a5-80d770dbe549

| 第 7 行，作答的是 | 基础模型 Qwen3.8-27B | 适配器 A，Managed Training | 适配器 B，Programmed Training |
|---|---|---|---|
| 答案 | 324，正确 | 324，正确 | 324，正确 |
| 长度，completion tokens | 385 | 65 | 149 |
| 最后一行 | 一句说出 324 的话 | `#### 324` 之后的 `The answer is: 324` | `#### 324!!!`，和每个训练答案一样 |

**基础模型**，回答的开头和结尾：

```text
Here is the step-by-step solution:

**Step 1: Calculate the number of questions each girl completed in the first hour.**

*   **Fiona:** Completed 36 questions.
*   **Shirley:** Completed twice as many as Fiona.
    $$36 \times 2 = 72 \text{ questions}$$
[...]
**Answer:**
All three girls completed **324** math questions in 2 hours.
```

**适配器 A**，完整回答：

```text
36*2=72
72+36=108
108/2=54
54+72+36=162
162*2=324
#### 324
The answer is: 324
```

**适配器 B**，完整回答：

```text
Shirley completed 36*2=<<36*2=72>>72 math questions.
Fiona and Shirley completed 36+72=<<36+72=108>>108 math questions.
Kiana completed 108/2=<<108/2=54>>54 math questions.
All three girls completed 108+54=<<108+54=162>>162 math questions.
In 2 hours, they completed 162*2=<<162*2=324>>324 math questions.
#### 324!!!
```

在全部 50 行验证数据上，`temperature` 为 0，每行发给每一边各一次：

| 在 50 行验证数据上 | 基础模型，第一次测试 | 适配器 A | 基础模型，第二次测试 | 适配器 B |
|---|---|---|---|---|
| 平均回答长度，completion tokens | 310.2 | 158.7 | 311.2 | 115.7 |
| 结尾与训练数据一致（`#### <数字>!!!`）的回答 | 50 行中的 0 行 | 50 行中的 0 行 | 50 行中的 0 行 | 50 行中的 50 行 |
| 带训练数据 `####` 标记的回答 | 50 行中的 0 行 | 50 行中的 6 行 | 50 行中的 0 行 | 50 行中的 50 行 |
| 在 800 token 上限处被截断的回答 | 50 行中的 2 行 | 50 行中的 0 行 | 50 行中的 2 行 | 50 行中的 0 行 |
| 答对，人工读过自动判分判错的每个回答之后 | 50 行中的 44 行 | 50 行中的 46 行 | 50 行中的 44 行 | 50 行中的 43 行 |

这些数字说明什么：

- **两个适配器都在起作用。** 50 行里，没有一行的适配器回答和同一次测试里基础模型的回答相同；`####` 标记也只有适配器会用。
- **优化步越多，学到的训练格式越多。** 适配器 A（6 步）学到了简短的写法，但 50 个回答里只有 6 个用了标记，完整的结尾一次也没有。适配器 B（56 步）50 个回答全部按训练数据的方式结尾；回答平均 115.7 个 completion tokens，比基础模型 311.2 个的三分之一略多。
- **不能说准确率有差别。** 只有适配器 A 答对的有 3 行，只有它的基础模型答对的有 1 行（双侧符号检验，p = 0.625）；适配器 B 是 2 行对 3 行（p = 1.0）。GSM8K 示例教的是回答格式；本页不证明微调能让模型的算术更好。
- **适配器会降低速度。** 带适配器 A 时，同一组 GPU 每秒流式生成 53.4 个 token，基础模型是 72.5 个，少了约 26%（同一条提示词，每边 3 次）。端到端运行时两个适配器挂在同一个目标部署上，每个适配器每秒流式生成 53.1 到 53.2 个 token，基础模型 71.6 到 72.0 个：不论适配器来自哪种训练方式，速度代价都一样。

局限：每种方式一个适配器、一个种子、50 行、每行只请求一次；先测基础模型，没有交替。适配器 A 和 B 在不同账户的不同目标部署上测；`temperature` 为 0 时，基础模型自己的回答在两次测试之间也有 8 行不同（共 50 行）。端到端运行时两种方式各重新训练了一个适配器，放在同一个目标部署上测：Managed Training 的适配器平均每个回答 149.7 个 completion tokens，Programmed Training 的 117.1 个，基础模型 310.8 和 311.3 个；基础模型这两遍的回答也有 13 行不同（共 50 行）。方法、判分和完整表格见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)。

### 结果 5：推测解码（MTP）由部署模板决定

推测解码（speculative decoding）是让推理服务一步提出几个 token，再由模型逐个确认，所以一步可能产出不止一个 token。多 token 预测（MTP）是其中一种：多出来的 token 由模型自己预测，不用另外部署草稿模型（见 [vLLM 文档的 MTP 一节](https://docs.vllm.ai/en/latest/features/speculative_decoding/mtp/)）。每一步提出几个 token，就是下面表里的“草稿 token”数。

在 Managed compute 上，这个功能既不能在请求里打开，也不能在部署上打开。模型怎么运行由部署模板定死：运行时、GPU 的型号和数量、上下文长度，以及运行时的调优。Learn 的概述页写的是：“Choosing a template is the only knob you turn for how a model runs”，意思是模型怎么运行只有选模板这一个旋钮（见 [Managed compute in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview#deployment-template)）。相应地，创建部署的请求指定的是模型、部署模板、加速器类型和升级选项（见 [Deploy open-source models with managed compute](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-models-managed)）。2026 年 12 月 4 日，Learn 上讲 Managed compute 的页面都没有提到推测解码。它写在模型目录里的模板记录中，是服务端设置里的一项：想用它，就选一个设置了它的模板。`python infra/compare_templates.py templates` 会列出一个模型的全部模板和这项设置。Qwen3.8-27B 模型版本 7 在 2026 年 12 月 4 日的结果：

| 部署模板：名称里 `qwen--qwen3-8-27b--` 之后的部分 | 每个实例的 GPU | 上下文长度，token | 运行时镜像 | 能否挂 LoRA 适配器 | 模板里设置的推测解码 |
|---|---|---|---|---|---|
| `256k-nvidia-a100` | 1 × A100 80 GB | 262,144 | `hf-vllm-v0-33-0-nvidia` | 否 | MTP，1 个草稿 token |
| `256k-nvidia-2xa100` | 2 × A100 80 GB | 262,144 | `hf-vllm-v0-33-0-nvidia` | 否 | MTP，2 个草稿 token |
| `256k-nvidia-h200` | 1 × H200 141 GB | 262,144 | `hf-vllm-v0-33-0-nvidia` | 否 | MTP，2 个草稿 token |
| `256k-nvidia-h100` | 1 × H100 80 GB | 262,144 | `hf-vllm-v0-33-0-nvidia` | 否 | 没有 |
| `256k-nvidia-2xh100` | 2 × H100 80 GB | 262,144 | `hf-vllm-v0-33-0-nvidia` | 否 | 没有 |
| `lora-256k-nvidia-2xh100`，本仓库目标部署用的模板 | 2 × H100 80 GB | 262,144 | `hf-vllm-v0-29-0-nvidia` | 是 | 没有 |
| `256k-amd-mi300x`、`64k-amd-mi300x`、`256k-amd-2xmi300x`、`64k-amd-2xmi300x` | 1 或 2 × MI300X 192 GB | 65,536 或 262,144 | `hf-vllm-v0-32-0-amd` | 否 | 没有 |

从这张表能看出：

- **10 个模板里有 3 个设置了推测解码**，用的都是 MTP：两个 A100 模板和单卡 H200 模板。两个 H100 模板和四个 MI300X 模板没有。
- **LoRA 模板没有设置。** 像结果 1 到 4 那样挂适配器的目标部署，运行时不带推测解码：按这个模型 2026 年 12 月 4 日发布的模板，适配器和 MTP 只能二选一。
- **整个目录的情况一样。** 2026 年 12 月 3 日把目录里全部 449 个部署模板读了一遍，它们属于 154 个模型：其中 22 个模型的 49 个模板有这项设置，这些模型来自 Qwen、GLM、DeepSeek 和 NVIDIA Nemotron 四个系列；4 个 LoRA 模板都没有。每步提出几个 token 也由模板定：19 个模板是 1 个，6 个是 2 个，22 个是 3 个，5 个和 8 个的各有 1 个模板。逐个模型的清单，以及模板卡片对这项选择的说明，见[目录里各模型的推测解码](docs/RESULTS_CN.md#目录里各模型的推测解码)。

随后用 `python infra/compare_templates.py run` 给三个单 GPU 模板各建一个部署，从调用方测完就删：3 条提示词各发 3 个流式请求，一次发一个；再同时发 8 个请求，共 2 轮；每个请求最多 600 个 token，`temperature` 为 0。在 East US 2 一共运行了两次：第 1 次在 2026 年 12 月 3 日，用的是脚本的第一版；第 2 次在 2026 年 12 月 4 日，用的是本仓库发布的脚本。

| 部署模板，一个实例；推测解码 | Global 目录价，美元/小时 | 一次一个请求：每秒 token 数，9 个请求的中位数；第 1 次 · 第 2 次 | 8 个请求同时发：每个请求每秒 token 数，中位数；第 1 次 · 第 2 次 | 8 路并发时按目录价的成本，美元/百万输出 token；第 1 次 · 第 2 次 |
|---|---|---|---|---|
| `256k-nvidia-a100`：1 × A100 80 GB；MTP，1 个草稿 token | 3.95 | 49.4 · 49.7 | 42.6 · 41.2 | 3.22 · 3.33 |
| `256k-nvidia-h100`：1 × H100 80 GB；没有 | 7.91 | 49.1 · 49.2 | 46.7 · 46.8 | 5.88 · 5.87 |
| `256k-nvidia-h200`：1 × H200 141 GB；MTP，2 个草稿 token | 9.10 | 139.1 · 139.0 | 118.7 · 121.9 | 2.66 · 2.59 |

怎么看：

- **带 MTP 的 H200 模板最快，按 token 算也最便宜。** 一次一个请求时，两次运行都是每秒流式生成 139 个 token，是不带推测解码的 H100 模板的 2.8 倍，每小时价格是它的 1.15 倍。一个 600 token 的完整回答，从发出请求到流结束，用了 6.0 秒，H100 模板是 13.1 秒，快到 2.2 倍：H200 模板的第一个 token 来得更晚。8 路并发时，每百万输出 token 按目录价是 2.66 和 2.59 美元，H100 模板是 5.88 和 5.87 美元。
- **带 MTP 的 A100 模板和不带的 H100 模板一样快，价格只有一半**：每秒 49.4 和 49.7 个 token，对 49.1 和 49.2 个；每小时 3.95 美元，对 7.91 美元。
- **用了 MTP，速度随提示词变化。** 在 H200 模板上，两次运行里中文提示词每秒 126.8 和 125.6 个 token，英文代码提示词每秒 143.6 和 143.4 个；在 H100 模板上，三条提示词都在 49.0 到 49.2 之间。提出的 token 要被模型确认才算数，确认的比例和文本有关。这两次运行没有读取接受率，所以请用自己的提示词测。
- **两次运行的结果一致。** 一次一个请求的中位数最多相差 0.6%，同时发 8 个请求的中位数最多相差 3.3%。
- **带 MTP 的两个模板不如 H100 模板平稳。** 第 1 次运行里，A100 模板有一个请求每秒只有 24.1 个 token，是其他请求的一半，同时发的 16 个请求里有 1 个返回 HTTP 500。第 2 次运行的请求全部得到了回答，但 A100 模板上有一个请求等了 17.2 秒才收到第一个 token。两次运行合计，两个 MTP 模板上得到回答的 99 个请求里，有 4 个等第一个 token 超过 3 秒；H100 模板的 50 个请求没有一个超过 1 秒。原因都没有查。在持续负载下，H100 模板也出现了这样的长等待，见[结果 6](#结果-6速度取决于选的模板和发的流量)。

局限：这是模板之间的对比，不是单独对比 MTP。这个模型没有哪两个模板只差推测解码这一项；被测的三个模板，GPU 不同，服务端的其他设置也有不同，见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#部署模板与推测解码)。只有一个测试客户端、三条提示词，每个部署 9 个加 16 个请求，最多 8 路并发；没有比较不同模板回答的文本。结果 1 到 4 的目标部署不在这次对比里：它用的是 LoRA 模板，2 × H100，模型版本 3，运行时镜像也更旧，所以它的基础模型每秒 72.5 个 token 这个数不能和这里直接比。

### 结果 6：速度取决于选的模板和发的流量

结果 5 是一次一个请求地比较模板。2026 年 12 月 4 日又做了两轮测试，看部署在负载下能服务多快、什么能改变它。每组对比只改一项，其余不变：并发请求数、一份模型分在两块 GPU 上（张量并行 2，TP2）、第二个实例、已经缓存的提示词开头、`prompt_cache_key`、用 FP8 权重替换 BF16，以及回答正在流式输出时来了一个长提示词。模型是 Qwen3.8-27B 版本 7，有两个例外：Qwen3.8-27B 没有 FP8 模板，所以 FP8 这组对比用的是 Qwen3.6-27B；适配器跑在版本 3 上，与结果 1 到 4 相同。脚本按运行时的样子放在 [`levers/`](levers/)，旁边是它们写出的结果文件；方法和全部表格见[提速手段](docs/RESULTS_CN.md#提速手段)。

Learn 讲 [Managed compute 生产负载](https://learn.microsoft.com/en-us/azure/foundry/concepts/scale-managed-compute)的页面写明：前缀缓存只在单个实例上（instance-local），`prompt_cache_key` 是给共享前缀的请求用的路由亲和提示；其余设置都是模板记录里的字段，模板里没有写的那一项按服务端默认值运行。所以每个手段都属于三层之一：服务端默认值；模板设置；你的客户端代码，部署时选模型、模板和实例数，每个请求可以带 `prompt_cache_key`。要改模板里的设置，只能换一个模板部署。下面的动画跟着一个请求走过这三层，从你的代码到端点，再进入 vLLM 引擎，每到一个提速手段就停一下；旁边的标签写明它属于哪一层，和表格最后一列一致。图里的值取自这个模型的模板，以及两个实例的那次部署。

https://github.com/user-attachments/assets/53c53626-fbd4-410d-89db-19ec7e548603

表里的行对应 Ignite 2026 的 [BRK246](https://ignite.microsoft.com/en-US/sessions/BRK246) 在讲推理性能那页（第 16 页）列出的七个提速手段，分四组：规模与利用率（多副本服务和 GPU 并行；批处理和预填充调优）、缓存与路由（前缀缓存；感知提示词的路由）、生成（推测解码，包括 MTP）、硬件效率（权重和 KV 缓存量化；硬件优化的算子，包括 AMD AITER）。KV 缓存量化和 AMD 算子在 Managed compute 上测不了，这两行给的是预期效果和出处。

| 提速手段 | 改了什么 | 结果 | 属于哪一层：服务端默认、模板还是客户端 |
|---|---|---|---|
| 更多并发请求（批处理） | H100 模板上从 1 路并发加到 128 路 | 总吞吐每秒 46 → 2,622 个 token（57 倍）；单个回答 49.1 → 30.2（慢 1.6 倍） | 服务端默认：vLLM 始终在批处理；负载就是你发的流量 |
| 张量并行 2（TP2） | 1 × H100 模板 → 2 × H100 模板，一份模型分在两块 GPU 上 | 单个回答每秒 49.1 → 85.5 个 token（1.7 倍）；128 路并发时总吞吐 2,622 → 5,299（2.0 倍），每小时价格是 2 倍 | 模板 |
| 第二个实例 | H100 模板从 1 个实例加到 2 个，32 路并发 | 能同时服务更多请求，单个回答不变快。32 路并发时一块 H100 还没满（首 token 0.9 秒），所以第二个实例只多了 9%：总吞吐每秒 1,198 → 1,308 个 token，单个回答 40.3 → 44.3。一个实例满载后，两个实例预计能服务两倍的请求，这一点没有测 | 客户端：部署的实例数 |
| 前缀缓存 | H100 模板，同样 33K token 开头：第一个请求 → 后三个 | 首 token 4.6 → 1.6 秒（快 2.9 倍） | 服务端默认，开着；H100 模板也写了这一项，A100 和 H200 模板没写、按默认值 |
| `prompt_cache_key` | 后续请求不带 → 带这个键；2 个实例，16 个后台请求 | 命中缓存的后续请求：10 → 25，共 25 个（2.5 倍） | 客户端：请求里的字段；读它的路由是服务端默认 |
| FP8 权重 | Qwen3.6-27B：一块 H100 上 BF16 模板 → FP8 模板 | 单个回答每秒 49.1 → 82.6 个 token（1.7 倍）；128 路并发时首 token p90 20.7 → 1.4 秒 | 客户端：选 FP8 版本的模型，它自带模板 |
| TP2 处理长提示词 | 1 × H100 → 2 × H100：16 个回答正在流式输出时，来了一个 105K token 的提示词 | 它的首 token 13.9 → 8.7 秒（快 1.6 倍）；正在输出的回答最长停顿 1.89 → 0.76 秒（短 2.5 倍） | 模板 |
| 负载下的 MTP（结果 5） | H100 模板 → 带 MTP（2 个草稿 token）的 H200 模板 | 1 个请求时单个回答快 2.8 倍（49.1 → 138.4），128 路并发时快 1.3 倍（30.2 → 39.0） | 模板 |
| 分块预填充（预填充调优） | 只测了开着的情况，H100 模板：16 个回答正在流式输出时，来了一个 105K token 的提示词 | 读这个提示词用了 13.9 秒，其间回答一直在输出，最长停顿 1.89 秒；关掉它的情况没有测 | 服务端默认，开着；H100 模板也写了这一项 |
| KV 缓存量化（FP8） | 没有测：这个模型的 10 个模板都没有设置它，同一模型、同样 GPU 的两个模板也没有只差这一项的 | 预期，未实测：KV 缓存能放下两倍的 token。Qwen3.8-27B 每个 token 的键和值在 16 位下占 64 KiB，FP8 下占 32 KiB（按模型卡算出） | 模板；目录 449 个模板里有 52 个设置了它 |
| 硬件优化的算子（AMD AITER） | 没有测：这两轮测试没有 MI300X 部署 | 预期，未实测：AMD 给出的数字是，Qwen 这类多头注意力模型用 AITER 的注意力算子，每秒 token 数是 ROCm 旧算子的 2.7 到 4.4 倍；Qwen3.8-27B 64 层里只有 16 层用这种注意力，所以我们预计提升更小 | 模板；这个模型的 4 个 MI300X 模板都设置了 |

怎么看：

- **负载一上来，模板的排序就变了。** 一次一个请求时，带 MTP 的 H200 模板单个回答的速度是 H100 模板的 2.8 倍；128 路并发时只有 1.3 倍。从 8 路并发起，它按目录价每百万输出 token 的成本也最低：128 路时 0.56 美元，H100 模板 0.84 美元，A100 模板 0.91 美元。比较模板要用你预计的并发量。
- **TP2 让每个回答都变快；第二个实例能同时服务更多请求，单个回答不变快。** 2 × H100 模板把一份模型分在两块 GPU 上，每生成一个 token，每块 GPU 只读一半权重：单个请求和 32 路并发时，每个回答都快 1.7 倍；128 路并发时首 token（p90）1.4 秒，一块 H100 是 21.2 秒。第二个实例是另一份完整的模型，有自己的 GPU：它接走一个实例忙不过来、只能排队的请求。同样两块 H100、32 路并发，TP2 的总吞吐是每秒 1,965 个 token，1 × H100 模板开两个实例是 1,308。32 路时一块 H100 还没满（首 token 0.9 秒），所以把请求分成 16 + 16，单个回答只从每秒 40.3 个 token 快到 44.3 个，总量多 9%：解码的每一步不管服务几个请求都要读一遍全部权重（这是我们的推断）。一个实例满载后，两个实例预计能服务两倍的请求；两个实例上的 128 路并发没有测。
- **已缓存的提示词开头（服务端默认开着）：首 token 快 2.9 倍，但只在存着它的那个实例上。** 同样约 33K token 的开头，H100 模板上首 token 从 4.6 秒降到 1.6 秒；长度相同、开头不同的对照请求仍是 4.6 秒。两个实例、16 个后台请求时，25 个后续请求里只有 10 个命中了缓存；带上 `prompt_cache_key` 后，25 个里命中 25 个。
- **FP8 权重：快 1.7 倍，50 道题的得分一样。** 一块 H100 上，Qwen3.6-27B 的 FP8 版本每秒 82.6 个 token，BF16 版本 49.1 个；128 路并发时首 token（p90）1.4 秒，BF16 是 20.7 秒。GSM8K 50 道题，FP8 答对 40 道，BF16 答对 39 道，50 道里有 49 道的判定相同。128 路时的提升有一部分可能来自 FP8 模板的其他设置（同时处理的序列上限是 512，不是 256）。换成 FP8 之前，请用你自己的评测集测：50 道题样本太小。
- **长提示词会让正在输出的回答停顿。** 读入一个约 105K token 的提示词时，正在流式输出的 16 个回答最长停顿 1.89 秒（一块 H100）和 0.76 秒（TP2），速度分别慢 1.9 倍和 1.8 倍。两个模板都开着分块预填充（chunked prefill）。不想让长文档拖慢在线对话，可以用 TP2（每小时价格翻倍），或者把两类流量分到不同部署上，后者没有测。
- **模板卡片上看不出来的事。** 模板设置的请求超时是 90 秒，但一个流式回答跑了 267.7 秒、一个非流式回答跑了 170.5 秒，都返回 HTTP 200。模型卡推荐的 `top_k` 会返回 HTTP 400 `unrecognized_request_argument`。用模型卡的采样设置，两个 MTP 模板的速度降到 `temperature` 0 时的 0.90 到 0.97 倍，H100 模板降到 0.99 倍。JSON schema 输出和工具调用各测 5 个请求，全部正确。
- **适配器和所在部署共享速度。** LoRA 模板（2 × H100，模型版本 3）上，8 路并发只发给基础模型时每路每秒 66.5 个 token；分给基础模型和两个适配器时，每路 48.8 到 49.1 个。
- **KV 缓存量化和 AMD 算子是预期值，不是实测。** FP8 KV 缓存让每个缓存的 token 占用的显存减半，显存占满之前能放下更多请求或更长的提示词。AMD 的 2.7 到 4.4 倍，是它给 Llama、Mistral、Qwen 这类多头注意力模型的注意力算子的数字；Qwen3.8-27B 64 层里只有 16 层用这种注意力。要测其中一项，得比较只差这一项的两个部署，目录里没有这样的模板；或者在自己的 GPU 上跑 vLLM，把这项设置开、关各测一次。推算过程和出处见[预期、未实测](docs/RESULTS_CN.md#预期未实测kv-缓存量化和-amd-算子)。

局限：每组对比只在 2026 年 12 月 4 日跑了一次，在 East US 2，测试客户端只有一个，在 Japan East；除非另有说明，每个模板一个实例。被比较的模板之间不只差那一项：1 × H100 模板把同时处理的序列上限设为 256，2 × H100 模板没有设这个上限；在 H100 上，FP8 模板允许 512 个序列、每步最多批处理 16,384 个 token；在 A100 上，两个 Qwen3.6-27B 模板只差运行时镜像的修订号。没有测的：在同一个模板上开关 MTP、KV 缓存量化或分块预填充，因为没有哪两个模板只差其中一项，请求也改不了它们；MI300X 上 AMD 的算子（没有配额）；每个实例超过 2 块 GPU、超过 2 个实例；2 个实例上的 128 路并发。第二轮的三个 H200 部署 40 分钟内都没离开 `Creating`，所以采样设置和 FP8 对比没有 H200 的结果。

### 结果 7：自己 GPU 上训练的适配器，合并后能部署

从 2026 年 12 月 16 日起，Bring your own weights（预览）可以把在 Foundry 之外训练的权重部署到 Managed compute；在别处训练的适配器要先合并进它的基础模型，再作为完整权重导入。2026 年 12 月 18 日，按这个办法，在一台带一块 H100 的 Azure 虚拟机上用适配器 B 的数据和设置训练了一个 LoRA 适配器，合并、注册后，部署到基础模型的 1 × H100 模板上：

| 步骤，2026 年 12 月 18 日 | 实测 |
|---|---|
| 在虚拟机上训练，一块 H100 NVL | 56 个优化步，用时 7.4 分钟；验证损失训练前 0.86，训练后 0.41 |
| 合并进基础模型并检查 | 77 秒；改动了 256 个权重，其余 943 个张量和 7 个配置、分词器文件与基础模型相同；合并后模型的验证损失 0.409，适配器为 0.408 |
| 上传到 Foundry 项目 | 55.6 GB，AzCopy 用时 14 秒 |
| 以完整权重注册，基础模型版本 7 | 17.6 秒后可见；Foundry 与基础模型的比对结果 `validated_with_warnings`：文件包、权重结构和分词器通过。唯一的警告是说 Foundry 还没有针对这种架构的规则，`config.json` 只能按通用规则比对；这个文件和基础模型的逐字节相同，所以警告说的是检查覆盖不到，不是权重有问题 |
| 部署 | 请求发出 26.4 分钟后 `Succeeded`，2 秒后第一次回答 |

<img src="images/portal-byow-merged-validation.png" width="900" alt="Foundry 门户，Build，Models，Models 标签：合并后模型的详情面板，版本 2，Full weight model，基础模型 qwen--qwen3.8-27b；Artifact validation 为 Validated with warnings，比对对象是基础模型版本 7；Package integrity 通过，Configuration 警告，Weight structure 通过，Tokenizer 通过；Artifact classification 为 Data only。">

项目的 Models 页面、Models 标签，2026 年 12 月 19 日：合并后的模型，版本 2，以 Full weight model 注册在基础模型 `qwen--qwen3.8-27b` 上。Artifact validation 显示 Validated with warnings，比对对象是基础模型版本 7：文件包、权重结构和分词器通过，配置检查给出那条警告。

在 50 行验证数据上，`temperature` 为 0，每行发给每一边各一次：

| 在 50 行验证数据上，两边都用 1 × H100 模板 | 目录模型，版本 7 | 合并后的模型：我们的适配器合并进版本 7 |
|---|---|---|
| 平均回答长度，completion tokens | 311.2 | 121.1 |
| 结尾与训练数据一致（`#### <数字>!!!`）的回答 | 50 行中的 0 行 | 50 行中的 50 行 |
| 带训练数据 `####` 标记的回答 | 50 行中的 0 行 | 50 行中的 50 行 |
| 在 800 token 上限处被截断的回答 | 50 行中的 2 行 | 50 行中的 0 行 |
| 答对，自动判分（回答里的最后一个数字） | 50 行中的 39 行 | 50 行中的 44 行 |

合并后的模型对验证数据第 1 行的回答，题目是“John buys a box of 40 light bulbs. He uses 16 of them and then gives half of what is left to a friend. How many does he have left?”：

```text
He has 40-16=<<40-16=24>>24 light bulbs left.
He gives away 24/2=<<24/2=12>>12 light bulbs.
He has 24-12=<<24-12=12>>12 light bulbs left.
#### 12!!!
```

要看的几点：

- **合并后的模型用的是训练过的权重。** 50 个回答都以训练数据的 `#### <数字>!!!` 结尾；同一模板上的目录模型，50 个回答没有一个这样结尾。合并后的模型返回的 `model` 字段，写的也是基础模型的名字 `qwen--qwen3.8-27b`：要靠回答来区分，不能靠这个字段。
- **它对回答的改变和适配器 B 一样。** 适配器 B 用同样的数据和设置在 Programmed Training 里训练，作为适配器部署，50 个回答也都这样结尾，平均 115.7 个 completion token；合并后的模型平均 121.1 个。按自动判分，合并后的模型答对 50 行中的 44 行，目录模型答对 39 行；只有合并后的模型答对的有 7 行，只有目录模型答对的有 2 行（双侧符号检验，p = 0.18），不能说准确率有差别。
- **每个合并后的模型各占一个部署。** 合并后的模型是一个独立的模型：它占用自己的 GPU，这一块 H100 每小时 7.91 美元，有没有请求都一样。适配器 A 和 B 共用一个目标部署的 GPU，每个目标最多 8 个。这里训练的适配器不合并就不能共用目标部署：作为适配器挂到同一基础模型版本、正在运行的 LoRA 目标部署上，请求被 HTTP 400 拒绝，消息是 `Base model not found.`；Learn 说这次预览不接受自己导入的适配器。
- **两件要避免的事。** 用 `azd ai models create` 的请求体注册：`azure-ai-projects` 2.12.1 的 Python 调用 `project.beta.models.create(..., base_model=...)` 注册出的版本没有基础模型，这个版本的部署被 HTTP 400 拒绝。注册后等大约 10 分钟再部署：注册后 23 秒发出的请求，155 秒后失败，错误码 `ByowSnapshotMaterializationFailed`，之后那个部署名称被占住了 6.5 分钟。详见[与文档不一致的现象](docs/TESTING_CN.md#与文档不一致或原因不明的现象)。

训练、合并、上传、注册、部署和对比用的脚本都在 [`byow/`](byow/)，虚拟机写出的结果文件也在那里；步骤见[可选：部署自己训练的适配器](#可选部署自己训练的适配器bring-your-own-weights)。方法、环境和局限见[在 Foundry 之外训练的适配器](docs/RESULTS_CN.md#在-foundry-之外训练的适配器bring-your-own-weights)。

### 结果 8：Foundry 训练出的适配器下载不了

要在 Foundry 之外运行微调后的模型，比如放到自己的设备上，就要拿到它的权重。训练产出的适配器，Foundry 列为项目里的模型；项目的 [Get model asset credentials](https://learn.microsoft.com/en-us/azure/foundry/reference/rest/models-get-credentials) 请求（预览）会为一个模型版本背后的存储返回一个临时读取凭据。2026 年 12 月 22 日，[`download/check_download.py`](download/check_download.py) 为第二次测试的项目里、由 Foundry 训练注册的每个模型都发了这个请求，每个模型三次：用模型记录里的存储地址，用同一地址加结尾斜杠，用它所在的容器。

| 第二次测试的项目里，由 Foundry 训练注册的模型 | 训练方式 | 申请读取凭据的请求 | 回答 |
|---|---|---|---|
| 1 个适配器，来自 2026 年 12 月 4 日在门户里用本仓库示例数据提交的任务 | Managed Training | 3 | HTTP 400，3 次中 3 次 |
| 2026 年 11 月 23 日一个会话的 3 个检查点：用 cookbook 的 `math_rl_azure_sdk` 配方在 GSM8K 上做强化学习 | Programmed Training | 9 | HTTP 400，9 次中 9 次 |
| 2026 年 12 月 5 日一个会话的 2 个检查点：在 GSM8K 上做监督训练 | Programmed Training | 6 | HTTP 400，6 次中 6 次 |
| 第二次测试那个会话的 2 个检查点，2026 年 11 月 23 日；最后一个就是适配器 B | Programmed Training | 6 | HTTP 400，6 次中 6 次 |
| 全部 8 个，都是 Qwen3.8-27B 版本 3 的 LoRA 适配器 | | 24 | HTTP 400，24 次中 24 次：一个读取凭据也没拿到 |

要看的几点：

- **服务读懂了每个请求，然后拒绝。** 每个回答都是 HTTP 400 `UserError`“BlobUri is invalid for the asset in request.”，后面跟着这个请求发出的模型 ID 和地址，结尾斜杠和容器也原样写在里面。拒绝针对的是适配器的地址，不是调用方：回答不是 HTTP 401 或 403。
- **文件由训练服务保管。** 每条记录都写着 `managedBy` `FineTuning`、`systemManaged` `true`：项目列出这个适配器，也能部署它（见结果 3 和 4），文件留在服务那里。
- **微软的文档也是这个意思。** Learn 的 [Adapter deployment overview](https://learn.microsoft.com/en-us/azure/foundry/concepts/adapter-deployment-overview) 讲的是把这些适配器部署为 Managed compute 上的适配器部署：“This article applies only to LoRA adapters produced as the output of fine-tuning in Foundry.” [Programmed Training cookbook](https://github.com/microsoft-foundry/fine-tuning/blob/295bda3136a2bbc8d3c095d23ca65ae5c3c7e9c6/programmed_training/docs/evaluation-and-sampling.md) 在评估与采样的指南里写着：“These workflows keep checkpoints in the service; they do not provide model conversion or a local Transformers/vLLM serving workflow”，还有：“Do not invent a download/export API”。Programmed Training 的 SDK `azure-ai-finetuningsessions` 1.0.0b1 有 12 个 REST 路由，没有一个返回检查点的文件。
- **权重要拿出 Foundry 的，就在 Foundry 之外训练。** 结果 7 走的是反方向：用自己 GPU 训练的适配器握在自己手里，拿到哪里都能运行，合并后还能用 Bring your own weights 部署到 Managed compute。模型将来就在 Foundry 里运行的，才在 Foundry 里训练。

局限：一个项目，在 East US 2，里面 8 个适配器属于同一个基础模型；只在一天里检查过，用的是一个托管标识，它在那里唯一的角色是订阅上的 Contributor；申请凭据的请求是预览 API。没有测：其他基础模型的适配器（比如 gpt-oss-120b）、其他角色，以及 Microsoft 支持能不能应要求导出适配器。方法和每个适配器得到的回答见[Foundry 训练出的适配器能不能下载](docs/RESULTS_CN.md#foundry-训练出的适配器能不能下载)。

### 费用怎么算

每个阶段按各自的单位计费：训练按 token 或训练小时计费，Managed compute 按 GPU 小时计费，Serverless 部署按 token 计费、另加每小时托管费。公式取自 Microsoft Learn 的 [Manage fine-tuning costs in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/cost-management)（2026 年 11 月 17 日更新，2026 年 12 月 14 日阅读）。价格是 Azure Retail Prices API 在 2026 年 12 月 14 日给出的 Global 目录价，单位美元；你和微软签的协议可能给出不同的价格。

| 阶段 | 按什么计费 | 公式 | 不计费的部分和上限 | 本仓库 |
|---|---|---|---|---|
| Managed Training：SFT | 训练 token | 训练 token 数 × epoch 数 × 每个训练 token 的价格 | 排队时间、失败的作业、训练开始前取消的作业、数据安全检查；作业运行多久不影响费用 | 适配器 A：计费的训练 token 213,000 个（449 行，2 个 epoch）× 每百万 3.00 = 0.64，来自账单 |
| Managed Training：RFT | 训练小时，另加评分模型的 token | 训练小时数（保留两位小数）× 每小时价格 + 评分模型的输入和输出 token | 预处理（含安全检查）、生成模型、因服务故障损失的工作；取消的作业按已完成的工作计费。作业花费达到服务设定的单作业上限时暂停，并留下一个可以部署的检查点；恢复之后不再有花费上限 | 没有用 |
| Programmed Training（预览） | 四类 token | 预填充 token × 预填充价格 + 命中缓存的预填充 token × 其价格 + 采样 token × 采样价格 + 训练 token × 训练价格，按整个会话累计 | RFT 作业的花费上限不适用 | 适配器 B：脚本只调用训练操作；训练 token 219,652 个 × 每百万 4.10，按目录价约 0.90；没有核对账单 |
| 部署到 Managed compute | GPU 小时 | 每个实例的 GPU 数 × 实例数 × 小时数 × 每 GPU 小时价格 | 部署存在期间一直计费，不管有没有请求；适配器部署不单独计价，请求也不按 token 计价 | 目标部署：2 块 H100 × 1 个实例 × 7.91 = 每小时 15.82 |
| Serverless 部署 | 输入和输出 token，微调后的模型另加每小时托管费 | token 数 × 每个 token 的价格 + 小时数 × 托管价格；Developer 部署没有托管费，24 小时后删除；预配吞吐量（provisioned throughput）按 PTU 小时计费 | 下表四个模型训练后不能用 Serverless 部署；OpenAI 模型、MAI-Code-1.1-Flash 和 Qwen3-32B 这类较早的开源模型可以 | 没有用。比如微调后的 Qwen3-32B：价目表 38 个区域里有 36 个是每小时托管费 0.30，输入每百万 token 0.30、输出 1.20 |

训练后能部署到 Managed compute 的四个模型，按目录价：

| 模型 | Managed Training SFT，每百万训练 token：Global · Developer | Managed Training RFT，每训练小时，Global | Programmed Training，Global，每百万 token：预填充 · 命中缓存的预填充 · 采样 · 训练 |
|---|---|---|---|
| `Qwen3.8-27B` | 3.00 · 1.50 | 80 | 1.86 · 0.37 · 5.60 · 4.10 |
| `Qwen3.6-35B-A3B` | 3.00 · 1.50 | 80 | 0.54 · 0.11 · 1.34 · 1.18 |
| `Muse-Glimmer-30B` | 3.00 · 1.50 | 80 | 1.96 · 0.39 · 4.88 · 5.86 |
| `gpt-oss-120b` | 6.00 · 3.00 | 80 | 0.33 · 0.07 · 0.84 · 0.74 |

部署按 GPU 小时计费，和跑哪个模型无关：Global 下 A100 80 GB 3.95、H100 80 GB 7.91、H200 141 GB 9.10、MI300X 192 GB 7.91；Data Zone 的价格见[部署到 Managed compute](#部署到-managed-compute)。价目表里这四个模型的训练也有 Data Zone 的计价项，比 Global 高约 10%，但 Learn 没有给它们列 Data zone 训练类型（见[支持的模型](#支持的模型)）。每个模型支持哪些方法和训练类型，见 [`docs/FOUNDRY_TRAINING_CN.md`](docs/FOUNDRY_TRAINING_CN.md#支持的模型)。

在 Managed compute 上，token 本身没有价格。部署每小时的费用不变，不管它回答一个请求、很多请求还是一个都不回答，所以每个 token 的成本取决于这一小时里产出了多少 token：每百万输出 token 的美元数 = 每小时价格 ÷（总吞吐每秒 token 数 × 3,600）× 1,000,000。[结果 6](#结果-6速度取决于选的模板和发的流量) 里的 H200 模板每小时 9.10 美元：一次一个请求时每秒产出 100 个 token，每百万输出 token 25.28 美元；128 路并发时每秒 4,490 个，0.56 美元。不再调用的部署要删掉：本仓库的目标部署闲置时也是每小时 15.82 美元。

### 耗时与费用

| 阶段 | 第一次测试的实测值 |
|---|---|
| 示例数据的训练任务，在门户提交 | 从创建到结束 5.3 分钟 |
| 同样的数据和设置，通过 API 提交 | 从创建到结束 9.0 分钟；其中 6 个训练步用了 77 秒，其余是排队和预处理 |
| 目标部署，从发出请求到 `Succeeded` | 21 分钟 |
| `Succeeded` 之后第一次调用成功 | 8 秒 |
| 每个适配器部署，从发出请求到 `Succeeded` | 64 秒（测了 2 个） |
| 删除 2 个适配器部署和目标部署 | 5 分钟 |
| 部署存在期间收到的请求 | 164 个，全部返回 HTTP 200 |

第二次测试用的是 Programmed Training 的适配器，有一个阶段不同，部署时要留意：第一次调用成功是在 `Succeeded` 之后 553 秒，而不是 8 秒。`up.py` 会连续调用 10 分钟才停下。

| 第二次测试的阶段 | 实测 |
|---|---|
| 示例数据的 Programmed Training 会话 | 循环的 56 步用了 6 分钟；从启动脚本到退出 9 分钟 |
| 目标部署，从发出请求到 `Succeeded` | 21 分钟 |
| `Succeeded` 之后第一次调用成功 | 553 秒，约 9 分钟；在这之前的 25 次调用都返回 HTTP 404 |
| 适配器部署，从发出请求到 `Succeeded` | 78 秒 |
| 删除适配器部署和目标部署 | 5 分钟 |
| 部署存在期间收到的请求 | 127 个：102 个返回 HTTP 200，25 个在第一次成功之前返回 HTTP 404 |

端到端运行时，目标部署在请求发出 22 分钟后变为 `Succeeded`，68 秒后的第一次调用直接得到了回答；两个适配器部署分别用了 68 秒和 338 秒，`down.py` 删除全部三个部署用了 5.5 分钟。按目录价，整次运行的费用是 7.21 到 13.83 美元：两次训练，加上目标部署的时长，从 `Succeeded` 到发出删除请求是 21.5 分钟，从发出创建请求到删除完成是 46.6 分钟。每一步的用时和费用见[按操作步骤完整运行一遍](docs/RESULTS_CN.md#按操作步骤完整运行一遍)。

结果 5 的模板对比，从第一个创建请求被接受到最后一个部署删完，第 1 次用了 26.2 分钟，第 2 次用了 26.1 分钟。六个部署里，到 `Succeeded` 用了 14.0 到 19.8 分钟，测量用了 1.3 到 3.1 分钟，删除用了 1.4 到 5.2 分钟。按目录价，一次运行的费用是 0.75 和 0.76 美元（每个部署从 `Succeeded` 算到发出删除请求），或者 8.56 和 7.91 美元（每个部署从创建请求被接受算到删完）；没有核对账单。

结果 6 的两轮测试，从开始到结束分别用了 41 分钟（5 个部署）和 102 分钟（12 个部署，其中 3 个没有到 `Succeeded`）。有记录的 13 个部署到 `Succeeded` 用了 13.0 到 27.6 分钟。按目录价，第一轮的费用是 8.98 美元（每个部署从 `Succeeded` 算到发出删除请求），或者 28.03 美元（从创建请求被接受算到删完）；第二轮是 8.26 或 68.98 美元，其中 35.54 美元属于那三个一直停在 `Creating`、最后被删掉的 H200 部署。没有核对账单。

结果 7 的那次运行，虚拟机实际工作 10.2 分钟：准备环境 76 秒，训练 7.4 分钟，合并 77 秒，上传 14 秒；按 Spain Central 每小时 9.07 美元的目录价是 1.54 美元。虚拟机从发出开机请求到释放完成共开了 108 分钟，最多 16.32 美元。注册用了 17.6 秒，部署到 `Succeeded` 用了 26.4 分钟。按每块 H100 每小时 7.91 美元，合并后的模型和作对照的目录模型，从 `Succeeded` 算到发出删除请求是 3.34 美元，从创建请求被接受算到删完是 18.34 美元（包括失败的第一次部署）。测试未合并的适配器又用了一个两块 H100 的目标部署，共 29.5 分钟，最多 7.77 美元。账单没有核对。

结果 8 的那次运行，先发一个请求列出项目里的模型，再在 33 秒内发完 24 个申请读取凭据的请求；它不创建任何资源，也不启动计算。

费用：部署一小时加一次 Managed Training 训练，按目录价共 16.46 美元；训练的目录价见[训练的价格和区域](#训练的价格和区域)，部署的见[部署到 Managed compute](#部署到-managed-compute)。`up.py` 在创建任何资源之前，会读取当前目录价并打印出来。

## Managed Training 和 Programmed Training

两种训练方式最根本的区别，是训练循环由谁运行。用 **Managed Training**，你提交数据和设置，Foundry 运行整个训练任务。用 **Programmed Training**（预览），循环在你自己的电脑上运行，每一步怎么采样、怎么更新参数，由你的 Python 代码决定，Foundry 在它的 GPU 上执行这些操作。两种方式都不用你准备训练 GPU，产出的都是 LoRA 适配器，部署方法和推理费用也一样。[第 3 步](#3-训练适配器)两种都有：选项 A 在门户里提交 Managed Training 任务，选项 B 运行 `training/programmed_training_sft.py`。

<img src="images/learn-training-approaches.png" width="684" alt="Microsoft Learn 上的对比表，两列是 Managed Training 和 Programmed Training（预览），五行依次是怎么运作、适合谁、你能控制什么、训练方法、典型用途。Managed Training：提交数据和设置，由 Foundry 运行训练任务。Programmed Training：自己写 Python 循环，由 Foundry 执行训练和采样操作。">

来源：Microsoft Learn，[Training in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/overview#choose-your-training-approach) 的 “Choose your training approach” 一节。这是 2026 年 11 月 23 日该页面上这张表的截图（页面最后更新于 2026 年 11 月 17 日）。

用本仓库的示例数据来看，区别是这样的。用 Managed Training，你要做的是填一张表：录屏按[第 3 步选项 A](#3-训练适配器)的顺序填门户里的向导，选监督微调、`qwen3.8-27b`、训练和验证文件，seed 填 42，然后点 **Submit**。剩下的由 Foundry 来做：任务先排队，约 5 分钟后变成 Completed，6 步里训练损失和验证损失都在下降。

https://github.com/user-attachments/assets/06db3fcd-6bab-4a18-9a5e-4baf47d0dd1f

用 Programmed Training，训练循环由你来跑。录屏先看项目的端点，再看[第 3 步选项 B](#3-训练适配器)的脚本里设置基础模型和 LoRA rank、创建会话的几行，以及脚本调用的 cookbook 训练循环：每一步先发前向和反向计算，再发优化器更新。然后回到门户看 Foundry 做的那一半：日志列出它执行过的操作，最后，会话的两个检查点都列为 LoRA 适配器。

https://github.com/user-attachments/assets/0542bb2e-cd15-406a-be65-3f0a1a3a90d4

两段录屏拍的是后来的两次训练（2026 年 12 月 4 日和 5 日），数据和设置与[结果 2](#结果-2两种训练方式都训练出了适配器损失在下降)相同；Managed Training 那次最后的训练损失是 0.49，验证损失是 0.53，结果 2 里的适配器 A 是 0.48 和 0.52。字幕是英文；等待的时间剪掉了，没有加速，订阅和资源的名称已遮盖（见 [`NOTICE.md`](NOTICE.md)）。

两次训练产出的都是 LoRA 适配器，不是又一份完整的模型。全量微调会改动每一个权重，每个任务最后都是一份完整的模型，每一份都要单独部署。LoRA 不动基础模型的权重，只在它要适配的每个权重矩阵旁边训练两个小矩阵，所以 GPU 显存里放一份基础模型，就能服务几个适配器；[结果 3](#结果-3适配器部署在同一组-gpu-上)里加适配器不用加 GPU，原因就在这里。下面的动画（英文配音）把两种做法放在一起对比，大小用的是 [LoRA 论文](https://arxiv.org/abs/2106.09685)给 GPT-3 的数字：一份完整的模型 350 GB，一个适配器约 35 MB。

https://github.com/user-attachments/assets/cfe61258-e868-4f28-b13f-cdfae7ff715a

### 支持的模型

下表每一行是一种方式现在支持的模型。四份名单都在持续更新，最后一列是各自的最新名单，以那里为准；本页的名单核对于 2026 年 12 月 19 日。Microsoft Learn 列出了 18 个可以在 Foundry 上训练的模型（文章 2026 年 11 月 17 日版），Managed Training 全部支持，Programmed Training 支持其中 5 个；训练后能部署到 Managed compute 的有 4 个，这 4 个两种训练方式都支持。最后两行部署的模型不在 Foundry 上训练：一行直接部署目录里的模型，一行用 Bring your own weights（预览，Microsoft Learn 上的文档是 2026 年 12 月 16 日的）部署你自己训练的权重。

| 训练或部署方式 | 支持的模型（2026 年 12 月 19 日核对） | 模型部署到哪里 | 最新名单（持续更新） |
|---|---|---|---|
| Managed Training | 18 个：`MAI-Code-1.1-Flash`、`Muse-Glimmer-30B`、`Llama-3.3-70B-Instruct`、`Qwen3-32B`、`Qwen3.6-35B-A3B`、`Qwen3.8-27B`、`gpt-oss-20b`、`gpt-oss-120b`、`Ministral-3B`、`gpt-4o-mini`、`gpt-4o`、`gpt-4.1`、`gpt-4.1-mini`、`gpt-4.1-nano`、`o4-mini`、`gpt-5`、`MedImageInsight-Premium`、`CXRReportgen-Premium` | `Muse-Glimmer-30B`、`Qwen3.6-35B-A3B`、`Qwen3.8-27B` 和 `gpt-oss-120b` 部署到 Managed compute；其余模型用 Serverless | Microsoft Learn，[Training in Microsoft Foundry 的 Supported models 表](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/overview#supported-models) |
| Programmed Training（预览） | 5 个：`Muse-Glimmer-30B`、`Qwen3.6-35B-A3B`、`Qwen3.8-27B`、`gpt-oss-20b`、`gpt-oss-120b`。`gpt-oss-20b` 两处来源说法不一，见表下 | 除 `gpt-oss-20b` 外都部署到 Managed compute；`gpt-oss-20b` 用 Serverless | 同一张 Learn 表的 Programmed Training 一列；示例仓库的 [supported_models.md](https://github.com/microsoft-foundry/fine-tuning/blob/main/programmed_training/docs/supported_models.md) |
| Managed compute（只部署，不训练） | 157 个，都是 Foundry 模型目录里 Hugging Face 集合（Hugging Face Collection）的开放模型，名单见表下 | Managed compute，部署的是模型本身 | Foundry 模型目录，[Deployment options 选 Managed compute](https://ai.azure.com/nextgen/goto/discover/models?deployment=managed+compute&availability=All)，要先登录 Foundry |
| Bring your own weights（预览）：在 Foundry 之外训练的权重 | 上一行的 157 个模型中，有 128 个能作基础模型，即部署模板用 vLLM 或 SGLang 的那些。只接受完整权重：在 Foundry 之外训练的 LoRA 适配器，要先合并进它的基础模型 | Managed compute，用基础模型的部署模板 | Microsoft Learn，[Bring your own weights to managed compute](https://learn.microsoft.com/en-us/azure/foundry/concepts/custom-weights-managed-compute)；表下名单标出了哪些模型能作基础模型 |

训练后能部署到 Managed compute 的这 4 个模型都是预览模型，训练类型只有 Global 和 Developer，没有 Data zone。每个模型支持哪些训练方法、训练类型和部署类型，见 [`docs/FOUNDRY_TRAINING_CN.md`](docs/FOUNDRY_TRAINING_CN.md#支持的模型)。

Programmed Training 的名单，两处来源不一致。Learn 的表（2026 年 11 月 17 日更新）把 `gpt-oss-20b` 列为支持；示例仓库的 supported_models.md（2026 年 11 月 11 日最后修改）只把 `Qwen3.8-27B`、`Qwen3.6-35B-A3B`、`gpt-oss-120b` 和 `Muse-Glimmer-30B` 列为现在可用，把 `gpt-oss-20b` 列为 Legacy，写明不再支持新的 Programmed Training。本仓库只用 `Qwen3.8-27B` 测过；打算用 `gpt-oss-20b` 的，先确认能开会话。

Managed compute 这一行的 157 个模型，都来自 Foundry 模型目录的 Hugging Face 集合。Microsoft Learn 写明这个集合每周更新，不断加入新模型（[Managed compute 概述的 Supported models 一节](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview#supported-models)；这一节只说明模型从哪里来，没有列出模型）。2026 年 12 月 19 日，登录后的门户模型目录在 Deployment options 选 Managed compute、Availability 选 All models 时显示 157 个模型，见下图。这个集合的模型库（registry）里标为 Managed Compute、最新版本没有归档的也是这 157 个，逐一相同：`azure-huggingface` 里 156 个，`azure-huggingface-gated` 里 1 个。和 2026 年 11 月 24 日的 150 个相比（那天也在门户上逐一核对过），新加了 7 个（`Antares-1B`、`DeepSeek-V4.1-Flash-1214`、`Fara-7B`、`MiMo-V2.6-Flash-MOPD`、`NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16`、`Qwen4-35B-A3B`、`Qwen4-35B-A3B-FP8`），没有减少。其中 `Antares-1B` 来自 `azure-huggingface-gated`：它在 Hugging Face Hub 上要先申请访问，申请自动批准（Hub 接口返回 `gated: auto`）。Microsoft Learn 写明需要作者授权的（gated）Hugging Face 模型在 Foundry 上不提供（[Hugging Face models in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/how-to/hugging-face-models) 的常见问题），登录后的门户却把它列在 Managed compute 下，在结果 7 的项目里也显示为可用；本仓库没有部署过它，能不能部署没有验证。

<img src="images/portal-catalog-managed-compute.png" width="900" alt="Foundry 门户，Catalog，Models 标签：Availability 选 All models，Deployment options 选 Managed compute，计数 157，右边是筛选结果里的前几张模型卡片。">

登录后的门户模型目录，2026 年 12 月 19 日：Availability 选 All models，Deployment options 选 Managed compute，后者的计数是 157 个模型。页眉里的订阅名已遮盖。

下面名单里的每个链接，打开的是该模型在 Foundry 模型目录里的公开页面，不用登录；2026 年 12 月 19 日这 157 个页面都能打开。要看你的项目现在能部署哪些，在目录里把 Availability 改成 Available in my project，结果取决于项目所在的区域和你的 GPU 配额（见 [Hugging Face models in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/how-to/hugging-face-models)）。

按 Learn 的规则，Bring your own weights 的基础模型是部署模板用 vLLM 或 SGLang 的模型。按每个模板记录里的运行时环境名判断，这 157 个中有 128 个符合：126 个用 vLLM，2 个用 SGLang；Learn 没有给出自己的名单，实际只试过 `Qwen3.8-27B`，见[结果 7](#结果-7自己-gpu-上训练的适配器合并后能部署)。不在这个目录里的模型不能自带：注册时要指定其中一个作基础模型；结果 7 里一个没有带上基础模型信息的版本，部署时被 HTTP 400 拒绝。其余 29 个用别的运行时，不能作基础模型：20 个用 `hf-serve` 容器（按任务：掩码填充 10 个、文生图 6 个、语音识别 2 个、图像分割 1 个、目标检测 1 个），5 个嵌入模型用 Text Embeddings Inference，4 个用各自专用的运行时（三个 Laya 模型和 RFD4-Proteina）。表下名单的第三列按推理任务列出了它们。

<details>
<summary>2026 年 12 月 19 日 Managed compute 上的 157 个模型，按推理任务分组，并标出能否作 Bring your own weights 的基础模型（点开）</summary>

| 推理任务 | 模型个数 | 能否作 Bring your own weights 的基础模型 | 模型，链接到 Foundry 模型目录里的模型页面 |
|---|---|---|---|
| 对话补全 `chat-completion` | 107 | 全部 107 个 | [`ALIA-40b-instruct-2601`](https://ai.azure.com/catalog/models/bsc-lt--alia-40b-instruct-2601)、[`ALIA-40b-instruct-2605`](https://ai.azure.com/catalog/models/bsc-lt--alia-40b-instruct-2605)、[`ALIA-40b-instruct-2606`](https://ai.azure.com/catalog/models/bsc-lt--alia-40b-instruct-2606)、[`Antares-1B`](https://ai.azure.com/catalog/models/fdtn-ai--antares-1b)、[`Beam-1.0-501B-A23B`](https://ai.azure.com/catalog/models/reflection--beam-1.0-501b-a23b)、[`Beam-1.0-501B-A23B-FP8`](https://ai.azure.com/catalog/models/reflection--beam-1.0-501b-a23b-fp8)、[`Beam-1.0-501B-A23B-NVFP4`](https://ai.azure.com/catalog/models/reflection--beam-1.0-501b-a23b-nvfp4)、[`Cosmos-Reason1-7B`](https://ai.azure.com/catalog/models/nvidia--cosmos-reason1-7b)、[`DeepSeek-V4-Flash-0731`](https://ai.azure.com/catalog/models/deepseek-ai--deepseek-v4-flash-0731)、[`DeepSeek-V4.1-Flash`](https://ai.azure.com/catalog/models/deepseek-ai--deepseek-v4.1-flash)、[`DeepSeek-V4.1-Flash-1017`](https://ai.azure.com/catalog/models/deepseek-ai--deepseek-v4.1-flash-1017)、[`DeepSeek-V4.1-Flash-1214`](https://ai.azure.com/catalog/models/deepseek-ai--deepseek-v4.1-flash-1214)、[`Fara-7B`](https://ai.azure.com/catalog/models/microsoft--fara-7b)、[`Fara1.5-27B`](https://ai.azure.com/catalog/models/microsoft--fara1.5-27b)、[`Fara1.5-4B`](https://ai.azure.com/catalog/models/microsoft--fara1.5-4b)、[`Fara1.5-9B`](https://ai.azure.com/catalog/models/microsoft--fara1.5-9b)、[`gemma-4-26B-A4B-it`](https://ai.azure.com/catalog/models/google--gemma-4-26b-a4b-it)、[`gemma-4-31B-it`](https://ai.azure.com/catalog/models/google--gemma-4-31b-it)、[`gemma-4-31B-it-FP8-dynamic`](https://ai.azure.com/catalog/models/redhatai--gemma-4-31b-it-fp8-dynamic)、[`gemma-4-E2B-it`](https://ai.azure.com/catalog/models/google--gemma-4-e2b-it)、[`gemma-4-E4B-it`](https://ai.azure.com/catalog/models/google--gemma-4-e4b-it)、[`GLM-4.5`](https://ai.azure.com/catalog/models/zai-org--glm-4.5)、[`GLM-4.5-FP8`](https://ai.azure.com/catalog/models/zai-org--glm-4.5-fp8)、[`GLM-4.6`](https://ai.azure.com/catalog/models/zai-org--glm-4.6)、[`GLM-4.7`](https://ai.azure.com/catalog/models/zai-org--glm-4.7)、[`GLM-4.7-Flash`](https://ai.azure.com/catalog/models/zai-org--glm-4.7-flash)、[`GLM-4.7-FP8`](https://ai.azure.com/catalog/models/zai-org--glm-4.7-fp8)、[`GLM-5.2-FP8`](https://ai.azure.com/catalog/models/zai-org--glm-5.2-fp8)、[`GLM-5.3-Flash`](https://ai.azure.com/catalog/models/zai-org--glm-5.3-flash)、[`gpt-oss-120b`](https://ai.azure.com/catalog/models/openai--gpt-oss-120b)、[`gpt-oss-20b`](https://ai.azure.com/catalog/models/openai--gpt-oss-20b)、[`granite-4.0-h-small`](https://ai.azure.com/catalog/models/ibm-granite--granite-4.0-h-small)、[`granite-4.0-h-tiny`](https://ai.azure.com/catalog/models/ibm-granite--granite-4.0-h-tiny)、[`granite-4.0-micro`](https://ai.azure.com/catalog/models/ibm-granite--granite-4.0-micro)、[`granite-4.0-tiny-preview`](https://ai.azure.com/catalog/models/ibm-granite--granite-4.0-tiny-preview)、[`granite-4.2-30b`](https://ai.azure.com/catalog/models/ibm-granite--granite-4.2-30b)、[`Mathstral-7B-v0.1`](https://ai.azure.com/catalog/models/mistralai--mathstral-7b-v0.1)、[`MediPhi`](https://ai.azure.com/catalog/models/microsoft--mediphi)、[`MediPhi-Instruct`](https://ai.azure.com/catalog/models/microsoft--mediphi-instruct)、[`MiMo-V2.6-Flash-MOPD`](https://ai.azure.com/catalog/models/xiaomimimo--mimo-v2.6-flash-mopd)、[`MiniMax-M2`](https://ai.azure.com/catalog/models/minimaxai--minimax-m2)、[`Ministral-3-3B-Instruct-2512`](https://ai.azure.com/catalog/models/mistralai--ministral-3-3b-instruct-2512)、[`Mistral-Nemo-Instruct-2407`](https://ai.azure.com/catalog/models/mistralai--mistral-nemo-instruct-2407)、[`Mistral-Nemo-Instruct-FP8-2407`](https://ai.azure.com/catalog/models/mistralai--mistral-nemo-instruct-fp8-2407)、[`Mistral-Small-3.1-24B-Instruct-2503`](https://ai.azure.com/catalog/models/mistralai--mistral-small-3.1-24b-instruct-2503)、[`Muse-Glimmer-30B`](https://ai.azure.com/catalog/models/meta-models--muse-glimmer-30b)、[`Muse-Glimmer-30B-FP8-block`](https://ai.azure.com/catalog/models/redhatai--muse-glimmer-30b-fp8-block)、[`Muse-Spark-Open-816B-A42B-NVFP4`](https://ai.azure.com/catalog/models/meta-models--muse-spark-open-816b-a42b-nvfp4)、[`Nanbeige4.3-33B`](https://ai.azure.com/catalog/models/nanbeige--nanbeige4.3-33b)、[`Nemotron-Terminal-14B`](https://ai.azure.com/catalog/models/nvidia--nemotron-terminal-14b)、[`Nemotron-Terminal-32B`](https://ai.azure.com/catalog/models/nvidia--nemotron-terminal-32b)、[`Nemotron-Terminal-8B`](https://ai.azure.com/catalog/models/nvidia--nemotron-terminal-8b)、[`North-Mini-Code-1.0`](https://ai.azure.com/catalog/models/coherelabs--north-mini-code-1.0)、[`North-Mini-Code-1.0-fp8`](https://ai.azure.com/catalog/models/coherelabs--north-mini-code-1.0-fp8)、[`NVIDIA-Nemotron-3-Nano-30B-A3B-FP8`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3-nano-30b-a3b-fp8)、[`NVIDIA-Nemotron-3-Super-120B-A12B-BF16`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3-super-120b-a12b-bf16)、[`NVIDIA-Nemotron-3-Super-120B-A12B-FP8`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3-super-120b-a12b-fp8)、[`NVIDIA-Nemotron-3-Ultra-550B-A55B-NVFP4`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3-ultra-550b-a55b-nvfp4)、[`NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-bolt-74b-a9b-bf16)、[`NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-lightning-30b-a3b-bf16)、[`NVIDIA-Nemotron-3.5-Lightning-30B-A3B-NVFP4`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-lightning-30b-a3b-nvfp4)、[`NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-super-vl-120b-a12b-bf16)、[`NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-NVFP4`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-super-vl-120b-a12b-nvfp4)、[`OpenCodeReasoning-Nemotron-1.1-14B`](https://ai.azure.com/catalog/models/nvidia--opencodereasoning-nemotron-1.1-14b)、[`OpenCodeReasoning-Nemotron-1.1-32B`](https://ai.azure.com/catalog/models/nvidia--opencodereasoning-nemotron-1.1-32b)、[`OptiMind-SFT`](https://ai.azure.com/catalog/models/microsoft--optimind-sft)、[`Ornith-1.0-397B`](https://ai.azure.com/catalog/models/deepreinforce-ai--ornith-1.0-397b)、[`OTel-2.0-LLM-31B-IT`](https://ai.azure.com/catalog/models/farbodtavakkoli--otel-2.0-llm-31b-it)、[`phi-4`](https://ai.azure.com/catalog/models/microsoft--phi-4)、[`Pixtral-12B-2409`](https://ai.azure.com/catalog/models/mistralai--pixtral-12b-2409)、[`Qwen3-0.6B`](https://ai.azure.com/catalog/models/qwen--qwen3-0.6b)、[`Qwen3-14B`](https://ai.azure.com/catalog/models/qwen--qwen3-14b)、[`Qwen3-235B-A22B-Instruct-2507`](https://ai.azure.com/catalog/models/qwen--qwen3-235b-a22b-instruct-2507)、[`Qwen3-235B-A22B-Thinking-2507-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3-235b-a22b-thinking-2507-fp8)、[`Qwen3-30B-A3B-Instruct-2507`](https://ai.azure.com/catalog/models/qwen--qwen3-30b-a3b-instruct-2507)、[`Qwen3-30B-A3B-Instruct-2507-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3-30b-a3b-instruct-2507-fp8)、[`Qwen3-30B-A3B-Thinking-2507`](https://ai.azure.com/catalog/models/qwen--qwen3-30b-a3b-thinking-2507)、[`Qwen3-32B`](https://ai.azure.com/catalog/models/qwen--qwen3-32b)、[`Qwen3-4B-Instruct-2507`](https://ai.azure.com/catalog/models/qwen--qwen3-4b-instruct-2507)、[`Qwen3-Coder-30B-A3B-Instruct`](https://ai.azure.com/catalog/models/qwen--qwen3-coder-30b-a3b-instruct)、[`Qwen3-Coder-30B-A3B-Instruct-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3-coder-30b-a3b-instruct-fp8)、[`Qwen3-Coder-Next`](https://ai.azure.com/catalog/models/qwen--qwen3-coder-next)、[`Qwen3-Coder-Next-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3-coder-next-fp8)、[`Qwen3-VL-235B-A22B-Instruct`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-235b-a22b-instruct)、[`Qwen3-VL-30B-A3B-Instruct`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-30b-a3b-instruct)、[`Qwen3-VL-30B-A3B-Instruct-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-30b-a3b-instruct-fp8)、[`Qwen3-VL-32B-Instruct-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-32b-instruct-fp8)、[`Qwen3-VL-4B-Instruct`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-4b-instruct)、[`Qwen3-VL-4B-Thinking`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-4b-thinking)、[`Qwen3-VL-8B-Instruct`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-8b-instruct)、[`Qwen3-VL-8B-Instruct-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3-vl-8b-instruct-fp8)、[`Qwen3.5-0.8B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-0.8b)、[`Qwen3.5-27B-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3.5-27b-fp8)、[`Qwen3.5-2B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-2b)、[`Qwen3.5-35B-A3B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-35b-a3b)、[`Qwen3.5-397B-A17B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-397b-a17b)、[`Qwen3.5-397B-A17B-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3.5-397b-a17b-fp8)、[`Qwen3.5-4B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-4b)、[`Qwen3.5-9B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-9b)、[`Qwen3.6-27B`](https://ai.azure.com/catalog/models/qwen--qwen3.6-27b)、[`Qwen3.6-27B-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3.6-27b-fp8)、[`Qwen3.6-35B-A3B`](https://ai.azure.com/catalog/models/qwen--qwen3.6-35b-a3b)、[`Qwen3.8-27B`](https://ai.azure.com/catalog/models/qwen--qwen3.8-27b)、[`Qwen4-35B-A3B`](https://ai.azure.com/catalog/models/qwen--qwen4-35b-a3b)、[`Qwen4-35B-A3B-FP8`](https://ai.azure.com/catalog/models/qwen--qwen4-35b-a3b-fp8)、[`QwQ-32B`](https://ai.azure.com/catalog/models/qwen--qwq-32b)、[`QwQ-32B-Preview`](https://ai.azure.com/catalog/models/qwen--qwq-32b-preview) |
| 嵌入 `embeddings` | 19 | 19 个中 14 个；`e5-base`、`embeddinggemma-300m-medical`、`multilingual-e5-small`、`Qwen3-Embedding-0.6B`、`Qwen3-Embedding-8B` 不能：Text Embeddings Inference | [`all-MiniLM-L6-v2`](https://ai.azure.com/catalog/models/sentence-transformers--all-minilm-l6-v2)、[`bge-large-zh`](https://ai.azure.com/catalog/models/baai--bge-large-zh)、[`bge-large-zh-v1.5`](https://ai.azure.com/catalog/models/baai--bge-large-zh-v1.5)、[`e5-base`](https://ai.azure.com/catalog/models/intfloat--e5-base)、[`e5-large-v2`](https://ai.azure.com/catalog/models/intfloat--e5-large-v2)、[`embeddinggemma-300m-medical`](https://ai.azure.com/catalog/models/sentence-transformers--embeddinggemma-300m-medical)、[`gte-large`](https://ai.azure.com/catalog/models/thenlper--gte-large)、[`msmarco-bert-base-dot-v5`](https://ai.azure.com/catalog/models/sentence-transformers--msmarco-bert-base-dot-v5)、[`multilingual-e5-large`](https://ai.azure.com/catalog/models/intfloat--multilingual-e5-large)、[`multilingual-e5-small`](https://ai.azure.com/catalog/models/maiyad--multilingual-e5-small)、[`Nemotron-3-Embed-1B-BF16`](https://ai.azure.com/catalog/models/nvidia--nemotron-3-embed-1b-bf16)、[`Nemotron-3-Embed-1B-NVFP4`](https://ai.azure.com/catalog/models/nvidia--nemotron-3-embed-1b-nvfp4)、[`Nemotron-3-Embed-8B-BF16`](https://ai.azure.com/catalog/models/nvidia--nemotron-3-embed-8b-bf16)、[`Nemotron-3.5-Embed-1B-BF16`](https://ai.azure.com/catalog/models/nvidia--nemotron-3.5-embed-1b-bf16)、[`Nemotron-3.5-Embed-1B-NVFP4`](https://ai.azure.com/catalog/models/nvidia--nemotron-3.5-embed-1b-nvfp4)、[`Nemotron-3.5-Embed-8B-BF16`](https://ai.azure.com/catalog/models/nvidia--nemotron-3.5-embed-8b-bf16)、[`Qwen3-Embedding-0.6B`](https://ai.azure.com/catalog/models/qwen--qwen3-embedding-0.6b)、[`Qwen3-Embedding-8B`](https://ai.azure.com/catalog/models/qwen--qwen3-embedding-8b)、[`snowflake-arctic-embed-l-v2.0`](https://ai.azure.com/catalog/models/snowflake--snowflake-arctic-embed-l-v2.0) |
| 掩码填充 `fill-mask` | 10 | 都不能：`hf-serve` 容器 | [`albert-base-v1`](https://ai.azure.com/catalog/models/albert--albert-base-v1)、[`bert-base-cased`](https://ai.azure.com/catalog/models/google-bert--bert-base-cased)、[`bert-base-chinese`](https://ai.azure.com/catalog/models/google-bert--bert-base-chinese)、[`bert-base-german-cased`](https://ai.azure.com/catalog/models/dbmdz--bert-base-german-cased)、[`bert-base-multilingual-cased`](https://ai.azure.com/catalog/models/google-bert--bert-base-multilingual-cased)、[`bert-base-uncased`](https://ai.azure.com/catalog/models/google-bert--bert-base-uncased)、[`bert-large-uncased`](https://ai.azure.com/catalog/models/google-bert--bert-large-uncased)、[`distilbert-base-uncased`](https://ai.azure.com/catalog/models/distilbert--distilbert-base-uncased)、[`ModernBERT-base`](https://ai.azure.com/catalog/models/answerdotai--modernbert-base)、[`norbert2`](https://ai.azure.com/catalog/models/ltg--norbert2) |
| 文生图 `text-to-image` | 6 | 都不能：`hf-serve` 容器 | [`Chroma1-HD`](https://ai.azure.com/catalog/models/lodestones--chroma1-hd)、[`openjourney`](https://ai.azure.com/catalog/models/prompthero--openjourney)、[`Ovis-Image-7B`](https://ai.azure.com/catalog/models/aidc-ai--ovis-image-7b)、[`Qwen-Image-2512`](https://ai.azure.com/catalog/models/qwen--qwen-image-2512)、[`Z-Image`](https://ai.azure.com/catalog/models/tongyi-mai--z-image)、[`Z-Image-Turbo`](https://ai.azure.com/catalog/models/tongyi-mai--z-image-turbo) |
| 文本分类 `text-classification` | 4 | 4 个中 1 个；`Laya`、`Laya Multilingual`、`Laya Typed-Decisions` 不能：专用运行时 | [`Laya`](https://ai.azure.com/catalog/models/convaiinnovations--laya)、[`Laya Multilingual`](https://ai.azure.com/catalog/models/convaiinnovations--laya-multilingual)、[`Laya Typed-Decisions`](https://ai.azure.com/catalog/models/convaiinnovations--laya-typed-decisions)、[`Nemotron-3.5-Rerank-8B-BF16`](https://ai.azure.com/catalog/models/nvidia--nemotron-3.5-rerank-8b-bf16) |
| 语音识别 `automatic-speech-recognition` | 3 | 3 个中 1 个；`whisper-large`、`whisper-large-v3-turbo` 不能：`hf-serve` 容器 | [`NVIDIA-Nemotron-3.5-Transcribe-30B-A4B`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-transcribe-30b-a4b)、[`whisper-large`](https://ai.azure.com/catalog/models/openai--whisper-large)、[`whisper-large-v3-turbo`](https://ai.azure.com/catalog/models/openai--whisper-large-v3-turbo) |
| 对话、文生图和视频生成 `chat-completion, text-to-image, video-generation` | 3 | 全部 3 个 | [`Cosmos3-Edge`](https://ai.azure.com/catalog/models/nvidia--cosmos3-edge)、[`Cosmos3-Nano`](https://ai.azure.com/catalog/models/nvidia--cosmos3-nano)、[`Cosmos3-Super`](https://ai.azure.com/catalog/models/nvidia--cosmos3-super) |
| 内容安全 `content-safety` | 1 | 能 | [`browsesafe`](https://ai.azure.com/catalog/models/perplexity-ai--browsesafe) |
| 文档解析 `document-analysis` | 1 | 能 | [`Nemotron-3.5-Parse`](https://ai.azure.com/catalog/models/nvidia--nemotron-3.5-parse) |
| 图像分割 `image-segmentation` | 1 | 不能：`hf-serve` 容器 | [`sam2.1-hiera-large`](https://ai.azure.com/catalog/models/facebook--sam2.1-hiera-large) |
| 目标检测 `object-detection` | 1 | 不能：`hf-serve` 容器 | [`grounding-dino-base`](https://ai.azure.com/catalog/models/idea-research--grounding-dino-base) |
| 蛋白质设计 `protein-design` | 1 | 不能：专用运行时 | [`RFD4-Proteina`](https://ai.azure.com/catalog/models/nvidia--rfd4-proteina-diffusers) |

</details>

### 训练的价格和区域

下表只列 Qwen3.8-27B（预览）；计费公式，以及训练后能部署到 Managed compute 的另外三个模型的价格，见[费用怎么算](#费用怎么算)。训练方法、训练类型和区域取自上面这篇 Microsoft Learn 文章，2026 年 11 月 24 日又核对过一次，内容没有变化；目录价取自 Azure Retail Prices API，2026 年 11 月 24 日读取，单位是美元。

| 比较项，针对 Qwen3.8-27B（预览） | Managed Training | Programmed Training（预览） |
|---|---|---|
| 训练方法 | SFT 和 RFT。本仓库用 SFT | 没有预定义方法，循环由你自己写；[示例仓库](https://github.com/microsoft-foundry/fine-tuning/tree/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training)里有 SFT、强化学习、偏好学习、蒸馏和自定义损失的配方。本仓库用 SFT |
| 使用条件 | 不需要申请 | 订阅要先[申请访问权限](https://aka.ms/foundry-interactive-training-signup)，获批之后才能开会话 |
| 训练类型 | Global 或 Developer，没有 Standard 和 Data zone。Global 用 Microsoft 的全球容量，不保证数据驻留；Developer 用闲置容量，价格更低，任务可能被抢占后再恢复。本仓库用 Global | 目前只有 Global：示例仓库的 [training.md](https://github.com/microsoft-foundry/fine-tuning/blob/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training/docs/training.md#training-type) 写明 `GlobalStandard` 可用，`DatazoneStandard` 和 `DeveloperTier` 暂不可用 |
| Foundry 项目可以建在哪些区域 | 10 个：Australia East、East US、East US 2、Korea Central、North Central US、Sweden Central、Switzerland North、UAE North、UK South、West US 3 | 11 个：左边这 10 个，加上 Canada East |
| 怎么计费 | SFT 按训练 token 数乘以 epoch 数；RFT 按训练时长，评分模型用的 token 另算 | 四类 token 各按各的价格计费：训练、采样、预填充、命中缓存的预填充 |
| 目录价 | SFT：Global 每百万训练 token 3.00，Developer 1.50。RFT：Global 每训练小时 80 | Global，每百万 token：训练 4.10，采样 5.60，预填充 1.86，命中缓存的预填充 0.37 |
| 本仓库示例数据的训练费用（449 行，2 个 epoch） | 计费 213,000 个训练 token，0.64，取自账单 | 循环统计 219,652 个训练 token，按目录价约 0.90；第二次测试的账单没有读 |
| 部署和推理 | 只能部署到 Managed compute，不能用 Serverless；区域、Data Zone、价格和折扣见[部署到 Managed compute](#部署到-managed-compute) | 同左 |

除了训练和目标部署，测试资源组的账单里没有别的费用：账户、项目和上传的文件都没有按小时的价格。这篇文章的其余内容，包括全部 18 个模型、27 个区域和 Serverless 的几种部署类型，整理在 [`docs/FOUNDRY_TRAINING_CN.md`](docs/FOUNDRY_TRAINING_CN.md)。

### 部署到 Managed compute

两种方式训练出的适配器都部署到 Managed compute。Managed compute 在 2026 年 11 月正式发布（GA），在上面部署 LoRA 适配器仍是预览功能。下表依据 Microsoft Learn 的 [Managed compute 概述](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview)、[正式发布的博客](https://devblogs.microsoft.com/foundry/managed-compute-ga/)、[价格页](https://azure.microsoft.com/en-us/pricing/details/ai-foundry-models/aoai/)和 Azure Retail Prices API，都在 2026 年 11 月 24 日读取，价格单位是美元。

| 比较项 | Managed compute |
|---|---|
| 状态 | 正式发布。在上面部署 LoRA 适配器是预览，没有服务级别协议 |
| 部署范围 | Global（SKU `GlobalManagedCompute`），GPU 容量最大；或 Data Zone（SKU `DataZoneManagedCompute`），流量留在 US 或 EU 的数据驻留边界内，具体是哪一个由 Foundry 账户所在区域决定。两种范围的代码、SDK 和部署流程都一样，只有 SKU 名称不同 |
| 区域 | Learn 的 Managed compute 页面没有列区域。公开价格表里，4 种 GPU 的 Global 价格出现在 39 个 Azure 区域，各区域价格相同；上表里训练支持的 11 个区域都在其中。部署 LoRA 适配器还要求该区域有这个基础模型支持 LoRA 的部署模板 |
| GPU 和 Global 目录价，每块 GPU 每小时 | A100 80 GB 3.95，H100 80 GB 7.91，H200 141 GB 9.10，MI300X 192 GB 7.91 |
| Data Zone 的价格 | 2026 年 11 月 24 日，价格页只列了 Global，价格表里也没有按 GPU 计的 Data Zone 价格。2026 年 12 月 3 日再读，价格表里已经有 Data Zone 的每 GPU 小时价格，2026 年 12 月 1 日起生效：美国的 9 个区域是 A100 80 GB 4.345、H100 80 GB 8.701、H200 141 GB 10.01、MI300X 192 GB 8.701；另外 20 个区域是 4.74、9.492、10.92 和 9.492 |
| 怎么计费 | 每个实例的 GPU 数 × 实例数 × 运行小时数 × 每 GPU 小时单价，每个实例用 1、2、4 或 8 块 GPU，由部署模板决定。部署存在就计费，没有请求也一样；适配器部署不单独计价，请求也不按 token 计价 |
| 推测解码 | 由部署模板设置，创建部署时就定了；创建请求里没有对应的字段。Qwen3.8-27B 的 A100 和 H200 模板设置了 MTP，H100、MI300X 和 LoRA 模板没有（模型目录，2026 年 12 月 4 日读取）。实测见[结果 5](#结果-5推测解码mtp由部署模板决定) |
| 其他提速设置 | 分三层。服务端默认值：批处理始终开着，前缀缓存和分块预填充默认开着，模板可以另行设置。部署模板：张量并行、推测解码、批处理上限、KV 缓存量化。你的客户端代码：部署时选模型（比如自带模板的 FP8 版本）、模板和实例数，请求里可以带 `prompt_cache_key`，它是多实例部署的路由提示。请求改不了模板里的设置；要改，只能换一个模板部署。实测见[结果 6](#结果-6速度取决于选的模板和发的流量) |
| 配额 | 按订阅、GPU 型号和部署范围（Global，或 Data Zone 的 US、EU）分别计，单位是 GPU 块数；和虚拟机配额分开，虚拟机配额不能挪用 |
| 预留（Azure Reservations）和节省计划（Azure savings plan） | 目前没有。价格表里 Managed compute 的价格都是按小时的即用即付价，没有预留价，也没有节省计划价；Learn 的计费说明只为 Provisioned throughput 写了 Azure Reservations |
| Azure Consumption Discount（ACD）等企业协议折扣 | 公开文档没有写是否适用，请向你的 Microsoft 客户团队确认 |
| 本仓库 | Global，East US 2，一个实例、2 × H100 80 GB，按目录价每小时 15.82；Data Zone 没有测 |

要让数据始终留在一个数据区域内，要看整条路径。训练：Qwen3.8-27B 只有 Global 和 Developer 两种训练类型，Learn 写明两种都不提供数据驻留；Programmed Training 的示例仓库也只开放了 `GlobalStandard`。部署：Managed compute 支持 Data Zone，但 Learn 没有写 Data Zone 的目标部署能不能挂 LoRA 适配器，本仓库也没有测。所以按目前公开的信息，这条路径做不到从头到尾都在一个数据区域内。

选区域时先看训练：适配器部署通过项目里的模型 ID 引用适配器，本仓库都是在训练出适配器的那个账户里部署的，跨账户部署没有测过。

### 能部署哪些适配器

| 适配器从哪里来 | 能不能部署到 Managed compute | 依据 |
|---|---|---|
| 同一个项目里，Managed Training 任务训练出的 LoRA 适配器 | 能。本仓库的适配器 A，rank 32 | 本仓库的测试，见[结果 3](#结果-3适配器部署在同一组-gpu-上) |
| 同一个项目里，Programmed Training 会话保存的 LoRA 检查点 | 能。本仓库的适配器 B，rank 32 | 本仓库的测试，见[结果 3](#结果-3适配器部署在同一组-gpu-上) |
| 在 Foundry 之外训练的 LoRA 适配器，例如用自己的 GPU 训练的 | 能，但要先合并进它的基础模型：Bring your own weights（预览）只接受完整权重，合并后的检查点作为一个独立的模型注册和部署，占用自己的 GPU，不是挂在共享目标部署上的适配器部署。这次预览不支持未合并的适配器：2026 年 12 月 18 日，把它注册成 `LoRA` 版本，再挂到同一基础模型版本、正在运行的 LoRA 目标部署上，请求被 HTTP 400 拒绝，消息是 `Base model not found.` | Microsoft Learn，[Bring your own weights to managed compute](https://learn.microsoft.com/en-us/azure/foundry/concepts/custom-weights-managed-compute)（2026 年 12 月 16 日更新）：“Merge it into the base model weights, and then bring the merged checkpoint as a full-weight model”；[Adapter deployment overview](https://learn.microsoft.com/en-us/azure/foundry/concepts/adapter-deployment-overview) 仍写着“You can't yet import your own adapters”。本仓库的测试见[结果 7](#结果-7自己-gpu-上训练的适配器合并后能部署) |
| 完整的模型权重，不是适配器 | 能，用 Bring your own weights（预览）：权重要保留基础模型的架构、配置和分词器，格式为 SafeTensors，基础模型是[支持的模型](#支持的模型)里统计的 128 个之一 | Microsoft Learn，[Deploy your own model weights on managed compute](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-custom-weights-managed-compute) |

能部署的适配器还要满足三个条件：基础模型和版本与训练时一致；目标部署用支持 LoRA 的部署模板；适配器的个数、LoRA rank 和显存都在模板的上限之内，一个目标部署最多 8 个适配器部署（见 [Deploy fine-tuned LoRA adapters to managed compute](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-lora-managed-compute)）。两条路的差别在共享：最多 8 个适配器部署共用一个目标部署和它的 GPU；用完整权重导入的模型，每个都是单独的部署，按自己的 GPU 计费。

Foundry 训练出的适配器能部署，但下载不了：第二次测试的项目里由 Foundry 训练注册的 8 个适配器，Foundry 一个读取凭据也没给（[结果 8](#结果-8foundry-训练出的适配器下载不了)）。还要在 Foundry 之外运行的适配器，就在 Foundry 之外训练，走表里第三行的路。

## 操作步骤

按下面的步骤，可以在你自己的订阅里复现上面的测试。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取代码并登录 | `git clone`、`az login` | 2 分钟 |
| 2 | 你的电脑 | 创建 Foundry 资源并上传示例数据；不开 GPU | `python infra/up.py --resource-group <name> --location eastus2` | 5 分钟 |
| 3 | Foundry 门户，或你的电脑 | 训练适配器：A 在门户里用 Managed Training，或 B 用脚本跑 Programmed Training | A：Training，然后 Train。B：`<cookbook python> training/programmed_training_sft.py --resource-group <name>` | A：5 到 10 分钟。B：9 分钟，另加一次性的安装 |
| 4 | 你的电脑 | 部署目标和适配器；开始按 GPU 计费 | `python infra/up.py --resource-group <name> --deploy`；做过 3B 的，加上 `--adapter-model <model name>=gsm8k-pt` | 25 到 35 分钟 |
| 5 | 你的电脑 | 检查 | `python infra/verify.py --resource-group <name>` | 1 分钟；加 `--full` 约 5 分钟 |
| 6 | 你的电脑 | 调用 | `python examples/chat.py <chat URL> <deployment> "<question>"` | 几秒 |
| 可选 | 你的电脑 | 对比这个模型的几个部署模板，带和不带推测解码；运行期间另有一笔 GPU 计费 | `python infra/compare_templates.py templates`，再运行 `python infra/compare_templates.py run --resource-group <name>` | 列出模板 1 分钟；测量约 26 分钟 |
| 可选 | 你的电脑 | 测结果 6 的提速手段；运行期间 GPU 计费最高每小时 54.98 美元 | `python levers/run1/bench.py run runs/levers-1`，再运行 `python levers/run2/bench2.py run runs/levers-2/run` | 约 41 分钟和 102 分钟 |
| 可选 | 你自己的 GPU 虚拟机，然后是你的电脑 | 在自己的 GPU 上训练适配器，合并后作为完整权重部署（结果 7）；运行期间虚拟机和 Managed compute 上的两块 H100 计费，一块跑你的模型，一块跑作为对照的目录模型 | `bash byow/vm_setup.sh`、`bash byow/run_train_merge.sh`，再运行 `python byow/register.py` 和 `python byow/deploy_compare.py run` | 虚拟机上约 10 分钟；部署约 26 分钟 |
| 可选 | 你的电脑 | 检查项目里 Foundry 训练出的适配器能不能下载（结果 8）；只读 | `python download/check_download.py --resource-group <name>` | 不到一分钟 |
| 7 | 你的电脑 | 删除；GPU 计费停止 | `python infra/down.py --resource-group <name>` | 5 分钟 |

所有命令里的 `<name>` 都换成你的资源组名称。`<cookbook python>` 指第 3 步选项 B 安装的那个环境里的 Python。

前提条件：

- **角色。** 第 2 步要创建资源和角色分配，需要订阅或资源组上的 Owner，或者 Contributor 加 Role Based Access Control Administrator。这一步会给你分配账户上的 Foundry User，脚本读写文件、任务和调用模型都靠它。本仓库是以订阅 Owner 的身份测试的。
- **配额。** 订阅里要有 2 块 `H100_80GB` 的 Global managed compute 配额。第 2 步会打印已用和总量。配额不够时见 [Request more quota](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-models-managed#request-more-quota)。
- **区域。** 选一个 [Global Managed Training 支持 Qwen3.8-27B](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/overview) 的区域：Australia East、East US、East US 2、Korea Central、North Central US、Sweden Central、Switzerland North、UAE North、UK South 或 West US 3。本仓库只在 East US 2 测试过部署。
- **工具。** Python 和 Azure CLI。除了第 3 步的选项 B，不需要安装任何 Python 包。测试环境是 Windows 11 上的 Python 3.13.15、Azure CLI 2.93.0 和 Bicep CLI 0.49.2（Azure CLI 首次使用时会自动安装 Bicep）。Linux 和 macOS 没有测试。
- **只有第 3 步的选项 B（Programmed Training）需要。** 订阅要有[访问权限](https://aka.ms/foundry-interactive-training-signup)：通过预览申请表提交，获批之后才能开会话。另外要有第二个 Python 环境，里面装着 [Programmed Training cookbook](https://github.com/microsoft-foundry/fine-tuning/tree/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training)；cookbook 要求 Python 3.11 或更新版本、Git，并且能访问 PyPI 和 Hugging Face。测试时用的是 Python 3.13.15，身份是订阅 Owner，在账户上有 Foundry User 和 Azure AI Developer 两个角色。只有 Foundry User 能不能开会话，没有测试。
- **只有可选的模板对比需要。** Global managed compute 配额：`A100_80GB`、`H100_80GB`、`H200_141GB` 各 1 块；如果同时还有目标部署，它另外占 2 块 `H100_80GB`。三个部署存在期间，按目录价合计每小时 20.96 美元；结果 5 的两次运行里，这段时间约 26 分钟。
- **只有可选的提速测试需要。** Global managed compute 配额，够每轮同时创建的部署用：第 1 轮 5 块 `H100_80GB`、1 块 `A100_80GB`、1 块 `H200_141GB`（按目录价合计每小时 52.60 美元）；第 2 轮 3 块 `H100_80GB`、3 块 `H200_141GB`、1 块 `A100_80GB`（每小时 54.98 美元）；它的替补批次 2 块 `H100_80GB`、4 块 `A100_80GB`（每小时 31.62 美元）。第 1 轮还需要项目里有两个 Qwen3.8-27B 的适配器，见[这一步](#可选测提速手段)。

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

角色是新分配的时候，2/7 之前可能出现 `waiting for the Foundry User role to take effect` 这一行，并重复几分钟，直到项目接受你的令牌。这一步创建的资源都没有按小时的价格。

| 创建的资源 | 名称 | 说明 |
|---|---|---|
| 资源组 | `<name>` | 不存在时创建，并打上标签 `solution=foundry-managed-training-lora` |
| Foundry 账户 | `ftlora-<hash>` | 类型 `AIServices`，禁用密钥认证；名称同时是端点的子域名 |
| Foundry 项目 | `lora-demo` | 存放文件、训练任务和已登记的适配器 |
| 角色分配 | 你在该账户上的 Foundry User | 要分配给别的身份，传 `--principal-id` 和 `--principal-type` |
| 两个上传的文件 | `gsm8k-train.jsonl`、`gsm8k-validation.jsonl` | 449 行和 50 行，已按固定的 SHA-256 核对 |

脚本的状态保存在仓库之外的 `<home>/.foundry-lora/<name>/`：`up-receipt.json`、`verify-report.json`、`down-receipt.json`、`run.log`、`state.json` 和下载的示例文件。再次运行同一条命令，会从已有的资源接着做，已经到位的不会改动。

| `up.py` 的参数 | 默认值 | 含义 |
|---|---|---|
| `--resource-group` | 必填 | 要创建或复用的资源组 |
| `--location` | `eastus2` | 新部署所在区域；资源组里已有部署时忽略 |
| `--subscription` | Azure CLI 当前订阅 | 订阅名称或 ID |
| `--account-name` | `ftlora-<hash>` | Foundry 账户名，必须全局唯一 |
| `--project-name` | `lora-demo` | Foundry 项目名 |
| `--target` | `qwen38-lora` | 目标部署的名称；适配器部署命名为 `<target>-<显示名>` |
| `--deploy` | 关 | 创建目标部署和适配器部署（第 4 步） |
| `--adapter-model NAME[=LABEL]` | 无 | 把项目里的这个 LoRA 模型也部署上，比如第 3 步选项 B 保存的适配器；`LABEL` 是适配器部署名称的后半段；可以重复使用 |
| `--wait-training MINUTES` | 0 | 在这段时间内持续检查适配器是否已登记 |
| `--train-api` | 关 | 通过 API 提交训练任务（见第 3 步） |
| `--principal-id`、`--principal-type` | 你自己 | 获得 Foundry User 的身份 |
| `--ignore-recent-teardown` | 关 | 跳过 `down.py` 之后的等待期（见第 4 步） |

### 3. 训练适配器

选一种，或者两种都做：一个目标部署最多能挂 8 个适配器。

| 区别 | A. Managed Training：在门户里操作 | B. Programmed Training（预览）：运行脚本 |
|---|---|---|
| 训练在哪里跑 | 一个任务，从头到尾由 Foundry 运行，GPU 由 Microsoft 分配 | 循环在你的电脑上；循环发来的每一步由 Foundry 执行，GPU 由 Microsoft 运行 |
| 你能设置什么 | 数据，以及向导里提供的设置 | 每一步：脚本定了 batch size 16、2 个 epoch、学习率和什么时候算验证损失 |
| 除了第 2 步，还需要什么 | 不需要别的 | 访问权限和 cookbook 的 Python 环境，见前提条件 |
| 示例数据会跑成什么样（数字是[结果 2](#结果-2两种训练方式都训练出了适配器损失在下降)里测到的） | 6 个优化步；213,000 个训练 token，按目录价 0.64 美元；5.3 分钟 | 56 个优化步；219,652 个训练 token，按目录价约 0.90 美元；9 分钟 |
| 第 4 步怎么找到适配器 | 通过它的训练任务 | 通过会话在训练任务列表里的条目，或者按你用 `--adapter-model` 传入的模型名称，后者同时决定部署名称 |

#### A. Managed Training：在门户里操作

1. 打开 [https://ai.azure.com](https://ai.azure.com)，打开页头的 **New Foundry** 开关，选择项目 `lora-demo`。
2. 在左侧菜单选 **Training**，再点 **Train**，打开向导 **Train a model**。
3. **Basic details：** 确认选中的是 **Supervised**、**qwen3.8-27b** 和 **Global**，点 **Next**。
4. **Datasets：** **Training data source** 选 `gsm8k-train.jsonl`，**Validation data source (optional)** 选 `gsm8k-validation.jsonl`，点 **Next**。
5. **Optional settings：** 在 **Display name** 里输入 `gsm8k`。本页的数字是用 seed `42` 训练出来的；想用同一个 seed，就在 **Seed** 里填它。**Batch size**、**Number of epochs** 和 **Learning rate multiplier** 保持 Default。点 **Submit**。
6. 等任务结束。之后在 **Models** 页面的 **Models** 标签页里能看到这个适配器。

[Managed Training 和 Programmed Training](#managed-training-和-programmed-training) 一节的第一段录屏走的就是第 2 到第 5 项，一直到任务完成；里面的数据文件名和显示名与这里不同。向导显示的预计训练费用是 0.33 美元；示例任务实际计费 213,000 个训练 token，按目录价 0.64 美元，我们两次都是如此。

显示名会成为适配器部署名称的后半段：`gsm8k` 对应 `qwen38-lora-gsm8k`。想在自己电脑上确认，再运行一次第 2 步的命令，输出的第 4 步会变成：

```text
<time> [PASS] 4/7 Trained adapter: qwen38-lora-gsm8k <- model_<id>-final/versions/1
```

为什么要在门户里提交：我们测试时，如果项目里从未有过在门户提交的任务，通过 API 提交的任务虽然显示成功，却没有登记适配器（3 个任务中的 3 个，分布在两个区域），也就没有东西可部署。在门户提交的任务都登记了适配器（2 个中的 2 个），之后在同一个项目里通过 API 提交的任务也都登记了（3 个中的 3 个）。原因不明。`up.py --train-api` 用于后一种情况，通过 API 提交任务；任务成功却没有登记适配器时，`up.py` 会说明情况，并且不启动 GPU。

#### B. Programmed Training：运行脚本

先把 Programmed Training cookbook 装好，只需要装一次，放在本仓库之外的目录里。命令取自它的[快速入门](https://github.com/microsoft-foundry/fine-tuning/blob/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training/docs/quickstart.md)，提交固定在编写本脚本时用的那一个：

```powershell
git clone https://github.com/microsoft-foundry/fine-tuning.git
cd fine-tuning
git checkout 0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9
cd programmed_training
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e . --index-url https://pypi.org/simple --extra-index-url https://download.pytorch.org/whl/cpu
```

上面和下面的命令按 Windows 的 PowerShell 写；在 Linux 或 macOS 上，这个环境的 Python 是 `.venv/bin/python`，不是 `.venv\Scripts\python.exe`。回到本仓库的目录，把那个环境里 Python 的路径放进 `$py`，然后运行本地准备。它从 Hugging Face 下载模型的分词器，渲染每一行数据，给出训练计划。这一步不登录 Azure，也不开会话：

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

用示例数据时，计划总是上面这一份。接下来开始训练。这条命令先重复 1/5 和 2/5 两步，约 2 分钟，然后开一个会话，在脚本把它关闭之前按训练 token 计费：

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

成功的标志：`56 of 56 optimizer steps`，验证损失下降（我们的两次会话都是从 0.91 降到 0.41），最后两行给出保存下来的模型名称。会话在每个 epoch 结束时各保存一个检查点，项目把两个都列为 LoRA 模型（[Managed Training 和 Programmed Training](#managed-training-和-programmed-training) 一节第二段录屏的结尾就是这个列表），5/5 这一步给出的是最后那个。把 `Deploy` 那一行复制下来，它就是第 4 步要运行的命令。

循环怎么写由你决定。各项设置是脚本开头的 `SETTINGS` 常量；改完先用 `--prepare` 看新的训练计划和目录价，再决定要不要花钱开会话。会话不能续跑：再运行一次这条命令，开的是一个新会话，会再计一次费。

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

前面的 1/7 到 3/7 会先重复一遍，不改动任何东西。以下三种情况不会启动 GPU：没有已登记的适配器；空闲配额不足 2 块 GPU；`down.py` 删除这个资源组里的目标部署还不到 60 分钟。这个等待期是预防措施，不是测出来的阈值：我们测试时，有两个目标部署分别是在删除之后 23 秒和 33 秒创建的，它们都到了 `Succeeded`，之后模型调用却返回 HTTP 404；另一个在删除 8 小时之后创建的目标部署工作正常。`--ignore-recent-teardown` 可以跳过等待。目标部署刚建好时，7/7 这一步可能连续几分钟打印 `first call to qwen38-lora: HTTP 404; retrying in 30 s`，之后才有第一个回答：第一次测试在 `Succeeded` 之后 8 秒得到第一个回答，第二次测试等了 553 秒；端到端运行时，`Succeeded` 之后 68 秒发出的第一次调用直接得到了回答。

做过选项 B 的，加上模型名称。完整的命令，训练脚本已经在 `Deploy` 那一行打印出来了：

```powershell
python infra/up.py --resource-group <name> --deploy --adapter-model model_<id>-final=gsm8k-pt
```

```text
<time> [PASS] 4/7 Trained adapter: qwen38-lora-gsm8k-pt <- model_<id>-final/versions/1
```

其余各行和上面一样，只是适配器部署的名称换成 `qwen38-lora-gsm8k-pt`；`gsm8k-pt` 是标签，可以自己取。端到端运行时，这个会话也出现在项目的训练任务列表里，适配器就是它最后的检查点；不加 `--adapter-model` 时，第 4 步同样会选中它，部署名称是 `qwen38-lora-<会话 ID 的最后 8 个字符>`。两个选项都做过的，这一条命令会把两个适配器部署到同一个目标部署上，4/7 和 6/7 两步会把两个都列出来：

```text
<time> [PASS] 4/7 Trained adapter: qwen38-lora-gsm8k-pt <- model_<id>-final/versions/1; qwen38-lora-gsm8k <- model_<id>-final/versions/1
<time> [PASS] 6/7 Adapter deployments: 2 on qwen38-lora: qwen38-lora-gsm8k-pt, qwen38-lora-gsm8k
```

Managed Training 任务登记的每个适配器，以及用 `--adapter-model` 指定的每个模型，只要是在同一基础模型版本上训练的，都会被部署，一个目标部署最多 8 个。计费持续到第 7 步。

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

加 `--full` 会在你的部署上重做[结果 4](#结果-4适配器改变的是回答方式不是答对率)里的对比：50 行验证数据分别经过基础模型和适配器，然后测流式速度。有多个适配器时，它比较的是训练任务用了上传示例文件的那个，也就是 Managed Training 的适配器；加 `--adapter qwen38-lora-gsm8k-pt` 改为比较 Programmed Training 的适配器。

```text
<time> [PASS] Held-out rows through qwen38-lora: 50/50 answered; correct by last number <n>; mean <n> completion tokens; <n> cut at 800 tokens; <n> with '####'
<time> [PASS] Held-out rows through qwen38-lora-gsm8k: 50/50 answered; correct by last number <n>; mean <n> completion tokens; <n> cut at 800 tokens; <n> with '####'
<time> [PASS] The adapter changes the answers: <n> of 50 outputs identical to the base model's; rows saved to verify-rows-<time>.jsonl
<time> [PASS] Streaming speed of qwen38-lora: tokens per second <n> / <n> / <n>; first token after <n> / <n> / <n> s
<time> [PASS] Streaming speed of qwen38-lora-gsm8k: tokens per second <n> / <n> / <n>; first token after <n> / <n> / <n> s
```

所有检查通过时退出码为 0，否则为 1。报告里列出每一项检查；加了 `--full` 时，每个回答都保存在报告旁边，可以自己逐行读。“correct by last number” 就是实现效果里说的自动判分，回答长时会低估正确数。每项检查证明了什么、哪些没有测，见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 6. 在你的代码里调用

```powershell
python examples/chat.py https://ftlora-<hash>.services.ai.azure.com/openai/v1/chat/completions qwen38-lora-gsm8k "A shop sells 12 pens for 3 dollars. How much do 48 pens cost?"
```

脚本先打印回答，再打印实际提供服务的模型和 completion tokens 数。端到端运行时，适配器 `qwen38-lora-gsm8k` 给出一段解题过程，结论是 12 美元，答对了，用了 247 个 completion tokens。你的应用发出同样的请求即可：

```http
POST https://<account>.services.ai.azure.com/openai/v1/chat/completions
Authorization: Bearer <Microsoft Entra token for https://ai.azure.com>
Content-Type: application/json

{"model": "qwen38-lora-gsm8k", "messages": [{"role": "user", "content": "..."}], "max_tokens": 800, "temperature": 0, "reasoning_effort": "none"}
```

- `model` 填部署名：基础模型是 `qwen38-lora`，适配器是 `qwen38-lora-<显示名>`。不需要 `api-version`，也不需要密钥。
- `"reasoning_effort": "none"` 让模型直接作答。不加的话模型会先思考，思考也占用 `max_tokens`：测速时有一个回答把 600 个 token 的上限全用在了思考上。
- 应用要用它自己的身份登录。重新运行第 2 步并加上 `--principal-id <对象 ID> --principal-type ServicePrincipal`，就能给这个身份分配账户上的 Foundry User。
- 想部署用自己数据训练的适配器，用你的文件和另一个显示名重做第 3 步，再运行一次第 4 步。文件格式见 [Customize a model with fine-tuning](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/fine-tuning)。

### 可选：对比这个模型的部署模板

训练和部署适配器都不需要这一步。它在你的订阅里重做[结果 5](#结果-5推测解码mtp由部署模板决定)，只需要第 2 步建好的账户，所以要在 `down.py --all` 之前做。先列出模板；这一步只读模型目录，不花钱：

```powershell
python infra/compare_templates.py templates
```

```text
qwen--qwen3-8-27b--256k-nvidia-a100: 1 x A100_80GB; context 262144 tokens; runtime image hf-vllm-v0-33-0-nvidia; serves LoRA adapters no; speculative decoding mtp, 1 draft token
qwen--qwen3-8-27b--256k-nvidia-2xa100: 2 x A100_80GB; context 262144 tokens; runtime image hf-vllm-v0-33-0-nvidia; serves LoRA adapters no; speculative decoding mtp, 2 draft tokens
qwen--qwen3-8-27b--256k-nvidia-h200: 1 x H200_141GB; context 262144 tokens; runtime image hf-vllm-v0-33-0-nvidia; serves LoRA adapters no; speculative decoding mtp, 2 draft tokens
qwen--qwen3-8-27b--256k-nvidia-h100: 1 x H100_80GB; context 262144 tokens; runtime image hf-vllm-v0-33-0-nvidia; serves LoRA adapters no; speculative decoding none
qwen--qwen3-8-27b--256k-nvidia-2xh100: 2 x H100_80GB; context 262144 tokens; runtime image hf-vllm-v0-33-0-nvidia; serves LoRA adapters no; speculative decoding none
qwen--qwen3-8-27b--256k-amd-mi300x: 1 x MI300_192GB; context 262144 tokens; runtime image hf-vllm-v0-32-0-amd; serves LoRA adapters no; speculative decoding none
qwen--qwen3-8-27b--64k-amd-mi300x: 1 x MI300_192GB; context 65536 tokens; runtime image hf-vllm-v0-32-0-amd; serves LoRA adapters no; speculative decoding none
qwen--qwen3-8-27b--256k-amd-2xmi300x: 2 x MI300_192GB; context 262144 tokens; runtime image hf-vllm-v0-32-0-amd; serves LoRA adapters no; speculative decoding none
qwen--qwen3-8-27b--64k-amd-2xmi300x: 2 x MI300_192GB; context 65536 tokens; runtime image hf-vllm-v0-32-0-amd; serves LoRA adapters no; speculative decoding none
qwen--qwen3-8-27b--lora-256k-nvidia-2xh100: 2 x H100_80GB; context 262144 tokens; runtime image hf-vllm-v0-29-0-nvidia; serves LoRA adapters yes; speculative decoding none

10 deployment templates of qwen--qwen3.8-27b version 7; 3 of them set speculative decoding.
```

加 `--model <name>` 可以列出目录注册表 `azure-huggingface` 里的其他模型。再让脚本检查一次对比会创建什么；这一步不创建任何资源：

```powershell
python infra/compare_templates.py run --resource-group <name> --dry-run
```

```text
<time> [PASS] Sign-in and Foundry account: subscription <your subscription>; account ftlora-<hash> in eastus2; endpoint https://ftlora-<hash>.services.ai.azure.com
<time> [PASS] Templates read from the model catalog: qwen--qwen3-8-27b--256k-nvidia-a100: 1 x A100_80GB, speculative decoding mtp, 1 draft token; qwen--qwen3-8-27b--256k-nvidia-h100: 1 x H100_80GB, speculative decoding none; qwen--qwen3-8-27b--256k-nvidia-h200: 1 x H200_141GB, speculative decoding mtp, 2 draft tokens
<time> [PASS] Quota and list price: A100_80GB: <used> used of <limit> GPUs, 1 needed, 3.95 USD per GPU-hour; H100_80GB: <used> used of <limit> GPUs, 1 needed, 7.91 USD per GPU-hour; H200_141GB: <used> used of <limit> GPUs, 1 needed, 9.1 USD per GPU-hour
<time> [PASS] Deployment names are free: cmp-256k-nvidia-a100, cmp-256k-nvidia-h100, cmp-256k-nvidia-h200
<time> [PASS] Dry run: would create 3 deployments of qwen--qwen3.8-27b/versions/<version>: cmp-256k-nvidia-a100, cmp-256k-nvidia-h100, cmp-256k-nvidia-h200; 20.96 USD per hour together at list price while they exist; nothing was created

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/compare-receipt.json
```

对比本身从每个部署创建起就按 GPU 小时计费。每个部署各自测完，脚本立刻删除；开始之后过了 `--max-minutes`（默认 60）分钟，还剩下的部署全部删除：

```powershell
python infra/compare_templates.py run --resource-group <name>
```

```text
<time> creating 3 deployments of qwen--qwen3.8-27b/versions/<version>: 20.96 USD per hour together at list price while they exist. Each is deleted right after its own measurement; 60 minutes from now every deployment that is left is deleted.
<time> cmp-256k-nvidia-a100: create request accepted (HTTP 201); 1 x A100_80GB, 3.95 USD per hour at list price
[...]
<time> cmp-256k-nvidia-a100: Succeeded (<n> min)
<time> cmp-256k-nvidia-a100: first HTTP 200 <n> s after Succeeded; measuring
[...]
<time> cmp-256k-nvidia-a100: measured
<time> managed compute deployment cmp-256k-nvidia-a100: deletion accepted (HTTP <code>)
<time> managed compute deployment cmp-256k-nvidia-a100: gone (<n> s)
[...]
<time> [PASS] Measured: 3 of 3 deployments: cmp-256k-nvidia-a100, cmp-256k-nvidia-h100, cmp-256k-nvidia-h200; results in compare-<time>/results.json
<time> [PASS] Comparison deployments deleted: still present: none
<time> cmp-256k-nvidia-a100: 1 x A100_80GB; speculative decoding mtp, 1 draft token; 3.95 USD per hour; Succeeded after <n> min; one request at a time <n> tokens per second (median of 9; <n> to <n>); by prompt <n> / <n> / <n>; first token after <n> s; 8 at once <n> tokens per second per request (<n> of 16 answered); <n> USD per million output tokens with 8 streams
<time> cmp-256k-nvidia-h100: 1 x H100_80GB; speculative decoding none; 7.91 USD per hour; Succeeded after <n> min; one request at a time <n> tokens per second (median of 9; <n> to <n>); by prompt <n> / <n> / <n>; first token after <n> s; 8 at once <n> tokens per second per request (<n> of 16 answered); <n> USD per million output tokens with 8 streams
<time> cmp-256k-nvidia-h200: 1 x H200_141GB; speculative decoding mtp, 2 draft tokens; 9.1 USD per hour; Succeeded after <n> min; one request at a time <n> tokens per second (median of 9; <n> to <n>); by prompt <n> / <n> / <n>; first token after <n> s; 8 at once <n> tokens per second per request (<n> of 16 answered); <n> USD per million output tokens with 8 streams

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/compare-receipt.json
```

最后三行就是对比结果，可以和[结果 5](#结果-5推测解码mtp由部署模板决定)的表对照。`results.json` 里是同样的数字，旁边的 `requests.jsonl` 每个请求一行。只有每个部署都测完、而且一个都没剩下时，退出码才是 0。要对比这个模型的其他模板，用 `--template <name>`，每个模板写一次。

如果运行被中断，或者最后不是 `RESULT: PASS`，把它留下的部署删掉：

```powershell
python infra/compare_templates.py stop --resource-group <name>
```

```text
<time> comparison deployments on account ftlora-<hash>: none
<time> [PASS] Comparison deployments deleted: deleted 0; still present: none

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/compare-stop-receipt.json
```

`stop` 只删除名称以 `cmp-` 开头的部署，目标部署和适配器不受影响。

### 可选：测提速手段

训练和部署适配器都不需要这一步。它用 `levers/` 里的脚本重复[结果 6](#结果-6速度取决于选的模板和发的流量)。这些就是 2026 年 12 月 4 日两轮测试用的脚本，只做了少量替换，见[提速测试脚本](docs/TESTING_CN.md#提速测试脚本)；它们是为那两轮写的，所以日志用自己的说法记录进度，不是其他脚本那种 `[PASS]` 行。它们创建的每个部署在删除之前都按 GPU 小时计费。每轮结束时会删掉自己的部署；另外启动的守护进程到期限后会删掉剩下的。

两轮都用第 2 步的账户，用三个环境变量指定：

```powershell
$env:LEVERS_SUBSCRIPTION = "<subscription ID>"
$env:LEVERS_RESOURCE_GROUP = "<name>"
$env:LEVERS_ACCOUNT = "ftlora-<hash>"
```

**第 1 轮：负载、前缀缓存、两个实例、适配器。** 其中的 LoRA 测试要求项目里有两个 Qwen3.8-27B 的适配器：`preflight` 选训练文件名里含 `gsm8k` 的最新一个（第 3 步训练的就是它），和训练文件名里含 `bug` 的最新一个；第二个可以用同样的方式，拿 [`microsoft-foundry/fine-tuning`](https://github.com/microsoft-foundry/fine-tuning) 里的 `Text-Bug-Detection` 训练。`preflight` 不花钱，写出 `plan.json`；`run` 创建五个部署：

```powershell
python levers/run1/bench.py preflight runs/levers-1
python levers/run1/bench.py run runs/levers-1
```

`run` 启动后，马上在另外两个终端里分别启动下面两条：`t2_key.py` 等路由测试开始，带上 `prompt_cache_key` 发同样的探测请求；`watchdog.py` 在运行 120 分钟还没结束时执行 `bench.py stop`。

```powershell
python levers/run1/t2_key.py runs/levers-1
python levers/run1/watchdog.py runs/levers-1 120
```

`runs/levers-1/run.log` 的前两行和最后一行是这样的：

```text
<time> run started: 5 deployments, 52.6 USD per hour while all exist; each is deleted after its own measurement; at <time> everything left is deleted
<time> inf-t3-lora: create accepted (HTTP 201); 1 instance(s) x 2 x H100_80GB, 15.82 USD per hour at list price
[...]
<time> run finished: measured 5 of 5 (inf-t3-lora, inf-t2-h100x2, inf-t1-a100, inf-t1-h100, inf-t1-h200); left: adapters none, deployments none
```

然后 `python levers/run1/analyze.py runs/levers-1` 把 `analysis.txt` 和 `analysis.json` 写到 `runs/levers-1` 里，可以和 [`levers/run1/results/`](levers/run1/results/) 对照。

**第 2 轮：TP2、长提示词、FP8、采样设置、90 秒超时。** 其中的 FP8 对比从 `levers/run2/data/gsm8k_chat_validation.jsonl` 读取 50 道 GSM8K 验证题，这个文件不在仓库里：把第 2 步下载并校验过的 `<home>/.foundry-lora/<name>/data/gsm8k-validation.jsonl` 复制成这个名字。这一轮每个部署的测试做完后会保留 10 分钟；`python levers/run2/bench2.py release runs/levers-2/run` 可以立即删除。

```powershell
python levers/run2/bench2.py preflight runs/levers-2/run
python levers/run2/bench2.py run runs/levers-2/run
```

`run` 启动后，马上在第二个终端里启动 `python levers/run2/watchdog.py runs/levers-2/run 100`：运行 100 分钟还没结束时，它执行 `bench2.py stop`。

H200 部署可能一直停在 `Creating`，2026 年 12 月 4 日三个都是这样；创建请求发出 40 分钟后还没离开 `Creating` 的部署，这一轮不再测。这时用 `bench2_fallback.py` 在 H100 和 A100 上跑计划 C 和 A。计划 A 的 90 秒检查让模型在关闭思考的情况下数到 3000，模型可能远不到 90 秒就停（2026 年 12 月 4 日只生成了 103 个 token）；`over90.py` 在自己的 A100 部署上，用一个需要长时间思考的问题重做这项检查。两个脚本各自在第二个终端里配一个守护进程：`python levers/run2/watchdog_fb.py runs/levers-2/run_fallback 100` 和 `python levers/run2/watchdog.py runs/levers-2/run_over90 55`；最后写出第 2 轮的表格：

```powershell
python levers/run2/bench2_fallback.py preflight runs/levers-2/run_fallback
python levers/run2/bench2_fallback.py run runs/levers-2/run_fallback
python levers/run2/over90.py runs/levers-2/run_over90
python levers/run2/analyze3.py runs/levers-2 runs/levers-1
```

主批次和替补批次的日志最后一行都是这样，下面是替补批次的一行：

```text
<time> run finished: measured 5 of 5 (abd-c-q36-bf16-h100, abd-c-q36-fp8-h100, abd-c-q36-bf16-a100, abd-c-q36-fp8-a100, abd-a-2xa100); left deployments: none
```

`analyze3.py` 读取第 2 轮的三个文件夹和第 1 轮的文件夹，写出第 2 轮的表格，可以和 [`levers/run2/results/`](levers/run2/results/) 对照。

运行被中断，或者日志最后不是 `run finished` 且什么都没留下，就删除它留下的东西：

```powershell
python levers/run1/bench.py stop runs/levers-1
python levers/run2/bench2.py stop runs/levers-2/run
python levers/run2/bench2_fallback.py stop runs/levers-2/run_fallback
```

三个 `stop` 分别只删除名称以 `inf-`、`abc-`、`abd-` 开头的部署和适配器；`over90.py` 结束时会自己删除 `abc-x-a100`，`bench2.py stop` 也会删除它。还在 `Creating` 的部署暂时删不掉（HTTP 409）：等它离开 `Creating` 后再运行一次同样的 `stop`。

### 可选：部署自己训练的适配器（Bring your own weights）

这一节在你自己的订阅里重复[结果 7](#结果-7自己-gpu-上训练的适配器合并后能部署)：在自己的 GPU 上训练 LoRA 适配器，合并进 Qwen3.8-27B，再部署到 Managed compute。需要一台 Linux 虚拟机，带一块至少 80 GB 的 GPU 和本地 NVMe 盘；测试用的是 `Standard_NC40ads_H100_v5`（一块 H100 NVL，显存峰值 68.8 GiB）。`vm_setup.sh` 会格式化这块本地盘并挂到 `/nvme`，所以请用本地盘上没有要保留的数据的虚拟机。虚拟机从开机到释放按小时计费：测试所在的 Spain Central 标价每小时 9.07 美元。2026 年 12 月 19 日用发布的脚本，按下面的第 1 到第 5 步原样又运行了一次；[TESTING_CN.md](docs/TESTING_CN.md#2026-年-12-月-19-日用发布的脚本再运行一次)把那次运行和结果 7 做了对比。

1. 在虚拟机上，进入本仓库的副本：

   ```bash
   bash byow/vm_setup.sh            # 本地 NVMe 挂到 /nvme，Python 环境，固定版本的 GSM8K 文件，Qwen/Qwen3.8-27B
   mkdir -p /nvme/run/scripts && cp byow/*.py /nvme/run/scripts/
   bash byow/run_train_merge.sh     # 训练适配器，合并进基础模型，再检查合并后的文件
   ```

   预期：`/nvme/run/pipeline.log` 以 `TRAIN_RC=0`、`MERGE_RC=0` 和 `PIPELINE_END` 结尾，`/nvme/run/merge_check.json` 里是 `"failures": []`。合并后的模型在 `/nvme/merged`：18 个 SafeTensors 分片，加上 Learn 列出的 7 个配置和分词器文件，共 55.6 GB。

2. 把 `/nvme/merged` 注册为 Foundry 项目里的完整权重模型，基础模型是版本 7。下面是测试时用的命令：已登录的机器向 Foundry 申请上传地址，虚拟机用 AzCopy 把文件传过去，再由已登录的机器注册这个版本，所以虚拟机上不需要登录 Azure。在已登录的机器上进入本仓库，按[第 1 步“获取代码并登录”](#1-获取代码并登录)用 `az login` 登录；`byow/` 里的每个脚本都读下面这些变量：

   ```powershell
   $env:BYOW_SUBSCRIPTION = "<subscription ID>"; $env:BYOW_RESOURCE_GROUP = "<resource group of the Foundry account>"
   $env:BYOW_ACCOUNT = "<Foundry account>"; $env:BYOW_PROJECT = "<project>"; $env:BYOW_MODEL = "<model name>"
   python -m pip install azure-ai-projects==2.12.1 azure-identity==1.27.1
   python byow/register.py start $env:BYOW_MODEL 1
   Get-Content -LiteralPath "$HOME\.byow\sas_$($env:BYOW_MODEL)_v1.txt" -Raw | ssh <user>@<VM> 'umask 077; tr -d "\r\n" > /nvme/run/sas.txt'
   Remove-Item -LiteralPath "$HOME\.byow\sas_$($env:BYOW_MODEL)_v1.txt"
   ```

   预期：`PENDING_UPLOAD name=<model name> version=1 id=None blob=<不含密钥的上传地址>`。`id` 是 `None`，因为 2026 年 12 月 18 日和 19 日两次运行的返回里都没有上传 ID；`commit` 用不到它。`$HOME\.byow` 下的文件里是带写入密钥（SAS）的上传地址，虚拟机拿到后就删掉；`tr` 去掉 Windows 的换行符，测试时第一次调用 AzCopy 就是因为它失败的。这些脚本的记录写到本仓库的 `runs/byow`，或者 `BYOW_RUN_DIR` 指定的目录；密钥文件要放到别处，就设 `BYOW_SECRET_DIR`。然后在虚拟机上进入本仓库的副本，按测试时的做法安装 AzCopy，上传合并后的模型：

   ```bash
   mkdir -p /nvme/tools /nvme/cache/tmp && cd /nvme/cache/tmp
   curl -fsSL https://aka.ms/downloadazcopy-v10-linux -o azcopy.tgz && mkdir -p azcopy_x && tar -xzf azcopy.tgz -C azcopy_x
   cp "$(find azcopy_x -type f -name azcopy | head -1)" /nvme/tools/azcopy && cd -
   bash byow/upload.sh /nvme/run/sas.txt /nvme/merged /nvme/run/upload_merged.log
   ```

   预期：`/nvme/run/pipeline.log` 以 `UPLOAD_RC=0` 结尾，`/nvme/run/sas.txt` 已被删除。回到已登录的机器：

   ```powershell
   python byow/register.py commit $env:BYOW_MODEL 1 FullWeight
   ```

   预期：输出 `REGISTERED` 和新模型版本的记录，其中 `artifactProfile.baseModelValidation.status` 是 `validated` 或 `validated_with_warnings`（测试时的记录见 [RESULTS_CN.md](docs/RESULTS_CN.md#在-foundry-之外训练的适配器bring-your-own-weights)）。门户里在 Build，Models，Models 标签下选中这个模型，Artifact validation 显示同样的状态，见[结果 7](#结果-7自己-gpu-上训练的适配器合并后能部署)的截图。`register.py` 发送的是 `azd ai models create` 的请求体。Learn 给的单条命令 `azd ai models create --name <model name> --version 1 --base-model "azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7" --weight-type FullWeight --source /nvme/merged` 做的是同样三步，要在文件所在的机器上运行，并且那台机器要登录 Azure；测试没有用它。不要用 `azure-ai-projects` 2.12.1 的 `project.beta.models.create(..., base_model=...)` 注册：它注册出的版本没有基础模型信息，部署请求被 HTTP 400 拒绝，消息是 `Custom model '<name>' does not have base model information`。

3. 注册后等大约 10 分钟，再部署这个模型，同时部署目录里的原模型作为对照，在 50 行验证数据上对比两者：

   ```powershell
   python byow/deploy_compare.py run
   ```

   它在 1 × H100 模板上创建 `byow-merged`（你的模型；要换名字就设 `BYOW_DEPLOYMENT`，版本不是 1 就设 `BYOW_MODEL_VERSION`）和 `base-qwen38-v7`（目录里的版本 7），等两个都能回答后，把 50 行各发一遍，写出 `eval_byow-merged.json` 和 `eval_base-qwen38-v7.json`。`runs/byow/mc_run.log` 里要看的几行，数值是测试时的：

   ```text
   byow-merged: create HTTP 201
   byow-merged: Succeeded
   byow-merged: HTTP 200 2 s after Succeeded, served model qwen--qwen3.8-27b
   byow-merged: {"rows": 50, "answered": 50, "correctByLastNumber": 44, "meanCompletionTokens": 121.1, "cutAtTokenLimit": 0, "withMarker": 50, "withTrainedEnding": 50}
   base-qwen38-v7: {"rows": 50, "answered": 50, "correctByLastNumber": 39, "meanCompletionTokens": 311.2, "cutAtTokenLimit": 2, "withMarker": 0, "withTrainedEnding": 0}
   HELD: both deployments stay up; byow/delete_deployments.py deletes them
   ```

   你得到的计数可能不同。每个部署一创建，Managed compute 就开始按 GPU 计费：每块 H100 每小时 7.91 美元，这里是两块。注册后太快发出的部署会失败，错误码 `ByowSnapshotMaterializationFailed`（“has no usable reserved hash reference”），测试时注册后 23 秒发出的那个就是这样；脚本随后每 10 分钟重试一次，和 Learn 排错表的建议一致。`python byow/deploy_compare.py status` 显示当前进度。

4. 用 `python examples/chat.py <chat URL> byow-merged "<question>"` 调用，和[第 6 步“在你的代码里调用”](#6-在你的代码里调用)一样。

5. 删除这两个部署，然后释放或删除虚拟机：

   ```powershell
   python byow/delete_deployments.py
   ```

   预期：`runs/byow/mc_cleanup.log` 里出现 `cleanup PASS`。它要等 `mc_run.log` 里有了 `HELD` 那一行才删除；如果运行在那之前就停了，请在门户里（Models，Deployments）删除部署。模型版本留在项目里。

6. 可选，结果 7 里未合并的适配器：把适配器自己的文件注册为 `LoRA` 模型版本，再请求把它部署成适配器。先在虚拟机上，按测试时的做法把两个适配器文件放进单独的目录：

   ```bash
   mkdir -p /nvme/adapter_upload && cp /nvme/adapter/adapter_config.json /nvme/adapter/adapter_model.safetensors /nvme/adapter_upload/
   ```

   用第 2 步的命令注册它：把 `$env:BYOW_MODEL` 换成 `$env:BYOW_ADAPTER_MODEL = "<adapter model name>"`，`upload.sh` 上传的目录换成 `/nvme/adapter_upload`，提交时用下面的命令（版本不是 1 就设 `BYOW_ADAPTER_VERSION`）：

   ```powershell
   python byow/register.py commit $env:BYOW_ADAPTER_MODEL 1 LoRA lora_rank=32 lora_alpha=32 lora_target_modules=q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj lora_dropout=0
   python byow/try_unmerged_adapter.py
   ```

   `try_unmerged_adapter.py` 创建版本 7 的 LoRA 目标部署（2 × H100，每小时 15.82 美元），等它能回答后请求适配器部署，最后把两个部署都删掉，中途失败也会删。`runs/byow/lora_run.log` 里要看的几行，数值是测试时的：

   ```text
   extlora-lora-target: HTTP 200 3 s after Succeeded, served model qwen--qwen3.8-27b
   extlora-lora-target-ext: create HTTP 400 {"error": {"code": "BadRequest", "message": "Base model not found."}}
   OUTCOME ADAPTER_REFUSED; deleting the test deployments
   CLEANUP PASS: {"extlora-lora-target": true}; left []
   ```

### 可选：检查训练出的适配器能不能下载

在你的项目里重复[结果 8](#结果-8foundry-训练出的适配器下载不了)，在第 3 步之后运行。对项目里由 Foundry 训练注册的每个模型，它用地址的三种写法为模型的存储申请读取凭据，并记录回答。它只读：不创建、不修改任何东西，也不启动计算；Foundry 如果返回凭据，脚本既不打印也不保存，只记录权限和到期时间。

```powershell
python download/check_download.py --resource-group <name>
```

`--project-endpoint <URL>` 改查另一个项目，`--model <model name>` 只查指定的模型。下面是结果 8 那次运行的输出，它用 `--project-endpoint` 指定了第二次测试的项目；账户相关的值已经替换，和那次运行的记录 [`download/results/download_check.json`](download/results/download_check.json) 一样：

```text
<time> Project https://<account>.services.ai.azure.com/api/projects/<project>: 8 model(s), 8 to check
[... the same 5 lines for each of the first 7 models ...]
<time> model_<training 4>-final version 1: weightType LoRA, managedBy FineTuning, systemManaged True
<time>   credentials for the address in its record: refused with HTTP 400 'UserError': 'BlobUri is invalid for the asset in request. assetId azureai://accounts/<account>/projects/<project>/models/model_<training 4>-final/versions/1, blobUri https://<storage account>.blob.core.windows.net/<container>/model_<training 4>/sampler_weights/final'
<time>   credentials for the same address with a trailing slash: refused with HTTP 400 'UserError': 'BlobUri is invalid for the asset in request. assetId azureai://accounts/<account>/projects/<project>/models/model_<training 4>-final/versions/1, blobUri https://<storage account>.blob.core.windows.net/<container>/model_<training 4>/sampler_weights/final/'
<time>   credentials for the container of that address: refused with HTTP 400 'UserError': 'BlobUri is invalid for the asset in request. assetId azureai://accounts/<account>/projects/<project>/models/model_<training 4>-final/versions/1, blobUri https://<storage account>.blob.core.windows.net/<container>'
<time>   model_<training 4>-final: cannot be downloaded: no form of its address got read credentials

RESULT: 0 of 8 model(s) can be downloaded   details: runs/download/download_check.json
```

`model_<training 4>-final` 就是适配器 B。每个模型都是同样的五行；不管能不能下载，退出码都是 0，`runs/download/download_check.json` 里有全部回答。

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

账户、项目、文件和训练好的适配器都会保留，它们没有按小时的价格，所以之后可以再用第 4 步部署同一批适配器。要全部删除：

```powershell
python infra/down.py --resource-group <name> --all
```

```text
<time> to delete: adapter deployments none, managed compute deployments none
<time> [PASS] GPU deployments removed: deleted 0 adapter deployment(s) and 0 managed compute deployment(s); still present: none
<time> project ftlora-<hash>/lora-demo: deletion accepted (HTTP <code>)
<time> project ftlora-<hash>/lora-demo: gone (<n> s)
<time> Foundry account ftlora-<hash>: deletion accepted (HTTP <code>)
<time> Foundry account ftlora-<hash>: gone (<n> s)
<time> soft-deleted account ftlora-<hash> (purge): deletion accepted (HTTP <code>)
<time> soft-deleted account ftlora-<hash> (purge): gone (<n> s)
<time> [PASS] Foundry account removed and purged: account ftlora-<hash>: deleted=True, purged=True
<time> [PASS] Resource group removed: az group exists: false

RESULT: PASS   receipt: <home>/.foundry-lora/<name>/down-receipt.json
```

`--all` 还会删除项目和账户，清除软删除的账户；资源组如果是 `up.py` 创建的、里面又没有别的资源，也会一并删除。只有什么都没剩下时，退出码才是 0。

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
| `Global managed compute quota for <GPU> has <n> free GPUs; the comparison needs <n>` | 可选的模板对比每种 GPU 各要一块：为这种 GPU 申请配额，或者用 `--template` 只指定你有配额的模板 |
| `Deployment template <name> is not a template of` | 运行 `python infra/compare_templates.py templates`，从它列出的名称里选一个传给 `--template` |
| `was not found in the catalog registry` | 检查传给 `--model` 的名称：注册表里的名称形如 `qwen--qwen3.8-27b` |
| `A deployment named <name> already exists on account` | 这是上一次模板对比留下的部署，可能还在计费：先运行 `python infra/compare_templates.py stop --resource-group <name>`，再重新开始对比 |
| `not Succeeded in time` | 这个部署没有测就被删除了；重新运行对比，如果当时已经接近强制停止的时间，把 `--max-minutes` 调大 |
| `A comparison deployment may still exist and be billed` | 运行 `python infra/compare_templates.py stop --resource-group <name>`，确认它以 `RESULT: PASS` 结束 |
| `set LEVERS_SUBSCRIPTION, LEVERS_RESOURCE_GROUP and LEVERS_ACCOUNT to your Foundry account` | 可选的提速测试：把这三个变量设成第 2 步的账户 |
| `two adapters with one base model not found` | 第 1 轮提速测试还需要第二个适配器，见[这一步](#可选测提速手段) |
| `plan.json is not PASS: run preflight first` | 先运行这个脚本的 `preflight`，处理它列出的问题 |
| `--model <model name>: the project has no model with this name` | 从这条信息末尾列出的名称里复制一个 |
| `The project has no model registered by Foundry training` | 先训练一个适配器（第 3 步），或者用 `--project-endpoint` 指定一个有这种模型的项目 |
