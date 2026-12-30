# 测试说明

[English](TESTING.md) · 返回 [README](../README_CN.md)

本页说明仓库里每项检查证明了什么、回答怎么判分、README 里的数字是怎么测的，以及哪些没有测。重做结果 5 到 8 的命令也在本页。

## 四种检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 只要 Python | 脚本自己的判断：哪些训练任务有可部署的适配器、用 `--adapter-model` 指定的模型哪些会被部署、适配器部署怎么命名、会话保存的检查点和训练日志怎么读、回答怎么判分、回执什么时候算 PASS、部署模板设置了什么、模板对比的各项数字怎么算、对比在什么情况下会在创建任何资源之前停下、它的 `stop` 命令删除什么；对结果 6 的提速测试脚本：它们自带的离线检查、没有账户时在任何调用之前停下、README 里的数字与按已发布的结果摘要重新算出的数字一致；对结果 7 的脚本：训练设置、合并检查，以及 README 里取自其结果的数字；对结果 8 的下载检查：它检查哪些模型、地址的三种写法、拒绝怎么记录、返回的凭据不会被保存，以及发布的结果里没有账户相关的值、README 里的数字取自这个结果 | Azure 是否接受这些请求 |
| Programmed Training 的本地准备 | `<cookbook python> training/programmed_training_sft.py --resource-group <name> --prepare` | cookbook 的 Python 环境；不登录 Azure，约 3 分钟 | 两个示例文件的 SHA-256 与固定值一致；每一行渲染后不超过 2,048 个 token，并且有可训练的回答 token；会话的训练计划：每个 epoch 28 批、每批 16 行，共 56 个优化步；目录价 | 你的订阅能不能开会话；训练出的适配器怎么样 |
| 部署检查 | `python infra/verify.py --resource-group <name>` | 一个已部署的环境（存在期间 GPU 一直计费） | 从公网端点看：目标部署和适配器部署都是 `Succeeded`，基础模型能回答，每个适配器能回答、且提供服务的模型与基础模型不同，不存在的名称会被拒绝 | 适配器是否带来改进 |
| 完整对比 | `python infra/verify.py --resource-group <name> --full` | 同一个部署；在部署检查之外再发 100 次对比调用和 6 次流式调用，约 5 分钟 | 在 50 行验证数据上，适配器给出的回答与基础模型不同；回答长度；流式速度 | 准确率，见[回答怎么判分](#回答怎么判分) |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

61 个测试不调用任何服务。它们把真实服务响应的结构（任务对象、项目里的模型、部署模板的记录、请求记录）喂给脚本，检查脚本做出的判断。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `DeployableAdapters` | 7 | 任务成功但没有登记适配器时，不算可部署；通过任务能找到适配器；任务指向项目里不存在的模型时跳过；运行中和失败的任务跳过；同名时取最新的任务；别的基础模型的适配器被排除；一个目标最多 8 个适配器 |
| `AdapterNames` | 3 | 门户里的显示名优先于任务后缀；字母、数字、`.`、`_`、`-` 之外的字符被替换；没有名称时退回到任务 ID，且不超过 64 个字符 |
| `NamedAdapters` | 7 | 用 `--adapter-model` 指定的项目模型按标签部署，不需要训练任务；不给标签时用模型名称；名称不存在、或者不是 LoRA 模型时脚本停下；基础模型不同的模型也会让脚本停下；指定的适配器排在任务的适配器前面；被指定的模型只列一次；两个适配器得到同一个部署名称时脚本停下 |
| `Sessions` | 2 | 会话最后一个检查点是按项目模型上的会话标签找到的，没有这个标签的模型不会被取；训练日志的汇总数出优化步、训练 token 和验证次数 |
| `Scoring` | 5 | 能读出示例数据的参考答案格式；有 `####` 标记时以标记后的数字为准；没有标记时取最后一个数字；回答里没有数字不算对；正确答案后面还有别的数字时会被判错（下面说的已知缺陷） |
| `Receipts` | 2 | 每一步都通过，回执才是 PASS；空回执不算 PASS |
| `Endpoints` | 4 | chat 路由在账户端点上；Azure Resource Manager 的 URL 带着测试过的 API 版本；适配器 ID 取自任务的 Managed compute 选项；列表第一页为空时，会顺着 `nextLink` 读到它指向的那一页 |
| `Templates` | 5 | 从模板记录里读出推测解码的设置、每个实例的 GPU 数、上下文长度、运行时镜像和是否支持 LoRA；模板没有这项设置时报告为 none；设置按“方法加草稿 token 数”打印；一个模型有哪些模板取自它的版本记录；对比用的部署按模板名称的最后一段命名，不超过 64 个字符 |
| `Comparison` | 8 | 汇总取中位数，失败的请求不计入；每百万输出 token 的成本等于每小时价格除以全部并发流一小时产出的 token 数；没有价格或者没有回答时不给成本；计划里每个模板对应一个部署，并带上它的价格；配额不够时 `run` 在创建任何资源之前停下，同名部署已经存在时也停下；`stop` 只删除对比用的部署，不动别的；还有对比部署没删掉时 `stop` 报失败 |
| `Levers` | 5 | `levers/run1/selftest.py` 和 `levers/run2/bench2.py selftest` 自带的离线检查通过；不设三个 `LEVERS_` 变量时，`levers/run1/bench.py preflight` 在任何调用之前停下，并报出这三个变量名；`levers/` 里的 8 个结果摘要不含订阅 ID 和账户端点，账户和项目写作 `<account>` 和 `<project>`；README.md 和 README_CN.md 里结果 6 的三组对比，与按这些摘要重新算出的值一致（1 路和 128 路并发时的总吞吐、一块 H100 与 TP2 的单个回答速度、BF16 与 FP8）；16 个脚本都能编译 |
| `Byow` | 6 | 结果 7 在 `byow/` 里的六个 Python 文件能编译，三个 shell 脚本以 `#!/usr/bin/env bash` 开头；脚本读取的每个 `BYOW_` 变量，两种语言的页面里都写到了；`train_lora.py` 里的训练设置（rank、alpha、batch size、epoch 数、学习率、种子）与 `train_summary.json` 一致，并记录了 56 个优化步；`merge_check.json` 没有不通过的检查，256 个张量有改动、943 个相同，18 个分片之外的 7 个文件与基础模型的相同；两种语言的页面里，结果 7 的训练和合并数字与这些结果文件一致；脚本和结果里没有订阅 ID、写明的账户端点、存储地址或虚拟机的用户名 |
| `Download` | 7 | 结果 8 的 `download/check_download.py`：一个存储地址带不带结尾斜杠，得到的三种写法都一样；默认检查记录里写着 `managedBy` `FineTuning` 的每个模型，不管权重类型，用户自己上传的模型不检查；用 `--model` 指定的模型不管记录怎么写都检查，名称不存在、或者项目里没有 Foundry 训练出的模型，脚本会停下；三个请求发的是三种写法，拒绝会连同服务的错误码和消息一起记录；Foundry 返回的凭据只保留权限和到期时间，不保留签名；发布的结果里没有这次运行的订阅 ID、账户、存储账户、容器或模型 ID；其中 8 个模型得到 24 个回答，全部是 HTTP 400 `UserError`，每个都写着自己那个请求的模型和地址；两种语言的页面里，结果 8 的数字与这个结果一致 |

## Programmed Training 脚本

`training/programmed_training_sft.py` 在 Programmed Training cookbook 的 Python 环境里运行。加 `--prepare` 时，它在 2/5 之后停下：不登录任何服务，也不开会话。

| 步骤 | 做什么 | 通过条件 |
|---|---|---|
| 1/5 Sample data | 下载两个固定版本的 GSM8K 文件；`up.py` 已经下载过的，直接用 | 每个文件的 SHA-256 与固定值一致 |
| 2/5 Local preparation | 用 cookbook 为这个模型提供的渲染器渲染每一行，分好批，读取目录价 | 每一行训练数据和验证数据渲染后都不超过 2,048 个 token、都有可训练的回答 token，批数与计划一致 |
| 3/5 Project | 找到 `up.py` 在这个资源组里创建的账户和项目 | 两者都存在 |
| 4/5 Training session | 开一个会话，运行循环，保存最后一个检查点，关闭会话 | 循环记录了计划中的每一个优化步，并且至少算了 2 次验证损失 |
| 5/5 Saved adapter | 列出项目里的模型，最多 12 次，每次间隔 10 秒 | 列表里有一个 LoRA 模型，标签里记着这个会话，名称以 `-final` 结尾 |

没有哪一步会因为损失的数值而失败。损失会打印出来，方便和 README 里的数字对照。

这个脚本和 README 里报告的那次会话是什么关系：

- **训练代码相同。** 渲染数据和运行会话的函数（`prepare_custom_sft`、`run_custom_sft`，以及它们用到的 5 个定义），就是第二次测试里跑的那个驱动脚本。两个文件按语法树做过比较：7 个定义全部相同，模型、渲染器和各项设置也相同。
- **训练计划相同。** `--prepare` 已经在测试客户端的 cookbook 环境里、从本仓库运行过。它给出的计划，与第二次测试保存的计划在所有不含目录名的字段上都一致：两个文件的 SHA-256、449 行和 50 行、每个 epoch 28 批、计划 56 步、计划 219,768 个训练 token。会话实际数到的是 219,652 个：449 行一共 110,106 个 token，每个 epoch 训练其中 448 行，而且每个 epoch 都重新打乱，漏掉的那一行不一样。
- **读取服务返回的结果。** `infra/foundry.py` 里的 `session_adapter`、`named_adapters` 和 `session_summary`，已经用第二次测试保存的模型记录和训练日志跑过。它们给出了最后一个检查点对应的模型、那次测试的适配器部署所用的模型 ID，以及 README 里报告的 56 步、219,652 个训练 token 和各个损失值。
- **完整运行过。** 2026 年 11 月 24 日，这个脚本在一个新资源组里跑完了全部五步：一个会话，全部 56 个优化步，219,652 个训练 token，验证损失从 0.91 降到 0.41，5/5 这一步在项目里找到了最后一个检查点；随后 `up.py --deploy --adapter-model` 部署了它。见[按操作步骤完整运行一遍](RESULTS_CN.md#按操作步骤完整运行一遍)。

## 部署和删除脚本

`infra/up.py` 在第 2 步创建这些资源：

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

第 4 步的细节：

前面的 1/7 到 3/7 会先重复一遍，不改动任何东西。以下三种情况不会启动 GPU：没有已登记的适配器；空闲配额不足 2 块 GPU；`down.py` 删除这个资源组里的目标部署还不到 60 分钟。这个等待期是预防措施，不是测出来的阈值：我们测试时，有两个目标部署分别是在删除之后 23 秒和 33 秒创建的，它们都到了 `Succeeded`，之后模型调用却返回 HTTP 404；另一个在删除 8 小时之后创建的目标部署工作正常。`--ignore-recent-teardown` 可以跳过等待。目标部署刚建好时，7/7 这一步可能连续几分钟打印 `first call to qwen38-lora: HTTP 404; retrying in 30 s`，之后才有第一个回答：第一次测试在 `Succeeded` 之后 8 秒得到第一个回答，第二次测试等了 553 秒；端到端运行时，`Succeeded` 之后 68 秒发出的第一次调用直接得到了回答。

只做过选项 B 时，加上 `--adapter-model`，4/7 是这样一行：

```text
<time> [PASS] 4/7 Trained adapter: qwen38-lora-gsm8k-pt <- model_<id>-final/versions/1
```

其余各行和上面一样，只是适配器部署的名称换成 `qwen38-lora-gsm8k-pt`；`gsm8k-pt` 是标签，可以自己取。端到端运行时，这个会话也出现在项目的训练任务列表里，适配器就是它最后的检查点；不加 `--adapter-model` 时，第 4 步同样会选中它，部署名称是 `qwen38-lora-<会话 ID 的最后 8 个字符>`。两个选项都做过的，这一条命令会把两个适配器部署到同一个目标部署上，4/7 和 6/7 两步会把两个都列出来：

Managed Training 任务登记的每个适配器，以及用 `--adapter-model` 指定的每个模型，只要是在同一基础模型版本上训练的，都会被部署，一个目标部署最多 8 个。计费持续到第 7 步。

`infra/down.py --all` 成功时的输出：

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

## 部署检查

`infra/verify.py` 先从 Azure Resource Manager 读回部署状态，再像应用那样调用账户端点：使用面向 `https://ai.azure.com` 的 Microsoft Entra 令牌，`model` 填部署名。

| 检查 | 发送的内容 | 通过条件 |
|---|---|---|
| Target deployment is Succeeded | 读取目标部署 | 预配状态是 `Succeeded` |
| Adapter deployments are Succeeded | 列出适配器部署 | 目标部署上至少挂着一个，且全部是 `Succeeded` |
| The base model answers under the target's name | “Tom has 3 apples and buys 5 more. How many apples does he have? Answer with a number.” | HTTP 200，回答里有 8 |
| Adapter `<name>` answers under its own name | 同一个问题，`model` 填适配器部署的名称 | HTTP 200，回答里有 8，且响应的 `model` 与基础模型的不同 |
| An unknown deployment name is rejected | 同一个问题，`model` 填一个编造的名称 | HTTP 404 |

`--full` 增加：

| 检查 | 发送的内容 | 通过条件 |
|---|---|---|
| Held-out rows through `<deployment>`，基础模型和适配器各一次 | 50 行验证数据，同时发 4 个，`temperature` 为 0，`reasoning_effort` 为 `"none"`，`max_tokens` 为 800，每行最多尝试 3 次 | 50 行全部得到回答 |
| The adapter changes the answers | 不发请求，比较两组回答 | 完全相同的回答少于 50 个 |
| Streaming speed of `<deployment>`，每边一次 | 3 个流式请求，一次发 1 个，最多 600 个 token，思考保持默认 | 每个请求都算出了速度 |

没有任何检查会因为答对的数量而失败。自动判分的结果会打印并保存，每个回答都写入状态目录下的 `verify-rows-<time>.jsonl`，可以逐行读。

加 `--full` 会在你的部署上重做[结果 4](../README_CN.md#结果-4适配器改变的是回答方式不是答对率)里的对比：50 行验证数据分别经过基础模型和适配器，然后测流式速度。有多个适配器时，它比较的是训练任务用了上传示例文件的那个，也就是 Managed Training 的适配器；加 `--adapter qwen38-lora-gsm8k-pt` 改为比较 Programmed Training 的适配器。

```text
<time> [PASS] Held-out rows through qwen38-lora: 50/50 answered; correct by last number <n>; mean <n> completion tokens; <n> cut at 800 tokens; <n> with '####'
<time> [PASS] Held-out rows through qwen38-lora-gsm8k: 50/50 answered; correct by last number <n>; mean <n> completion tokens; <n> cut at 800 tokens; <n> with '####'
<time> [PASS] The adapter changes the answers: <n> of 50 outputs identical to the base model's; rows saved to verify-rows-<time>.jsonl
<time> [PASS] Streaming speed of qwen38-lora: tokens per second <n> / <n> / <n>; first token after <n> / <n> / <n> s
<time> [PASS] Streaming speed of qwen38-lora-gsm8k: tokens per second <n> / <n> / <n>; first token after <n> / <n> / <n> s
```

所有检查通过时退出码为 0，否则为 1。报告里列出每一项检查；加了 `--full` 时，每个回答都保存在报告旁边，可以自己逐行读。“correct by last number” 就是实现效果里说的自动判分，回答长时会低估正确数。每项检查证明了什么、哪些没有测，见 [`docs/TESTING_CN.md`](TESTING_CN.md)。

## 模板对比脚本

`infra/compare_templates.py` 有三个命令。`templates` 只读模型目录，不花钱。`run` 按 GPU 小时计费：每个部署模板创建一个部署，通过账户端点测量，各自测完立刻删除。`stop` 删除一次被中断的运行留下的对比部署。

| `run` 的步骤 | 做什么 | 通过条件 |
|---|---|---|
| Sign-in and Foundry account | 找到 `up.py` 在这个资源组里创建的账户，或者 `--account-name` 指定的账户，以及它的项目端点 | 两者都存在 |
| Templates read from the model catalog | 读取模型的版本记录，以及每个要对比的模板的记录 | 每个模板都是这个模型版本的模板 |
| Quota and list price | 读取每种 GPU 的 Global managed compute 配额和目录价 | 空闲配额够这些模板用 |
| Deployment names are free | 在账户上读取它要用的每个部署名称 | 都不存在 |
| Dry run，只在加 `--dry-run` 时 | 打印它会创建哪些部署、每小时的目录价是多少；运行到此结束 | 总是通过；不创建任何资源 |
| Measured | 每个部署依次是：创建请求，等到 `Succeeded`，等到第一次 HTTP 200，1 个预热请求，9 个一次发一个的请求（3 条提示词 × 3 次），2 轮同时发 8 个的请求，删除 | 每个部署都测完 |
| Comparison deployments deleted | 删除这次运行剩下的部署，再列出账户上的部署 | 列表里没有这次运行的部署 |

没有哪一步会因为速度的数值而失败。有三种情况会让一个部署不测就被删除：创建请求发出 40 分钟后还不是 `Succeeded`；`Succeeded` 之后 12 分钟内没有回答；离强制停止不到 8 分钟。强制停止在开始之后 `--max-minutes` 分钟，默认 60：到时候还剩下的部署全部删除。

这个脚本和 README 里报告的两次运行是什么关系：

- **2026 年 12 月 4 日的运行：发布的脚本。** 仓库里的这个文件就是当时运行的文件，逐字节相同：运行目录里留有一份副本，两者的 SHA-256 一致。那次运行用 `--account-name` 指定了测试账户（它不是 `up.py` 创建的），并设了 `--max-minutes 36`。
- **2026 年 12 月 3 日的运行：脚本的第一版。** 它发送的提示词、请求设置和每秒 token 数的算法都相同，但名称是写死的，文件布局也不同，没有放进本仓库。它的请求记录用发布脚本的 `summarize()` 重新汇总过，页面上的数字就是汇总的结果。
- **`stop`。** 两次运行里，所有部署都是运行本身删除的。所以 `stop` 只在没有对比部署的账户上运行过：它什么也没删，以 `RESULT: PASS` 结束；它删除什么，由两个离线测试覆盖。

### 重做结果 5：对比部署模板

列出模板用 1 分钟，测量约 26 分钟。Global managed compute 配额：`A100_80GB`、`H100_80GB`、`H200_141GB` 各 1 块；如果同时还有目标部署，它另外占 2 块 `H100_80GB`。三个部署存在期间，按目录价合计每小时 20.96 美元；结果 5 的两次运行里，这段时间约 26 分钟。下文的“第 N 步”指 README 的[操作步骤](../README_CN.md#操作步骤)。

训练和部署适配器都不需要这一步。它在你的订阅里重做[结果 5](../README_CN.md#结果-5推测解码mtp由部署模板决定)，只需要第 2 步建好的账户，所以要在 `down.py --all` 之前做。先列出模板；这一步只读模型目录，不花钱：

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

最后三行就是对比结果，可以和[结果 5](../README_CN.md#结果-5推测解码mtp由部署模板决定)的表对照。`results.json` 里是同样的数字，旁边的 `requests.jsonl` 每个请求一行。只有每个部署都测完、而且一个都没剩下时，退出码才是 0。要对比这个模型的其他模板，用 `--template <name>`，每个模板写一次。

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

这个脚本停下来时：

| 你看到 | 怎么办 |
|---|---|
| `Global managed compute quota for <GPU> has <n> free GPUs; the comparison needs <n>` | 可选的模板对比每种 GPU 各要一块：为这种 GPU 申请配额，或者用 `--template` 只指定你有配额的模板 |
| `Deployment template <name> is not a template of` | 运行 `python infra/compare_templates.py templates`，从它列出的名称里选一个传给 `--template` |
| `was not found in the catalog registry` | 检查传给 `--model` 的名称：注册表里的名称形如 `qwen--qwen3.8-27b` |
| `A deployment named <name> already exists on account` | 这是上一次模板对比留下的部署，可能还在计费：先运行 `python infra/compare_templates.py stop --resource-group <name>`，再重新开始对比 |
| `not Succeeded in time` | 这个部署没有测就被删除了；重新运行对比，如果当时已经接近强制停止的时间，把 `--max-minutes` 调大 |
| `A comparison deployment may still exist and be billed` | 运行 `python infra/compare_templates.py stop --resource-group <name>`，确认它以 `RESULT: PASS` 结束 |

## 提速测试脚本

`levers/` 里是 2026 年 12 月 4 日测出[结果 6](RESULTS_CN.md#提速手段) 的脚本，以及它们写出的结果摘要。这些脚本是为那两轮测试写的，不是本仓库的工具：它们用自己的话记录进度，没有 `[PASS]` 行；有几个值固定在那一天，比如 `observability.py` 读取的时间段。`bench2.py` 从 `levers/run1/` 导入 `bench.py`；两者都用 `infra/foundry.py`、`infra/compare_templates.py` 和 `infra/down.py`。

| 脚本 | 做什么 | 费用 |
|---|---|---|
| `run1/bench.py` | `preflight` 登录，读取账户、模板、GPU 配额、目录价和两个适配器，检查部署名称没有被占用，写出 `plan.json`。`run` 创建第 1 轮的五个部署：在三个单 GPU 模板上测负载、前缀缓存和长输入，在 2 个实例的模板上测路由和 32 路并发，在 LoRA 模板上测基础模型和两个适配器同时服务；每个部署测完就删除。`status` 打印状态；`stop` 删除名称以 `inf-` 开头的所有适配器和部署 | `run` 按 GPU 小时计费，五个部署都在时每小时 52.6 美元；其他命令不计费 |
| `run1/t2_key.py` | 等 `bench.py run` 进入路由测试，在同样的后台负载下，向 2 个实例的部署发送带 `prompt_cache_key` 的同一组探测请求 | 不创建自己的部署 |
| `run1/watchdog.py` | 运行到截止时间还没结束时，执行 `bench.py stop` | 不计费 |
| `run1/follow.py` | 打印 `run.log` 的新行，直到出现指定的标记 | 不计费 |
| `run1/analyze.py` | 从这次运行的记录生成 `analysis.txt` 和 `analysis.json` | 不计费 |
| `run1/t2_instances.py` | 按响应头 `azureml-model-session` 统计每个路由探测请求由哪个实例回答 | 不计费 |
| `run1/observability.py` | 读取 Azure Monitor 在 2026 年 12 月 4 日那轮运行的时间段里为账户记录的指标；页面上没有数字取自它 | 不计费 |
| `run1/selftest.py` | 对 `bench.py` 的汇总做离线检查 | 不计费 |
| `run2/bench2.py` | 计划 A：A100、H100 和 H200 模板上的三种采样设置，以及在 H100 模板上测 16 个回答流式输出时来一个长提示词、90 秒检查和结构化输出；计划 B：在 2 × H100 模板上测 `bench.py` 的负载测量和长提示词；计划 C：Qwen3.6-27B 的 BF16 和 FP8 版本各在一块 H200 上测负载、一个 134K token 的提示词和 50 道 GSM8K 题。`run` 在每个部署测完之后保留一段查看时间，然后删除；其他命令是 `selftest`、`preflight`、`hold`、`release`、`status` 和 `stop`（名称以 `abc-` 开头） | `run` 按 GPU 小时计费 |
| `run2/bench2_fallback.py` | 不用 H200 重跑计划 C 和 A：C 在 1 × H100 和 1 × A100 上，A 在 2 × A100 模板上；部署名称以 `abd-` 开头 | `run` 按 GPU 小时计费 |
| `run2/over90.py` | 在自己的 A100 部署上重做 90 秒检查：同时发一个最多 12,000 个 token 的流式请求和一个最多 8,000 个 token 的非流式请求；结束时删除部署 | 计费，每小时 3.95 美元 |
| `run2/analyze2.py` | 第 2 轮主批次的表格，与第 1 轮并列 | 不计费 |
| `run2/analyze3.py` | 用主批次、替补批次和 90 秒重测生成第 2 轮的表格，与第 1 轮并列；`levers/run2/results/analysis.txt` 和 `analysis.json` 是它写的 | 不计费 |
| `run2/follow.py`、`run2/watchdog.py`、`run2/watchdog_fb.py` | 同第 1 轮；两个 watchdog 分别执行 `bench2.py stop` 和 `bench2_fallback.py stop` | 不计费 |

与当时运行的文件有什么不同：

- **16 个脚本里有 14 个就是当时运行的文件**，逐字节相同：每个的 SHA-256 都与运行目录里的副本一致。
- **`run1/bench.py`，6 处替换。** 订阅、资源组和账户改为从 `LEVERS_SUBSCRIPTION`、`LEVERS_RESOURCE_GROUP` 和 `LEVERS_ACCOUNT` 读取，不再写死在文件里，为此加了 `import os`；其中任何一个为空时，`solution()` 报出这三个变量名并停下。库路径改为指向 `infra/`，不再指向运行目录里的 `lib/`；`lib/` 里的 `foundry.py`、`compare_templates.py` 和 `down.py` 与 `infra/` 里的同名文件 SHA-256 相同。
- **`run2/bench2.py`，4 处替换。** 它改为从 `../run1/` 导入 `bench.py`，不再从自己的目录导入。文档字符串、一条关于删除的注释和计划里的 `approval` 字段原来用中文引用了对这次运行的批准，现在改为英文转述。
- 这 10 处替换改了 9 行，加了 3 行。
- **`results/` 里的 8 个结果摘要**就是运行写出的文件，只把 Windows 换行（CRLF）改成了 LF，并在其中 4 个里做了 22 处替换：Azure Resource Manager 路径里的订阅和资源组、账户名、项目名分别改成 `<subscription>`、`<resource group>`、`<account>` 和 `<project>`；服务在作者项目里给两个适配器起的模型名改成 `model_<adapter A>-final` 和 `model_<bug adapter>-final`；第 2 轮两个结果文件的 `approval` 字段里引用的批准改为 "approved before the run"。没有改动任何测量值。
- **没有发布的：** 逐个请求的记录（`requests.jsonl`）、运行日志，以及第 2 轮读取的 GSM8K 副本。页面上的数字取自 `results/` 里的结果摘要。只有一处说法依据的是第 2 轮没有发布的记录：删除处于 `Creating` 状态的部署时返回 HTTP 409。

### 重做结果 6：测提速手段

两轮约 41 分钟和 102 分钟。Global managed compute 配额，够每轮同时创建的部署用：第 1 轮 5 块 `H100_80GB`、1 块 `A100_80GB`、1 块 `H200_141GB`（按目录价合计每小时 52.60 美元）；第 2 轮 3 块 `H100_80GB`、3 块 `H200_141GB`、1 块 `A100_80GB`（每小时 54.98 美元）；它的替补批次 2 块 `H100_80GB`、4 块 `A100_80GB`（每小时 31.62 美元）。第 1 轮还需要项目里有两个 Qwen3.8-27B 的适配器，见[这一步](#重做结果-6测提速手段)。下文的“第 N 步”指 README 的[操作步骤](../README_CN.md#操作步骤)。

训练和部署适配器都不需要这一步。它用 `levers/` 里的脚本重复[结果 6](../README_CN.md#结果-6推理速度取决于部署模板和请求负载)。这些就是 2026 年 12 月 4 日两轮测试用的脚本，只做了少量替换，见[提速测试脚本](#提速测试脚本)；它们是为那两轮写的，所以日志用自己的说法记录进度，不是其他脚本那种 `[PASS]` 行。它们创建的每个部署在删除之前都按 GPU 小时计费。每轮结束时会删掉自己的部署；另外启动的守护进程到期限后会删掉剩下的。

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

然后 `python levers/run1/analyze.py runs/levers-1` 把 `analysis.txt` 和 `analysis.json` 写到 `runs/levers-1` 里，可以和 [`levers/run1/results/`](../levers/run1/results/) 对照。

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

`analyze3.py` 读取第 2 轮的三个文件夹和第 1 轮的文件夹，写出第 2 轮的表格，可以和 [`levers/run2/results/`](../levers/run2/results/) 对照。

运行被中断，或者日志最后不是 `run finished` 且什么都没留下，就删除它留下的东西：

```powershell
python levers/run1/bench.py stop runs/levers-1
python levers/run2/bench2.py stop runs/levers-2/run
python levers/run2/bench2_fallback.py stop runs/levers-2/run_fallback
```

三个 `stop` 分别只删除名称以 `inf-`、`abc-`、`abd-` 开头的部署和适配器；`over90.py` 结束时会自己删除 `abc-x-a100`，`bench2.py stop` 也会删除它。还在 `Creating` 的部署暂时删不掉（HTTP 409）：等它离开 `Creating` 后再运行一次同样的 `stop`。

这些脚本停下来时：

| 你看到 | 怎么办 |
|---|---|
| `set LEVERS_SUBSCRIPTION, LEVERS_RESOURCE_GROUP and LEVERS_ACCOUNT to your Foundry account` | 可选的提速测试：把这三个变量设成第 2 步的账户 |
| `two adapters with one base model not found` | 第 1 轮提速测试还需要第二个适配器，见[这一步](#重做结果-6测提速手段) |
| `plan.json is not PASS: run preflight first` | 先运行这个脚本的 `preflight`，处理它列出的问题 |

## Bring your own weights 脚本

`byow/` 里是 2026 年 12 月 18 日为[结果 7](RESULTS_CN.md#在-foundry-之外训练的适配器bring-your-own-weights) 运行的九个脚本，以及虚拟机写出的结果。其中五个在 H100 虚拟机上运行，所有东西都放在虚拟机的本地 NVMe 盘 `/nvme` 上：基础模型、适配器、合并后的模型和日志。另外四个在已登录的机器（测试客户端）上运行，从 `BYOW_` 环境变量读取账户和模型名称，记录写到本仓库的 `runs/byow`，或者 `BYOW_RUN_DIR` 指定的目录。

| 脚本 | 做什么 | 测试时的耗时 |
|---|---|---|
| `vm_setup.sh` | `/nvme` 上还没有挂载时，格式化本地 NVMe 盘并挂到 `/nvme`；安装 uv 0.14.0 和 Python 3.12 环境，带 PyTorch 2.16.0、Transformers 5.27.1、PEFT 0.22.0、Accelerate 1.16.0、safetensors 0.8.0 和 Hugging Face Hub 客户端 2.8.0，都是测试时装上的版本，再尝试安装 flash-linear-attention 0.6.1；按 `infra/foundry.py` 固定的提交和 SHA-256 下载并核对两个 GSM8K 文件；下载提交 `37561816e66b5b9153b1b64c10968c18c1e6f4a0` 的 `Qwen/Qwen3.8-27B` | 76 秒 |
| `run_train_merge.sh` | 先运行 `train_lora.py`，再运行 `merge_lora.py`，每个阶段在 `/nvme/run/pipeline.log` 里写一行 | 即下面两项 |
| `train_lora.py` | 用 PEFT 在 449 行训练数据上训练 LoRA 适配器：rank 32，alpha 32，不用 dropout，作用在语言模型的 q、k、v、o、gate、up 和 down 投影上；batch size 16，2 个 epoch，学习率从 0.0001 线性降到零，AdamW 的 betas 为 0.9 和 0.95，种子 42，只对回答部分的 token 计算损失。它在第一步之前和每个 epoch 之后，在 50 行验证数据上计算验证损失，写出 `/nvme/adapter`、`train_log.jsonl` 和 `train_summary.json`，后者最后是适配器对三行验证数据的回答 | 442.8 秒 |
| `merge_lora.py` | 对每个加了适配器的权重，用 FP32 算出更新量 alpha ÷ rank × B × A，加到基础模型里同名的张量上，以 BF16 存回基础模型自己的分片文件；其余张量原样复制，分片旁边只放 Learn 为检查点列出的文件。随后在上传之前检查合并后的模型，写出 `/nvme/merged` 和 `merge_check.json`；有一项检查不通过就以退出码 1 结束 | 76.6 秒 |
| `upload.sh` | 在虚拟机上运行：从一个文件里读出上传地址和写入密钥，用 AzCopy 把一个目录传过去，删掉这个文件，并在 `/nvme/run/pipeline.log` 里写下 `UPLOAD_START` 和 `UPLOAD_RC` | 合并后的模型 14 秒 |
| `register.py` | 在已登录的机器上运行，需要 `azure-ai-projects` 2.12.1：`start` 向项目申请上传地址，把地址连同写入密钥写进仓库之外的一个文件；`commit` 用 `azd ai models create` 的请求体注册上传好的目录，`derivedModelInformation` 里写基础模型版本 7，并等到这个版本可见；`show` 打印版本记录。它调用了这个包版本的私有函数 `_extract_pending_upload_targets` | 请求发出 17.6 秒后版本可见 |
| `deploy_compare.py` | 在 1 × H100 模板上创建注册模型的部署，以及作为对照的目录版本 7 的部署；等两个都能回答，第一个失败时每 10 分钟重试一次；通过 `infra/verify.py` 的 `held_out()` 把 50 行验证数据各发一遍，统计结尾与训练数据一致的回答；两个部署都留着不删 | 请求发出 26.4 分钟后 `Succeeded` |
| `delete_deployments.py` | `mc_run.log` 里出现 `HELD` 那一行后，删除这两个部署，等到它们都消失 | 没有单独计时 |
| `try_unmerged_adapter.py` | 用两块 H100 创建版本 7 的 LoRA 目标部署，等它能回答后为未合并的适配器请求适配器部署；如果适配器能用，就在 50 行上对比两者；最后把两个部署都删掉，中途失败也会删 | 目标部署 22.5 分钟后 `Succeeded`；适配器请求当即被拒绝 |

与当时运行的文件有什么不同：

- **这 9 个脚本就是当时运行的文件，做了 54 处替换。** 由一个导出脚本完成替换，并检查每一行改动都来自其中一处替换。
- **4 个训练脚本：9 处替换。** 5 处注释原来写着作者的虚拟机或一个 Programmed Training 会话 ID，现在写的是 H100 虚拟机和适配器 B。`vm_setup.sh` 原来把 `/nvme` 交给虚拟机的用户名，现在交给运行脚本的用户。`vm_setup.sh` 有 3 行现在锁定了测试时装上的版本（取自它的安装日志），原来只锁定了 Transformers。去掉文档字符串之后，两个 Python 文件的语法树与当时运行的文件相同。
- **另外 5 个脚本：45 处替换。** 注释和文档字符串原来写着作者的机器和用户的授权，现在写的是这些步骤。订阅、资源组、账户、项目和模型名称原来写死在文件里，现在从 `BYOW_` 变量读取。`infra/` 的路径从作者的目录改成相对于本仓库。50 行验证数据改用 `infra/foundry.py` 的 `dataset_bytes()` 读取，文件和 SHA-256 与测试时的副本相同。传给 `Solution` 的区域留空，这些调用用不到它。`delete_deployments.py` 删除这些步骤创建的两个部署；测试时的版本还删除了第一次请求失败的那个部署。
- **替换之后又运行了一次。** Python 文件能编译，shell 脚本通过 `bash -n`，离线测试检查了文件名和变量。2026 年 12 月 19 日，第 1 到第 5 步用到的 8 个脚本按发布的样子对 Azure 运行过，见 [2026 年 12 月 19 日用发布的脚本再运行一次](#2026-年-12-月-19-日用发布的脚本再运行一次)。`try_unmerged_adapter.py` 替换之后没有再运行。
- **`byow/results/` 里的 4 个文件**就是运行写出的文件，没有改动。
- **没有发布的：** `vm_azd.sh`，它在虚拟机上安装了 azd 和 AzCopy，并启动了一次注册时没有用到的 azd 登录（重做结果 7 的步骤给出了其中安装 AzCopy 的几行）；`vm_collect.sh`，它计算了上传文件的哈希、准备了适配器目录、打包了小的结果文件（重做结果 7 的步骤给出了其中准备适配器目录的两行）；以及在作者机器上把脚本放到后台运行的启动脚本。

### 重做结果 7：部署自己训练的适配器

虚拟机上约 10 分钟，部署约 26 分钟；运行期间虚拟机和 Managed compute 上的两块 H100 计费，一块跑你的模型，一块跑作为对照的目录模型。下文的“第 N 步”指 README 的[操作步骤](../README_CN.md#操作步骤)。

这一节在你自己的订阅里重复[结果 7](../README_CN.md#结果-7自己-gpu-上训练的适配器合并后能部署)：在自己的 GPU 上训练 LoRA 适配器，合并进 Qwen3.8-27B，再部署到 Managed compute。需要一台 Linux 虚拟机，带一块至少 80 GB 的 GPU 和本地 NVMe 盘；测试用的是 `Standard_NC40ads_H100_v5`（一块 H100 NVL，显存峰值 68.8 GiB）。`vm_setup.sh` 会格式化这块本地盘并挂到 `/nvme`，所以请用本地盘上没有要保留的数据的虚拟机。虚拟机从开机到释放按小时计费：测试所在的 Spain Central 标价每小时 9.07 美元。2026 年 12 月 19 日用发布的脚本，按下面的第 1 到第 5 步原样又运行了一次；[TESTING_CN.md](#2026-年-12-月-19-日用发布的脚本再运行一次)把那次运行和结果 7 做了对比。

1. 在虚拟机上，进入本仓库的副本：

   ```bash
   bash byow/vm_setup.sh            # 本地 NVMe 挂到 /nvme，Python 环境，固定版本的 GSM8K 文件，Qwen/Qwen3.8-27B
   mkdir -p /nvme/run/scripts && cp byow/*.py /nvme/run/scripts/
   bash byow/run_train_merge.sh     # 训练适配器，合并进基础模型，再检查合并后的文件
   ```

   预期：`/nvme/run/pipeline.log` 以 `TRAIN_RC=0`、`MERGE_RC=0` 和 `PIPELINE_END` 结尾，`/nvme/run/merge_check.json` 里是 `"failures": []`。合并后的模型在 `/nvme/merged`：18 个 SafeTensors 分片，加上 Learn 列出的 7 个配置和分词器文件，共 55.6 GB。

2. 把 `/nvme/merged` 注册为 Foundry 项目里的完整权重模型，基础模型是版本 7。下面是测试时用的命令：已登录的机器向 Foundry 申请上传地址，虚拟机用 AzCopy 把文件传过去，再由已登录的机器注册这个版本，所以虚拟机上不需要登录 Azure。在已登录的机器上进入本仓库，按[第 1 步“获取代码并登录”](../README_CN.md#1-获取代码并登录)用 `az login` 登录；`byow/` 里的每个脚本都读下面这些变量：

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

   预期：输出 `REGISTERED` 和新模型版本的记录，其中 `artifactProfile.baseModelValidation.status` 是 `validated` 或 `validated_with_warnings`（测试时的记录见 [RESULTS_CN.md](RESULTS_CN.md#在-foundry-之外训练的适配器bring-your-own-weights)）。门户里在 Build，Models，Models 标签下选中这个模型，Artifact validation 显示同样的状态，见[结果 7](../README_CN.md#结果-7自己-gpu-上训练的适配器合并后能部署)的截图。`register.py` 发送的是 `azd ai models create` 的请求体。Learn 给的单条命令 `azd ai models create --name <model name> --version 1 --base-model "azureml://registries/azure-huggingface/models/qwen--qwen3.8-27b/versions/7" --weight-type FullWeight --source /nvme/merged` 做的是同样三步，要在文件所在的机器上运行，并且那台机器要登录 Azure；测试没有用它。不要用 `azure-ai-projects` 2.12.1 的 `project.beta.models.create(..., base_model=...)` 注册：它注册出的版本没有基础模型信息，部署请求被 HTTP 400 拒绝，消息是 `Custom model '<name>' does not have base model information`。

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

4. 用 `python examples/chat.py <chat URL> byow-merged "<question>"` 调用，和[第 6 步“在你的代码里调用”](../README_CN.md#6-在你的代码里调用)一样。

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

### 2026 年 12 月 19 日用发布的脚本再运行一次

[重做结果 7](#重做结果-7部署自己训练的适配器)的第 1 到第 5 步用发布的 `byow/` 脚本又运行了一次：从提交 `4138b496` 新取的仓库副本运行，副本里 54 个离线测试都通过。虚拟机是结果 7 用的那台（`Standard_NC40ads_H100_v5`，Spain Central），`vm_setup.sh` 重新格式化了它的本地 NVMe 盘；Foundry 项目也是结果 7 的那个，模型换了新名字；已登录的机器是 Windows，Python 3.13，装了那两个固定版本的包。命令就是上面的命令，只有三处不同：`ssh` 和 `scp` 加了这台虚拟机的端口；每一步的命令放在一个加时间戳的小脚本里运行；第 3 步在单独的进程里运行，以便在后台继续。每一步的输出都和上面写的预期一致。

| 运行中测得 | 2026 年 12 月 18 日：结果 7 的那次运行 | 2026 年 12 月 19 日：用发布的脚本运行第 1 到第 5 步 |
|---|---|---|
| `vm_setup.sh` | 76 秒 | 77 秒 |
| `train_lora.py` 整个脚本 | 442.8 秒 | 259.8 秒 |
| `train_lora.py` 从启动到第一次验证结束 | 106.6 秒 | 32.8 秒 |
| `train_lora.py` 第 1 个优化步 | 99.4 秒 | 4.1 秒 |
| `train_lora.py` 第 2 到第 56 个优化步，每步的中位数 | 3.4 秒 | 3.3 秒 |
| 第 1、第 2 个优化步的训练损失 | 0.79851、0.67613 | 0.79851、0.67672 |
| 验证损失：训练前、第 1 轮后、第 2 轮后 | 0.862、0.415、0.408 | 0.862、0.415、0.410 |
| `merge_lora.py` | 76.6 秒，没有不通过的检查 | 76.7 秒，没有不通过的检查 |
| 合并后的模型 | 25 个文件，其中 18 个分片，55,586,018,828 字节 | 相同 |
| `upload.sh`：AzCopy 上传合并模型的用时 | 14.0 秒 | 14.0 秒 |
| `register.py commit`：版本出现在列表里的用时 | 17.6 秒 | 17.7 秒 |
| 注册版本的 Artifact validation | `validated_with_warnings`，configuration 的结论 `GenericArchitectureRules` | 相同 |
| 你的模型的部署请求，注册后多久发出 | 23 秒后：`Failed`；换名字后 610 秒：接受 | 712 秒后：接受 |
| 你的模型的部署：请求后多久 `Succeeded` | 26.4 分钟 | 27.9 分钟 |
| 你的模型的部署：`Succeeded` 后第一次 HTTP 200 | 2 秒 | 2 秒 |
| 对照（目录版本 7）：请求后多久 `Succeeded` | 12.9 分钟 | 22.1 分钟 |
| 50 行验证数据，自动判分答对：你的模型、版本 7 | 44、39 | 45、39 |
| 50 行验证数据，结尾与训练数据一致的回答：你的模型、版本 7 | 50、0 | 50、0 |
| 50 行验证数据，平均回答长度（completion token）：你的模型、版本 7 | 121.1、311.2 | 123.1、312.3 |

- **训练用时。** 两次用的数据文件（SHA-256 相同）、设置、随机种子和包版本都一样。差别几乎都在第 2 个优化步之前，也就是第一次验证和第 1 个优化步；第 2 到第 56 步每步 3.4 秒和 3.3 秒。记录里看不出原因。有一个说得通但没有核实的原因：`flash-linear-attention` 在第一次用到 Triton 内核时编译它们，存在用户主目录的 `~/.triton/cache`（脚本没有改这个位置），在系统盘上，虚拟机释放后内容还在；而 `/nvme` 每次启动后都是空的。如果是这个原因，在一台新虚拟机上第一次运行，用时和 18 日差不多。
- **训练不能逐位复现。** 两天第 1 个优化步的损失相同；从第 2 步起，损失在小数点后第四位不同，第 2 轮后的验证损失是 0.410，18 日是 0.408。所以 19 日合并出的模型，权重和 18 日略有不同。在 50 行上，它的自动判分结果有 47 行和 18 日相同。没有变化的目录模型重新部署后，有 48 行的判分和 18 日相同，39 行的回答一字不差。
- **第 4 步和第 5 步。** `examples/chat.py` 从 `byow-merged` 拿到了回答，served model 是 `qwen--qwen3.8-27b`，62 个 completion token。`delete_deployments.py` 写出 `cleanup PASS`：你的模型的部署在删除请求后 248 秒消失，对照的部署 165 秒；之后读回账户的 Managed compute 部署列表，是空的。
- **按目录价算的费用。** 最多 13.56 美元：虚拟机从启动请求到释放完成 13 分钟，1.99 美元（Spain Central 每小时 9.07 美元）；两个 Managed compute 部署在 4.08 到 11.57 美元之间（East US 2 每个每小时 7.91 美元），算法与结果 7 相同：从 `Succeeded` 算到发出删除请求，以及从创建请求被接受算到部署消失。
- **没有再运行：** 第 6 步，`try_unmerged_adapter.py`。

## 下载检查脚本

`download/check_download.py` 在 2026 年 12 月 22 日为[结果 8](RESULTS_CN.md#foundry-训练出的适配器能不能下载)运行过，就是这里发布的样子，用 `--project-endpoint` 指定了第二次测试的项目。它用 `infra/foundry.py` 的 `project_models()` 读取项目的模型，用它的 `http()` 带着 Azure CLI 登录的令牌发出每个申请凭据的请求，结果写到 `runs/download/download_check.json`。

- **发布的结果。** [`download/results/download_check.json`](../download/results/download_check.json) 是那次运行的文件，做了 121 处替换：项目端点 1 处；24 个模型 ID 里的账户和项目；24 个地址里的存储账户；24 个地址里的容器；服务给 4 次训练分配的 4 个模型 ID 前缀，共 48 处，换成按文件中出现顺序编号的 `model_<training 1>` 到 `model_<training 4>`。由一个导出脚本完成替换，并检查把替换还原后与那次运行的文件完全相同。其他值都没有改。
- **在这之前。** 同一天早些时候用脚本的草稿跑过两次，发的是同样的 24 个请求，得到的回答也一样；草稿打印和保存回答的格式不同。
### 重做结果 8：检查适配器能不能下载

不到一分钟，只读。下文的“第 N 步”指 README 的[操作步骤](../README_CN.md#操作步骤)。

在你的项目里重复[结果 8](../README_CN.md#结果-8foundry-训练出的适配器下载不了)，在第 3 步之后运行。对项目里由 Foundry 训练注册的每个模型，它用地址的三种写法为模型的存储申请读取凭据，并记录回答。它只读：不创建、不修改任何东西，也不启动计算；Foundry 如果返回凭据，脚本既不打印也不保存，只记录权限和到期时间。

```powershell
python download/check_download.py --resource-group <name>
```

`--project-endpoint <URL>` 改查另一个项目，`--model <model name>` 只查指定的模型。下面是结果 8 那次运行的输出，它用 `--project-endpoint` 指定了第二次测试的项目；账户相关的值已经替换，和那次运行的记录 [`download/results/download_check.json`](../download/results/download_check.json) 一样：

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

这个脚本停下来时：

| 你看到 | 怎么办 |
|---|---|
| `--model <model name>: the project has no model with this name` | 从这条信息末尾列出的名称里复制一个 |
| `The project has no model registered by Foundry training` | 先训练一个适配器（第 3 步），或者用 `--project-endpoint` 指定一个有这种模型的项目 |

## 回答怎么判分

示例数据的每个参考答案都以 `#### <数字>!!!` 结尾。自动判分的做法是：回答里有 `####` 标记时取标记后面的数字，否则取回答里的最后一个数字，再和参考答案的数字比较。

正确答案后面如果还有别的数字，这种判分就会出错。验证文件第 5 行问的是一只变形虫分裂成 16 只需要几天，参考答案是 8。基础模型的回答以 `It will take **8** days for one amoeba to divide into 16 amoebae.` 结尾。这个回答是对的，但最后一个数字是 16。基础模型常用这样的句子收尾；适配器的回答大多以答案数字结尾。

因此，README 里的对比把自动检查对任意一边判错的行都读了一遍，共 12 行（总共 50 行）。

| | 基础模型 | 基础模型 + GSM8K 适配器 |
|---|---|---|
| 自动判分答对 | 50 行中的 39 行 | 50 行中的 45 行 |
| 自动判分漏掉的正确回答 | 5 | 1 |
| 人工读过之后答对 | 50 行中的 44 行 | 50 行中的 46 行 |
| 仍然答错的行（行号从 0 开始） | 9、13、24、27、33、36；其中第 13、27 行在 800 token 上限处被截断 | 9、11、13、24 |

两边结论不同的有 4 行：只有适配器答对的是第 27、33、36 行，只有基础模型答对的是第 11 行。3 对 1 的双侧符号检验 p = 0.625，所以这 50 行看不出准确率有差别。另一种自动检查会去找“最终答案”（标记、boxed 数字、最后一个加粗数字、“the answer is”），它只用来挑选要人工读的行。

想给自己的对比判分，读 `verify-rows-<time>.jsonl`：每行有行号、部署名、回答、判分取到的数字和参考答案的数字。

## README 里的数字是怎么测的

两次测试的测试拓扑图都在 [RESULTS_CN.md](RESULTS_CN.md)：第一次测试见[适配器 A](RESULTS_CN.md#适配器-a用-managed-training-训练第一次测试)，第二次见[适配器 B](RESULTS_CN.md#适配器-b用-programmed-training-训练第二次测试)。计时都在测试客户端上。

| 数字 | 取法 |
|---|---|
| 训练设置 | 从任务对象读回：seed 42（在向导里填的），`n_epochs` 2、`batch_size` 128、学习率倍数 1（服务默认值；向导里的 **Number of epochs** 和 **Learning rate multiplier** 保持 Default） |
| 训练任务时长 | 任务对象的 `finished_at` 减 `created_at`；包含排队和预处理 |
| 训练步数和训练时长 | 任务的结果文件：共 6 行，取最后一行的 `train_runtime` |
| 计费的训练 token | 任务事件 “Training tokens billed”；任务对象的 `trained_tokens` 字段是另一个更小的数（163,164） |
| 目标部署和适配器部署的时长 | 从请求被接受到第一次读到 `Succeeded`，由轮询的客户端观察 |
| 两边的先后顺序 | 依次测量，先基础模型、后适配器，在同一个目标部署上一次做完；两边没有交替进行 |
| 回答长度 | 每个非流式回答的 `usage.completion_tokens`；取 50 行的平均值 |
| 首 token 时间 | 从发出请求到收到第一个流式 token（思考或正文）；包含网络传输和提示词处理 |
| 每秒 token 数 | （completion tokens − 1）÷（最后一个数据块的时间 − 首 token 的时间）；completion tokens 包含思考 token |
| 价格 | 公开的 Azure Retail Prices API，计量项 `Mngd H100_80GB Gl` 和 `Qwen38 27b SFT Gl 1M Tokens`，单位美元 |
| 第二次测试：Programmed Training 的设置 | 取自循环在第一步之前保存的配置：batch size 16，2 个 epoch，学习率 0.0001、线性变化，LoRA rank 32，种子 42，每行最多 2,048 个 token。449 行数据每个 epoch 分成 28 批，所以每个 epoch 训练 448 行，剩下 1 行不参与 |
| 第二次测试：两次训练的学习率 | 每个优化步记录的值：任务结果文件里的 6 个值和循环指标文件里的 56 个值，都落在一条直线上：第一步是 0.0001，最后一步的下一步降到零 |
| 第二次测试：验证损失 | 由循环计算：50 行验证数据（6,170 个回答 token）上每个回答 token 的平均负对数似然；只做前向计算，不更新适配器；在第一步之前、28 步之后和全部 56 步之后各算一次。Managed Training 的数值取自在门户提交的那个任务（训练出适配器 A）的结果文件的 `eval_loss` 列 |
| 第二次测试：token 数和费用 | 由循环按它发送的批次统计：56 步共 219,652 个训练 token，3 次验证共 36,042 个 token。费用是训练 token 乘以计量项 `Qwen38 27b Train Gl 1M Tokens` 的目录价。实际用的是不是这个计量项、验证怎么计费、账单本身，都没有核对 |
| 第二次测试：训练用时 | 循环自己记录的 56 步加 3 次验证的用时（363 秒），以及从启动脚本到退出的时间（532 秒），后者还包括准备数据、创建会话和关闭会话 |
| 第二次测试：`Succeeded` 之后的第一次调用 | 测试客户端上的一个进程大约每 30 秒发一次 chat 调用，第一次在首次读到 `Succeeded` 之后 6 秒。有 25 次调用返回 HTTP 404 `The specified endpoint does not exist`（17 次在 `/openai/v1/chat/completions` 上，8 次在顺带尝试的另外两条路由上）；第 553 秒的那次调用返回 HTTP 200 |
| 第二次测试：基础模型的判分 | 自动判分把 11 个回答判为错。其中 8 个的文本与第一次测试里读过的回答完全相同，沿用当时的结论；另外 3 个重新读过：2 个在 800 token 上限处被截断，1 个给出的数字与参考答案不同 |
| 端到端运行 | 脚本自己的输出，每一步单独保存：每条命令的开始和退出时间，`Succeeded (<n> min)`、`Succeeded (<n> s)` 和 `gone (<n> s)` 这几行，以及 `verify.py --full` 的输出行；回答的计数取自 `verify.py --full` 保存的逐行答案。门户任务的数字取自它的任务对象、事件和结果文件，会话的数字取自它的指标文件 |
| 结果 5：部署模板和它们的设置 | `compare_templates.py templates` 用当前登录用户的 Azure Resource Manager token，从模型目录的 `azure-huggingface` 注册表读取：注册表的发现记录；模型的版本记录，里面列着它的模板；每个模板的记录。显示的设置就是模板的环境变量 `AZ_VLLM_SPECULATIVE_CONFIG`。Learn 讲了模板定死哪些内容、门户在哪里显示模板 ID，没有讲这些记录；门户里看不看得到这项设置，没有核对 |
| 结果 5：Learn 对推测解码怎么说 | 2026 年 12 月 4 日读了四个页面，最后更新时间都是 2026 年 11 月 17 日：Managed compute 概述、部署操作文档、讲生产负载的页面、适配器部署概述。四个页面里都没有 “speculative”、“MTP” 或 “multi-token” |
| 结果 5：整个目录里的模板 | 2026 年 12 月 3 日用一个不在本仓库里的脚本统计，2026 年 12 月 4 日又读了一次，还是这 49 个模板。它对注册表里全部 154 个模型的最新版本读了同样的记录：449 个模板，其中 49 个有这项设置，分属 22 个模型；4 个加载 LoRA 适配器的模板都没有。[目录里各模型的推测解码](RESULTS_CN.md#目录里各模型的推测解码)按模型列出了它们，写的是 `AZ_VLLM_SPECULATIVE_CONFIG` 里的 `method` 和 `num_speculative_tokens`；模板的卡片就是记录里的 `description` |
| 结果 5：到 `Succeeded` 和到第一次 HTTP 200 的时间 | 从创建请求被接受，到第一次读到 `Succeeded`，每 20 秒读一次；然后发一个很短的 chat 调用，每 15 秒重复一次，直到返回 HTTP 200，时间从读到 `Succeeded` 的那一刻算到得到回答 |
| 结果 5：每秒 token 数和首 token 时间 | 每个流式请求的取法，和上面讲首 token 时间、每秒 token 数的两行相同。一次一个请求：取 9 个请求的中位数；每条提示词取它 3 个请求的中位数。同时发 8 个：取 2 轮里得到回答的请求的中位数，全部得到回答时是 16 个。两次运行的 54 个单独请求都写到了 600 个 token 的上限，其中 51 个只有思考 token |
| 结果 5：每百万输出 token 的费用 | 每小时目录价 ÷（8 × 同时发 8 个请求时每个请求每秒 token 数的中位数 × 3,600）× 1,000,000。它假定 8 路一直不空闲，并且把思考 token 也算作输出 |
| 结果 5：目录价和一次运行的费用 | Azure Retail Prices API，计量项 `Mngd A100_80GB Gl`、`Mngd H100_80GB Gl` 和 `Mngd H200_141GB Gl`，单位是每 GPU 小时多少美元。一次运行的费用是每个部署的时间 × 它的价格，算了两种：从 `Succeeded` 到发出删除请求；从创建请求被接受到再也读不到这个部署。账单没有核对 |
| 结果 5：两次运行相差多少 | 每个模板两次运行的中位数之差，占第 1 次运行中位数的百分比 |
| 结果 6：两轮运行 | 2026 年 12 月 4 日用 `levers/` 里的脚本跑了两轮，从 Japan East 的测试客户端调用 East US 2 的账户；每个部署都用结果 5 的创建请求和它自己的模板创建 |
| 结果 6：负载 | 每一档有 1、8、32、64 或 128 个 worker，各自一个接一个地发流式请求，持续 60 秒，每个请求最多 600 个 token。总吞吐：得到回答的请求在这 60 秒内产出的输出 token 数，除以 60；一个请求的 token 按它从第一个到最后一个 token 的时间段落在窗口内的比例计入。单个回答每秒 token 数和首 token 时间按上面几行的方法逐个请求计算，再对得到回答的请求取中位数、p90 和最长值。返回 HTTP 200 且有输出 token 的请求才算得到回答 |
| 结果 6：p90 和 p99 | 把 n 个值从小到大排好，取第 ⌊q × n⌋ 个（从 0 数起），不做插值 |
| 结果 6：每百万输出 token 的费用 | 部署每小时的目录价 ÷（总吞吐 × 3,600）× 1,000,000。与结果 5 不同，它用的是所有请求合计的实测总吞吐；思考 token 也算作输出 |
| 结果 6：前缀缓存和路由 | 从缓存读取的 token 数是每个响应的 `usage.prompt_tokens_details.cached_tokens`；后续请求的提示词 token 至少有一半从缓存读取，才算命中了缓存的开头。回答请求的实例取自响应头 `azureml-model-session` |
| 结果 6：回答流式输出时来了一个长提示词 | 记录 16 个回答每个流式数据块到达的时间。两个数据块之间的间隔，如果与某个长提示词从发出到首 token 的这段时间重叠，就算“长提示词期间”，否则算“其他时间”；p99 和最长间隔分别在两类间隔里取。正在输出的回答的速度：与这段等待重叠的回答的每秒 token 数中位数，对比其他回答的中位数 |
| 结果 6：FP8 的 GSM8K | 本仓库的 50 道验证题，不流式，最多 800 个 token，按[回答怎么判分](#回答怎么判分)里的自动判分计分；回答没有人工读过 |
| 结果 6：两轮运行的费用 | 同结果 5：每个部署的时间 × 它的目录价，算两种：从 `Succeeded` 到发出删除请求；从创建请求被接受到再也读不到这个部署。账单没有核对 |
| 结果 6：KV 缓存量化和 AMD 算子的预期值 | 没有实测。每个 token 的键和值，按目录里 Qwen3.8-27B 的模型卡计算（2026 年 12 月 4 日读到的版本记录：64 层，其中 16 层是门控注意力，4 个 KV 头，头维度 256），再 × 2（键和值）× 每个值的字节数。AMD 的数字引自它的 ROCm 文档。哪些模板设置了 `AZ_VLLM_KV_CACHE_DTYPE`、`VLLM_ROCM_USE_AITER` 和 `AZ_VLLM_ATTENTION_BACKEND`，以及同一模型、同样 GPU 的两个模板有没有只差其中一项的，来自 2026 年 12 月 4 日的模板记录 |
| 费用怎么算：公式和目录价 | 公式取自 Learn 页面 [Manage fine-tuning costs](https://learn.microsoft.com/en-us/azure/foundry/fine-tuning/cost-management)。价格取自 2026 年 12 月 14 日的 Azure Retail Prices API，Global 计量项，单位美元：`<model> SFT Gl 1M Tokens` 和 `<model> SFT Dev 1M Tokens`、`<model> RFT Gl Unit`，Programmed Training 用 `<model> Prefill Gl 1M Tokens`、`<model> Cd Prefill Gl 1M Tokens`、`<model> Sample Gl 1M Tokens` 和 `<model> Train Gl 1M Tokens`，其中 `<model>` 是 `Qwen38 27b`、`Qwen36 35b`、`Muse Glimmer` 或 `GPT OSS 120b`；每 GPU 小时的价格用 `Mngd <GPU> Gl`；Serverless 的例子用 `Qwen3 32B FT Deployment Hosting Unit`、`Qwen3 32B-IN-FT Tokens` 和 `Qwen3 32B-Out-FT Tokens`。这些计量项在列出它的每个区域都是同一个价格，只有三个 Qwen3-32B 计量项在 38 个区域里有 2 个更高 |
| Data Zone 的价格 | 2026 年 12 月 3 日读 Azure Retail Prices API：计量项 `Mngd A100_80GB Dz`、`Mngd H100_80GB Dz`、`Mngd H200_141GB Dz` 和 `Mngd MI300_192GB Dz`，每个计量项在美国的 9 个区域是一个价格，在另外 20 个区域是更高的一个价格，2026 年 12 月 1 日起生效。这些区域里能不能都创建 Data Zone 部署，没有测试 |
| 结果 7：训练 | `byow/train_lora.py` 把每一步的训练损失，以及第一步之前、第 28 步之后和第 56 步之后的验证损失写进 `train_log.jsonl` 和 `train_summary.json`：在 50 行验证数据（6,176 个回答 token）上按回答 token 算的平均负对数似然，只做前向计算，不更新适配器。耗时是脚本自己从开始到结束计的时，包括加载模型和三次验证 |
| 结果 7：合并检查 | `byow/merge_lora.py` 写出 `merge_check.json`：张量名、形状和数据类型与基础模型对比，943 个没有适配器的张量与基础模型对比，7 个配置和分词器文件逐字节对比，合并后模型的验证损失按训练时的方法计算 |
| 结果 7：上传和注册 | 上传的大小和耗时取自 AzCopy 自己的汇总；注册耗时从发出注册请求算到第一次读到这个版本；校验结果是项目返回的该版本的 `artifactProfile` |
| 结果 7：部署 | 和其他部署一样：从创建请求被接受，算到第一次读到 `Succeeded`，每 30 秒读一次；之后每 20 秒发一个短的对话调用，直到 HTTP 200。第一次尝试失败的原因取自资源组的 Azure 活动日志，因为部署记录里只有 `Failed` |
| 结果 7：对比和费用 | 用 `infra/verify.py` 的 `held_out()` 在 50 行验证数据上对比，方法和适配器各节相同，对象是同一模板的两个部署；只用自动判分，没有人工阅读回答。虚拟机的费用是从发出开机请求到释放完成的小时数乘以 Azure Retail Prices API 里 Spain Central `NC40ads H100 v5` 的目录价，是上限；Managed compute 的费用按结果 5 的方法计算 |
| 结果 7：未合并的适配器 | LoRA 目标部署的计时和其他部署一样。它回答之后，发出一个适配器部署请求，即 `infra/foundry.py` 发送的、API 版本 `2026-09-15-preview` 的 `adapterDeployments` `PUT`，指定这个 `LoRA` 版本和这个目标；HTTP 状态和响应体按返回原样记录 |
| 结果 8：请求和回答 | 发布的 `download/check_download.py`：先列出项目的模型，再对记录里写着 `managedBy` `FineTuning` 的每个模型，用地址的三种写法发申请凭据的请求；状态、错误码和消息按服务返回的原样记录。每个模型是哪次训练注册的，来自那些训练的记录，没有发布 |
| 结果 8：用时 | 结果文件里 `finished` 减 `started`：列出模型之后的 24 个申请凭据的请求 |
| 结果 8：文件在哪里 | 8 个地址里的存储账户和容器；2026 年 12 月 22 日用 Azure CLI 列出的项目所在订阅的存储账户；第一次测试的适配器记录里的存储账户，这些记录没有发布 |
| 结果 8：SDK | `azure-ai-finetuningsessions` 1.0.0b1，2026 年 12 月 22 日从 PyPI 下载，没有安装：代码里 12 个不同的请求路径，以及检查点记录的字段 |
| 结果 8：身份的角色 | 2026 年 12 月 22 日用 Azure CLI 读取的这个托管标识的角色分配 |

README 里的测速用的是这条中文提示词：“请用中文写一段约 300 字的说明：企业在 Azure 上用 Managed Compute 部署开源模型时，怎样根据业务量选择 GPU 型号和实例数。” `verify.py --full` 发送的是同一条。

## 与文档不一致、或原因不明的现象

- **响应里的 `model` 字段。** [操作文档](https://learn.microsoft.com/en-us/azure/foundry/how-to/deploy-lora-managed-compute)说响应的 `model` 会返回适配器部署的名称。实际上适配器的响应里是形如 `rp-<hash>-1` 的内部 ID。所以 `verify.py` 只检查它与基础模型的值不同。
- **在新项目里通过 API 提交的任务。** 在两个区域里，项目从未有过门户提交的任务时，通过 API 提交的 3 个任务全部成功，却都没有在项目里登记适配器。在门户提交的任务都登记了（2 个中的 2 个），之后在同一项目里通过 API 提交的任务也都登记了（3 个中的 3 个）。原因不明。
- **`Succeeded` 之后返回 HTTP 404。** 有两个目标部署分别是在一次删除把账户清空之后 23 秒和 33 秒创建的，它们都到了 `Succeeded`，模型调用却返回 HTTP 404。直到删除它们之前的最后一次调用仍是如此，那时距 `Succeeded` 已经 18 分钟和 23 分钟。另一个在删除 8 小时之后创建的，8 秒后就能回答。第二次测试里，目标部署建在一个没有任何部署的账户里，测试本身也没有在这个账户里删除过东西。它在 `Succeeded` 之后同样返回 HTTP 404，持续 553 秒，之后每次调用都正常。可见 `Succeeded` 之后的 404 可能只是暂时的，也不一定要有紧挨着的删除。前面那两个目标部署如果多等一会儿能不能回答，不知道。这个故障没有特意去复现，两种间隔之间的情况也没有测；`up.py` 里的 60 分钟等待是预防措施。`up.py` 会把第一次调用重复 10 分钟才停下；第二次测试的 553 秒已经接近这个时限。端到端运行时，目标部署建在一个新账户里，`Succeeded` 之后 68 秒发出的第一次调用直接得到了回答。
- **第一页为空的列表。** 在端到端运行所用的订阅里，Azure Resource Manager 列出资源组里的账户时，第一页是空的，带一个 `nextLink`，账户在它指向的那一页上。当时 `infra/foundry.py` 只读第一页，所以 `training/programmed_training_sft.py` 在 3/5 停下，报 `No Foundry account created by this repository in resource group`。现在脚本会顺着 `nextLink` 读到最后一页，并有离线测试覆盖；这次运行的会话是在修复之后开始的。
- **训练任务列表里的 Programmed Training 会话。** 端到端运行时，这个会话以 `session_<id>` 出现在项目的训练任务列表里，状态 `succeeded`，它的 Managed compute 选项指向最后一个检查点。用保存下来的这份列表离线运行 `up.py` 的选取逻辑：不加 `--adapter-model` 时它也会选中这个检查点，部署名称是 `qwen38-lora-<会话 ID 的最后 8 个字符>`；加上这个选项时只按标签部署。
- **一次较慢的适配器部署。** 适配器部署变为 `Succeeded` 的用时：第一次测试 64 秒（2 个适配器），第二次测试 78 秒，端到端运行的第一个适配器 68 秒。端到端运行的第二个适配器用了 338 秒。原因不明。
- **目标部署的基础模型版本。** 一个在模型版本 3 上训练的适配器，它的适配器部署请求被一个运行版本 7 的目标部署接受了。那个目标部署从未成功回答过模型调用，所以这种搭配的实际效果未知。`up.py` 按适配器记录的版本创建目标部署，并设置 `NoAutoUpgrade`。
- **一个模板上出现过一次 HTTP 500 和一个慢请求。** 2026 年 12 月 3 日的模板对比里，A100 模板同时处理的 16 个请求中有 1 个返回 HTTP 500 `Failed to serve inference request`；它的 9 个单独请求里有一个每秒只有 24.1 个 token，是其他八个的一半。2026 年 12 月 4 日的对比里这两种情况都没有出现。原因不明。
- **负载下所有模板都有请求等第一个 token 等了很久。** 两次模板对比里，带 MTP 的 A100 和 H200 模板上得到回答的 99 个请求中，有 4 个等第一个 token 等了 3.7 到 17.2 秒；H100 模板的 50 个请求最多等 0.99 秒。结果 6 的负载测量在三个模板上都看到了这种长等待：8 路并发时最长的等待是 A100 模板 19.7 秒、H100 模板 10.0 秒、H200 模板 16.9 秒，而中位数在 0.9 到 1.7 秒之间。所以这些长等待与 MTP 无关。原因没有查。见[部署模板与推测解码](RESULTS_CN.md#部署模板与推测解码)和[负载：1 到 128 路并发](RESULTS_CN.md#负载1-到-128-路并发)。
- **配额读数里算着一块没有部署在用的 GPU。** 两次模板对比之前，Global managed compute 上 `A100_80GB` 的配额读数都显示有 1 块 GPU 在用。2026 年 12 月 3 日第一次对比之前，把订阅里的 Foundry 账户全部列了一遍，没有找到任何 Managed compute 部署。原因不明。脚本算空闲配额时，用的是上限减去这个读数。
- **通过 Python SDK 传基础模型信息（结果 7）。** Learn 的 Python 示例用 `project.beta.models.create(..., base_model=...)` 注册自己的权重。在 2026 年 12 月 18 日最新的 `azure-ai-projects` 2.12.1 里，这个调用把基础模型放在顶层字段 `baseModel` 里发出。用这个请求体注册的版本，记录里没有基础模型（`derivedModelInformation` 为空），部署请求被 HTTP 400 拒绝，消息是 `Custom model '<name>' does not have base model information`。改用 `azd ai models create` 的请求体注册（它发送 `derivedModelInformation.baseModel` 和标签 `baseArchitecture`），版本保留了基础模型，也部署成功了。
- **注册后几秒就发出的部署（结果 7）。** 版本注册 23 秒后发出的部署请求被接受，155 秒后部署变成 `Failed`。部署记录里没有原因，资源组的 Azure 活动日志里有：`ByowSnapshotMaterializationFailed`，“has no usable reserved hash reference”。Learn 的排错表说，大模型注册后完整性处理可能还没做完，要等一会儿再重试。失败之后 6.5 分钟内，用同一个部署名称发出的 11 个创建请求全部返回 HTTP 409 `RequestConflict`（“Another operation is in progress”），记录一直显示 `Failed`；换一个新名称的请求被接受了。
- **Qwen3.8-27B 权重的校验（结果 7）。** 与基础模型的比对结果是 `validated_with_warnings`：文件包、权重结构和分词器都通过，配置检查给出发现 `GenericArchitectureRules`：“No architecture-specific rules exist for this model definition; it was compared with the generic structural rules.”
- **未合并的适配器被拒，消息是 `Base model not found.`（结果 7）。** 适配器以 `LoRA` 注册，`derivedModelInformation.baseModel` 写的是版本 7；读到的记录类别是 `DataOnly`，没有与基础模型的比对。作为适配器部署挂到版本 7、已经回答过对话调用的 LoRA 目标上，请求被 HTTP 400 拒绝，消息是 `Base model not found.`，而这个版本的记录里写着基础模型。Learn 说这次预览还不能导入自己的适配器；错误消息没有这么说。

## 没有测试的内容

- 对着 Azure 运行 `infra/up.py --train-api`。操作步骤里的其他命令已于 2026 年 11 月 24 日从头到尾跑过一遍，见[按操作步骤完整运行一遍](RESULTS_CN.md#按操作步骤完整运行一遍)。
- Linux 和 macOS；3.13 以外的 Python 版本。
- East US 2 以外的区域的部署。
- 只在账户上拥有 Foundry User 的用户。测试时用的是订阅 Owner，Foundry User 也在订阅范围上。
- 一个目标部署上超过 2 个适配器，以及挂着适配器的目标部署超过 1 个实例。挂着适配器的目标部署上的并发请求只在结果 6 里测过：发给基础模型、发给一个适配器、混合发送各 8 路和 32 路，混合发送 64 路。
- 人工阅读端到端运行的回答：那次运行的答对数只有自动判分。
- 在没有 Programmed Training 访问权限的订阅里运行 `training/programmed_training_sft.py`，以及由只有 Foundry User 角色的用户来运行。第二次测试用的是订阅 Owner，在账户上有 Foundry User 和 Azure AI Developer。
- README 第 3 步里照原样写的 cookbook 安装命令。这些命令取自 cookbook 的快速入门；测试客户端上的 cookbook 环境是之前就有的，没有按这些命令重建。
- cookbook 自带的 Programmed Training 检查点部署路线（`scripts/deploy_to_foundry.py`，部署目标 `Fireworks`）。
- Managed Training 默认值以外的设置，包括 batch size 16；Programmed Training 上表以外的设置；两套示例数据以外的数据。
- 单独的推测解码。这个模型没有哪两个模板只差这一项设置，创建请求里也没有对应的属性，所以对比的是模板。
- 这个模型的 MI300X 模板，以及结果 6 用过的 2 × H100、2 × A100 模板之外的双 GPU 模板。对其他任何模型运行 `compare_templates.py run`：对别的模型只运行过 `compare_templates.py templates --model`；结果 6 用自己的脚本对比了 Qwen3.6-27B 的两个模板。
- 有部署可删时的 `compare_templates.py stop`，`--max-minutes` 之后的强制停止，以及让一个部署不测就被删除的三个时限：没有哪次运行碰到过。
- 被对比的模板上超过 600 个 token 的回答（结果 6 里 90 秒检查的两个请求除外）；带和不带推测解码时，回答的文本是否相同。结果 6 在这些模板上测到了 128 路并发，并测了 H100 模板的 2 个实例。
- 按本仓库的目录结构对着 Azure 运行 `levers/` 里的脚本。它们 2026 年 12 月 4 日是在运行自己的目录里跑的；在本仓库里它们从三个环境变量读取账户、从 `infra/` 导入库，这些只有离线测试覆盖。
- 结果 6 里：在同一个模板上开、关 MTP、KV 缓存量化或分块预填充；每个实例超过 2 块 GPU、超过 2 个实例；2 个实例上 128 路并发；第 2 轮的 H200 模板；人工阅读 FP8 对比的 GSM8K 回答。
- Data Zone 部署。
- 结果 7 里，`azd ai models create` 本身，以及用 `project.beta.models.create` 注册：测试发出的是 azd 扩展的那三个调用，分在已登录的机器和虚拟机上。
- 用别的基础模型、Qwen3.8-27B 的其他模板、多个实例、Data Zone，或者通过 SAS URL 从 Azure Blob Storage 复制权重来做 Bring your own weights。
- `download/check_download.py --resource-group`：结果 8 那次运行用 `--project-endpoint` 指定了项目。
- 结果 8 里：其他基础模型的适配器，比如 gpt-oss-120b；托管标识（订阅上的 Contributor）之外的身份或角色；其他租户里的项目；Microsoft 支持能不能应要求导出适配器。
- `byow/` 里的脚本在 Spain Central 的 `Standard_NC40ads_H100_v5` 之外的虚拟机上运行，以及发布后的 `try_unmerged_adapter.py`：2026 年 12 月 19 日用发布的脚本和重做结果 7 的命令运行了第 1 到第 5 步，第 6 步只在结果 7 那次运行过，当时脚本里写的是作者的值。
- 和账户在同一个区域的测试客户端：模板对比和结果 6 的两轮运行，都是从 Japan East 调用 East US 2 的账户。
