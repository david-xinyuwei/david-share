# 实现效果详情：测试环境、方法和完整表格

[English](RESULTS.md) · 返回 [README](../README_CN.md)

本页给出 README [实现效果](../README_CN.md#实现效果)里八个结果背后的测试环境、方法、完整表格和局限。每个数字是怎么取的、重做这些检查的命令，见 [TESTING_CN.md](TESTING_CN.md)。

## 测试环境

在 East US 2 做了两次测试，各用一个 Foundry 账户和各自的目标部署：Qwen3.8-27B 模型版本 3 加 LoRA 部署模板，Global managed compute，一个实例、2 × H100 80 GB。两次都用本仓库的 GSM8K 示例（449 行训练数据，50 行验证数据），LoRA rank 32。

- **第一次测试，2026 年 11 月 22、23 日：适配器 A，Managed Training。** 在门户提交的一个监督微调任务，默认训练设置，种子 42，训练出的就是适配器 A。同样的数据和设置还通过 API 提交过一次，它的用时见[各次运行的用时和费用](#各次运行的用时和费用)，它的适配器没有部署。另一个适配器用同样的设置训练，数据是 [`microsoft-foundry/fine-tuning`](https://github.com/microsoft-foundry/fine-tuning) 里的另一套示例 `Text-Bug-Detection`，和适配器 A 部署在同一个目标部署上，没有参与对比。下面的对比和测速针对的都是适配器 A。
- **第二次测试，2026 年 11 月 23 日：适配器 B，Programmed Training。** 训练循环在测试客户端上运行，所在的另一个账户的订阅已获得 Programmed Training 的访问权限。
- **端到端运行，2026 年 11 月 24 日：README 的操作步骤。** 在 East US 2 的一个新资源组和新账户里，把两种训练各重新做一次，两个适配器挂在同一个目标部署上；见[按操作步骤完整运行一遍](#按操作步骤完整运行一遍)。
- **模板对比，2026 年 12 月 3 日和 4 日：结果 5。** `infra/compare_templates.py` 的两次运行，用的是第一次测试的那个 Foundry 账户，模型版本 7 的三个单 GPU 部署模板，不带适配器；见[部署模板与推测解码](#部署模板与推测解码)。
- **提速手段，2026 年 12 月 4 日：结果 6。** 用 [`levers/`](../levers/) 里的脚本做了两轮，同一个账户：第 1 轮测负载、前缀缓存、两个实例和适配器；第 2 轮测张量并行 2、长提示词、FP8 权重、采样设置和 90 秒超时；见[提速手段](#提速手段)。
- **Bring your own weights，2026 年 12 月 18 日：结果 7。** 用 [`byow/`](../byow/) 里的脚本在一台带一块 H100 的 Azure 虚拟机上训练适配器，合并进基础模型，作为完整权重注册到 East US 2 的一个项目，再用基础模型的 1 × H100 模板部署到 Global managed compute；见[在 Foundry 之外训练的适配器](#在-foundry-之外训练的适配器bring-your-own-weights)。
- **下载检查，2026 年 12 月 22 日：结果 8。** [`download/check_download.py`](../download/check_download.py) 为第二次测试的项目里、由 Foundry 训练注册的每个模型的存储申请读取凭据：8 个适配器，来自 Managed Training 和 Programmed Training；见[Foundry 训练出的适配器能不能下载](#foundry-训练出的适配器能不能下载)。

## 适配器 A：用 Managed Training 训练（第一次测试）

**问题。** 用适配器部署的名称调用，到达的是不是和目标部署名称不同的模型？只用 449 行数据训练出来的适配器，改变了什么？

<img src="../images/test-topology-zh.png" width="900" alt="测试拓扑。测试客户端：Azure 之外的一台 Windows 笔记本，Python 3.13，使用 Azure CLI 取得的 Microsoft Entra 令牌；50 行对比同时发 4 个请求，测速一次发 1 个流式请求。它通过 HTTPS 调用 East US 2 的 Foundry 账户端点，端点把请求转给目标部署：Qwen3.8-27B 模型版本 3 加 LoRA 部署模板，Global managed compute，1 个实例、2 块 H100 80 GB，同时提供基础模型和 LoRA rank 32 的 GSM8K 适配器。GPU 实际所在区域，这些测试无法确定。计时都在测试客户端上。">

**方法。** 输入是 `chat_validation.jsonl` 的 50 行，也就是 `up.py` 上传的那个固定文件。每行的 system 和 user 消息原样发送，参考答案不发。每一行分别发给基础模型（`model` 填目标部署的名称）和 GSM8K 适配器（`model` 填适配器部署的名称）各一次，共 100 次调用，同时发 4 个，`temperature` 为 0，`reasoning_effort` 为 `"none"`，`max_tokens` 为 800。两边唯一的差别是 `model` 字段。判分在测试客户端上做，有两种：自动判分，把回答里的最后一个数字和参考答案比较；人工判分，把自动检查对任意一边判错的行逐一读一遍（共 12 行）。测速时把同一条提示词每边发 3 次，一次 1 个流式请求，思考（reasoning）保持默认，`max_tokens` 为 600。

| 在 50 行验证数据上测得 | 基础模型（目标部署的名称） | 基础模型 + GSM8K 适配器（适配器部署的名称） |
|---|---|---|
| 返回 HTTP 200 的行数 | 50 行中的 50 行 | 50 行中的 50 行 |
| 与另一边完全相同的回答 | 50 行中的 0 行 | 50 行中的 0 行 |
| 平均回答长度，completion tokens | 310.2 | 158.7 |
| 在 800 token 上限处被截断的回答 | 50 行中的 2 行 | 50 行中的 0 行 |
| 带训练数据 `####` 标记的回答 | 50 行中的 0 行 | 50 行中的 6 行 |
| 结尾与训练数据一致（`#### <数字>!!!`）的回答 | 50 行中的 0 行 | 50 行中的 0 行 |
| 答对，自动判分（回答里的最后一个数字） | 50 行中的 39 行 | 50 行中的 45 行 |
| 答对，人工读过 12 个被标记的行之后 | 50 行中的 44 行 | 50 行中的 46 行 |

| 流式速度：同一条提示词每边发 3 次，一次 1 个请求 | 基础模型 | 基础模型 + GSM8K 适配器 |
|---|---|---|
| 首 token 之后的每秒 token 数（含思考和正文 token） | 72.5 / 72.1 / 72.6 | 53.4 / 53.4 / 53.4 |
| 到第一个流式 token 的秒数（思考或正文） | 2.16 / 1.15 / 1.28 | 1.63 / 1.38 / 1.30 |

这些数字说明什么：

- **适配器确实在起作用。** 两边没有一个回答完全相同；适配器的回答大约短一半（158.7 对 310.2 个 completion tokens）；`####` 标记只有适配器会用。响应里的 `model` 字段也不同：基础模型返回 `qwen--qwen3.8-27b`，适配器返回形如 `rp-<hash>-1` 的内部 ID，不是部署名。
- **不能说准确率有差别。** 人工读过被标记的行之后，基础模型答对 44 行，适配器答对 46 行。只有适配器答对的有 3 行，只有基础模型答对的有 1 行；对这 4 行做双侧符号检验，p = 0.625。自动判分的 39 对 45 夸大了差距：它取的是文本里的最后一个数字，而基础模型有 5 个正确回答的末句里还有别的数字，比如 README [结果 4](../README_CN.md#结果-4适配器改变的是回答方式不是答对率) 里第 7 行例子的 “in 2 hours”。
- **格式只学到了一部分。** 示例任务只有 6 个优化步（449 行，2 个 epoch，batch size 128）。适配器学到了简短的写法，50 个回答里有 6 个用了标记，完整的结尾一次也没有出现。
- **适配器会降低速度。** 在这条提示词上，同一组 GPU 带适配器时每秒生成 53.4 个 token，基础模型是 72.5 个，少了约 26%。第一个 token 两边都在 1.15 到 2.16 秒之间到达。

局限：一个适配器、一个训练种子、50 行、每行只请求一次、一个目标部署、一台客户端；两边是依次测的（先基础模型），没有交替。测速是单用户测量，不是容量测试；token 数包含思考 token，六个回答里有一个全部是思考。判分细节见 [`TESTING_CN.md`](TESTING_CN.md)。

## 适配器 B：用 Programmed Training 训练（第二次测试）

**问题。** Programmed Training 训练出来的适配器，能不能像 Managed Training 任务的适配器那样部署到 Managed compute？同样的 449 行数据，优化步从 6 个变成 56 个，回答有什么变化？

<img src="../images/test-topology-pt-zh.png" width="900" alt="第二次测试。测试客户端：Azure 之外的一台 Windows 笔记本，Python 3.13，Foundry 微调 cookbook，使用 Azure CLI 取得的 Microsoft Entra 令牌；它运行训练循环（449 行，batch size 16，2 个 epoch），并做 50 行对比，同时发 4 个请求。它通过 HTTPS 访问 East US 2 的第二个 Foundry 账户和项目，里面有 Qwen/Qwen3.8-27B 的 Programmed Training 会话、作为项目模型保存下来的检查点（LoRA rank 32，基础模型版本 3）和账户端点。端点把请求转给目标部署：Qwen3.8-27B 模型版本 3 加 LoRA 部署模板，Global managed compute，1 个实例、2 块 H100 80 GB，同时提供基础模型和 Programmed Training 适配器。依次是：训练（56 批数据，每批 16 行；验证损失训练前 0.91，训练后 0.41），保存最后一个检查点，部署（目标部署 21 分钟后 Succeeded，再过 553 秒第一次返回 HTTP 200；适配器部署 78 秒后 Succeeded），对比（50 行验证数据先发给基础模型，再发给适配器）。GPU 实际所在区域，这些测试无法确定。">

**方法。** 第二次测试在 East US 2 的另一个 Foundry 账户里做，所在订阅已获得 Programmed Training 的访问权限。训练按 Foundry 微调 cookbook 里的监督对话数据配方（[`programmed_training/docs/custom-data.md`](https://github.com/microsoft-foundry/fine-tuning/blob/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training/docs/custom-data.md)）进行。测试客户端上的一个 Python 循环读取同样两个固定版本的 GSM8K 文件，用 cookbook 为这个模型提供的渲染器（`qwen3_8_low_reasoning`）把每一行渲染成模型的对话格式，再一批一批发给 `Qwen/Qwen3.8-27B` 的训练会话。这个循环现在就是 [`training/programmed_training_sft.py`](../training/programmed_training_sft.py)：准备数据和运行会话的函数，就是这次测试里跑的那些。设置：LoRA rank 32，2 个 epoch，batch size 16，学习率从 0.0001 开始线性降到零，种子 42，只对助手的回答计算损失。第一步之前、第一个 epoch 之后和训练结束时，循环各在 50 行验证数据上算一次损失，不更新适配器。循环保存了最后一个检查点，项目随后把它列为一个 LoRA 模型（rank 32），基础模型版本是 3。这个模型的 ID 和 Managed Training 适配器的 ID 形式相同：`azureai://accounts/<account>/projects/<project>/models/<model name>/versions/1`。

部署发了两个请求：先建目标部署（`PUT .../managedComputeDeployments/<name>`），部署模板、模型版本和 GPU 与第一次测试相同；再建一个适配器部署（`PUT .../adapterDeployments/<name>`），用上面那个 ID 指向保存下来的模型。这次测试里，两个请求是另一个脚本发的；[第 4 步](../README_CN.md#4-部署目标和适配器开始按-gpu-计费)的 `infra/up.py --deploy --adapter-model` 发的是同样的两个请求。cookbook 自带一个部署脚本 `scripts/deploy_to_foundry.py`，说明见 [`docs/deployment-and-inference.md`](https://github.com/microsoft-foundry/fine-tuning/blob/0b8bcfe9519ed382a5bc202f0f1b2ce65c22a2c9/programmed_training/docs/deployment-and-inference.md)。在这个提交上，它唯一的部署目标是 `Fireworks`，这是一种预配置（provisioned）部署，要另外申请预览权限；它没有 Managed compute 这个目标，本次测试也没有用它。

对比沿用[适配器 A 一节](#适配器-a用-managed-training-训练第一次测试)的方法，同样的 50 行、同样的请求设置：共 100 次调用，同时发 4 个，先测基础模型。自动判分把基础模型的 11 个回答判为错：其中 8 个的文本和第一次测试里已经人工读过的回答一字不差，沿用当时的结论；另外 3 个重新读过。适配器有 7 个回答被判错；这些回答都以 `#### <数字>!!!` 结尾，所以拿去比较的数字就是适配器的最终答案。

| 在 449 行数据上训练 2 个 epoch | Managed Training 任务（第一次测试） | Programmed Training 会话（第二次测试） |
|---|---|---|
| batch size | 128，服务默认值 | 16，在循环里设定 |
| 优化步数 | 6 | 56 |
| 学习率 | 从 0.0001 开始，线性降到零 | 从 0.0001 开始，线性降到零 |
| 50 行验证数据上的验证损失，报告的第一个值 | 0.91 | 0.91 |
| 50 行验证数据上的验证损失，报告的最后一个值 | 0.52 | 0.41 |
| 训练 token | 计费 213,000 个 | 循环自己统计 219,652 个 |
| 这些 token 按目录价的费用，美元 | 0.64 | 0.90，估算值 |
| 用时 | 从创建到结束 5.3 分钟 | 循环本身 6 分钟，从启动脚本到退出 9 分钟 |

| 在 50 行验证数据上测得 | 基础模型（第二次测试） | 基础模型 + Programmed Training 适配器（第二次测试） | 对照：基础模型 + Managed Training 适配器（第一次测试，取自上一张表） |
|---|---|---|---|
| 返回 HTTP 200 的行数 | 50 行中的 50 行 | 50 行中的 50 行 | 50 行中的 50 行 |
| 与同一次测试里基础模型完全相同的回答 | 不适用 | 50 行中的 0 行 | 50 行中的 0 行 |
| 平均回答长度，completion tokens | 311.2 | 115.7 | 158.7 |
| 在 800 token 上限处被截断的回答 | 50 行中的 2 行 | 50 行中的 0 行 | 50 行中的 0 行 |
| 带训练数据 `####` 标记的回答 | 50 行中的 0 行 | 50 行中的 50 行 | 50 行中的 6 行 |
| 结尾与训练数据一致（`#### <数字>!!!`）的回答 | 50 行中的 0 行 | 50 行中的 50 行 | 50 行中的 0 行 |
| 答对，自动判分（回答里的最后一个数字） | 50 行中的 39 行 | 50 行中的 43 行 | 50 行中的 45 行 |
| 答对，人工读过被标记的行之后 | 50 行中的 44 行 | 50 行中的 43 行 | 50 行中的 46 行 |

第 7 行这道题，以及基础模型和两个适配器各自的回答，见 README 的[结果 4](../README_CN.md#结果-4适配器改变的是回答方式不是答对率)。基础模型回答的开头和结尾，比 README 里引用的长一些：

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

这些数字说明什么：

- **部署和调用的方式与 Managed Training 的适配器相同。** 适配器部署 78 秒后变为 `Succeeded`，第一次调用返回 HTTP 200。响应的 `model` 字段同样是形如 `rp-<hash>-1` 的内部 ID。
- **这个适配器的每个回答都是训练数据的格式。** 50 个回答全部以 `#### <数字>!!!` 结尾。Managed Training 的适配器只有 6 个回答用了标记（共 50 个），完整的结尾一次也没有出现。回答平均 115.7 个 completion tokens，比基础模型 311.2 个的三分之一略多。
- **不能说准确率有差别。** 基础模型答对 44 行，适配器答对 43 行。只有适配器答对的有 2 行，只有基础模型答对的有 3 行；对这 5 行做双侧符号检验，p = 1.0。自动判分的 39 对 43 低估了基础模型，原因和上一节相同：它有 5 个正确回答的末句里还有别的数字。
- **验证损失比示例任务降得更低。** 第一个 epoch 之后从 0.91 降到 0.42，第二个 epoch 之后是 0.41；只有 6 步的示例任务结束时是 0.52。两边都从 0.91 开始：同一个基础模型、同样的 50 行，如果两个服务计算损失的方法相同，起点就应该一样；除了这一点吻合，两者的算法是否相同没有另外核对。
- **两个适配器的差别，不能当成两种训练方式的优劣结论。** 两次训练的数据、基础模型及其版本、2 个 epoch、LoRA rank 32 和学习率的变化方式都相同。不同的是 batch size，16 对 128，优化步数也就不同，56 对 6。Managed Training 任务内部怎么做（优化器设置、提示词渲染），从外部看不到；用 batch size 16 的 Managed Training 也没有跑过。

局限：一个会话、一个种子、50 行、每行只请求一次；先测基础模型，没有交替。Managed Training 的适配器是在另一个账户的另一个目标部署上测的，没有和这个适配器放在一起测；`temperature` 为 0 时，基础模型自己的回答在两次测试之间也有 8 行不同（共 50 行）。这个适配器没有重测速度；端到端运行时测了那次重新训练的 Programmed Training 适配器，见[下文](#按操作步骤完整运行一遍)。第二次测试的费用是按 token 数和目录价估算的，没有读账单。

## 按操作步骤完整运行一遍

**问题。** [操作步骤](../README_CN.md#操作步骤)里的命令，在一个新资源组里从第一次运行 `up.py` 到 `down.py --all`，能不能照写的那样跑通？两种训练方式各出一个适配器，能不能挂在同一个目标部署上？

**方法。** 2026 年 11 月 24 日，从一份新克隆的代码出发，在 East US 2 的一个新资源组里、第二次测试所用的订阅中，按顺序执行了 README 的第 2 到第 7 步，名称都用脚本的默认值。第 3 步两种方式都做了：选项 A 在门户里操作，显示名 `gsm8k`，seed 42；选项 B 运行 `training/programmed_training_sft.py`。第 4 步跑了两次：第一次加 `--adapter-model`，当时门户任务还没有结束；门户任务结束后再跑一次，保留目标部署，加上第二个适配器。`verify.py --full` 对每个适配器各跑一次，所以基础模型把 50 行回答了两遍。两个适配器都是这次重新训练的，不是适配器 A 和 B。门户里的操作由浏览器自动化程序在单独的 Microsoft Edge 配置文件里完成，点击和填写的内容与选项 A 写的相同。

| 步骤 | 命令 | 结果 | 用时 |
|---|---|---|---|
| 2 | `up.py --resource-group <name> --location eastus2` | PASS；Global H100 配额：8 块 GPU 中已用 0 块；没有等待角色分配生效 | 2.8 分钟 |
| 3，选项 B | `programmed_training_sft.py --prepare`，再去掉 `--prepare` 运行同一条命令 | PASS；一个会话，全部 56 个优化步，219,652 个训练 token，训练损失 0.90 → 0.33，验证损失训练前 0.91，2 个 epoch 之后各是 0.41 | 2.5 分钟，然后 8.9 分钟；其中循环本身 6.7 分钟 |
| 3，选项 A | 选项 A 的门户操作 | 成功；任务登记了适配器；6 个优化步；验证损失 0.91 → 0.62 → 0.53；计费 213,000 个训练 token | 从创建到结束 7.1 分钟 |
| 4 | `up.py --deploy --adapter-model <model>=gsm8k-pt`，当时选项 A 还没结束 | PASS；目标部署在请求发出 22.3 分钟后变为 `Succeeded`；适配器部署 68 秒；第一次调用就返回 HTTP 200，没有 HTTP 404 | 24.9 分钟 |
| 4，再一次 | 选项 A 结束后运行同一条命令 | PASS；保留目标部署；第二个适配器部署用了 338 秒；目标部署上有 2 个适配器 | 7.0 分钟 |
| 5 | `verify.py`，第 4 步每跑一次之后各一次 | PASS，所有检查 | 15 秒和 14 秒 |
| 5 | `verify.py --full`，然后 `verify.py --full --adapter qwen38-lora-gsm8k-pt` | PASS，所有检查 | 3.5 分钟和 3.3 分钟 |
| 6 | `examples/chat.py <chat URL> qwen38-lora-gsm8k "A shop sells 12 pens ..."` | 一段解题过程，结论是 12 美元，247 个 completion tokens | 几秒 |
| 7 | `down.py` | PASS；删除了 2 个适配器部署和目标部署 | 5.5 分钟 |
| 7 | `down.py --all` | PASS；删除了项目和账户，清除了软删除的账户，删除了资源组 | 2.9 分钟 |

运行结束后，在脚本之外另做了一次读回：资源组不存在，没有软删除的账户，Global H100 配额 8 块 GPU 中已用 0 块。

| 在 50 行验证数据上测量，两个适配器挂在同一个目标部署上 | 基础模型，第一遍 | `qwen38-lora-gsm8k`，Managed Training | 基础模型，第二遍 | `qwen38-lora-gsm8k-pt`，Programmed Training |
|---|---|---|---|---|
| 返回 HTTP 200 的行 | 50 行中的 50 行 | 50 行中的 50 行 | 50 行中的 50 行 | 50 行中的 50 行 |
| 与同一遍里基础模型回答完全相同的回答 | 不适用 | 50 行中的 0 行 | 不适用 | 50 行中的 0 行 |
| 平均回答长度，completion tokens | 310.8 | 149.7 | 311.3 | 117.1 |
| 在 800 token 上限处被截断的回答 | 50 行中的 2 行 | 50 行中的 0 行 | 50 行中的 2 行 | 50 行中的 0 行 |
| 含训练数据 `####` 标记的回答 | 50 行中的 0 行 | 50 行中的 6 行 | 50 行中的 0 行 | 50 行中的 50 行 |
| 按训练数据的方式结尾（`#### <数字>!!!`）的回答 | 50 行中的 0 行 | 50 行中的 0 行 | 50 行中的 0 行 | 50 行中的 50 行 |
| 答对，自动判分（取回答里的最后一个数）；没有人工阅读 | 50 行中的 39 行 | 50 行中的 44 行 | 50 行中的 39 行 | 50 行中的 42 行 |
| 流式速度，每秒 token 数，第 1 · 2 · 3 次 | 71.9 · 72.0 · 71.6 | 53.2 · 53.2 · 53.1 | 71.9 · 71.8 · 71.9 | 53.1 · 53.2 · 53.1 |
| 首 token 时间，秒，第 1 · 2 · 3 次 | 1.1 · 1.05 · 1.23 | 1.25 · 1.22 · 1.25 | 1.34 · 1.14 · 1.22 | 1.24 · 1.23 · 1.2 |

这些数字说明什么：

- **步骤照写的就能跑通。** `infra/` 和 `training/` 下的脚本每次运行都以 `RESULT: PASS` 结束，`examples/chat.py` 得到了回答，`down.py --all` 之后什么都没剩下。运行中修了一个问题，见下文。
- **两种训练方式产出的适配器用同一组 GPU。** 门户任务的适配器和脚本训练的适配器挂在同一个目标部署上，各自用自己的名称回答；README [结果 3](../README_CN.md#结果-3适配器部署在同一组-gpu-上) 的截图就来自这次运行。
- **在同一个目标部署上，结果 4 的规律重现了。** Managed Training 的适配器把回答缩短到 149.7 个 completion tokens，6 个回答用了标记；Programmed Training 的适配器缩短到 117.1 个，50 个回答全部按训练数据的方式结尾。前两次测试分别是 158.7 和 115.7。两个适配器每秒流式生成 53.1 到 53.2 个 token，基础模型 71.6 到 72.0 个，少了约 26%，与第一次测试里的适配器 A 相同。
- **`Succeeded` 之后没有出现 HTTP 404。** 适配器部署完成后，`Succeeded` 之后 68 秒发出的第一次调用就返回了 HTTP 200；第二次测试里，第一次成功等了 553 秒。
- **第二个适配器部署用了 338 秒**，这些测试里其他适配器部署都在 64 到 78 秒之间。原因不明。
- **在同一个目标部署上，`temperature` 为 0 时基础模型的回答也会变。** 相隔约 4 分钟的两遍里，有 13 行的文本不同（共 50 行）；两遍的自动判分都是 39。

**运行中修复的问题。** 在这个订阅里，Azure Resource Manager 列出资源组里的账户时，第一页是空的，带一个 `nextLink`，账户在下一页上。`infra/foundry.py` 只读第一页，所以 `training/programmed_training_sft.py` 第一次启动时在 3/5 停下，报 `No Foundry account created by this repository in resource group`；`verify.py` 和 `down.py` 用的是同一个查找。现在脚本会顺着 `nextLink` 读到最后一页，有离线测试覆盖，训练会话和之后的每一步都是在修复后运行的；第 2 步和本地准备在修复之前就已经通过。

**按目录价的费用：7.21 到 13.83 美元。** 训练：选项 A 0.64 美元（计费 213,000 个 token），选项 B 约 0.90 美元（219,652 个训练 token）。目标部署每小时 15.82 美元：从 `Succeeded` 到发出删除请求的 21.5 分钟是 5.67 美元；从发出创建请求到删除完成的 46.6 分钟是 12.29 美元。`Succeeded` 之前的时间是否计费、账单本身，都没有核对。

局限：只跑了一次、一个种子、50 行、每行只请求一次；每一遍都先测基础模型，没有交替；回答没有人工阅读；`up.py --train-api` 和 cookbook 安装命令不在这次运行里。

## 部署模板与推测解码

**要回答的问题。** 在 Managed compute 部署上能不能打开推测解码，比如多 token 预测（MTP）？打开之后有多快？

**这项设置在哪里。** 一个 Managed compute 部署由一个模型和一个部署模板创建出来。Learn 的概述页列出了模板定死的内容（推理运行时、加速器的型号和数量、上下文长度、运行时的调优），并且写道：“Choosing a template is the only knob you turn for how a model runs”（见 [Managed compute in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview#deployment-template)）。2026 年 12 月 4 日读到的 Learn 上讲 Managed compute 的页面，都没有提到推测解码。模型目录 `azure-huggingface` 注册表里的模板记录有，而且有两处。以 2026 年 12 月 3 日读到的 Qwen3.8-27B 的 A100 模板为例：说明里有一行 “Speculative decoding: Multi-token prediction with up to 1 draft token per step”；给推理服务的环境变量 `AZ_VLLM_SPECULATIVE_CONFIG` 的值是 `{"method":"mtp","num_speculative_tokens":1}`。H100 模板这两处都没有。按 [Deploy open-source models with managed compute](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-models-managed) 的说明，创建部署的请求有 `model`、`deploymentTemplate`、`acceleratorType` 和 `versionUpgradeOption` 这几个属性，没有哪一个管推测解码。`infra/compare_templates.py templates` 会打印一个模型每个模板的这项设置；Qwen3.8-27B 模型版本 7 在 2026 年 12 月 4 日的列表：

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
- **整个目录的情况一样。** 2026 年 12 月 3 日把目录里全部 449 个部署模板读了一遍，它们属于 154 个模型：其中 22 个模型的 49 个模板有这项设置，这些模型来自 Qwen、GLM、DeepSeek 和 NVIDIA Nemotron 四个系列；4 个 LoRA 模板都没有。每步提出几个 token 也由模板定：19 个模板是 1 个，6 个是 2 个，22 个是 3 个，5 个和 8 个的各有 1 个模板。逐个模型的清单，以及模板卡片对这项选择的说明，见[目录里各模型的推测解码](#目录里各模型的推测解码)。

**方法。** `infra/compare_templates.py run` 给 Qwen3.8-27B 模型版本 7 的三个单 GPU 模板各建了一个部署，Global managed compute，East US 2。每个部署发的都是下面这个请求，只是模板和加速器类型各用各的（这里分成几行显示）：

```http
PUT https://management.azure.com/subscriptions/<subscription>/resourceGroups/<name>
    /providers/Microsoft.CognitiveServices/accounts/<account>
    /managedComputeDeployments/cmp-256k-nvidia-a100?api-version=2026-11-01

{
  "sku": {"name": "GlobalManagedCompute", "capacity": 1},
  "properties": {
    "model": "azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7",
    "deploymentTemplate": "azureml://registries/azure-huggingface/deploymenttemplates/qwen--qwen3-8-27b--256k-nvidia-a100/labels/latest",
    "acceleratorType": "A100_80GB",
    "versionUpgradeOption": "NoAutoUpgrade"
  }
}
```

测试客户端是 Azure 里 Japan East 的一台 Windows 虚拟机，Python 3.13，用 Azure CLI 取 Microsoft Entra token。它调用账户端点（`POST https://<account>.services.ai.azure.com/openai/v1/chat/completions`），`model` 填部署名。每个请求都是流式的，`temperature` 为 0，`max_tokens` 为 600，思考（reasoning）保持默认。每个部署：先发 1 个预热请求，不计入结果；三条提示词各发 3 次，一次一个请求；再用第一条提示词同时发 8 个请求，共 2 轮。三条提示词如下，每条都是请求里唯一的一条用户消息：

| 提示词 | 原文 | 输入 token 数 |
|---|---|---|
| 中文说明，也就是 `verify.py --full` 测速用的那一条 | 请用中文写一段约 300 字的说明：企业在 Azure 上用 Managed Compute 部署开源模型时，怎样根据业务量选择 GPU 型号和实例数。 | 89 |
| 英文说明 | Explain in about 300 words how a company picks the GPU type and the number of instances when it serves an open-source model on Managed Compute. | 84 |
| 英文代码 | Write a Python function that parses an ISO 8601 date-time string into a datetime object without third-party libraries. Include type hints, a docstring and five unit tests. | 89 |

每秒 token 数的算法和 `verify.py` 一样：（completion tokens − 1）÷（流结束的时刻 − 第一个 token 到达的时刻）；completion tokens 包含思考 token。每百万输出 token 的费用 = 每小时目录价 ÷（8 路 × 每个请求每秒 token 数的中位数 × 3,600 秒）× 1,000,000，也就是一个部署的 8 路一直不空闲时，每个 token 摊到的费用。

第 1 次运行在 2026 年 12 月 3 日，用的是脚本的第一版；第 2 次在 2026 年 12 月 4 日，用的是发布出来的脚本。两次都是三个部署一起创建，哪个先能回答就先测哪个，所以两个部署的测量在测试客户端上可能重叠：第 1 次里，H200 的测量有 78 秒落在 H100 的测量期间；第 2 次里，H200 测量的最后 28 秒和 A100 测量的开头重叠。每个部署有自己的实例和 GPU，重叠的测量共用的只是测试客户端和它的网络路径。H100 模板在第 1 次里和别的测量重叠过，在第 2 次里没有，两次的中位数只差 0.2%。

每个部署的速度：

| 哪次运行 | 部署模板；推测解码 | 一次一个请求：每秒 token 数，9 个请求的中位数（最低到最高） | 按提示词分，每秒 token 数：中文说明 · 英文说明 · 英文代码 | 8 个请求同时发：每个请求每秒 token 数，中位数（得到回答的请求数） | 8 路并发时按目录价，美元/百万输出 token |
|---|---|---|---|---|---|
| 第&nbsp;1&nbsp;次 | `256k-nvidia-a100`；MTP，1 个草稿 token | 49.4（24.1 到 50.5） | 47.4 · 49.4 · 50.5 | 42.6（16 个中的 15 个） | 3.22 |
| 第&nbsp;1&nbsp;次 | `256k-nvidia-h100`；没有 | 49.1（49.0 到 49.1） | 49.0 · 49.1 · 49.1 | 46.7（16 个中的 16 个） | 5.88 |
| 第&nbsp;1&nbsp;次 | `256k-nvidia-h200`；MTP，2 个草稿 token | 139.1（126.7 到 144.1） | 126.8 · 139.1 · 143.6 | 118.7（16 个中的 16 个） | 2.66 |
| 第&nbsp;2&nbsp;次 | `256k-nvidia-a100`；MTP，1 个草稿 token | 49.7（47.6 到 50.8） | 47.7 · 49.7 · 50.7 | 41.2（16 个中的 16 个） | 3.33 |
| 第&nbsp;2&nbsp;次 | `256k-nvidia-h100`；没有 | 49.2（49.2 到 49.2） | 49.2 · 49.2 · 49.2 | 46.8（16 个中的 16 个） | 5.87 |
| 第&nbsp;2&nbsp;次 | `256k-nvidia-h200`；MTP，2 个草稿 token | 139.0（124.1 到 146.0） | 125.6 · 139.0 · 143.4 | 121.9（16 个中的 16 个） | 2.59 |

同一批部署的等待时间：

| 哪次运行 | 部署模板；推测解码 | 从创建请求被接受到 `Succeeded`，分钟 | 从 `Succeeded` 到第一次 HTTP 200，秒 | 到第一个 token 的秒数，9 个单独请求的中位数 | 所有得到回答的请求里，等第一个 token 最久的一次，秒 | 一个 600 token 的回答从发出请求到流结束的秒数，9 个单独请求的中位数 |
|---|---|---|---|---|---|---|
| 第&nbsp;1&nbsp;次 | `256k-nvidia-a100`；MTP，1 个草稿 token | 16.7 | 1.3 | 0.93 | 6.94 | 13.1 |
| 第&nbsp;1&nbsp;次 | `256k-nvidia-h100`；没有 | 19.8 | 1.0 | 0.91 | 0.97 | 13.1 |
| 第&nbsp;1&nbsp;次 | `256k-nvidia-h200`；MTP，2 个草稿 token | 19.4 | 1.9 | 1.67 | 3.66 | 6.0 |
| 第&nbsp;2&nbsp;次 | `256k-nvidia-a100`；MTP，1 个草稿 token | 16.1 | 1.3 | 1.21 | 17.21 | 13.2 |
| 第&nbsp;2&nbsp;次 | `256k-nvidia-h100`；没有 | 19.1 | 1.0 | 0.89 | 0.99 | 13.1 |
| 第&nbsp;2&nbsp;次 | `256k-nvidia-h200`；MTP，2 个草稿 token | 14.0 | 2.5 | 1.67 | 5.08 | 6.0 |

怎么看这些数字：

- **带 MTP 的 H200 模板，速度是不带推测解码的 H100 模板的 2.8 倍。** 一次一个请求：每秒 139.1 和 139.0 个 token，对 49.1 和 49.2 个。同时发 8 个请求：每个请求每秒 118.7 和 121.9 个，对 46.7 和 46.8 个，是 2.5 和 2.6 倍。一个 600 token 的完整回答，从发出请求到流结束，两次运行都是 6.0 秒（9 个单独请求的中位数），H100 模板是 13.1 秒，A100 模板是 13.1 和 13.2 秒。也就是比 H100 模板快到 2.2 倍，比流式速度的倍数小，因为第一个 token 来得更晚。它每小时的目录价是 H100 模板的 1.15 倍，所以 8 路并发时每百万输出 token 的费用低 55% 和 56%。
- **带 MTP 的 A100 模板达到了 H100 模板的速度。** 每秒 49.4 和 49.7 个 token，对 49.1 和 49.2 个，每小时价格只有一半；8 路并发时每百万输出 token 的费用低 45% 和 43%。A100 不带 MTP 有多快没有测：这个模型没有这样的模板。
- **不带推测解码，速度和提示词无关；带 MTP 就有关。** H100 模板上两次运行的 18 个单独请求，全部在每秒 49.0 到 49.2 个 token 之间。H200 模板上，三条提示词在第 1 次是 126.8、139.1 和 143.6，第 2 次是 125.6、139.0 和 143.4。提出的 token 要被模型确认才算数；这两次运行没有读取接受率。
- **8 路并发没有把一块 GPU 用满。** 同时发 8 个请求时，每个请求仍有单独请求时 83% 到 95% 的速度。费用那一列按 8 路都不空闲算：只有 1 路时，第 1 次运行里 A100、H100、H200 模板分别是每百万输出 token 22.2、44.7 和 18.2 美元；部署空闲时，每小时的费用也一样。
- **两次运行的结果一致。** 一次一个请求的中位数，两次最多相差 0.6%；同时发 8 个请求的中位数，最多相差 3.3%。
- **H200 模板的第一个 token 来得更晚**：两次的中位数都是 1.67 秒，另外两个模板的中位数是 0.89 到 1.21 秒。这个时间包含从 Japan East 到端点的路径；差别的原因没有查。
- **到 `Succeeded` 用了 14.0 到 19.8 分钟**，之后 1.0 到 2.5 秒就得到了第一个 HTTP 200。上面链接的 Learn 文档说，预配通常需要 10 到 15 分钟；过了 20 分钟还是 `Creating`，就该去查原因。

不顺利的地方：

- **一个慢请求和一个 HTTP 500，都出在第 1 次运行的 A100 模板上。** 英文说明的第二个请求每秒只有 24.1 个 token，用时是其他八个请求的两倍。同时发 8 个请求的第二轮里，有一个请求返回 HTTP 500，内容是 `Failed to serve inference request`；其余 15 个得到了回答。第 2 次运行里这两种情况都没有出现。
- **带 MTP 的两个模板上，有请求等第一个 token 等了很久。** 两次运行里，A100 和 H200 模板上得到回答的 99 个请求中，有 4 个等第一个 token 超过 3 秒：第 1 次运行是 3.7 秒和 6.9 秒，都出在同时发 8 个请求的轮次里；第 2 次运行是 5.1 秒和 17.2 秒，都是单独请求。17.2 秒的那个是 A100 模板上第一个计入结果的请求；它前面那个不计入结果的预热请求，等了 6.9 秒。第一个 token 到了之后，这两个单独请求的流式速度和平时一样，所以每秒 token 数和首 token 时间的中位数都看不出这些等待。H100 模板上得到回答的 50 个请求，第一个 token 都在 0.77 到 0.99 秒之间到达。原因没有查。
- **`temperature` 为 0 时，同一条提示词得到的文本也不总是一样。** 54 个单独请求全部写到了 600 个 token 的上限，其中 51 个只有思考内容。同时发 8 个请求的各轮里，得到回答的 95 个请求中有 20 个在 405 到 451 个 token 时自己结束了，三个模板上都有。所以表里给的是每个请求的速度，不是一整轮的 token 数。

| 哪次运行 | 从第一个创建请求被接受到最后一个部署删完，分钟 | 按目录价，每个部署从 `Succeeded` 到发出删除请求的费用合计，美元 | 按目录价，每个部署从创建请求被接受到删完的费用合计，美元 |
|---|---|---|---|
| 第&nbsp;1&nbsp;次 | 26.2 | 0.75 | 8.56 |
| 第&nbsp;2&nbsp;次 | 26.1 | 0.76 | 7.91 |

每个部署各自测完就删除：测量用了 1.3 到 3.1 分钟，删除用了 1.4 到 5.2 分钟。每次运行结束后，在脚本之外又读了一次，账户上没有列出任何 Managed compute 部署。账单没有核对，所以不知道实际扣费更接近这两个数里的哪一个。

局限：这是部署模板之间的对比，不是单独对比推测解码。除了 GPU 和推测解码的设置，2026 年 12 月 3 日读到的这三个模板记录还有四项服务端设置不同：H100 模板把 `AZ_VLLM_ENABLE_CHUNKED_PREFILL` 和 `AZ_VLLM_ENABLE_PREFIX_CACHING` 设为 `true`，把 `AZ_VLLM_MAX_NUM_SEQS` 设为 256；A100 模板把 `AZ_VLLM_GPU_MEMORY_UTILIZATION` 设为 0.95；H200 模板这四项都没有设。运行时镜像、上下文长度、每个实例 256 个并发请求的上限，三个模板相同。测试客户端只有一个，而且在另一个区域；每个模板一个实例；三条短提示词；每个部署 9 个加 16 个请求；最多 8 路并发；两次运行在相邻的两天。没有比较不同模板回答的文本，测到的 token 几乎都是思考 token。双 GPU 模板、MI300X 模板、Data Zone 和其他模型都没有测。

### 目录里各模型的推测解码

**问题。** 目录里哪些模型自带推测解码，在哪些模板上，每步提出几个草稿 token？

**方法。** 读模型目录 `azure-huggingface` 注册表里全部部署模板的记录，每个模型取最新版本，共 154 个模型、449 个模板；2026 年 12 月 3 日读了一次，2026 年 12 月 4 日又读了一次。模板的环境变量 `AZ_VLLM_SPECULATIVE_CONFIG` 写了方法，就算设置了推测解码；表里的方法和草稿 token 数就是这个变量里 `method` 和 `num_speculative_tokens` 的原值。两次读到的都是同样的 49 个模板。读全目录的脚本不在本仓库里；`python infra/compare_templates.py templates --model <name>` 可以列出一个模型各模板的这项设置。

| 目录里的模型 | 设置了推测解码的模板：模型名之后的模板名 · 方法 · 每步草稿 token 数 | 设置了的模板数／该模型的模板数 |
|---|---|---|
| [`DeepSeek-V4.1-Flash`](https://ai.azure.com/catalog/models/deepseek-ai--deepseek-v4.1-flash) | `512k-amd-4xmi300x` · dspark · 3<br>`512k-nvidia-4xh200` · dspark · 3 | 2／4 |
| [`DeepSeek-V4.1-Flash-1017`](https://ai.azure.com/catalog/models/deepseek-ai--deepseek-v4.1-flash-1017) | `1m-nvidia-4xh200` · dspark · 3 | 1／5 |
| [`DeepSeek-V4-Flash-0731`](https://ai.azure.com/catalog/models/deepseek-ai--deepseek-v4-flash-0731) | `512k-amd-4xmi300x` · dspark · 3<br>`512k-amd-8xmi300x` · dspark · 3<br>`512k-nvidia-2xh200` · dspark · 3<br>`512k-nvidia-8xh100` · dspark · 3 | 4／6 |
| [`GLM-4.6`](https://ai.azure.com/catalog/models/zai-org--glm-4.6) | `198k-nvidia-8xh100` · mtp · 1<br>`198k-nvidia-8xh200` · mtp · 1 | 2／3 |
| [`GLM-4.7`](https://ai.azure.com/catalog/models/zai-org--glm-4.7) | `198k-nvidia-8xh100` · mtp · 1<br>`198k-nvidia-8xh200` · mtp · 1 | 2／3 |
| [`GLM-4.7-Flash`](https://ai.azure.com/catalog/models/zai-org--glm-4.7-flash) | `198k-nvidia-2xa100` · mtp · 1<br>`198k-nvidia-2xh100` · mtp · 1<br>`198k-nvidia-h200` · mtp · 1 | 3／4 |
| [`GLM-4.7-FP8`](https://ai.azure.com/catalog/models/zai-org--glm-4.7-fp8) | `198k-amd-4xmi300x` · mtp · 1<br>`198k-nvidia-4xh200` · mtp · 1<br>`198k-nvidia-8xa100` · mtp · 1<br>`198k-nvidia-8xh100` · mtp · 1 | 4／4 |
| [`GLM-5.2-FP8`](https://ai.azure.com/catalog/models/zai-org--glm-5.2-fp8) | `512k-amd-8xmi300x` · mtp · 3 | 1／2 |
| [`GLM-5.3-Flash`](https://ai.azure.com/catalog/models/zai-org--glm-5.3-flash) | `512k-nvidia-4xh200` · mtp · 3 | 1／4 |
| [`NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-lightning-30b-a3b-bf16) | `256k-nvidia-2xh100` · nemotron_h_mtp · 3<br>`256k-nvidia-4xh100` · nemotron_h_mtp · 3<br>`256k-nvidia-h100` · nemotron_h_mtp · 3<br>`256k-nvidia-h200` · nemotron_h_mtp · 1 | 4／6 |
| [`NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-super-vl-120b-a12b-bf16) | `512k-nvidia-4xa100` · mtp · 3<br>`512k-nvidia-4xh100` · mtp · 3<br>`512k-nvidia-4xh200` · mtp · 3 | 3／3 |
| [`NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-NVFP4`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-super-vl-120b-a12b-nvfp4) | `512k-nvidia-2xa100` · mtp · 3<br>`512k-nvidia-2xh100` · mtp · 3<br>`512k-nvidia-a100` · mtp · 3 | 3／6 |
| [`NVIDIA-Nemotron-3.5-Transcribe-30B-A4B`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3.5-transcribe-30b-a4b) | `64k-nvidia-h100` · mtp · 8 | 1／1 |
| [`NVIDIA-Nemotron-3-Super-120B-A12B-BF16`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3-super-120b-a12b-bf16) | `512k-nvidia-4xa100` · mtp · 3<br>`512k-nvidia-4xh100` · mtp · 3 | 2／2 |
| [`NVIDIA-Nemotron-3-Ultra-550B-A55B-NVFP4`](https://ai.azure.com/catalog/models/nvidia--nvidia-nemotron-3-ultra-550b-a55b-nvfp4) | `256k-nvidia-8xh100` · nemotron_h_mtp · 5 | 1／2 |
| [`Qwen3.5-35B-A3B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-35b-a3b) | `256k-nvidia-2xa100` · mtp · 3 | 1／4 |
| [`Qwen3.5-397B-A17B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-397b-a17b) | `256k-amd-8xmi300x` · mtp · 3<br>`256k-nvidia-8xh100` · mtp · 1 | 2／3 |
| [`Qwen3.5-4B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-4b) | `256k-nvidia-h200` · mtp · 2 | 1／4 |
| [`Qwen3.5-9B`](https://ai.azure.com/catalog/models/qwen--qwen3.5-9b) | `256k-amd-mi300x` · mtp · 1<br>`256k-nvidia-h200` · mtp · 1 | 2／4 |
| [`Qwen3.6-27B`](https://ai.azure.com/catalog/models/qwen--qwen3.6-27b) | `256k-amd-mi300x` · mtp · 1<br>`256k-max256seqs-nvidia-a100` · mtp · 1<br>`256k-nvidia-2xa100` · mtp · 2<br>`256k-nvidia-h200` · mtp · 2 | 4／6 |
| [`Qwen3.6-27B-FP8`](https://ai.azure.com/catalog/models/qwen--qwen3.6-27b-fp8) | `256k-nvidia-a100` · mtp · 1<br>`256k-nvidia-h200` · mtp · 2 | 2／3 |
| [`Qwen3.8-27B`](https://ai.azure.com/catalog/models/qwen--qwen3.8-27b) | `256k-nvidia-2xa100` · mtp · 2<br>`256k-nvidia-a100` · mtp · 1<br>`256k-nvidia-h200` · mtp · 2 | 3／10 |

从这张表能看出：

- **449 个模板里有 49 个，154 个模型里有 22 个。** 这 22 个模型来自 DeepSeek、GLM、NVIDIA Nemotron 和 Qwen 四个系列。方法是 `mtp` 的有 37 个模板，`nemotron_h_mtp` 的有 5 个（都是 Nemotron 模型），`dspark` 的有 7 个（都是 DeepSeek 模型）。
- **每步提出几个 token 由模板定。** 19 个模板每步提出 1 个，6 个提出 2 个，22 个提出 3 个，还有一个是 5 个、一个是 8 个。请求改不了这个数。
- **大多数模型只有部分模板设置了。** 22 个模型里只有 4 个是所有模板都设置了；其余 18 个要看选哪个模板，比如 Qwen3.8-27B：1 × A100、2 × A100 和 1 × H200 带 MTP，H100 和 MI300X 不带（[结果 5](../README_CN.md#结果-5推测解码mtp由部署模板决定)）。
- **LoRA 模板都没有设置。** 目录里能挂 LoRA 适配器的 4 个模板都没有设置推测解码，所以挂适配器的部署运行时不带它。
- **有两张卡片写了 MTP，记录里却没有设置。** `qwen--qwen3-5-35b-a3b--256k-nvidia-h200` 和 `nvidia--nvidia-nemotron-3-ultra-550b-a55b-nvfp4--256k-nvidia-4xh200` 的卡片在调优一栏写了 "Multi-token prediction speculative decoding"，分别是 2 个和 3 个推测 token，但两条记录都没有 `AZ_VLLM_SPECULATIVE_CONFIG`，也没有别的变量设置它。这两个模板都没有部署过，所以不知道哪边是对的；表里按记录计数。
- **有一张卡片说明了为什么不开。** `deepseek-ai--deepseek-v4-1-flash--512k-nvidia-8xh200` 的卡片写道："DSpark speculative decoding is left off as it lowers throughput on prompts that share a cached prefix, despite faster per-request decoding."（DSpark 推测解码没有开：它虽然让单个请求解码更快，但在共享已缓存前缀的提示词上会降低吞吐。）在负载下，结果 6 在 Qwen3.8-27B 上也看到 MTP 的优势缩小：带 MTP 的 H200 模板，1 个请求时是 H100 模板的 2.8 倍，128 路并发时只有 1.3 倍（见[负载](#负载1-到-128-路并发)）。

局限：只读了记录。这些模板里，本仓库只部署过 Qwen3.8-27B、Qwen3.6-27B 和 Qwen3.6-27B-FP8 的模板（结果 5 和 6）。这张表说明每个模板设置了什么，不说明它跑多快，也不说明提出的 token 被接受的比例。

## 提速手段

**问题。** 在负载下，什么能让 Managed compute 上的部署更快？快多少？

**测试环境。** 2026 年 12 月 4 日的两轮测试，用的是第一次测试的 Foundry 账户，East US 2，Global managed compute，测试客户端就是结果 5 的那台，在 Japan East。第 1 轮 10:27 到 11:08，用 [`levers/run1/bench.py`](../levers/run1/bench.py) 同时创建五个部署：结果 5 的三个单 GPU 模板（Qwen3.8-27B，模型版本 7），开两个实例的 1 × H100 模板，以及 2 × H100 上的 LoRA 模板（模型版本 3），挂适配器 A 和用 `Text-Bug-Detection` 训练的适配器。第 2 轮 17:05 到 18:47，用 [`levers/run2/bench2.py`](../levers/run2/bench2.py)：2 × H100 模板（张量并行 2），测采样设置用的 A100、H100 和 H200 模板，以及 H200 上 BF16 和 FP8 两个版本的 Qwen3.6-27B。其中三个 H200 部署 40 分钟内都没离开 `Creating`，所以 [`bench2_fallback.py`](../levers/run2/bench2_fallback.py) 在 H100 和 A100 上重做了 FP8 对比，在 2 × A100 模板上重做了采样设置，[`over90.py`](../levers/run2/over90.py) 又在单独的一个 A100 部署上重做了 90 秒检查。每个部署的创建请求都和[部署模板与推测解码](#部署模板与推测解码)里给出的一样，只换成各自的模板；两个实例的那个部署 `capacity` 是 2。

**方法。** 所有请求都是流式的，`temperature` 为 0，发到账户端点，`model` 设为部署名称。

- **负载。** 每一档 60 秒，1、8、32、64、128 个工作线程各自一个接一个地发请求：最多 600 个 token，思考保持默认，提示词是结果 5 的提示词前面加一行唯一的内容，这样没有请求能命中缓存的前缀。总每秒 token 数统计的是所有请求在这 60 秒里产出的输出 token；每百万输出 token 的成本是每小时目录价除以一小时按这个速度产出的 token 数。
- **前缀缓存。** 一个约 8K token、一个约 33K token 的系统提示词，各先发一次（没有缓存），再用同样的开头发三次，最后用长度相同、开头不同的提示词发两次作对照。这些请求只要 16 个 token，关闭思考；来自缓存的 token 数取响应里的 `usage.prompt_tokens_details.cached_tokens`。
- **路由。** 25 条提示词，各有一个约 6,300 token 的开头，分 3 轮发，每轮重新打乱顺序：一次没有其他流量，一次旁边有 16 个后台请求。第二阶段里，[`t2_key.py`](../levers/run1/t2_key.py) 同时发出同样的探测请求，每条提示词带自己的 `prompt_cache_key`。
- **长提示词。** 16 个工作线程先流式输出 30 秒；然后来了两个约 105K token 的提示词，相隔 20 秒。每个流式分块到达的时间都记了下来。
- **FP8。** 上面的负载测试、单独一个 134K token 的提示词，以及本仓库 GSM8K 的 50 道验证题（非流式，最多 800 个 token）。

### 负载：1 到 128 路并发

| 模板，一个实例 | 并发请求数 | 总每秒 token 数，所有请求合计 | 单个回答每秒 token 数，中位数 | 首 token：中位数 · p90 · 最长，秒 | 得到回答 / 发出 | 按目录价每百万输出 token 的美元数 |
|---|---|---|---|---|---|---|
| `256k-nvidia-a100`：A100，MTP 1 | 1 | 46 | 49.7 | 0.8 · 0.8 · 0.8 | 5/5 | 23.89 |
| `256k-nvidia-a100`：A100，MTP 1 | 8 | 312 | 44.6 | 0.9 · 1.8 · 19.7 | 38/38 | 3.52 |
| `256k-nvidia-a100`：A100，MTP 1 | 32 | 950 | 31.7 | 1.0 · 1.5 · 5.5 | 100/100 | 1.15 |
| `256k-nvidia-a100`：A100，MTP 1 | 64 | 1,204 | 25.7 | 1.8 · 22.1 · 24.7 | 162/162 | 0.91 |
| `256k-nvidia-a100`：A100，MTP 1 | 128 | 1,204 | 25.6 | 26.1 · 48.0 · 53.7 | 226/226 | 0.91 |
| `256k-nvidia-h100`：H100，无 MTP | 1 | 46 | 49.1 | 0.9 · 0.9 · 0.9 | 5/5 | 48.17 |
| `256k-nvidia-h100`：H100，无 MTP | 8 | 325 | 46.4 | 0.9 · 1.9 · 10.0 | 38/38 | 6.76 |
| `256k-nvidia-h100`：H100，无 MTP | 32 | 1,198 | 40.3 | 0.9 · 1.1 · 17.0 | 127/127 | 1.83 |
| `256k-nvidia-h100`：H100，无 MTP | 64 | 1,992 | 34.0 | 1.2 · 1.3 · 15.7 | 254/254 | 1.10 |
| `256k-nvidia-h100`：H100，无 MTP | 128 | 2,622 | 30.2 | 1.5 · 21.2 · 21.3 | 309/309 | 0.84 |
| `256k-nvidia-h200`：H200，MTP 2 | 1 | 100 | 138.4 | 1.7 · 1.7 · 1.9 | 11/11 | 25.28 |
| `256k-nvidia-h200`：H200，MTP 2 | 8 | 740 | 124.8 | 1.7 · 1.8 · 16.9 | 78/78 | 3.42 |
| `256k-nvidia-h200`：H200，MTP 2 | 32 | 2,244 | 95.7 | 1.0 · 1.8 · 25.5 | 247/247 | 1.13 |
| `256k-nvidia-h200`：H200，MTP 2 | 64 | 3,620 | 70.1 | 1.1 · 1.8 · 25.1 | 417/417 | 0.70 |
| `256k-nvidia-h200`：H200，MTP 2 | 128 | 4,490 | 39.0 | 1.1 · 2.0 · 17.3 | 506/506 | 0.56 |

怎么看：

- **总每秒 token 数随请求数增长，直到 GPU 满载。** H100 模板从 46 涨到 2,622，57 倍；H200 模板从 100 涨到 4,490；A100 模板从 46 涨到 1,204，64 路以后不再增长。单个回答会变慢：H100 模板上从每秒 49.1 个 token 降到 30.2 个，慢 1.6 倍。
- **负载下 H200 模板的领先缩小了。** 1 个请求时它的回答是 H100 模板的 2.8 倍快，128 路时只有 1.3 倍。从 8 路并发起，它每百万输出 token 的成本最低；1 个请求时 A100 模板最低（23.89 美元，H200 是 25.28 美元）。
- **GPU 满载之前，首 token 都在 1 秒左右。** 1 到 32 路时，三个模板的中位数在 0.8 到 1.7 秒之间。128 路时，A100 模板的中位数到了 26.1 秒，H100 模板的 p90 到了 21.2 秒。
- **三个模板都有首 token 长等待。** 8 路并发时最长的等待就已经是：A100 模板 19.7 秒，H100 模板 10.0 秒，H200 模板 16.9 秒，而中位数在 0.9 到 1.7 秒之间。H100 模板没有 MTP，所以这些长等待不只是 MTP 造成的。原因没有查。

### 张量并行 2 和第二个实例

| 2026 年 12 月 4 日实测 | `256k-nvidia-h100`：1 × H100，1 个实例 | `256k-nvidia-2xh100`：2 × H100，TP2 | TP2 ÷ 1 × H100 | `256k-nvidia-h100`：1 × H100，2 个实例 |
|---|---|---|---|---|
| 目录价，美元/小时 | 7.91 | 15.82 | 2.0 倍 | 15.82 |
| 1 个请求：首 token，秒 | 0.9 | 0.9 | – | 未测 |
| 1 个请求：回答每秒 token 数 | 49.1 | 85.5 | 1.7 倍 | 未测 |
| 32 路并发：首 token 中位数，秒 | 0.9 | 0.9 | – | 0.8 |
| 32 路并发：单个回答每秒 token 数 | 40.3 | 68.5 | 1.7 倍 | 44.3 |
| 32 路并发：总每秒 token 数 | 1,198 | 1,965 | 1.6 倍 | 1,308 |
| 128 路并发：首 token p90，秒 | 21.2 | 1.4 | – | 未测 |
| 128 路并发：总每秒 token 数 | 2,622 | 5,299 | 2.0 倍 | 未测 |
| 128 路并发：每百万输出 token 的美元数 | 0.84 | 0.83 | – | 未测 |
| 单独一个 134K token 的提示词：首 token，秒 | 18.8 | 11.4 | – | 未测 |

- **TP2 单个回答快 1.7 倍**，1 个请求和 32 路并发时都是：单独时每秒 85.5 个 token，对 49.1；32 路时 68.5，对 40.3。模型权重分在两块 GPU 上，每生成一个 token，每块 GPU 只读一半。
- **128 路并发时 TP2 撑得住。** 一块 H100 时请求要排队：首 token 的 p90 是 21.2 秒。TP2 有两块 GPU 的显存，首 token 的 p90 是 1.4 秒，每秒产出 5,299 个 token，对 2,622：价格是 2 倍，产出也是 2.0 倍，所以每百万输出 token 的成本不变（0.83 对 0.84 美元）。TP2 读 134K token 的提示词也更快：首 token 11.4 秒，对 18.8 秒。
- **第二个实例能同时服务更多请求，单个回答不变快。** 它是另一份完整的模型，有自己的 GPU。32 路并发时一块 H100 还没满（首 token 0.9 秒），第二个实例能分担的不多：解码的每一步不管服务几个请求都要读一遍全部权重（这是我们的推断），所以分成 16 + 16 之后，单个回答只快一点。单个回答每秒 44.3 个 token，对 40.3；总量每秒 1,308 对 1,198，多 9%。同样两块 H100，TP2 是 1,965。一个实例满载后，两个实例预计能服务两倍的请求；两个实例上的 128 路并发没有测。
- 这两个模板还有一项设置不同：1 × H100 模板把同时处理的序列上限设为 256（`AZ_VLLM_MAX_NUM_SEQS`），2 × H100 模板没有设这个上限。

### 回答流式输出时来了一个长提示词

| 16 个回答流式输出时来一个长提示词 | `256k-nvidia-h100`：1 × H100 | `256k-nvidia-2xh100`：2 × H100，TP2 |
|---|---|---|
| 长提示词：首 token，秒 | 13.9 和 13.9 | 8.7 和 8.8 |
| 与它的预填充重叠的流式回答 | 32/96 | 48/144 |
| 流式分块之间的间隔 p99：平时 → 预填充期间，秒 | 0.05 → 1.00 | 0.04 → 0.58 |
| 预填充期间最长的间隔，秒 | 1.89 | 0.76 |
| 单个流式回答每秒 token 数：平时 → 预填充期间 | 44.6 → 24.1 | 75.1 → 41.4 |

- TP2 读长提示词快 1.6 倍：8.7 和 8.8 秒，对 13.9 和 13.9 秒。
- 读长提示词期间，正在流式输出的回答会停顿：两个分块之间最长的间隔，一块 H100 是 1.89 秒，TP2 是 0.76 秒；平时的 p99 最多 0.05 和 0.04 秒。它们的速度从每秒 44.6 降到 24.1 个 token（一块 H100），从 75.1 降到 41.4（TP2）。不想让长文档拖慢在线对话，可以用 TP2（每小时价格翻倍），或者把两类流量分到不同部署上，后者没有测。
- 两个模板都把 `AZ_VLLM_ENABLE_CHUNKED_PREFILL` 设为 `true`：长提示词分块读入，穿插在解码步之间，所以正在输出的回答只是短暂停顿，而不是停满 13.9 秒。关掉它会停多久，没有测。

### 前缀缓存和 `prompt_cache_key`

| 模板，一个实例 | 同样约 8K token 的开头：第一个请求 → 后三个，秒（来自缓存的 token） | 同样约 33K token 的开头：第一个请求 → 后三个，秒（来自缓存的 token） | 对照组，开头不同，秒：8K · 33K |
|---|---|---|---|
| `256k-nvidia-a100`：A100，MTP 1 | 3.1 → 1.2（8,000） | 11.0 → 1.6（32,800） | 3.1 · 11.1 |
| `256k-nvidia-h100`：H100，无 MTP | 1.9 → 1.2（8,320） | 4.6 → 1.6（33,280） | 1.8 · 4.6 |
| `256k-nvidia-h200`：H200，MTP 2 | 3.2 → 1.7（8,320） | 6.4 → 3.2（33,280） | 2.4 · 5.9 |

- 三个模板上，开头相同的那三个请求都命中了缓存（每个响应里的缓存 token 数可以证明），首 token 更快；对照请求没有缓存 token，也没有变快。共享的开头越长，收益越大：H100 模板上约 8K token 时从 1.9 秒降到 1.2 秒，约 33K 时从 4.6 秒降到 1.6 秒。
- 前缀缓存是服务端默认：H200 和 A100 模板没有设置 `AZ_VLLM_ENABLE_PREFIX_CACHING`，缓存 token 数说明运行时默认就会缓存。

| 2 个实例，25 条提示词，各有 6,300 token 的开头 | 命中缓存：第 2 个请求 | 命中缓存：第 3 个请求 |
|---|---|---|
| 没有其他流量 | 25/25 | 25/25 |
| 16 个后台请求 | 10/25 | 18/25 |
| 16 个后台请求 + `prompt_cache_key` | 25/25 | 25/25 |

- 两个实例、没有其他流量时，每个后续请求都命中了缓存。旁边有 16 个后台请求时，第 2 个请求 25 个里有 10 个命中，第 3 个请求 25 个里有 18 个；带 `prompt_cache_key` 的请求在同一时间、同样的负载下发出，两次都是 25 个里命中 25 个。命中缓存的后续请求首 token 用了 1.01 秒，没命中的 1.49 秒（负载下第二轮的中位数）。
- 8 段对话、每段 4 轮，后面 24 轮里有 16 轮命中了前面几轮的缓存。
- 在响应里标明了实例的请求中（响应头 `azureml-model-session`），两个实例分别回答了 130 个和 52 个，所以路由两个实例都用到了。

### FP8 权重

| Qwen3.6-27B 模板 | 1 个请求：回答每秒 token 数 | 128 路并发：总每秒 token 数 | 128 路并发：首 token 中位数 / p90，秒 | 128 路并发：每百万输出 token 的美元数 | 单独一个 134K token 的提示词：首 token，秒 | GSM8K：50 道答对几道 |
|---|---|---|---|---|---|---|
| 1 × H100 · BF16 | 49.1 | 2,839 | 1.2 / 20.7 | 0.77 | 18.3 | 39 |
| 1 × H100 · FP8 | 82.6 | 3,881 | 1.2 / 1.4 | 0.57 | 14.4 | 40 |
| 1 × A100 · BF16 | 50.8 | 1,262 | 24.9 / 45.7 | 0.87 | 62.6 | 39 |
| 1 × A100 · FP8 | 82.5 | 1,392 | 2.3 / 42.3 | 0.79 | 74.7 | 40 |

- **单个回答**：H100 上快 1.7 倍（每秒 49.1 到 82.6 个 token），A100 上快 1.6 倍（50.8 到 82.5）。每个权重从 2 个字节变成 1 个字节，每生成一个 token 要读的字节减半。
- **H100 上 128 路并发**：总吞吐从每秒 2,839 涨到 3,881 个 token，首 token 的 p90 从 20.7 秒降到 1.4 秒，每百万输出 token 的成本从 0.77 降到 0.57 美元。A100 上总吞吐涨得少，从 1,262 到 1,392。
- **单独一个 134K token 的提示词**：H100 上首 token 从 18.3 秒降到 14.4 秒，A100 上却从 62.6 秒升到 74.7 秒。
- **GSM8K**：两种 GPU 上，FP8 都答对 50 道里的 40 道，BF16 答对 39 道；50 道题里有 49 道的判定相同。按[回答怎么判分](TESTING_CN.md#回答怎么判分)自动判分，没有人工阅读。
- **还有什么不同**：A100 上两个模板只差运行时镜像的修订号（1 和 5）。H100 上 FP8 模板还把同时处理的序列上限设为 512（BF16 模板是 256），每步最多批处理 16,384 个 token，并用镜像的第 5 版；128 路时的提升有一部分可能来自这些设置。两个模板都没有设置 FP8 的 KV 缓存，所以这里只是权重量化。Managed compute 不报告 GPU 显存；“FP8 给请求留出了更多显存”是我们从首 token 时间和总吞吐推断出来的。

### MTP 模板上的采样设置

| 模板，一次一个请求 | `temperature` 0：每秒 token 数 | 模型卡的思考模式设置：每秒 token 数（相对 `temperature` 0） | 非思考模式设置：每秒 token 数（相对 `temperature` 0） |
|---|---|---|---|
| `256k-nvidia-a100`：A100，MTP 1 | 49.1 | 45.7（0.93 倍） | 47.5（0.97 倍） |
| `256k-nvidia-2xa100`：2 × A100，MTP 2 | 100.8 | 91.6（0.91 倍） | 90.2（0.90 倍） |
| `256k-nvidia-h100`：H100，无 MTP | 49.2 | 48.8（0.99 倍） | 48.8（0.99 倍） |

Qwen3.8-27B 模型卡的思考模式设置是 `temperature` 1.0、`top_p` 0.95、`top_k` 20、`min_p` 0、`presence_penalty` 0；非思考模式是 `temperature` 0.7、`top_p` 0.8、`top_k` 20、`min_p` 0、`presence_penalty` 1.5，并关闭思考。端点拒绝 `top_k`，所以 `top_k` 和 `min_p` 都没有发。用了采样设置，两个 MTP 模板的速度降到 `temperature` 0 时的 0.90 到 0.97 倍；不带 MTP 的 H100 模板降到 0.99 倍。下一个 token 是采样出来、而不是取概率最高的那个时，提出的草稿 token 被确认的机会更少（这是我们的推断）。H200 模板没有测到：它的部署一直没离开 `Creating`。

### 适配器和基础模型在同一个部署上

| LoRA 模板，2 × H100 | 一次一个请求：每秒 token 数 | 8 路并发，只发给这个模型 | 8 路并发，分给全部三个 |
|---|---|---|---|
| 基础模型 | 72.5 | 66.5 | 49.1 |
| 适配器 A，用 GSM8K 训练 | 53.6 | 52.1 | 48.9 |
| 用 `Text-Bug-Detection` 训练的适配器 | 53.6 | 未测 | 48.8 |

LoRA 模板和结果 1 到 4 一样是 2 × H100、模型版本 3。一次一个请求时，基础模型每秒 72.5 个 token，每个适配器 53.6 个。8 路并发只发给基础模型时，每路 66.5；分给基础模型和两个适配器时，每路都是 48.8 到 49.1，基础模型也一样。

### 模板卡片上看不出来的事

- **回答不会在 90 秒时被截断。** 模板记录把 `requestTimeout` 设为 `PT1M30S`。在 A100 模板上，一个最多 12,000 个 token 的流式请求跑了 267.7 秒，一个最多 8,000 个 token 的非流式请求跑了 170.5 秒；都返回 HTTP 200，都停在 token 上限。第一次尝试让模型在关闭思考的情况下数到 3000，只生成了 103 个 token 就自己停了；之后换成一个需要长时间思考的问题重做。
- **`top_k` 会被拒绝。** 返回 HTTP 400，内容是 `"code":"unrecognized_request_argument","message":"Unrecognized request argument supplied: top_k"`，尽管模型卡推荐 `top_k` 20；`temperature`、`top_p` 和 `presence_penalty` 都能用。
- **结构化输出可用。** 带 JSON schema 时 5 个回答全部合法；带工具定义时 5 个回答都用正确的参数调用了工具；每个请求约 1.7 秒。不带 schema、只要求 JSON 时，返回的 JSON 包在 Markdown 代码块里。

### 哪项模板设置对应哪个提速手段

| 模板记录里的设置（`AZ_VLLM_…`） | 提速手段 | `256k-nvidia-h200`：取值，或（服务端默认） | `256k-nvidia-h100`：取值，或（服务端默认） | 449 个模板里设置它的个数 |
|---|---|---|---|---|
| `TENSOR_PARALLEL_SIZE` | GPU 并行（TP） | 1 | 1 | 222 |
| `SPECULATIVE_CONFIG` | 推测解码 | mtp, 2 | （默认关） | 49 |
| `ENABLE_PREFIX_CACHING` | 前缀缓存 | （默认开） | true | 40 |
| `ENABLE_CHUNKED_PREFILL` | 预填充调优 | （默认开） | true | 46 |
| `MAX_NUM_SEQS` | 批处理：最多同时处理的请求 | （默认值） | 256 | 84 |
| `KV_CACHE_DTYPE` | KV 缓存量化 | （默认关） | （默认关） | 52 |
| `MAX_MODEL_LEN` | 上下文长度，token | 262,144 | 262,144 | 334 |

括号里的值表示模板里没有这一行，按服务端默认值运行。（默认开）：前缀缓存，上面 H200 模板请求的缓存 token 数可以证明；分块预填充，vLLM V1 只要可行就默认开启（[vLLM 文档 Optimization and Tuning](https://docs.vllm.ai/en/latest/configuration/optimization/)，2026 年 12 月 14 日读取）。（默认关）：推测解码，只有模板设置了才会启用；KV 缓存量化，默认保持模型自己的数据类型。（默认值）：`MAX_NUM_SEQS`，用运行时自己的上限；两个模板的请求设置里还都把每个实例的并发请求上限设为 256（`maxConcurrentRequestsPerInstance`）。计数覆盖目录里全部 449 个模板，2026 年 12 月 4 日用一个不在本仓库里的脚本读取。

部署怎么运行由三层决定：服务端默认值；模板，覆盖默认值；你的客户端代码，创建请求里写模型、模板、GPU 类型和实例数，每次调用可以设 `temperature`、`top_p`、`max_tokens` 和 `prompt_cache_key`。请求改不了模板里的设置；要改，只能换一个模板部署。

### 预期、未实测：KV 缓存量化和 AMD 算子

[BRK246](https://ignite.microsoft.com/en-US/sessions/BRK246) 列出的提速手段里，有两个在 Managed compute 上测不了：请求开关不了它们；同一模型、同样 GPU 的两个模板里，没有只差其中一项的（2026 年 12 月 4 日的模板记录里，两项都找不到这样的一对）；这两轮测试也没有 MI300X 部署。下面是根据公开文档和模型卡给出的预期效果：

| 提速手段和模板设置 | 改变的是什么 | 预期效果 | 出处 | 目录 449 个模板里设置了的 |
|---|---|---|---|---|
| KV 缓存量化（FP8）：`AZ_VLLM_KV_CACHE_DTYPE` | 每个请求缓存的键和值，每个值从 2 字节变成 1 字节 | 同样的 KV 缓存显存能放两倍的 token，显存占满之前能容纳更多并发请求或更长的提示词 | vLLM 文档 [Quantized KV Cache](https://docs.vllm.ai/en/latest/features/quantization/quantized_kvcache.html)：它 "enables you to store more tokens in memory, leading to improved throughput and support for longer context windows"（能在显存里存更多 token，从而提高吞吐、支持更长的上下文）；2026 年 12 月 14 日阅读 | 52 个，其中 51 个是 `fp8`、1 个是 `fp8_e4m3`；Qwen3.8-27B 的 10 个模板都没有 |
| 硬件优化的算子（AMD AITER）：`VLLM_ROCM_USE_AITER` | MI300X 上 AMD 的融合算子；`AZ_VLLM_ATTENTION_BACKEND` 设为 `ROCM_AITER_FA` 时，注意力算子也换成它的 | Llama、Mistral、Qwen 这类多头注意力模型用 `ROCM_AITER_FA` 注意力后端，每秒 token 数是旧的 `ROCM_ATTN` 的 2.7 到 4.4 倍 | AMD ROCm 文档 [vLLM V1 performance optimization](https://rocm.docs.amd.com/en/latest/how-to/rocm-for-ai/inference-optimization/vllm-optimization.html) 的注意力后端选择一节；2026 年 12 月 14 日阅读 | 41 个，属于 32 个模型；Qwen3.8-27B 的 4 个 MI300X 模板都设置了，而且都用 `ROCM_AITER_FA` |

对 Qwen3.8-27B 意味着什么：

- **每个 token 的键和值。** 模型卡写的是 64 层，排布为 16 × (3 × (Gated DeltaNet → FFN) → 1 × (Gated Attention → FFN))。只有 16 个门控注意力（Gated Attention）层为每个 token 保存键和值，有 4 个 KV 头，头维度 256：16 层 × 2（键和值）× 4 个头 × 256 × 2 字节 = 65,536 字节，即 16 位下每个 token 64 KiB，FP8 下 32 KiB。262,144 个 token 的完整上下文，键和值在 16 位下占 16 GiB，FP8 下占 8 GiB。48 个 Gated DeltaNet 层为每个请求保存的状态不随提示词变长（这是我们对模型卡的理解）。
- **AMD 的算子。** AMD 的数字是注意力算子的。Qwen3.8-27B 64 层里只有 16 层用这种注意力，所以预计在这个模型上提升更小（这是我们的推断）。它在 2 × MI300X 上的两个模板是每块 GPU 一份模型（`AZ_VLLM_DATA_PARALLEL_SIZE` 为 2），不是张量并行。
- **要实测需要什么。** 只差这一项设置的两个部署，目前目录里没有；或者在自己的 GPU 上跑 vLLM，把这项设置开、关各测一次，用你预计的并发量和提示词长度。

### 不顺利的地方

- 第 2 轮的三个 H200 部署在创建请求发出 40 分钟后仍是 `Creating`，而正在创建的部署删不掉（HTTP 409）；能删的时候马上删了。FP8 对比和采样设置在替补批次里换到 H100 和 A100 上重做。
- 两个实例的部署上 32 路并发时，160 个请求里 156 个得到了回答：3 个返回 HTTP 503，1 个返回 HTTP 200 但没有算作得到回答。
- 第一次 90 秒检查只生成了 103 个 token 就停了，换到单独的部署上重做，见上文。

| 轮次 | 部署 | 从运行开始到结束，分钟 | 按目录价从 `Succeeded` 算到每个部署发出删除请求，美元 | 按目录价从创建请求被接受算到每个部署删完，美元 |
|---|---|---|---|---|
| 第&nbsp;1&nbsp;轮 | 5 | 41 | 8.98 | 28.03 |
| 第&nbsp;2&nbsp;轮 | 12，其中 3 个没有到 `Succeeded` | 102 | 8.26 | 68.98 |

68.98 美元里有 35.54 美元属于那三个一直停在 `Creating` 的 H200 部署。账单没有核对。

局限：每组对比只跑了一次，一天、一个区域，测试客户端只有一个，而且在另一个区域。提示词是合成的：三条短提示词前面各加一行唯一内容，共享开头和长提示词用的是生成的填充文本；测到的 token 大多是思考 token。被比较的模板不只差那一项，各节都写明了差别。没有测的：在同一个模板上开关 MTP、KV 缓存量化或分块预填充，MI300X 上 AMD 的算子，每个实例超过 2 块 GPU 或超过 2 个实例，两个实例上的 128 路并发，以及第 2 轮的 H200 模板。两轮的逐请求记录没有公开；表格用到的汇总在 [`levers/run1/results/`](../levers/run1/results/) 和 [`levers/run2/results/`](../levers/run2/results/)。

## 在 Foundry 之外训练的适配器：Bring your own weights

**问题。** 从 2026 年 12 月 16 日起，Microsoft Learn 有了 Bring your own weights（预览）的文档：从 Managed compute 目录里的模型微调出的权重，以完整的 SafeTensors 文件上传，在 Managed compute 上用那个目录模型的部署模板部署。在 Foundry 之外训练的适配器，要先合并进它的基础模型（[Bring your own weights to managed compute](https://learn.microsoft.com/en-us/azure/foundry/concepts/custom-weights-managed-compute)）。对一个在我们自己的 GPU 上训练的 LoRA 适配器，这条路走不走得通？合并后的模型，回答是不是和用同样设置、在 Programmed Training 里训练的适配器 B 一样？不合并，适配器能不能直接部署？

<img src="../images/test-topology-byow-zh.png" width="900" alt="结果 7 的测试拓扑。Spain Central 的一台 GPU 虚拟机（Standard_NC40ads_H100_v5，一块 H100 NVL；Linux，Python 3.12.3，PyTorch 2.16.0，PEFT 0.22.0）训练并合并适配器，再用 AzCopy 经 HTTPS 把合并后的模型传到 East US 2 一个 Foundry 项目给出的上传地址，这个项目在另一个订阅里，写入密钥来自测试客户端。项目里有两个模型版本：合并后的模型注册为 FullWeight，适配器注册为 LoRA，基础模型都是版本 7；注册时 Foundry 把合并后的模型与版本 7 比对，结果是 validated_with_warnings。Global managed compute 用 1 × H100 模板部署合并后的模型，以及作为对照的目录版本 7；未合并适配器的 LoRA 目标部署（2 × H100）能回答，适配器部署请求返回 HTTP 400。GPU 实际所在区域没有确定。测试客户端是 Japan East 的一台 Windows 虚拟机，Python 3.13，用 Azure CLI 登录，负责注册、部署和发送 50 行数据。依次是：训练，56 个优化步，用时 7.4 分钟；合并，77 秒；上传，55.6 GB 用时 14 秒；注册，17.6 秒后可见；部署，注册后 610 秒发出，26.4 分钟后 Succeeded；对比，结尾与训练数据一致的回答 50 行对 0 行。第 1 到 3 步在虚拟机上计时，第 4 到 6 步在测试客户端上计时。">

**在哪里运行。**

| 环节 | 在哪里 | 软件 |
|---|---|---|
| 训练和合并 | Spain Central 的一台 Azure 虚拟机 `Standard_NC40ads_H100_v5`，一块 NVIDIA H100 NVL；所有文件都在它的本地 NVMe 盘上 | Linux，Python 3.12.3，PyTorch 2.16.0（CUDA 13.2），Transformers 5.27.1，PEFT 0.22.0；脚本在 [`byow/`](../byow/) |
| 上传 | 从这台虚拟机上传到 Foundry 项目给出的上传地址 | AzCopy |
| 注册、部署和对比 | 测试客户端：Japan East 的一台 Windows 虚拟机，用 Azure CLI 登录；访问 East US 2 的 Foundry 账户和项目，与训练用的虚拟机不在同一个订阅 | Python 3.13 |
| 部署 | Global managed compute，模板 `qwen--qwen3-8-27b--256k-nvidia-h100`：一个实例、一块 H100 80 GB。未合并的适配器用 `infra/foundry.py` 为适配器目标部署选的 LoRA 模板 `qwen--qwen3-8-27b--lora-256k-nvidia-2xh100`：一个实例、两块 H100 80 GB | 模板自带的运行时 |

**方法。**

- **基础权重和数据。** Hugging Face 上提交 `37561816e66b5b9153b1b64c10968c18c1e6f4a0` 的 `Qwen/Qwen3.8-27B`，27,781,427,952 个 BF16 参数，分在 18 个分片文件里。目录里模型版本 7 的记录写的是同一个 Hugging Face 模型，但没有写提交号，所以两者文件是否完全相同没有核对；注册时 Foundry 与版本 7 的比对，权重结构和分词器都通过了（见下文）。数据是本仓库固定的两个 GSM8K 文件。
- **训练。** 用适配器 B 的设置：LoRA rank 32，alpha 32，不用 dropout，作用在语言模型的 q、k、v、o、gate、up 和 down 投影上（256 个权重矩阵，159,383,552 个可训练参数）；batch size 16，2 个 epoch，即 56 个优化步；学习率从 0.0001 线性降到零；AdamW，betas 为 0.9 和 0.95；种子 42；只对回答部分的 token 计算损失。每行数据用模型自带的对话模板、`enable_thinking=False` 渲染。适配器 B 用的是 cookbook 的渲染器，所以两次训练打分的 token 序列略有不同，验证数据上分别是 6,176 和 6,170 个回答 token：两者的损失值很接近，但不完全在同一个尺度上。
- **合并。** 对 256 个权重中的每一个，用 FP32 算出更新量 alpha ÷ rank × B × A，加到基础模型里同名的张量上，以 BF16 存回基础模型自己的分片文件。其余张量和所有配置、分词器文件保持原样。分片旁边只保留 Learn 为检查点列出的文件；对话模板文件、处理器配置、README 和许可证文件都不放。检查在上传之前完成。
- **注册。** 合并后的目录注册为项目里的 `FullWeight` 模型版本，基础模型 `azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7`，用的是 `azd ai models create` 的三个调用：申请上传地址，用 AzCopy 复制文件，再用带 `derivedModelInformation.baseModel` 的请求体注册。虚拟机上没有 Azure 登录，所以第一和第三个调用由已登录的测试客户端发出，复制由虚拟机完成。测试客户端的两个调用由 [`byow/register.py`](../byow/register.py) 发出，复制由 [`byow/upload.sh`](../byow/upload.sh) 完成；命令见[重做结果 7](TESTING_CN.md#重做结果-7部署自己训练的适配器)。
- **部署和对照。** 这个模型版本部署在 1 × H100 模板上，`versionUpgradeOption` 为 `OnceNewDefaultVersionAvailable`。对照组是目录里的版本 7，用同一个模板，在合并后的模型能回答之后创建。
- **未合并的适配器。** 合并之前的适配器文件，以 `LoRA` 模型版本注册，基础模型相同，带上适配器的 LoRA 设置。先在 LoRA 模板上创建版本 7 的目标部署；它回答了一次对话调用之后，为这个版本发出一个适配器部署请求，挂到这个目标上，请求和 `infra/foundry.py` 为适配器 A、B 发出的相同。这些请求由 [`byow/try_unmerged_adapter.py`](../byow/try_unmerged_adapter.py) 发出，它最后删除了目标部署。
- **对比。** 用适配器各节的方法，同样 50 行：system 和 user 两轮，`temperature` 0，`reasoning_effort` `"none"`，`max_tokens` 800，每次 4 个请求；先合并后的模型，再目录模型。用 [TESTING_CN.md](TESTING_CN.md#回答怎么判分) 的自动判分；训练数据的结尾是回答以 `#### <数字>!!!` 结束。两个部署由 [`byow/deploy_compare.py`](../byow/deploy_compare.py) 创建，数据也由它发送。

| 步骤，2026 年 12 月 18 日 | 实测 |
|---|---|
| 准备虚拟机环境 | 76 秒：Python 环境、两个数据文件，以及从 Hugging Face 下载基础模型的 18 个分片 |
| 训练 | 56 步，用时 442.8 秒，包括加载模型和三次验证；GPU 显存最多用了 68.8 GiB。验证损失第一步之前 0.862，第 1 个 epoch 之后 0.41，结束时 0.408；训练损失第一步 0.80，最后一步 0.42 |
| 适配器在虚拟机上回答的三行验证数据 | 3 个都以 `#### <数字>!!!` 结尾 |
| 合并和检查 | 76.6 秒，没有不通过的检查：1,199 个张量里，256 个有改动，943 个与基础模型相同；7 个配置和分词器文件逐字节相同；18 个分片加 7 个其他文件，共 55,586,018,828 字节。合并后模型的验证损失 0.409，适配器为 0.408，相差 0.1% |
| 上传 | 25 个文件、55,586,018,828 字节，用时 14 秒 |
| 注册 | 发出请求 17.6 秒后能读到这个版本。类别 `DataOnly`；与基础模型的比对结果 `validated_with_warnings`：文件包、权重结构和分词器 `pass`，配置 `warning`，发现项 `GenericArchitectureRules`，字段 `config.json:model_type`，原文是 "No architecture-specific rules exist for this model definition; it was compared with the generic structural rules."（这种模型定义还没有专门的规则，只按通用的结构规则比对） |
| 第一次部署请求 | 注册后 23 秒发出；被接受 155 秒后变成 `Failed`。活动日志给出的原因是 `ByowSnapshotMaterializationFailed`，“has no usable reserved hash reference”。之后 6.5 分钟内用这个名称发出的 11 个创建请求都返回 HTTP 409 |
| 第二次部署请求 | 注册后 610 秒用新名称发出；26.4 分钟后 `Succeeded`。2 秒后的第一次对话调用返回 HTTP 200，`model` 为 `qwen--qwen3.8-27b` |
| 未合并的适配器 | 注册为 `LoRA`，发出请求 17.4 秒后能读到；类别 `DataOnly`，记录里没有与基础模型的比对。它的 LoRA 目标部署在请求发出 22.5 分钟后 `Succeeded`，3 秒后能回答。适配器部署请求被 HTTP 400 拒绝，消息是 `Base model not found.`，而这个版本的记录里写着基础模型是版本 7 |

<img src="../images/portal-byow-models.png" width="900" alt="Foundry 门户，Build，Models，Models 标签：两个架构为 qwen--qwen3.8-27b 的模型，合并后的模型为 Full weight model，未合并的适配器为 LoRA adapter。">

项目的 Models 标签，2026 年 12 月 19 日：合并后的模型列为 Full weight model，未合并的适配器列为 LoRA adapter，架构都是 `qwen--qwen3.8-27b`。

<img src="../images/portal-byow-adapter.png" width="900" alt="Foundry 门户，Models 标签：未合并适配器的详情面板，版本 2，LoRA adapter，基础模型 qwen--qwen3.8-27b；Artifact validation 为 Not applicable：Claimed-base artifact validation currently applies to full-weight models；Artifact classification 为 Data only。">

未合并适配器的详情，版本 2：Artifact validation 为 Not applicable，原文是“Claimed-base artifact validation currently applies to full-weight models.”（与声明的基础模型比对的校验，目前只适用于完整权重的模型）；它的记录里也没有与基础模型的比对（见上表）。

注册后 Foundry 给合并版本的记录里 `artifactProfile` 这一部分，即 `register.py commit` 打印的原文，省略了两个内容哈希、时间，以及这条发现的 message 和 remediation；上表和下面第一点引用了这两句：

```json
"artifactProfile": {
  "category": "DataOnly",
  "signals": [],
  "baseModelValidation": {
    "selectedBase": "azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7",
    "resolvedBase": "azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7",
    "ruleset": "byow-full-claimed-base-min-v1",
    "parserVersion": "byow-artifact-parser-v1",
    "status": "validated_with_warnings",
    "checks": {"package": "pass", "configuration": "warning",
               "weightStructure": "pass", "tokenizer": "pass"},
    "findings": [
      {"code": "GenericArchitectureRules", "kind": "warning", "subject": "config.json:model_type"}
    ]
  }
}
```

| 在 50 行验证数据上测得，两边都用 1 × H100 模板 | 目录模型，版本 7 | 合并后的模型：我们的适配器合并进版本 7 |
|---|---|---|
| 返回 HTTP 200 的行数 | 50 行中的 50 行 | 50 行中的 50 行 |
| 与另一边完全相同的回答 | 50 行中的 0 行 | 50 行中的 0 行 |
| 平均回答长度，completion tokens | 311.2 | 121.1 |
| 在 800 token 上限处被截断的回答 | 50 行中的 2 行 | 50 行中的 0 行 |
| 带训练数据 `####` 标记的回答 | 50 行中的 0 行 | 50 行中的 50 行 |
| 结尾与训练数据一致（`#### <数字>!!!`）的回答 | 50 行中的 0 行 | 50 行中的 50 行 |
| 答对，自动判分（取回答里的最后一个数）；没有人工阅读 | 50 行中的 39 行 | 50 行中的 44 行 |

合并后的模型对验证数据第 1 行的回答，题目是“John buys a box of 40 light bulbs. He uses 16 of them and then gives half of what is left to a friend. How many does he have left?”：

```text
He has 40-16=<<40-16=24>>24 light bulbs left.
He gives away 24/2=<<24/2=12>>12 light bulbs.
He has 24-12=<<24-12=12>>12 light bulbs left.
#### 12!!!
```

这些数字说明什么：

- **在 Foundry 之外训练的适配器，以完整权重的形式到了 Managed compute 上。** 训练、合并、注册和部署都完成了，合并后的模型能回答。Foundry 在注册时拿文件和基础模型比对：结构和分词器没有变化；它还没有针对这种架构的规则，所以配置是按通用规则比对的。这个警告说的是检查本身，不是文件：`config.json` 和基础模型的逐字节相同；发现项给出的处理建议也写着，它 "does not establish training ancestry or deployment support"（既不证明权重是从这个基础模型训练来的，也不证明能部署）。能不能用，要看部署结果。
- **不合并，适配器部署会被拒绝。** 适配器能以 `LoRA` 版本注册进去，但作为适配器挂到同一基础模型版本、正在运行的目标部署上时被拒绝了，和 Learn 对这次预览的说明一致：在 Foundry 之外训练的适配器，只能合并后用自己的 GPU 部署。错误消息说找不到基础模型，而这个版本的记录里写着基础模型，所以这条消息并不表示注册时漏了基础模型。
- **回答来自合并后的权重。** 合并后的模型 50 个回答都以 `#### <数字>!!!` 结尾；同一模板上的目录模型，50 个回答没有一个这样结尾，也没有一个带 `####` 标记。响应里的 `model` 字段分不出两者：都是 `qwen--qwen3.8-27b`。
- **效果和适配器 B 一样。** 用同样的数据和设置，适配器 B 的 50 个回答也都这样结尾，平均 115.7 个 completion token；合并后的模型平均 121.1 个。合并既没有改变验证损失（适配器 0.408，合并后 0.409），也没有改变回答的格式。按自动判分，合并后的模型答对 50 行中的 44 行，目录模型答对 39 行；只有合并后的模型答对的有 7 行，只有目录模型答对的有 2 行（双侧符号检验，p = 0.18），不能说准确率有差别；回答没有人工读过。
- **注册和部署之间要等一等。** 注册后 23 秒发出的部署失败了，610 秒后发出的成功了。Learn 的排错表给出了原因：大权重注册后的完整性处理还没做完。失败的名称在之后发请求的 6.5 分钟里一直返回 HTTP 409；没有试过删除那个失败的部署。

局限：一个适配器、一个基础模型、一个模板，一天里的一次运行，50 行数据，只有自动判分，没有人工阅读回答。合并后的模型和目录模型是先后测的，先测合并后的模型。适配器 B 跑在基础模型版本 3、2 × H100 的 LoRA 模板上，合并后的模型跑在版本 7、1 × H100 的模板上：和适配器 B 的比较是两次运行之间的比较，不是受控对照。训练用的机器在 Spain Central，账户在 East US 2；部署的 GPU 实际在哪个区域运行，这次测试没有确认。未合并的适配器只试了一次：一个目标部署、一个请求。没有比较速度：回答不是流式返回的，两边回答的长度也不同。

| 这次运行的耗时和费用 | |
|---|---|
| 虚拟机上的工作：准备环境、训练、合并、上传 | 10.2 分钟，按 Spain Central `NC40ads H100 v5` 每小时 9.07 美元的目录价是 1.54 美元。虚拟机从发出开机请求到释放完成共开了 108 分钟：最多 16.32 美元 |
| 注册 | 17.6 秒；本身不收费 |
| 部署到 `Succeeded` | 26.4 分钟 |
| Managed compute：合并后的模型和对照组 | 每块 H100 每小时 7.91 美元：两个能回答的部署，从 `Succeeded` 算到发出删除请求是 3.34 美元；每个部署从创建请求被接受算到删完是 18.34 美元，包括失败的第一次部署 |
| Managed compute：未合并适配器的 LoRA 目标部署 | 两块 H100，每小时 15.82 美元：从 `Succeeded` 算到发出删除请求是 0.03 美元，从创建请求被接受算到删完（29.5 分钟）是 7.77 美元。账单没有核对 |

## Foundry 训练出的适配器能不能下载

**问题。** Managed Training 或 Programmed Training 训练出的适配器，文件能不能下载下来，拿到 Foundry 之外运行？Learn 的 REST 参考里有 [Get model asset credentials](https://learn.microsoft.com/en-us/azure/foundry/reference/rest/models-get-credentials)（2026 年 10 月 20 日更新）：`POST {endpoint}/models/{name}/versions/{version}/credentials?api-version=v1`，带请求头 `Foundry-Features: Models=V1Preview`，请求体里写明存储地址 `blobUri`，返回一个模型版本背后存储的临时读取凭据，也就是一个 SAS URL。这一页没有说它是否适用于由 Foundry 训练注册的模型。

**方法。**

- **在哪里。** 第二次测试在 East US 2 的那个 Foundry 项目；2026 年 12 月 22 日项目里有 8 个模型，全部由 Foundry 训练注册。运行时通过 Azure CLI 以一个托管标识登录，它在那里唯一的角色是项目所在订阅上的 Contributor。
- **发了哪些请求。** [`download/check_download.py`](../download/check_download.py) 读取项目的模型列表，对记录里写着 `managedBy` `FineTuning` 的每个模型，把申请凭据的请求发三次：用模型记录里的地址（`blobUri`），用同一地址加结尾斜杠，用这个地址所在的容器。它记录每个回答的 HTTP 状态和错误；Foundry 如果返回了凭据，只会记录凭据的权限和到期时间。
- **能下载**的意思是：至少有一个回答是 HTTP 200，而且凭据允许读取，即权限 `sp` 里有 `r`。

| 项目里的模型（发布时的写法） | 注册它的训练 | 注册日期（UTC） | 3 个请求得到的回答 |
|---|---|---|---|
| `model_<training 1>-final` | 一个 Managed Training 任务，在门户里用本仓库的示例数据提交，种子 42，其余用默认设置 | 2026 年 12 月 4 日 | HTTP 400 `UserError`，3 次中 3 次 |
| `model_<training 2>-1` | 一个 Programmed Training 会话：用 cookbook 的 `math_rl_azure_sdk` 配方在 GSM8K 上做强化学习 | 2026 年 11 月 23 日 | HTTP 400 `UserError`，3 次中 3 次 |
| `model_<training 2>-2` | 同一个会话 | 2026 年 11 月 23 日 | HTTP 400 `UserError`，3 次中 3 次 |
| `model_<training 2>-final` | 同一个会话 | 2026 年 11 月 23 日 | HTTP 400 `UserError`，3 次中 3 次 |
| `model_<training 3>-28` | 一个 Programmed Training 会话：在 GSM8K 上做监督训练 | 2026 年 12 月 5 日 | HTTP 400 `UserError`，3 次中 3 次 |
| `model_<training 3>-final` | 同一个会话 | 2026 年 12 月 5 日 | HTTP 400 `UserError`，3 次中 3 次 |
| `model_<training 4>-28` | 第二次测试的 Programmed Training 会话 | 2026 年 11 月 23 日 | HTTP 400 `UserError`，3 次中 3 次 |
| `model_<training 4>-final` | 同一个会话；这个检查点就是适配器 B | 2026 年 11 月 23 日 | HTTP 400 `UserError`，3 次中 3 次 |

每条记录都写着 `weightType` `LoRA`、`managedBy` `FineTuning`、`systemManaged` `true`，基础模型是 `qwen--qwen3.8-27b` 版本 3。适配器 B 的三个回答，按脚本打印的样子，见[重做结果 8](TESTING_CN.md#重做结果-8检查适配器能不能下载)；全部 24 个回答都在 [`download/results/download_check.json`](../download/results/download_check.json)。同一天还用脚本的草稿跑过两次，发的是同样的 24 个请求，得到的回答也一样。

这些数字说明什么：

- **同一种拒绝，24 次。** 每个回答都是 HTTP 400，错误码 `UserError`，消息“BlobUri is invalid for the asset in request.”，后面是 `assetId`（模型的 ID）和 `blobUri`（这个请求发出的地址）。地址的三种写法得到的回答一样，所以拒绝和地址怎么写无关。回答里写出了资产和地址，说明服务先把请求对应到了这个适配器，然后才拒绝。
- **针对资产，不针对调用方。** 状态码是 400，不是 401 或 403。换一个角色会不会得到别的回答，没有测。
- **文件在训练服务的存储里。** 8 个地址都在同一个存储账户的同一个容器里，这个存储账户不在项目所在订阅的 20 个存储账户之中。第一次测试的项目在另一个 Microsoft Entra 租户和订阅里，按记录（没有发布），它的 6 个适配器也在这个存储账户里，只是容器不同。
- **文档讲的是部署，不是下载。** Learn 的 [Adapter deployment overview](https://learn.microsoft.com/en-us/azure/foundry/concepts/adapter-deployment-overview)（2026 年 11 月 17 日更新）只适用于“LoRA adapters produced as the output of fine-tuning in Foundry”，讲的是它们在 Managed compute 上的适配器部署。cookbook 的[评估与采样指南](https://github.com/microsoft-foundry/fine-tuning/blob/295bda3136a2bbc8d3c095d23ca65ae5c3c7e9c6/programmed_training/docs/evaluation-and-sampling.md)（2026 年 12 月 22 日时的最新提交）写着它的工作流“keep checkpoints in the service”，还写着：“Do not invent a download/export API”。Programmed Training 的 SDK `azure-ai-finetuningsessions` 1.0.0b1 有 12 个 REST 路由：会话、单个会话及其结束、心跳和请求状态、训练步骤 `forward_backward` 和 `optim_step`、采样，以及检查点的列出、读取、保存和采样。它的检查点记录只有 ID、类型和时间；没有一个路由返回检查点的文件。

局限：一个项目，8 个适配器都属于同一个基础模型 Qwen3.8-27B 版本 3，一天，一个身份。申请凭据的请求是预览 API，它的参考页没有说它服务哪些模型。没有测：其他基础模型的适配器，比如 gpt-oss-120b；其他身份或角色，包括训练这些适配器的用户本人；其他租户里的项目；脚本的 `--resource-group` 用法，它找的是 `infra/up.py` 创建的项目；以及 Microsoft 支持能不能应要求导出适配器。

| 这次运行的用时和费用 | |
|---|---|
| 24 个申请读取凭据的请求 | 33 秒，在一个列出项目模型的请求之后 |
| 资源 | 没有创建或修改任何资源；没有启动计算 |

## 各次运行的用时和费用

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

端到端运行时，目标部署在请求发出 22 分钟后变为 `Succeeded`，68 秒后的第一次调用直接得到了回答；两个适配器部署分别用了 68 秒和 338 秒，`down.py` 删除全部三个部署用了 5.5 分钟。按目录价，整次运行的费用是 7.21 到 13.83 美元：两次训练，加上目标部署的时长，从 `Succeeded` 到发出删除请求是 21.5 分钟，从发出创建请求到删除完成是 46.6 分钟。每一步的用时和费用见[按操作步骤完整运行一遍](#按操作步骤完整运行一遍)。

结果 5 的模板对比，从第一个创建请求被接受到最后一个部署删完，第 1 次用了 26.2 分钟，第 2 次用了 26.1 分钟。六个部署里，到 `Succeeded` 用了 14.0 到 19.8 分钟，测量用了 1.3 到 3.1 分钟，删除用了 1.4 到 5.2 分钟。按目录价，一次运行的费用是 0.75 和 0.76 美元（每个部署从 `Succeeded` 算到发出删除请求），或者 8.56 和 7.91 美元（每个部署从创建请求被接受算到删完）；没有核对账单。

结果 6 的两轮测试，从开始到结束分别用了 41 分钟（5 个部署）和 102 分钟（12 个部署，其中 3 个没有到 `Succeeded`）。有记录的 13 个部署到 `Succeeded` 用了 13.0 到 27.6 分钟。按目录价，第一轮的费用是 8.98 美元（每个部署从 `Succeeded` 算到发出删除请求），或者 28.03 美元（从创建请求被接受算到删完）；第二轮是 8.26 或 68.98 美元，其中 35.54 美元属于那三个一直停在 `Creating`、最后被删掉的 H200 部署。没有核对账单。

结果 7 的那次运行，虚拟机实际工作 10.2 分钟：准备环境 76 秒，训练 7.4 分钟，合并 77 秒，上传 14 秒；按 Spain Central 每小时 9.07 美元的目录价是 1.54 美元。虚拟机从发出开机请求到释放完成共开了 108 分钟，最多 16.32 美元。注册用了 17.6 秒，部署到 `Succeeded` 用了 26.4 分钟。按每块 H100 每小时 7.91 美元，合并后的模型和作对照的目录模型，从 `Succeeded` 算到发出删除请求是 3.34 美元，从创建请求被接受算到删完是 18.34 美元（包括失败的第一次部署）。测试未合并的适配器又用了一个两块 H100 的目标部署，共 29.5 分钟，最多 7.77 美元。账单没有核对。

结果 8 的那次运行，先发一个请求列出项目里的模型，再在 33 秒内发完 24 个申请读取凭据的请求；它不创建任何资源，也不启动计算。

费用：部署一小时加一次 Managed Training 训练，按目录价共 16.46 美元；训练的目录价见[训练的价格和区域](../README_CN.md#训练的价格和区域)，部署的见[部署到 Managed compute](../README_CN.md#部署到-managed-compute)。`up.py` 在创建任何资源之前，会读取当前目录价并打印出来。
