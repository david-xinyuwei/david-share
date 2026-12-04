# 实现效果详情：测试环境、方法和完整表格

[English](RESULTS.md) · 返回 [README](../README_CN.md)

本页给出 README [实现效果](../README_CN.md#实现效果)里五个结果背后的测试环境、方法、完整表格和局限。每个数字是怎么取的、重做这些检查的命令，见 [TESTING_CN.md](TESTING_CN.md)。

## 测试环境

在 East US 2 做了两次测试，各用一个 Foundry 账户和各自的目标部署：Qwen3.8-27B 模型版本 3 加 LoRA 部署模板，Global managed compute，一个实例、2 × H100 80 GB。两次都用本仓库的 GSM8K 示例（449 行训练数据，50 行验证数据），LoRA rank 32。

- **第一次测试，2026 年 11 月 22、23 日：适配器 A，Managed Training。** 在门户提交的一个监督微调任务，默认训练设置，种子 42，训练出的就是适配器 A。同样的数据和设置还通过 API 提交过一次，它的用时见[耗时与费用](../README_CN.md#耗时与费用)，它的适配器没有部署。另一个适配器用同样的设置训练，数据是 [`microsoft-foundry/fine-tuning`](https://github.com/microsoft-foundry/fine-tuning) 里的另一套示例 `Text-Bug-Detection`，和适配器 A 部署在同一个目标部署上，没有参与对比。下面的对比和测速针对的都是适配器 A。
- **第二次测试，2026 年 11 月 23 日：适配器 B，Programmed Training。** 训练循环在测试客户端上运行，所在的另一个账户的订阅已获得 Programmed Training 的访问权限。
- **端到端运行，2026 年 11 月 24 日：README 的操作步骤。** 在 East US 2 的一个新资源组和新账户里，把两种训练各重新做一次，两个适配器挂在同一个目标部署上；见[按操作步骤完整运行一遍](#按操作步骤完整运行一遍)。
- **模板对比，2026 年 12 月 3 日和 4 日：结果 5。** `infra/compare_templates.py` 的两次运行，用的是第一次测试的那个 Foundry 账户，模型版本 7 的三个单 GPU 部署模板，不带适配器；见[部署模板与推测解码](#部署模板与推测解码)。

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

第 7 行这道题，以及基础模型和两个适配器各自的回答，见 README 的[结果 4](../README_CN.md#结果-4适配器改变的是回答方式不是答对率)。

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

**这项设置在哪里。** 一个 Managed compute 部署由一个模型和一个部署模板创建出来。Learn 的概述页列出了模板定死的内容（推理运行时、加速器的型号和数量、上下文长度、运行时的调优），并且写道：“Choosing a template is the only knob you turn for how a model runs”（见 [Managed compute in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/concepts/managed-compute-overview#deployment-template)）。2026 年 12 月 4 日读到的 Learn 上讲 Managed compute 的页面，都没有提到推测解码。模型目录 `azure-huggingface` 注册表里的模板记录有，而且有两处。以 2026 年 12 月 3 日读到的 Qwen3.8-27B 的 A100 模板为例：说明里有一行 “Speculative decoding: Multi-token prediction with up to 1 draft token per step”；给推理服务的环境变量 `AZ_VLLM_SPECULATIVE_CONFIG` 的值是 `{"method":"mtp","num_speculative_tokens":1}`。H100 模板这两处都没有。按 [Deploy open-source models with managed compute](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-models-managed) 的说明，创建部署的请求有 `model`、`deploymentTemplate`、`acceleratorType` 和 `versionUpgradeOption` 这几个属性，没有哪一个管推测解码。`infra/compare_templates.py templates` 会打印一个模型每个模板的这项设置；Qwen3.8-27B 的列表在 README 的[结果 5](../README_CN.md#结果-5推测解码mtp由部署模板决定) 里。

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
