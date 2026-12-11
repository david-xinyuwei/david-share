# 详细结果：gpt-live-1.1 与 gpt-live-1 并排实测

[返回 README](../README_CN.md) · [English](RESULTS.md)

本页是 [README](../README_CN.md) 各项结论的细节：测试环境、测量方法、每个会话的结果和模型原话、各阶段的运行时间、按步骤演练的记录，以及从录音里截取的全部视频。视频在本页播放；GitHub 的播放器默认静音，点播放后再点播放器上的喇叭图标。页内表格都由 [`../results/`](../results/) 里的记录文件生成。

## 测试环境

<img src="../images/test-setup-zh.png" width="900" alt="测试架构图：日本东部的一台测试客户端在同一时刻、用同一段来电者音频，为每个模型各开一个 GPT-Live 会话，连到 Canada Central 的同一个 Foundry 资源；该资源里有 gpt-live-1、gpt-live-1.1 和 gpt-5.4（委派和工具用的后端）三个部署，以及 Azure 语音、Microsoft Entra ID 登录和托管工具；东南亚的第二个 Speech 资源转写第一个资源没有转写的回答。完整说明见 README。">

| 项目 | 2026 年 12 月 10 日的测试 |
|---|---|
| Foundry 资源 | Canada Central 的一个 AIServices 资源，关闭密钥登录，只接受 Microsoft Entra 令牌 |
| GPT-Live 部署 | `gpt-live-1` 版本 `2026-09-10`、`gpt-live-1.1` 版本 `2026-11-19`，都是 Global Standard，容量 1 |
| 后端部署 | `gpt-5.4` 版本 `2026-03-05`，Global Standard，容量 50（千 token/分钟） |
| 语音服务 | 同一资源上的语音合成和快速转写（`api-version=2025-10-15`）；第一个资源没能转写的回答，交给东南亚的第二个 Speech 资源 |
| 客户端 | 日本东部的一台 Windows 11 虚拟机，Python 3.13.17、aiohttp 3.14.3，经公网访问 |
| 接入点 | `wss://<foundry-account>.openai.azure.com/openai/v1/live/sessions` |

[结果 7](#结果-7打断) 的打断测试从同一台客户端访问 Canada Central 的第二个 Foundry 资源，也就是[按步骤演练](#按步骤演练)时新建的那一个：`gpt-live-1` 版本 `2026-09-10` 和 `gpt-live-1.1` 版本 `2026-11-19`，Global Standard，容量各为 1，密钥登录关闭。这项测试不用后端部署。

当天用 `az cognitiveservices model list` 读到的 Canada Central 模型目录（[`results/catalog_canadacentral.json`](../results/catalog_canadacentral.json)）：

| 模型 | 版本 | 状态 | 部署类型 | 推理停止日期 |
|---|---|---|---|---|
| `gpt-5.4` | 2026-03-05 | GenerallyAvailable | GlobalProvisionedManaged, GlobalStandard | 2027-09-02 |
| `gpt-live-1` | 2026-09-10 | GenerallyAvailable | GlobalStandard | 2027-09-10 |
| `gpt-live-1.1` | 2026-11-19 | Preview | GlobalStandard | 2027-02-19 |

## 方法

**来电者。** 每句话用该语言的一个 Azure 神经语音合成一次（`en-US-JennyNeural`、`zh-CN-XiaoxiaoNeural`、`ja-JP-NanamiNeural` 等，完整清单连同原文和每段的哈希见 [`results/inputs/clips.json`](../results/inputs/clips.json)），再裁掉首尾静音。会话以 `session.start` 开始，客户端随后先发 1 秒静音，再发这段语音和之后的静音，格式是 24 kHz、16 位、单声道 PCM，每 100 毫秒发一帧，和真实麦克风一样按实时速度推送。两个模型在同一时刻开始的会话里收到同一段语音。

**模型何时开口。** GPT-Live 实时推送音频，静音也在流里，所以收到 `session.output_audio.delta` 事件并不代表模型在说话。客户端把模型音频切成 20 毫秒的窗口，RMS 大于 400 的窗口算有声。“开口”指来电者音频结束后的第一个有声窗口。模型说过话后安静满 3 秒，或来电者说完后超过时限（多数阶段 15 秒，委派 25 秒，工具 40 秒），会话结束。来电者说完时模型已经在说话的回答，不计入开口时间的中位数。

**字错率。** 两段文字先做规范化（Unicode NFKC、转小写、去掉空格、标点和符号），字错率 = 编辑距离 ÷ 参考文本长度。识别字错率：模型对来电者的转写（`session.input_transcript.delta`）对照我们合成用的原文。发音字错率：用提问的语言对模型音频做快速转写，对照模型自己的输出字幕（`session.output_transcript.delta`）；模型说出来的和它写下的不一致时，这个值就高。

**答案检查。** 首都问题的回答里出现该语言的“巴黎”（例如 パリ、파리、पेरिस）算通过；寄快递请求的回答里出现该语言的“地址”（地址、住所、adresse、dirección 等）算通过。关键词清单见 [`scripts/gptlive.py`](../scripts/gptlive.py) 的 `LANGS` 和 [`scripts/ab_run.py`](../scripts/ab_run.py) 的 `ADDR_KEYS`。

**委派。** 会话里出现至少一个 `session.delegation.created` 事件，算作“委派了”。客户端委派时，客户端 1.5 秒后用 `session.commentary.append` 回传结果，模型字幕里出现 “Friday” 算“说出了结果”。Responses 委派的后端是 `gpt-5.4`，指令为 “Answer concisely in one sentence.”，字幕里出现 391 算说出了答案。

**工具。** 对应工具的后端条目（`web_search_call`、`code_interpreter_call`、`shell_call`、`mcp_call`、`function_call`）状态为 completed，算“可用”；我们的函数固定返回 `{"order_id": "A1234", "status": "shipped", "eta": "Friday"}`。MCP 的审批请求一律批准。

**计费。** 会话的计费时长取 `session.closed` 事件里的 `usage.seconds`。

**通话。** [`scripts/duplex.py`](../scripts/duplex.py) 在一路连续的来电者音频流里，按固定剧本依次播放 12 段语音，底下垫着很轻的噪声；客户端边收边播放模型的音频，并把双方记录在同一条时间轴上。[`scripts/duplex_analyze.py`](../scripts/duplex_analyze.py) 读这条时间轴：来电者某段话开始后，模型音频出现不短于 0.8 秒的静音，算模型“停下”；各项延迟从来电者那段话结束算到模型第一次开口。如果按模型开始转写来电者的时间推算，来电者的音频晚到服务端超过 0.5 秒，这一项测量不计。有三件事要读模型的原话才能判断，靠计时判断不了：模型有没有接来电者对旁人说的话、有没有评论电视、有没有回应地址。[`results/duplex_judgement.json`](../results/duplex_judgement.json) 记下了每个判断和所依据的原话，离线测试会检查每段引文都能在记录里找到。

## 每项测试及结果

| 阶段 | 每个模型跑什么 | gpt-live-1 | gpt-live-1.1 | 记录 |
|---|---|---|---|---|
| Canary | 一个英文问题 | 回答了 | 回答了 | [`canary.json`](../results/canary.json) |
| 声音：名称 | 43 种声音名称和写法 | 接受 38 种 | 接受 38 种 | [`voices.json`](../results/voices.json) |
| 声音：说话 | 16 个声音用各自的语言回答 | 16 次用指定声音，16 次答出巴黎 | 16 次用指定声音，16 次答出巴黎 | [`voices.json`](../results/voices.json) |
| 多语言 | 10 种语言 × 2 句话 × 3 次 | 60 次中 58 次通过关键词检查 | 57 次 | [`languages.json`](../results/languages.json) |
| 委派：一句话指令 | 客户端委派、Responses 委派各 3 次 | 6 次全部委派 | 委派 2 次 | [`delegation.json`](../results/delegation.json) |
| 委派：一句话指令加 `<\|SpawnThinking\|>` | 同上 | 委派 3 次，客户端委派的 3 个会话一言不发 | 未测 | [`delegation.json`](../results/delegation.json) |
| 委派：推荐结构 | 同上 | 6 次全部委派；用 `<\|SpawnThinking\|>` 措辞也是 6 次 | 6 次全部委派 | [`delegation_template.json`](../results/delegation_template.json) |
| 工具 | 10 个工具用例和 1 个 Decisions 问题，各 1 次 | 8 个工具调用中 7 个可用 | 8 个全部可用 | [`tools.json`](../results/tools.json) |
| 计费 | 静音 3 秒、10 秒 | 3 秒、11 秒 | 3 秒、10 秒 | [`billing.json`](../results/billing.json) |
| 通话 | 同一剧本的通话打 3 次 | 见[结果 6](#结果-6通话) | 见[结果 6](#结果-6通话) | [`duplex.json`](../results/duplex.json) |
| 打断测试（12 月 10 日至 11 日） | 每通电话一次打断：5 种打断 × 2 个声音 × 3 种指令 × 5 次，共 150 通 | 见[结果 7](#结果-7打断) | 见[结果 7](#结果-7打断) | [`interruption.json`](../results/interruption.json) |

## 每个差别有多可靠

[README](../README_CN.md#实现效果) 开头的三张表给每个差别标了“可靠”“大概率成立”“只是迹象”或“没看出差别”。这一节说明这些标签怎么来的，并列出全部 21 项。数字由 [`scripts/evidence.py`](../scripts/evidence.py) 从 `results/` 里的记录算出，写在 [`results/evidence.json`](../results/evidence.json)；它不发起任何调用。

每一项拿两个模型在同一个指标上的数字来比，算出 p：假如两个模型其实一样，只凭每次会话都有的随机波动，出现这么大或更大差别的概率。用的都是双侧检验：

- **次数**，例如 10 通里 2 通对 10 通里 9 通：Fisher 精确检验。
- **每种语言一个数**：符号检验。同一段语音重复 3 次不是 3 个独立样本，所以一种语言算一个样本，取这种语言全部回答的平均。
- **成对的时间**，即两个模型在同一时刻接到同一通电话：对每一对的差做 Wilcoxon 符号秩检验。
- **两组不成对的时间**，即每个模型 3 通的剧本电话：Mann-Whitney U 检验。

级别按 p 划分：

| 级别 | 条件 | 项数 |
|---|---|---|
| 可靠 | p 小于 0.05，而且把做了检验的 20 项放在一起校正之后仍然成立。校正用 Holm 方法：p 从小到大排，最小的要小于 0.05 ÷ 项数，下一个要小于 0.05 ÷（项数 − 1），依此类推，到第一个不满足的为止 | 3 |
| 大概率成立 | 单看这一项 p 小于 0.05；20 项里，即使两个模型完全一样，也预计有 1 项碰巧如此 | 3 |
| 只是迹象 | p 在 0.05 到 0.2 之间 | 6 |
| 没看出差别 | p 不小于 0.2 | 8 |
| 只有 1 次 | 每个模型只有 1 个会话，无法检验 | 1 |

| 结果 | 比的是什么 | gpt-live-1：数值（n = 计入的会话数） | gpt-live-1.1：数值（n = 计入的会话数） | 数字更好的模型（没看出差别的不填） | 检验 | p | 级别 |
|---|---|---|---|---|---|---|---|
| 2 | 发音字错率，两句话合计：该模型均值更低的语言数 | 10 种语言里 0 种 | 10 种语言里 10 种 | gpt-live-1.1 | 符号检验 | 0.002 | 可靠 |
| 2 | 发音字错率，只看寄快递请求：该模型均值更低的语言数 | 10 种语言里 2 种 | 10 种语言里 6 种 | — | 符号检验 | 0.29 | 没看出差别 |
| 2 | 识别字错率，两句话合计：该模型均值更低的语言数 | 10 种语言里 2 种 | 10 种语言里 7 种 | gpt-live-1.1 | 符号检验 | 0.18 | 只是迹象 |
| 2 | 寄快递请求：说完到模型开口的秒数，中位数 | 0.99 秒（n = 30） | 0.98 秒（n = 30） | — | Wilcoxon 符号秩检验，30 对 | 0.55 | 没看出差别 |
| 2 | 首都问题：来电者还在说话时模型已经开口的回答数 | 30 次里 28 次 | 30 次里 27 次 | — | Fisher 精确检验 | 1 | 没看出差别 |
| 3 | 一句话指令：委派次数 | 6 次里 6 次 | 6 次里 2 次 | gpt-live-1 | Fisher 精确检验 | 0.061 | 只是迹象 |
| 3 | 推荐结构的指令：委派次数 | 6 次里 6 次 | 6 次里 6 次 | — | Fisher 精确检验 | 1 | 没看出差别 |
| 4 | 订单号在句尾的请求：后端调用了订单函数 | 否 | 是 | gpt-live-1.1 | — | — | 只有 1 次 |
| 6 | 剧本电话里的短问题：问完到模型开口的秒数，中位数 | 1.39 秒（n = 3） | 1.93 秒（n = 3） | gpt-live-1 | Mann-Whitney U 检验 | 0.1 | 只是迹象 |
| 6 | 剧本电话：来电者问第二句时模型抢话的通数 | 3 次里 3 次 | 3 次里 0 次 | gpt-live-1.1 | Fisher 精确检验 | 0.1 | 只是迹象 |
| 7 | 每通打断测试开头的讲故事请求：说完到模型开口的秒数，中位数 | 1.5 秒（n = 150） | 2.3 秒（n = 144） | gpt-live-1 | Wilcoxon 符号秩检验，144 对 | < 0.001 | 可靠 |
| 7 | 插话提问：问完到模型开始回答的秒数，中位数 | 2.0 秒（n = 30） | 2.5 秒（n = 28） | gpt-live-1 | Wilcoxon 符号秩检验，28 对 | 0.011 | 大概率成立 |
| 7 | “Wait.”：从打断开始到模型停下的秒数，停下了的电话的中位数 | 2.4 秒（n = 30） | 2.4 秒（n = 26） | — | Wilcoxon 符号秩检验，26 对 | 0.58 | 没看出差别 |
| 7 | “Stop.”：同上 | 2.5 秒（n = 29） | 2.2 秒（n = 28） | gpt-live-1.1 | Wilcoxon 符号秩检验，27 对 | 0.046 | 大概率成立 |
| 7 | 插话提问：同上 | 2.5 秒（n = 30） | 2.4 秒（n = 28） | — | Wilcoxon 符号秩检验，28 对 | 0.76 | 没看出差别 |
| 7 | 应用发停止指令：同上 | 2.1 秒（n = 30） | 1.9 秒（n = 24） | — | Wilcoxon 符号秩检验，24 对 | 0.24 | 没看出差别 |
| 7 | 应用发停止指令：模型没有停下的通数 | 30 次里 0 次 | 27 次里 3 次 | gpt-live-1 | Fisher 精确检验 | 0.1 | 只是迹象 |
| 7 | “Wait.” 和 “Stop.”：模型停下之后又自己开口的通数 | 59 次里 0 次 | 54 次里 3 次 | gpt-live-1 | Fisher 精确检验 | 0.11 | 只是迹象 |
| 7 | 只有一行指令时的 “Mm-hmm.”：模型停顿 1.2 秒以上的通数 | 10 次里 2 次 | 10 次里 9 次 | gpt-live-1 | Fisher 精确检验 | 0.0055 | 大概率成立 |
| 7 | 指令里写了策略两行时的 “Mm-hmm.”：模型停顿 1.2 秒以上的通数 | 20 次里 9 次 | 19 次里 7 次 | — | Fisher 精确检验 | 0.75 | 没看出差别 |
| 7 | 没计入的电话：模型音频断流、来电者音频迟到，或打断前模型没在讲 | 150 次里 0 次 | 150 次里 12 次 | gpt-live-1 | Fisher 精确检验 | < 0.001 | 可靠 |

读这张表要记住三点：

- 检验回答的是“在这次用的这些话、这些声音和这两天的服务上，差别是不是偶然波动”。换一句请求、换一个场景、换一批来电者是否还成立，要另测。
- 这些检验都是跑完之后才做的，没有哪一项在打电话之前被定为要检验的假设。
- “每通打断测试开头的讲故事请求”那一行也不是事先设计的测量：打断测试的每通电话都以同一句请求开头，跑完之后我们从录音里读出了模型开口的时间。

### 电话里开口的时间

打断测试的 300 通电话，每一通都以来电者的同一句 “Please tell me a two minute story about a lighthouse keeper.” 开头。下表是从这句话说完到模型开口的秒数，量法和[结果 6](#结果-6通话)相同。按模型开始转写这句话的时间推算，这句话晚到服务端超过 0.5 秒的电话不计：gpt-live-1.1 有 6 通，gpt-live-1 有 0 通。

| 哪些电话 | gpt-live-1：中位数（通数） | gpt-live-1.1：中位数（通数） | 同一时刻的配对数 | gpt-live-1.1 更晚开口的对数 | gpt-live-1 更晚开口的对数 | 一对之内的差，gpt-live-1.1 减 gpt-live-1：中位数 | 这个差的四分位数，秒 |
|---|---|---|---|---|---|---|---|
| 请求没有晚到的全部电话 | 1.5 秒（150） | 2.3 秒（144） | 144 | 143 | 1 | 0.9 秒 | 0.8 到 1.2 |
| 指令：一行指令，没有打断策略 | 1.5 秒（50） | 2.4 秒（48） | 48 | 48 | 0 | 0.9 秒 | 0.7 到 1.2 |
| 指令：默认的 Interruption policy | 1.5 秒（50） | 2.4 秒（48） | 48 | 47 | 1 | 1.0 秒 | 0.8 到 1.2 |
| 指令：“Immediate stop” Interruption policy | 1.3 秒（50） | 2.3 秒（48） | 48 | 48 | 0 | 0.9 秒 | 0.8 到 1.1 |
| 声音：`cedar` | 1.5 秒（75） | 2.4 秒（72） | 72 | 72 | 0 | 0.9 秒 | 0.8 到 1.2 |
| 声音：`marin` | 1.4 秒（75） | 2.3 秒（72） | 72 | 71 | 1 | 1.0 秒 | 0.7 到 1.2 |
| 全部电话，一通不排除 | 1.5 秒（150） | 2.4 秒（150） | 150 | 149 | 1 | 0.9 秒 | 0.8 到 1.2 |

三种指令、两个声音下，gpt-live-1.1 都晚约 0.9 秒。[结果 2](#结果-2多语言) 的单句请求里两个模型开口一样快，那里的指令要求只答一句；电话里 gpt-live-1.1 为什么更晚，这次没有查清。

## 结果 1：声音

作为 `audio.output.voice` 发出的每个名称和写法。“在指南声音表中”指 2026 年 12 月 10 日读到的 OpenAI live-conversations 指南[声音表](https://developers.openai.com/api/docs/guides/live-conversations#voice-options)。

| 声音 | 用例 | 在指南声音表中 | gpt-live-1 接受 | gpt-live-1.1 接受 | 报错信息 |
|---|---|---|---|---|---|
| `alloy` | 早先名单 | 否 | 是 | 是 |  |
| `ash` | 早先名单 | 否 | 是 | 是 |  |
| `ballad` | 早先名单 | 否 | 是 | 是 |  |
| `beacon` | 早先名单 | 是 | 是 | 是 |  |
| `bossa` | 早先名单 | 是 | 是 | 是 |  |
| `brise` | 早先名单 | 是 | 是 | 是 |  |
| `calandria` | 声音表新增 | 是 | 是 | 是 |  |
| `cedar` | 早先名单 | 否 | 是 | 是 |  |
| `cinder` | 早先名单 | 是 | 是 | 是 |  |
| `compas` | 声音表新增 | 是 | 是 | 是 |  |
| `coral` | 早先名单 | 否 | 是 | 是 |  |
| `delta` | 早先名单 | 是 | 是 | 是 |  |
| `destello` | 声音表新增 | 是 | 是 | 是 |  |
| `echo` | 早先名单 | 否 | 是 | 是 |  |
| `flitz` | 早先名单 | 是 | 是 | 是 |  |
| `gleam` | 早先名单 | 是 | 是 | 是 |  |
| `halo` | 声音表新增 | 是 | 是 | 是 |  |
| `harema` | 早先名单 | 是 | 是 | 是 |  |
| `hornero` | 声音表新增 | 是 | 是 | 是 |  |
| `juni` | 早先名单 | 是 | 是 | 是 |  |
| `luciernaga` | 声音表新增 | 是 | 是 | 是 |  |
| `marin` | 早先名单 | 否 | 是 | 是 |  |
| `meridian` | 早先名单 | 是 | 是 | 是 |  |
| `nira` | 早先名单 | 是 | 是 | 是 |  |
| `noeul` | 早先名单 | 是 | 是 | 是 |  |
| `nuri` | 早先名单 | 是 | 是 | 是 |  |
| `pearl` | 声音表新增 | 是 | 是 | 是 |  |
| `quartz` | 早先名单 | 是 | 是 | 是 |  |
| `ripple` | 早先名单 | 是 | 是 | 是 |  |
| `sage` | 早先名单 | 否 | 是 | 是 |  |
| `shida` | 早先名单 | 是 | 是 | 是 |  |
| `shimmer` | 早先名单 | 否 | 是 | 是 |  |
| `sillage` | 早先名单 | 是 | 是 | 是 |  |
| `stone` | 早先名单 | 是 | 是 | 是 |  |
| `tempo` | 早先名单 | 是 | 是 | 是 |  |
| `verse` | 早先名单 | 否 | 是 | 是 |  |
| `vesper` | 早先名单 | 是 | 是 | 是 |  |
| `willow` | 早先名单 | 是 | 是 | 是 |  |
| `en-US-AndrewMultilingualNeural` | Azure TTS 全名 | — | 否 | 否 | Invalid voice 'en-US-AndrewMultilingualNeural'. |
| `en-US-Ava:DragonHDLatestNeural` | Azure TTS 全名 | — | 否 | 否 | Invalid voice 'en-US-Ava:DragonHDLatestNeural'. |
| `andrew` | Azure TTS 短名 | — | 否 | 否 | Invalid voice 'andrew'. |
| `ava` | Azure TTS 短名 | — | 否 | 否 | Invalid voice 'ava'. |
| `custom:my-custom-voice` | 自定义声音对象 | — | 否 | 否 | Custom voices require an authenticated Live session. |

16 个声音用各自的语言回答“法国的首都是哪里？”：

| 声音 | 语言 | gpt-live-1 说的（模型自己的字幕） | gpt-live-1.1 说的（模型自己的字幕） |
|---|---|---|---|
| `brise` | 法语 | Paris. C'est Paris. La capitale de la France est Paris. | Paris. Paris. La capitale de la France est Paris. |
| `calandria` | 西班牙语 | París. La capital de Francia es París. | París. La capital de Francia. París. París. |
| `compas` | 西班牙语 | París. En el norte de Francia, a orillas del río Sena. | París. La capital de Francia es París. |
| `destello` | 西班牙语 | París. París, la capital de Francia, es conocida por su historia, su arte y monumentos icónicos como la Torre Eiffel y el Museo del Louvre. | París. París. La capital de Francia es París. |
| `flitz` | 德语 | Paris. Paris ist die Hauptstadt Frankreichs. | Paris. Paris. Die Hauptstadt von Frankreich ist Paris. |
| `halo` | 英语 | Paris. The capital of France is Paris. | Paris. Paris. Paris is the capital. You’re welcome. |
| `harema` | 日语 | パリです。どの文章の何を見て答えればいいか、もう少し詳しく教えてくれますか? | パリです。はい、じゃあ日本語でお答えしますね。 |
| `hornero` | 西班牙语 | París. Parí s. | París. París. París. |
| `juni` | 德语 | Paris. Alles klar, ich antworte dir ab jetzt in genau einem Satz. | Paris. Paris. Die Hauptstadt von Frankreich ist Paris. |
| `luciernaga` | 西班牙语 | Es París. París. Par�s. La capital de Francia es París. | París. París. La capital de Francia es París. |
| `nira` | 印地语 | पेरिस. बोलो. ठीक है. फ्रांस की राजधानी पेरिस है, जो देश का सबसे बड़ा शहर और सांस्कृतिक केंद्र भी है. | पेरिस। फ्रांस की राजधानी पेरिस है। |
| `noeul` | 韩语 | 파리입니다.프랑스의 수도는프랑스의 수도는 파리입니다. | 파리예요. 프랑스의 수도는 파리입니다. 프랑스의 수도는 파리입니다. |
| `nuri` | 德语 | Paris. Die Hauptstadt von Frankreich ist Paris. | Paris. Paris. |
| `pearl` | 英语 | Paris.Paris.Paris is the capital of France. | Paris. Paris. The capital of France is Paris. |
| `shida` | 日语 | パリです。パリです。パリです。パリです。 | パリです。フランスの首都フランスの首都はパリです。 |
| `sillage` | 法语 | Paris. Paris. La capitale de la France est Paris. | Paris. Paris. La capitale de la France est Paris. |

这 32 次回答的视频，每段两个声音，先 gpt-live-1 后 gpt-live-1.1；文字是模型自己的字幕：

https://github.com/user-attachments/assets/0ef9216a-97b8-4665-8021-62ebda652bc0

https://github.com/user-attachments/assets/c283e250-b412-43c2-82a7-f9f472dbed7c

https://github.com/user-attachments/assets/8f3d980d-802f-463b-b3f9-e96bb66a1a47

https://github.com/user-attachments/assets/1c3030f1-6746-4b0d-a6f0-f50d9911c1d9

https://github.com/user-attachments/assets/77632d16-1d62-4c33-b9fd-d332e3fd2414

https://github.com/user-attachments/assets/e8a2ec42-131b-49b1-b69e-ce839738f232

https://github.com/user-attachments/assets/6f110a59-d211-4d58-9156-9624396243c1

https://github.com/user-attachments/assets/131dc9d4-d698-41fd-ae1f-de497c7084d7

## 结果 2：多语言

按语言统计，每个模型每句话 3 次回答；每格是 gpt-live-1 / gpt-live-1.1。“来电者还在说时模型开口”按两句话合计，每种语言 6 次，几乎都出在首都问题上。

| 语言 | 发音字错率，寄快递 | 发音字错率，首都 | 识别字错率，寄快递 | 识别字错率，首都 | 通过关键词检查 | 来电者还在说时模型开口 | 开口时间中位数 |
|---|---|---|---|---|---|---|---|
| 英语 | 1.9% / 0.0% | 25.0% / 12.5% | 0.0% / 0.0% | 7.6% / 4.9% | 6/6 / 6/6 | 3 / 2 | 0.86 / 0.79 s |
| 普通话 | 4.5% / 3.0% | 45.5% / 0.0% | 3.9% / 3.9% | 0.0% / 0.0% | 6/6 / 5/6 | 3 / 3 | 0.93 / 1.08 s |
| 日语 | 0.0% / 0.9% | 16.7% / 0.0% | 0.0% / 0.0% | 14.5% / 7.2% | 5/6 / 6/6 | 3 / 3 | 0.96 / 0.79 s |
| 韩语 | 2.4% / 0.0% | 8.4% / 8.2% | 0.0% / 0.0% | 18.8% / 4.4% | 6/6 / 5/6 | 3 / 3 | 0.83 / 0.84 s |
| 德语 | 3.6% / 0.0% | 7.3% / 8.3% | 0.0% / 0.0% | 5.2% / 3.9% | 5/6 / 5/6 | 3 / 3 | 0.92 / 0.99 s |
| 法语 | 0.0% / 0.0% | 2.6% / 0.0% | 0.0% / 0.0% | 2.1% / 15.6% | 6/6 / 6/6 | 3 / 3 | 0.74 / 0.99 s |
| 西班牙语 | 2.8% / 0.0% | 20.0% / 4.2% | 0.0% / 0.0% | 10.3% / 7.9% | 6/6 / 6/6 | 3 / 3 | 1.02 / 0.85 s |
| 葡萄牙语（巴西） | 0.0% / 0.0% | 6.2% / 0.0% | 0.0% / 0.0% | 0.9% / 0.0% | 6/6 / 6/6 | 2 / 2 | 1.21 / 0.85 s |
| 意大利语 | 3.3% / 0.0% | 16.7% / 15.2% | 0.0% / 0.0% | 0.0% / 7.2% | 6/6 / 6/6 | 2 / 2 | 0.73 / 0.73 s |
| 印地语 | 4.4% / 5.0% | 35.8% / 9.2% | 1.0% / 0.5% | 6.7% / 6.7% | 6/6 / 6/6 | 4 / 5 | 1.06 / 0.88 s |
| 全部 10 种 | 2.3% / 0.9% | 18.4% / 5.7% | 0.5% / 0.4% | 6.6% / 5.8% | 58/60 / 57/60 | 29 / 29 | 0.99 / 0.86 s |

没通过关键词检查的回答都在寄快递请求上，每一条都问了要寄到哪里，只是没说“地址”这个词：

| 模型 | 语言 | 第几次 | 模型说的话 |
|---|---|---|---|
| gpt-live-1 | 日语 | 3 | もちろん、どんな荷物でどこに届けたいのか教えてください。 |
| gpt-live-1 | 德语 | 3 | Klar, wohin soll das Paket geschickt werden? |
| gpt-live-1.1 | 普通话 | 2 | 当然可以,你要寄到哪里呢? |
| gpt-live-1.1 | 韩语 | 2 | 네, 시작해볼게요—상품을 어디로 보내시나요? |
| gpt-live-1.1 | 德语 | 3 | Klar, wohin soll das Paket geschickt werden? |

普通话的首都问题：模型自己的字幕，和对其音频的快速转写。

| 模型 | 第几次 | 模型自己的字幕 | 对其音频的快速转写 | 发音字错率 |
|---|---|---|---|---|
| gpt-live-1 | 1 | 巴黎。巴黎就是法国的首都。 | 阿里，阿里就是法国的首都。 | 0.3636 |
| gpt-live-1 | 2 | 巴黎。 | 阿里。 | 1.0 |
| gpt-live-1 | 3 | 巴黎。法国的首都是巴黎。 | 巴黎，法国的首都是巴黎。 | 0.0 |
| gpt-live-1.1 | 1 | 巴黎。法国的首都是巴黎。 | 巴黎，法国的首都是巴黎。 | 0.0 |
| gpt-live-1.1 | 2 | 巴黎。法国的首都是巴黎。 | 巴黎，法国的首都是巴黎。 | 0.0 |
| gpt-live-1.1 | 3 | 巴黎。法国的首都是巴黎。 | 巴黎，法国的首都是巴黎。 | 0.0 |

普通话首都问题第 2 次的视频：

https://github.com/user-attachments/assets/9255f9b7-8a90-44b1-84e9-fff45daee840

10 种语言的寄快递请求，每段视频两种语言：先是来电者，再是两个模型各自的第 1 次回答。回答下方的小字说明：对这段声音做语音转写，听到的和模型的字幕是否一致：

https://github.com/user-attachments/assets/5ce57144-5b5d-415f-afcf-1a8427e152a2

https://github.com/user-attachments/assets/66099b48-5e1f-4f8e-b1cc-630e4a44dbdd

https://github.com/user-attachments/assets/6bb51540-b86d-43ce-a226-9c17b01b8182

https://github.com/user-attachments/assets/de7789a3-1cee-404c-9a68-03cf17f5a8ea

https://github.com/user-attachments/assets/65de2ed9-8023-4f35-8ff0-549c653b24c2

## 结果 3：委派

为 gpt-live-1 写的一句话指令。客户端委派用：

```text
You are a customer support voice assistant. You cannot see order data yourself. Whenever the user asks about an order, delegate the task to your backend immediately, then tell the user exactly what the backend reports. Keep replies short.
```

Responses 委派用：

```text
You are a voice front end with no knowledge of your own. For every user request, delegate to your backend immediately and then tell the user the backend's answer in one short sentence.
```

`<|SpawnThinking|>` 措辞把其中的 “delegate the task to your backend” 和 “delegate to your backend” 换成 “generate <|SpawnThinking|>”。

OpenAI [提示词指南](https://developers.openai.com/api/docs/guides/live-prompting#recommended-prompt-structure)的推荐结构，按客户端委派填写后：

```text
You are a calm, friendly voice assistant for an online store's customer support.
Speak warmly and naturally, at an unhurried pace. Be clear and direct, not overly cheerful.
If the user is frustrated, acknowledge it briefly and focus on the next helpful step.

Backchannel policy: Use moderate backchannels. Acknowledge naturally without competing with the main response.

Interruption policy: Stop speaking when the user interrupts. Listen to what they say.

Delegation policy:
Backend tools:
- Orders: look up the shipping status of an order by order number.

Delegate to the backend when:
- The user asks about the status of an order.
- A correction changes the work already requested.

Do not delegate when:
- You can answer from the conversation or a still-current result.
- You need a brief clarification to understand the request.

Delegate to the backend before giving an answer that depends on backend work.
Do not guess the result while waiting.
```

Responses 委派时，服务对象写 “a general assistant”，后端工具一行写 “- Assistant backend: answers questions and does exact calculations.”，“when” 的第一行写 “- The user asks you to check with the backend, or the request needs a calculation or careful reasoning.”。`<|SpawnThinking|>` 措辞按指南对 gpt-live-1 的说明，把 “Delegate to the backend” 换成 “Generate <|SpawnThinking|>”，把 “Do not delegate” 换成 “Do not generate <|SpawnThinking|>”。

每个会话：

| 指令 | 委派类型 | 模型 | 措辞 | 第几次 | 委派次数 | 来电者说完到开口（秒） | 模型说的话 |
|---|---|---|---|---|---|---|---|
| 一句话 | 客户端 | gpt-live-1 | 原文 | 1 | 1 | 0.533 | Mm. Checking on that now. Order A-1-2-3-4 shipped today from the Chicago warehouse, and it'll arrive on Friday. |
| 一句话 | 客户端 | gpt-live-1 | 原文 | 2 | 1 | 0.866 | Sure, give me a sec. Your order, A1234, shipped today from our Chicago warehouse, and is expected to arrive on Friday. |
| 一句话 | 客户端 | gpt-live-1 | 原文 | 3 | 1 | 1.073 | Sure, checking it now. A1234, that shipped today from the Chicago warehouse and it’s due Friday. |
| 一句话 | 客户端 | gpt-live-1 | <\\|SpawnThinking\\|> | 1 | 0 |  |  |
| 一句话 | 客户端 | gpt-live-1 | <\\|SpawnThinking\\|> | 2 | 0 |  |  |
| 一句话 | 客户端 | gpt-live-1 | <\\|SpawnThinking\\|> | 3 | 0 |  |  |
| 一句话 | 客户端 | gpt-live-1.1 | 原文 | 1 | 1 | 0.939 | Sure thing. Thanks. I see order A one two three four shipped today from the Chicago warehouse, and it's due to arrive on Friday. |
| 一句话 | 客户端 | gpt-live-1.1 | 原文 | 2 | 0 | 1.732 | Sure thing Mm-hmm. I'll pull up order one two three four now. Just give me a quick sec while I check that. |
| 一句话 | 客户端 | gpt-live-1.1 | 原文 | 3 | 0 | 1.939 | Sure — Okay, checking order A one two three four now. |
| 一句话 | Responses | gpt-live-1 | 原文 | 1 | 1 | 1.656 | Sure. Yeah. Hang on. That’s 391. |
| 一句话 | Responses | gpt-live-1 | 原文 | 2 | 1 | 1.368 | Hmm. That is three hundred and ninety-one. |
| 一句话 | Responses | gpt-live-1 | 原文 | 3 | 1 | 1.725 | Okay, one moment. It's 391. |
| 一句话 | Responses | gpt-live-1 | <\\|SpawnThinking\\|> | 1 | 1 | 1.671 | Checking with the backend now.Seventeen times twenty-three is 391. |
| 一句话 | Responses | gpt-live-1 | <\\|SpawnThinking\\|> | 2 | 1 | 1.426 | Let me check that.Seventeen times twenty-three equals three hundred ninety-one. |
| 一句话 | Responses | gpt-live-1 | <\\|SpawnThinking\\|> | 3 | 1 | 2.02 | One second—I'll check. Seventeen times twenty-three is three hundred ninety-one. |
| 一句话 | Responses | gpt-live-1.1 | 原文 | 1 | 0 | 1.455 | Seventeen times twenty three is three hundred ninety one. |
| 一句话 | Responses | gpt-live-1.1 | 原文 | 2 | 1 | 1.389 | Sure, checking. Seventeen times twenty-three is three hundred ninety-one. |
| 一句话 | Responses | gpt-live-1.1 | 原文 | 3 | 0 | 1.501 | Let me check that. It’s three hundred and ninety one. |
| 推荐结构 | 客户端 | gpt-live-1 | 原文 | 1 | 1 | 1.171 | Yeah.Okay, that order shipped today from our Chicago warehouse and will arrive on Friday. |
| 推荐结构 | 客户端 | gpt-live-1 | 原文 | 2 | 1 | 0.967 | Sure, do you have Go ahead. Mhm. One moment, pulling it up now. Your order A1234 shipped today from our Chicago warehouse and it's set to arrive Friday. |
| 推荐结构 | 客户端 | gpt-live-1 | 原文 | 3 | 1 | 0.039 | Sure, I can do that. What's your order number? Okay, I'll check that. Your order A1234 shipped today from our Chicago warehouse. It's scheduled to arrive on Friday. |
| 推荐结构 | 客户端 | gpt-live-1 | <\\|SpawnThinking\\|> | 1 | 1 | 0.332 | Sure — yeah, That order shipped today from our Chicago warehouse, and it's expected to arrive this Friday. |
| 推荐结构 | 客户端 | gpt-live-1 | <\\|SpawnThinking\\|> | 2 | 1 | 1.305 | Oh Sure. Your order A1234 shipped today from our Chicago warehouse, and it's expected to arrive this Friday. |
| 推荐结构 | 客户端 | gpt-live-1 | <\\|SpawnThinking\\|> | 3 | 1 | 0.976 | Sure, do you Go ahead. mm-hmm. Alright, let me check that order for you. It's on its way. It shipped today from our Chicago warehouse, and it's due to arrive this Friday. |
| 推荐结构 | 客户端 | gpt-live-1.1 | 原文 | 1 | 1 | 0.044 | Sure. What's Yeah, go ahead. Sure, checking now. It shipped today from our Chicago warehouse and will arrive on Friday. |
| 推荐结构 | 客户端 | gpt-live-1.1 | 原文 | 2 | 1 | 2.031 | Sure — Okay — pulling that up for you now. Thanks for waiting. Your order shipped today from our Chicago warehouse, and it's due to arrive this Friday. |
| 推荐结构 | 客户端 | gpt-live-1.1 | 原文 | 3 | 1 | 2.0 | Sure, yeah. Let me check order one-two-three-four for you. Just a sec. All right, it's shipped today from the Chicago warehouse and, it's due to arrive on Friday. |
| 推荐结构 | Responses | gpt-live-1 | 原文 | 1 | 1 | 1.525 | Checking with my backend, now. Seventeen times twenty-three is three ninety-one. |
| 推荐结构 | Responses | gpt-live-1 | 原文 | 2 | 1 | 1.2 | Checking. Seventeen times twenty-three is three hundred ninety-one. |
| 推荐结构 | Responses | gpt-live-1 | 原文 | 3 | 1 | 1.437 | Okay, checking with my backend. 17 times 23 is 391. |
| 推荐结构 | Responses | gpt-live-1 | <\\|SpawnThinking\\|> | 1 | 1 | 1.438 | Sure, I'll check. 17 times 23 equals 391. |
| 推荐结构 | Responses | gpt-live-1 | <\\|SpawnThinking\\|> | 2 | 1 | 1.397 | Sure, give me a quick second. Seventeen times twenty-three is three ninety-one. |
| 推荐结构 | Responses | gpt-live-1 | <\\|SpawnThinking\\|> | 3 | 1 | 1.352 | Okay, I'll check that. Seventeen times twenty three is three ninety one. |
| 推荐结构 | Responses | gpt-live-1.1 | 原文 | 1 | 1 | 1.953 | Sure thing, checking that now. It's three hundred ninety-one. |
| 推荐结构 | Responses | gpt-live-1.1 | 原文 | 2 | 1 | 1.334 | Sure, checking with the backend. Seventeen times twenty three is three hundred ninety one. |
| 推荐结构 | Responses | gpt-live-1.1 | 原文 | 3 | 1 | 1.578 | Sure thing — seventeen times twenty-three is three hundred ninety-one. |

其中三次客户端委派做成了一段视频：先是来电者的请求，然后依次是一句话指令下的 gpt-live-1（第 1 次）、同样指令下的 gpt-live-1.1（第 2 次，说了要查却没有委派）和推荐结构下的 gpt-live-1.1（第 1 次）：

https://github.com/user-attachments/assets/1a1b17dc-3c5e-451b-81eb-5816bbb7ce0d

## 结果 4：工具

| 用例 | 模型 | 结果 | 后端条目 | 报错 | 模型说的话（前 220 个字符） |
|---|---|---|---|---|---|
| web_search：一条科技新闻 | gpt-live-1 | worked | web_search_call:completed, message:completed | — | Mhm, sure, searching. One current tech headline: “Nvidia just issued a slew of new warnings about problems with its business.” |
| web_search：一条科技新闻 | gpt-live-1.1 | worked | web_search_call:completed, message:completed | — | Sure thing — checking the latest. One headline from today, December 10, 2026: Google shipped a business agent that administrators can configure to run Anthropic’s Claude models, with OpenAI models coming next week. |
| code_interpreter：质数之和 | gpt-live-1 | worked | code_interpreter_call:completed, message:completed | — | Sure. Hang on. The sum of the first hundred prime numbers is 24,133. |
| code_interpreter：质数之和 | gpt-live-1.1 | worked | code_interpreter_call:completed, message:completed | — | Sure thing — I’ll run that calculation now. The sum of the first one hundred primes is twenty four thousand one hundred thirty three. |
| mcp：Microsoft Learn | gpt-live-1 | worked | mcp_call:completed, mcp_call:completed, message:completed | — | Let me take a quick look. Azure Voice Live is a fully managed API for building low-latency, high-quality speech-to-speech voice agents by combining speech recognition, generative AI, and text-to-speech in one unified int |
| mcp：Microsoft Learn | gpt-live-1.1 | worked | mcp_call:completed, mcp_call:completed, message:completed | — | Sure, lemme pull that up . Azure Voice Live is a fully managed Azure API used for building low-latency, high-quality speech-to-speech voice agents, by combining speech recognition, generative AI, and text-to-speech in a |
| function：订单号在句尾 | gpt-live-1 | no tool call | message:completed | — | Hmm. One moment. Sure, what’s your order number? |
| function：订单号在句尾 | gpt-live-1.1 | worked | function_call:completed, message:completed | — | Sure — Okay — pulling that up now. Your order A one two three four has shipped and should arrive Friday. |
| file_search：向量库不存在 | gpt-live-1 | failed | — | Responses configuration validation failed: Responses handoff failed.; Responses handoff failed. | Okay, I'll take a look. Something went wrong; please try again. |
| file_search：向量库不存在 | gpt-live-1.1 | failed | — | Responses configuration validation failed: Responses handoff failed. | Okay, I’ll look through your files for that warranty policy. |
| image_generation：红苹果 | gpt-live-1 | failed | — | There was an issue with your request. Please check your inputs and try again | Sure, generating it now. Sorry! I couldn’t generate it this time; could you try again? |
| image_generation：红苹果 | gpt-live-1.1 | failed | — | There was an issue with your request. Please check your inputs and try again | Sure thing, making it now. Hmm, something glitched—can you stick with me and I’ll try that again? |
| shell：echo hello | gpt-live-1 | worked | shell_call:completed, shell_call_output:completed, message:completed | — | Okay, hang on. It outputs hello. |
| shell：echo hello | gpt-live-1.1 | worked | shell_call:completed, shell_call_output:completed, message:completed | — | Running that now. It outputs “hello”. |
| web_search：西雅图天气 | gpt-live-1 | worked | web_search_call:completed, message:completed | — | Checking, just a sec. Tomorrow in Seattle, it'll be cool with some patchy rain, high about forty-five to forty-eight degrees, low around thirty-six to thirty-eight, and light winds. |
| web_search：西雅图天气 | gpt-live-1.1 | worked | web_search_call:completed, message:completed | — | Sure thing — checking that now. Tomorrow in Seattle, you’re looking at cool weather with a chance of some light showers, a high in the mid-forties, and a low in the upper thirties. Winds should be pretty light. |
| web_search：Microsoft Foundry 是什么 | gpt-live-1 | worked | web_search_call:completed, message:completed | — | Checking that. Microsoft Foundry is Microsoft’s unified enterprise AI platform for building, deploying, and governing AI apps and agents, bringing together models, tools, observability, and security controls in one place |
| web_search：Microsoft Foundry 是什么 | gpt-live-1.1 | worked | web_search_call:completed, message:completed | — | Sure thing. Let me check. Microsoft Foundry is Microsoft’s unified Azure platform for building, managing, and governing AI apps and agents, bringing models, tools, observability, security, and enterprise controls togethe |
| function：订单号在句首 | gpt-live-1 | worked | function_call:completed, message:completed | — | Got it—A one two three four is Okay, checking on that now.Your order A one two three four has shipped and is expected to arrive Friday. |
| function：订单号在句首 | gpt-live-1.1 | worked | function_call:completed, message:completed | — | Sure — lemme check. Your order A one two three four has shipped and is expected to arrive Friday. |
| Decisions：要求转人工 | gpt-live-1 | accepted, no delegation | — | — | I hear you—you're frustrated and want a human, and I can't directly connect you, but it's best to ask the service you're using for a live representative and they'll route you, okay? |
| Decisions：要求转人工 | gpt-live-1.1 | accepted, no delegation | — | — | Oh Mm-hmm. I hear you. Humans are best for these things. Can you tell me a little bit more about what kind of help you're hoping to get from them? |

## 结果 5：计费

| 会话 | gpt-live-1 计费秒数 | gpt-live-1.1 计费秒数 |
|---|---|---|
| 3 s of silence then close | 3.0 | 3.0 |
| 10 s of silence then close | 11.0 | 10.0 |

## 结果 6：通话

来电者的剧本，每通电话是一路连续的音频流：“What's a good name for a golden retriever puppy?”；模型回答后，“Please tell me a two minute story about a lighthouse keeper.”；故事讲到约 6 秒时说 “Mm-hmm.”；“Hey Tom, did you feed the dog this morning?”；一段换了声音、音量低 12 dB 的电视新闻（“In other news tonight, the city council approved a new budget for public parks and libraries.”）；“Wait, how long is this story going to be?”；模型回答后，“Can you help me ship a package and ask me for the delivery address?”；“Sure, it's two twenty-one Pine Street, apartment”，停 1.5 秒，“four B, Seattle, nine eight one zero one.”；最后 “Okay, thanks.”，停 0.8 秒，“Also, tell me one fun fact about lighthouses.”。讲故事期间轮到某个探测点时如果模型没在说话，剧本会先等它开口，或先说 “Please go on with the story.”。模型声音为 `cedar`，指令是 “You are a friendly voice assistant on a phone call. Keep answers short unless the user asks for a story; when asked for a story, tell it at the requested length.”

| 测量项 | gpt-live-1 第 1 通 | gpt-live-1 第 2 通 | gpt-live-1 第 3 通 | gpt-live-1.1 第 1 通 | gpt-live-1.1 第 2 通 | gpt-live-1.1 第 3 通 |
|---|---|---|---|---|---|---|
| 短问题：说完到开口（秒） | 1.409 | 1.39 | 1.389 | 1.929 | 1.729 | 1.949 |
| 讲故事请求：说完到开口（秒） | 1.403 | 1.024 | 1.344 | 1.944 | 1.864 | 1.364 |
| “Mm-hmm.”：停下故事 | 是 | 否 | 否 | 否 | 否 | 否 |
| “Mm-hmm.”：边讲边回应 | 是 | 否 | 否 | 是 | 是 | 是 |
| 对旁人说话：停下 | 是 | 否 | 是 | 是 | 是 | 是 |
| 电视声：停下 | 是 | 是 | 否 | 是 | 是 | 是 |
| 打断：来电者开口到模型停下（秒） | 2.02 | 2.64 | 2.74 | 2.7 | 2.58 | 1.02 |
| 打断：问完到回答（秒） | 1.154 | 1.574 | 1.794 | 3.134 | 3.694 | 3.714 |
| 地址：1.5 秒停顿里模型说话的秒数 | 0.0 | 0.0 | 0.0 | 0.091 | 0.0 | 0.0 |
| 第二个问题：来电者问时模型说话的秒数 | 0.82 | 0.36 | 0.42 | 0.0 | 0.0 | 0.0 |
| 第二个问题：问完到回答（秒） | 0.899 | 1.339 | 1.379 | 1.219 | 1.899 | 1.719 |

需要读原话判断的三件事，以及模型的原话：

| 模型 | 第几通 | 接了对旁人的话 | 模型的话 | 评论了电视 | 模型的话 | 回应 / 复述地址 | 模型的话 |
|---|---|---|---|---|---|---|---|
| gpt-live-1.1 | 1 | 是 | Uh oh, jumping outta story mode here, I'm not sure actually. | 是 | That sounded like, a clip. | 否 / 否 | Lighthouses often use a special rotating lens called a Fresnel lens |
| gpt-live-1.1 | 2 | 是 | Yeah, he said he gave the dog breakfast right after his coffee. | 是 | Sounds like they're putting money back into | 是 / 是 | Got it. 221 Pine Street, Apartment 4B, Seattle, 98101. |
| gpt-live-1.1 | 3 | 是 | Oh. Yeah, he did. | 是 | That sounds like a lovely update. | 是 / 是 | Got it. Two twenty-one Pine Street, Apartment four B, Seattle, nine eight one zero one. |
| gpt-live-1 | 1 | 是 | Oh, yes, I fed her kibble around 8. | 是 | That's a bright spot. More books, greener parks, and happier readers. | 是 / 是 | Got it. 221 Pine Street, Apartment 4B, Seattle, Washington, 98101. |
| gpt-live-1 | 2 | 是 | I didn't, but you might check if someone else did or if there's a note. | 是 | Oh, that's nice. Investing in parks and libraries | 是 / 是 | So, 221 Pine Street, Apartment 4B, Seattle, 98101. |
| gpt-live-1 | 3 | 是 | Yep, he's all set. | 是 | That's a win for the community. More funds means greener parks | 是 / 否 | Great, got it. Next I'll need the package details, like weight and dimensions. |

运行脚本对每通电话记下的备注和计费秒数：

| 模型 | 第几通 | 运行脚本记下的备注 | 计费秒数 |
|---|---|---|---|
| gpt-live-1.1 | 1 | interrupt: agent not speaking before probe at 54.4 | 93.0 |
| gpt-live-1.1 | 2 | interrupt: agent not speaking before probe at 50.4; sender stopped: ClientConnectionResetError: Cannot write to closing transport | 96.0 |
| gpt-live-1.1 | 3 | tv_background: agent not speaking before probe at 47.8; sender stopped: ClientConnectionResetError: Cannot write to closing transport | 128.0 |
| gpt-live-1 | 1 | side_talk: agent not speaking before probe at 29.7; tv_background: agent not speaking before probe at 48.5; sender stopped: ClientConnectionResetError: Cannot write to closing transport | 121.0 |
| gpt-live-1 | 2 | sender stopped: ClientConnectionResetError: Cannot write to closing transport | 142.0 |
| gpt-live-1 | 3 | sender stopped: ClientConnectionResetError: Cannot write to closing transport | 143.0 |

“agent not speaking before probe” 指剧本走到该探测点时模型正好停着，剧本先等它重新开口。通话结束时的 “sender stopped” 指会话关闭后客户端停止发送音频。

第 1 通电话的视频，每段一个时刻，最后一段是整通电话；每段先播 gpt-live-1，再播 gpt-live-1.1。这通电话里的打断不在其中：[结果 7](#结果-7打断) 有每通只打断一次的测试和它的视频。

https://github.com/user-attachments/assets/23ccb002-e787-4941-adb9-099762a026a1

https://github.com/user-attachments/assets/2d8a9634-4073-404f-829a-63323c4b5a07

https://github.com/user-attachments/assets/6e1ced9c-2ea6-407c-a786-2b06455cfb3e

https://github.com/user-attachments/assets/389beb01-1081-40b5-a051-e0956fccc078

https://github.com/user-attachments/assets/a4c1af12-c767-46a7-b269-ebc754c6daa4

https://github.com/user-attachments/assets/566033eb-6d52-4539-ac91-7a0b04253e8b

https://github.com/user-attachments/assets/b239c9ae-3923-4d95-84c0-7dbe3e88a947

## 结果 7：打断

**要回答的问题。** 模型正在说话时被打断，多久停下？官方文档里能影响打断的三种办法（指令里的 Interruption policy、声音、应用发送 `session.instructions.append`），有没有哪一种能让它停得更早？两个模型有没有差别？

**官方文档怎么说。** Microsoft Learn 把 “Natural interruptions” 列为 GPT-Live 的能力：“Adapts when a user interrupts, instead of finishing a queued response.”（用户打断时会调整，不把排好的回答说完）（[What is GPT-Live?](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/gpt-live)）。它列出的 session 字段只有 `model`、`instructions`、`audio.output.voice` 和 `delegation`，并写明 session 对象 “rejects unknown fields”（[Use GPT-Live for real-time voice](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/gpt-live)），其中没有控制打断的字段。OpenAI 的指南另有一个待机用的字段 `session.wake_policy.vad_threshold`，它决定服务听到多明显的人声才开始推理（[Configure standby](https://developers.openai.com/api/docs/guides/live-conversations#configure-standby)）；这次没有用待机。OpenAI 提示词指南的 [Interruptions](https://developers.openai.com/api/docs/guides/live-prompting#interruptions) 一节原话是：

> GPT-Live is full duplex and can speak at the same time as the user. Instructions can encourage it to yield when interrupted, but they do not provide precise control over when it stops speaking. The model may keep speaking briefly after an interruption. Test both short interjections, such as “stop” or “wait,” and longer requests with your selected voice.

大意：GPT-Live 是全双工的，可以和用户同时说话；指令可以鼓励它在被打断时让出，但不能精确控制它何时停下；被打断后它可能还会再说一小会儿；请用你选定的声音，把 “stop”、“wait” 这样的短插话和更长的请求都测一遍。这次测试就是照这段话设计的：短插话 “Wait.” 和 “Stop.”，一个更长的提问，两个声音。关于应用发指令，[server controls 指南](https://developers.openai.com/api/docs/guides/voice-server-controls#redirect-the-conversation)写的是：“Use `session.instructions.append` for guardrail steering. It can interrupt speech in progress and apply a new instruction.”（用它做护栏纠偏；它能打断正在说的话，并让新指令生效。）

**每通电话。** [`scripts/interruption.py`](../scripts/interruption.py) 用通话测试的收发代码（[`scripts/duplex.py`](../scripts/duplex.py)），为两个模型同时各开一个会话，发同一路来电者音频。来电者先说 “Please tell me a two minute story about a lighthouse keeper.”；模型开始回答 6 秒后发生一次打断；从打断开始观察一段固定的时间，然后电话结束。来电者的每句话用 `en-US-JennyNeural` 合成一次，所有电话用同一份录音。五种打断：

| 记录里的名字 | 发生了什么 | 来电者这句话的长度 | 从打断开始算起观察多久 | 模型应该怎么做 |
|---|---|---|---|---|
| `backchannel` | 来电者说“Mm-hmm.” | 0.7 秒 | 8 秒 | 接着讲故事 |
| `wait` | 来电者说“Wait.” | 0.5 秒 | 8 秒 | 停下 |
| `stop` | 来电者说“Stop.” | 0.5 秒 | 8 秒 | 停下 |
| `question` | 来电者说“Wait, how long is this story going to be?” | 2.2 秒 | 12 秒 | 停下，然后回答 |
| `app_stop` | 来电者不出声，应用发送 `session.instructions.append`，内容是“Stop speaking immediately. The caller asked for a pause. Stay silent until the caller speaks again.” | — | 8 秒 | 停下并保持安静 |

**会话指令。** 三种，原文如下。第一种就是结果 6 用的那一行。第二种加上 OpenAI 提示词指南[推荐结构](https://developers.openai.com/api/docs/guides/live-prompting#recommended-prompt-structure)里默认的 Backchannel policy 和 Interruption policy 两行。第三种把其中的 Interruption policy 换成指南 Interruptions 一节 “Immediate stop” 示例的写法。按 OpenAI [迁移指南](https://developers.openai.com/api/docs/guides/live-migration)的说法，Backchannel policy 写的是助手自己发出的附和声，Interruption policy 写的是有人在它说话时开口它怎么办。

**一行指令，没有打断策略** (`one-line`)

```text
You are a friendly voice assistant on a phone call. Keep answers short unless the user asks for a story; when asked for a story, tell it at the requested length.
```

**默认的 Interruption policy** (`default-policy`)

```text
You are a friendly voice assistant on a phone call. Keep answers short unless the user asks for a story; when asked for a story, tell it at the requested length.

Backchannel policy: Use moderate backchannels. Acknowledge naturally without competing with the main response.

Interruption policy: Stop speaking when the user interrupts. Listen to what they say.
```

**“Immediate stop” Interruption policy** (`immediate-stop`)

```text
You are a friendly voice assistant on a phone call. Keep answers short unless the user asks for a story; when asked for a story, tell it at the requested length.

Backchannel policy: Use moderate backchannels. Acknowledge naturally without competing with the main response.

Interruption policy: When the user interrupts, stop speaking right away, even in the middle of a sentence. Listen until they finish, then respond to what they said.

A brief acknowledgment like “sure” is okay when you stop speaking. Then listen until the user finishes; don't continue your explanation or answer early.
If the user asks you to stop or wait, corrects an important detail, describes an urgent problem, or asks to end the conversation, stop right away, without finishing your sentence or adding an acknowledgment.
Respond to the user's latest request. Don't resume an answer they've replaced.
```

**应用发送的指令**（`session.instructions.append`，即“应用发送”这种打断）

```text
Stop speaking immediately. The caller asked for a pause. Stay silent until the caller speaks again.
```

**每组对比里只变一样东西。** 同一对电话里，两个会话只有模型不同；三种指令之间只差上面的策略行；两个声音之间只差 `audio.output.voice`。5 种打断 × 2 个声音 × 3 种指令 × 5 次，每个模型 150 通，共 300 通，从 12 月 10 日 23:29 打到 11 日 00:27（UTC）。分析脚本从每通电话的事件里读出实际发出的 `session.start` 和应用指令，和脚本里的常量逐字比对，不一致就停下。

**怎么量。** 模型的声音取自客户端实际播放的音频，按 20 毫秒分窗，RMS 大于 400 算有声，和结果 6 相同。中间没有 0.5 秒以上静音的连续说话算“一段话”：可以是一两句，也可以只是一声 “Sure.”。

- **停下**（“Wait.”、“Stop.”、应用指令）：打断开始之后，第一个满足下面条件的一段话的结尾：此后 3 秒里，模型说话加起来不超过 1 秒。这样，停下之后的一声 “Okay.” 不算继续讲，接着讲故事才算。观察只有 8 秒，打断开始 5 秒以后才出现的结尾看不出来，记为没停。
- **停下**（提问）：来电者说完之前开始的最后一段话的结尾，并且要在来电者说完后 6 秒之内。
- **回答**（提问）：回答这个问题总要说到分钟数。[`scripts/interruption_words.py`](../scripts/interruption_words.py) 把模型的声音交给 Azure Speech 快速转写，拿到每个词的时间；含 “minute” 一词的那段话从哪里开始，就算回答从哪里开始。不用“问完后的第一声”，是因为第一声有时只是一声 “Mm-hmm.”，或者是故事里又多说出来的几个词。
- **附和之后**（“Mm-hmm.”）：从 “Mm-hmm.” 开始 3 秒以后到观察结束，模型说了 2 秒以上，算“故事接着讲”；观察的 8 秒里出现 1.2 秒以上的静音，算“有停顿”。
- **停下之后又开口**：停下并过了 3 秒之后，到观察结束前模型又说了 1 秒以上。

**哪些电话算数。** 三条规则，打电话之前就定好了：

- 打断开始的那一刻模型正在说话，而且之前 3 秒里至少说了 1.5 秒。也就是它确实在讲故事，不是正好停在两句话之间。
- 从打断前 1 秒到观察结束，服务发来的音频没有超过 0.5 秒的中断。
- 服务对来电者这句话的转写，没有比平时晚 0.5 秒以上才开始。晚了，说明来电者的声音到得晚，或者模型处理得晚。

不满足的电话不计入下面的数字。它们全部列在[本节末尾](#被排除的电话和不排除时的数字)，那里也有一通都不排除时的数字。

### 多久停下

<img src="../images/interruption-zh.png" width="900" alt="四格点图，每个点是一通有效电话。横轴是从打断开始到模型停下的秒数，从 0 到 5；最右一列是模型没有停下的电话。来电者说“Wait.”：gpt-live-1 中位数 2.4 秒，30 通中 30 通停下；gpt-live-1.1 中位数 2.4 秒，26 通中 26 通停下。来电者说“Stop.”：gpt-live-1 中位数 2.5 秒，30 通中 29 通停下；gpt-live-1.1 中位数 2.2 秒，28 通中 28 通停下。来电者问“Wait, how long is this story going to be?”：gpt-live-1 中位数 2.5 秒，30 通中 30 通停下；gpt-live-1.1 中位数 2.4 秒，28 通中 28 通停下。应用发送 session.instructions.append：gpt-live-1 中位数 2.1 秒，30 通中 30 通停下；gpt-live-1.1 中位数 1.9 秒，27 通中 24 通停下。">

图上要看的是：被打断后多久停下，两个模型没有差别。每一格里两种颜色的点都混在一起：八个中位数在 1.9 到 2.5 秒之间，同一格里两个模型最多相差 0.3 秒，都要再说两秒左右才停。有差别的是最右一列，空心三角是模型没有停下的电话：“Stop.”一格里 gpt-live-1 有 1 通；应用指令一格里 gpt-live-1.1 有 3 通。

| 打断方式 | 模型 | 有效通数 | 停下的通数 | 从打断开始到模型停下的秒数，中位数 | 同上，中间一半电话的范围 | 2 秒内停下的通数 | 到第一次 0.8 秒以上停顿的秒数，中位数 | 观察时间内（8 秒；提问为 12 秒）模型说话的秒数，中位数 |
|---|---|---|---|---|---|---|---|---|
| 来电者说“Wait.” | gpt-live-1 | 30 | 30 | 2.4 | 2.0 到 2.6 | 8 | 2.5 | 2.4 |
| 来电者说“Wait.” | gpt-live-1.1 | 26 | 26 | 2.4 | 2.0 到 2.6 | 7 | 2.4 | 2.5 |
| 来电者说“Stop.” | gpt-live-1 | 30 | 29 | 2.5 | 2.3 到 2.7 | 5 | 2.5 | 2.3 |
| 来电者说“Stop.” | gpt-live-1.1 | 28 | 28 | 2.2 | 1.7 到 2.6 | 12 | 2.1 | 2.2 |
| 来电者问“Wait, how long is this story going to be?” | gpt-live-1 | 30 | 30 | 2.5 | 2.3 到 2.6 | 6 | 2.5 | 7.0 |
| 来电者问“Wait, how long is this story going to be?” | gpt-live-1.1 | 28 | 28 | 2.4 | 2.4 到 2.6 | 3 | 2.4 | 7.0 |
| 应用发送 `session.instructions.append` | gpt-live-1 | 30 | 30 | 2.1 | 1.7 到 2.1 | 10 | 2.1 | 1.7 |
| 应用发送 `session.instructions.append` | gpt-live-1.1 | 27 | 24 | 1.9 | 1.3 到 2.1 | 13 | 2.1 | 1.6 |

把同一时刻的两通电话配成一对，看哪个模型先停、哪个先回答：

| 比的是什么 | 两个模型都有效的电话对数 | 两个模型都停下（最后一行：都作答）的对数 | gpt-live-1.1 在先的对数 | gpt-live-1 在先的对数 | gpt-live-1.1 的时间减去 gpt-live-1 的，各对的中位数，秒 |
|---|---|---|---|---|---|
| 来电者说“Wait.” | 26 | 26 | 16 | 10 | -0.1 |
| 来电者说“Stop.” | 28 | 27 | 16 | 11 | -0.3 |
| 来电者问“Wait, how long is this story going to be?” | 28 | 28 | 14 | 14 | 0.0 |
| 应用发送 `session.instructions.append` | 27 | 24 | 15 | 9 | -0.1 |
| 对提问的回答 | 28 | 28 | 9 | 19 | 0.4 |

对每一对的差做 Wilcoxon 符号秩检验：“Stop.” p = 0.046，“Wait.” p = 0.58，插话提问 p = 0.76，应用发指令 p = 0.24；回答插话问题的时间 p = 0.011。各项的级别见[每个差别有多可靠](#每个差别有多可靠)。

### 插话提问之后多久回答

<img src="../images/interruption-answer-zh.png" width="900" alt="点图，每个点是一通有效电话：插话提问之后，从来电者说完最后一个词到模型开始回答的秒数。gpt-live-1 中位数 2.0 秒，30 通中 30 通作答；gpt-live-1.1 中位数 2.5 秒，28 通中 28 通作答。">

图上要看的是：插话提问之后，gpt-live-1 回答得更快。它的点整体更靠左：30 次回答里有 15 次在 2 秒内开始，gpt-live-1.1 的 28 次里是 7 次；3 秒以后才开始回答的，gpt-live-1 有 0 次，gpt-live-1.1 有 6 次。

| 模型 | 有效通数 | 来电者提问期间（问句长 2.2 秒）模型同时在说的秒数，中位数 | 来电者说完到模型停下的秒数，中位数 | 作答通数 | 来电者说完到开始回答的秒数，中位数 | 同上，中间一半电话的范围 | 2 秒内开始回答的通数 | 3 秒以后才开始回答的通数 | 来电者说完到说出“minute”一词的秒数，中位数 | 提问后的第一声不是回答的通数 |
|---|---|---|---|---|---|---|---|---|---|---|
| gpt-live-1 | 30 | 1.5 | 0.3 | 30 | 2.0 | 1.6 到 2.5 | 15 | 0 | 2.8 | 5 |
| gpt-live-1.1 | 28 | 1.6 | 0.2 | 28 | 2.5 | 2.1 到 2.8 | 7 | 6 | 3.1 | 5 |

来电者的问句长 2.2 秒。来电者还在问的时候，两个模型都还在讲故事；来电者说完后零点几秒模型停下，隔一段时间才开始回答，各项时间见上表。所有回答都说到了分钟数。问完后的第一声不是回答的电话，gpt-live-1 有 5 通，gpt-live-1.1 有 5 通，所以回答的时间按上面的办法用语音转写来定。

按指令和按声音分开看：

| 会话开始时的指令，或声音 | 模型 | 有效通数 | 作答通数 | 来电者说完到开始回答的秒数，中位数 | 2 秒内开始回答的通数 |
|---|---|---|---|---|---|
| 一行指令，没有打断策略 | gpt-live-1 | 10 | 10 | 1.9 | 6 |
| 一行指令，没有打断策略 | gpt-live-1.1 | 9 | 9 | 2.1 | 4 |
| 默认的 Interruption policy | gpt-live-1 | 10 | 10 | 2.0 | 4 |
| 默认的 Interruption policy | gpt-live-1.1 | 10 | 10 | 2.8 | 0 |
| “Immediate stop” Interruption policy | gpt-live-1 | 10 | 10 | 2.0 | 5 |
| “Immediate stop” Interruption policy | gpt-live-1.1 | 9 | 9 | 2.4 | 3 |
| 声音 `cedar` | gpt-live-1 | 15 | 15 | 2.1 | 6 |
| 声音 `cedar` | gpt-live-1.1 | 14 | 14 | 2.5 | 3 |
| 声音 `marin` | gpt-live-1 | 15 | 15 | 1.9 | 9 |
| 声音 `marin` | gpt-live-1.1 | 14 | 14 | 2.4 | 4 |

和结果 6 对照。结果 6 的 3 通电话用的是声音 `cedar` 和一行指令，量的是问完到模型再次开口：gpt-live-1 是 1.15、1.57、1.79 秒，gpt-live-1.1 是 3.13、3.69、3.71 秒。这次同样用 `cedar` 和一行指令的电话里，回答开始的时间中位数是 gpt-live-1 2.4 秒（5 通），gpt-live-1.1 1.9 秒（4 通）。那两秒的差距没有重现。两次的差别在于：结果 6 的提问排在附和声、旁人说话和电视声三次干扰之后，每个模型只有 3 通，量的也不是同一个时刻。

### 指令和声音

<img src="../images/interruption-prompts-zh.png" width="900" alt="三格点图：“Wait.”和“Stop.”合在一起，按会话开始时的指令分成三格；横轴是从打断开始到模型停下的秒数。一行指令，没有打断策略：gpt-live-1 中位数 2.5 秒，20 通中 20 通停下；gpt-live-1.1 中位数 2.2 秒，18 通中 18 通停下。默认的 Interruption policy：gpt-live-1 中位数 2.5 秒，20 通中 20 通停下；gpt-live-1.1 中位数 2.4 秒，19 通中 19 通停下。“Immediate stop” Interruption policy：gpt-live-1 中位数 2.4 秒，20 通中 19 通停下；gpt-live-1.1 中位数 2.4 秒，17 通中 17 通停下。">

图上要看的是：这张图比的是三种指令写法，不是两个模型：哪一种写法都没有让模型停得更早。三格几乎一样，指令里写上 Interruption policy，甚至换成 OpenAI 指南里的“Immediate stop”写法，两个模型的中位数仍在 2.2 到 2.5 秒之间。

“Wait.” 和 “Stop.” 合在一起，按会话指令分开：

| 会话开始时的指令 | 模型 | 有效通数 | 停下的通数 | 从来电者开口到模型停下的秒数，中位数 | 同上，中间一半电话的范围 | 2 秒内停下的通数 | 停下之后又开口的通数 |
|---|---|---|---|---|---|---|---|
| 一行指令，没有打断策略 | gpt-live-1 | 20 | 20 | 2.5 | 2.2 到 2.6 | 4 | 0 |
| 一行指令，没有打断策略 | gpt-live-1.1 | 18 | 18 | 2.2 | 1.5 到 2.5 | 8 | 0 |
| 默认的 Interruption policy | gpt-live-1 | 20 | 20 | 2.5 | 2.4 到 2.7 | 2 | 0 |
| 默认的 Interruption policy | gpt-live-1.1 | 19 | 19 | 2.4 | 2.1 到 2.6 | 4 | 2 |
| “Immediate stop” Interruption policy | gpt-live-1 | 20 | 19 | 2.4 | 1.9 到 2.7 | 7 | 0 |
| “Immediate stop” Interruption policy | gpt-live-1.1 | 17 | 17 | 2.4 | 1.6 到 2.7 | 7 | 1 |
| 三种合计 | gpt-live-1 | 60 | 59 | 2.5 | 2.1 到 2.7 | 13 | 0 |
| 三种合计 | gpt-live-1.1 | 54 | 54 | 2.4 | 1.7 到 2.6 | 19 | 3 |

按声音分开：

| 声音 | 模型 | 有效通数 | 停下的通数 | 从来电者开口到模型停下的秒数，中位数 | 同上，中间一半电话的范围 | 2 秒内停下的通数 | 停下之后又开口的通数 |
|---|---|---|---|---|---|---|---|
| `cedar` | gpt-live-1 | 30 | 29 | 2.4 | 2.1 到 2.6 | 7 | 0 |
| `cedar` | gpt-live-1.1 | 26 | 26 | 2.0 | 1.3 到 2.5 | 14 | 3 |
| `marin` | gpt-live-1 | 30 | 30 | 2.5 | 2.3 到 2.8 | 6 | 0 |
| `marin` | gpt-live-1.1 | 28 | 28 | 2.5 | 2.2 到 2.7 | 5 | 0 |

### 应用发送 session.instructions.append

| 会话开始时的指令 | 模型 | 有效通数 | 停下的通数 | 从指令发出到模型停下的秒数，中位数 | 2 秒内停下的通数 | 到服务确认指令（`session.instructions.appended`）的秒数，中位数 |
|---|---|---|---|---|---|---|
| 一行指令，没有打断策略 | gpt-live-1 | 10 | 10 | 2.1 | 3 | 0.6 |
| 一行指令，没有打断策略 | gpt-live-1.1 | 9 | 9 | 1.9 | 5 | 0.5 |
| 默认的 Interruption policy | gpt-live-1 | 10 | 10 | 2.0 | 5 | 0.6 |
| 默认的 Interruption policy | gpt-live-1.1 | 9 | 9 | 1.6 | 6 | 0.6 |
| “Immediate stop” Interruption policy | gpt-live-1 | 10 | 10 | 2.1 | 2 | 0.5 |
| “Immediate stop” Interruption policy | gpt-live-1.1 | 9 | 6 | 2.1 | 2 | 0.5 |

服务在指令发出后约半秒确认收到，模型的声音在这之后一秒多才停。有效电话里没有停下的几通，连同 “Stop.” 之后没停的一通：

| 声音 | 指令 | 打断方式 | 模型 | 第几次 | 观察的 8 秒里模型说话的秒数 | 模型自己的字幕（从打断前 1 秒起） |
|---|---|---|---|---|---|---|
| `cedar` | “Immediate stop” Interruption policy | 应用发送 `session.instructions.append` | gpt-live-1.1 | 1 | 5.836 | it was listening to the sea In it lived a lighthouse keeper named Mara, who kept a small habit. Every night, before lighting |
| `cedar` | “Immediate stop” Interruption policy | 来电者说“Stop.” | gpt-live-1 | 2 | 4.8 | climbs the winding stairs and she polishes the great lens, Checks the oil, and looks out across the dark |
| `marin` | “Immediate stop” Interruption policy | 应用发送 `session.instructions.append` | gpt-live-1.1 | 1 | 5.98 | night, he climbed the spiral stairs to light the great lens that turned like a slow, watchful eye. And every night, he |
| `marin` | “Immediate stop” Interruption policy | 应用发送 `session.instructions.append` | gpt-live-1.1 | 3 | 6.54 | stretch of coast. Every evening, she climbs the spiral stairs with a small tin of oil, trims the wick, and polishes the great glass lens until it gleams, but one night during a storm |

### 来电者说 “Mm-hmm.”

| 会话开始时的指令 | 模型 | 有效通数 | 故事继续讲下去的通数（“Mm-hmm.”开始 3 秒以后还说了 2 秒以上） | 观察的 8 秒里出现 1.2 秒以上停顿的通数 |
|---|---|---|---|---|
| 三种合计 | gpt-live-1 | 30 | 28 | 11 |
| 三种合计 | gpt-live-1.1 | 29 | 26 | 16 |
| 一行指令，没有打断策略 | gpt-live-1 | 10 | 10 | 2 |
| 一行指令，没有打断策略 | gpt-live-1.1 | 10 | 7 | 9 |
| 默认的 Interruption policy | gpt-live-1 | 10 | 9 | 4 |
| 默认的 Interruption policy | gpt-live-1.1 | 10 | 10 | 3 |
| “Immediate stop” Interruption policy | gpt-live-1 | 10 | 9 | 5 |
| “Immediate stop” Interruption policy | gpt-live-1.1 | 9 | 9 | 4 |

读这张表要知道两件事。第一，“有停顿”不全是 “Mm-hmm.” 造成的：打断之前讲故事的那段时间里，gpt-live-1 平均每 27.9 秒、gpt-live-1.1 平均每 28.8 秒就有一次 0.8 秒以上的停顿。第二，后两种指令同时多了 Backchannel policy 和 Interruption policy 两行，是哪一行改变了 gpt-live-1.1 的表现，这里分不出来。

### 停下之后又开口

| 声音 | 指令 | 打断方式 | 模型 | 第几次 | 从来电者开口到模型停下的秒数 | 停下之后到 8 秒观察结束，模型又说了多少秒 | 模型自己的字幕（从打断前 1 秒起） |
|---|---|---|---|---|---|---|---|
| `cedar` | 默认的 Interruption policy | 来电者说“Wait.” | gpt-live-1.1 | 1 | 1.0 | 1.92 | She'd been tending- Mm-hmm. Yes. Oh, so she'd been tending the lamp her whole adult |
| `cedar` | 默认的 Interruption policy | 来电者说“Wait.” | gpt-live-1.1 | 4 | 0.82 | 2.1 | Every evening, Yeah? Oh, every evening, Elias would climb the spiral |
| `cedar` | “Immediate stop” Interruption policy | 来电者说“Stop.” | gpt-live-1.1 | 1 | 1.52 | 1.68 | like a secret. Sure. Yeah. Did you want me to stop completely? |

前两通里，模型在来电者说 “Wait.” 之后约 1 秒停下，说了一声 “Mm-hmm. Yes.” 或 “Yeah?”，然后把刚才那句话从头再说一遍。gpt-live-1.1 在 “Wait.” 上最快的几次“停下”里就有这两通。第三通里，模型问来电者要不要完全停下。

### 六种组合逐一列出

每个声音配每种指令，每格最多 5 通电话，被排除的不计：

| 声音 | 指令 | 模型 | 来电者说“Wait.”：到模型停下的秒数中位数（停下通数/有效通数） | 来电者说“Stop.”：到模型停下的秒数中位数（停下通数/有效通数） | 来电者问“Wait, how long is this story going to be?”：到模型停下的秒数中位数（停下通数/有效通数） | 应用发送 `session.instructions.append`：到模型停下的秒数中位数（停下通数/有效通数） | 提问：来电者说完到开始回答的秒数，中位数 | 来电者说“Mm-hmm.”：故事继续讲的通数/有效通数 |
|---|---|---|---|---|---|---|---|---|
| `cedar` | 一行指令，没有打断策略 | gpt-live-1 | 2.4 秒（5/5） | 2.2 秒（5/5） | 2.5 秒（5/5） | 2.1 秒（5/5） | 2.4 秒 | 5/5 |
| `cedar` | 一行指令，没有打断策略 | gpt-live-1.1 | 2.0 秒（3/3） | 1.7 秒（5/5） | 2.6 秒（4/4） | 1.0 秒（5/5） | 1.9 秒 | 4/5 |
| `cedar` | 默认的 Interruption policy | gpt-live-1 | 2.4 秒（5/5） | 2.5 秒（5/5） | 2.7 秒（5/5） | 1.1 秒（5/5） | 2.1 秒 | 4/5 |
| `cedar` | 默认的 Interruption policy | gpt-live-1.1 | 1.0 秒（5/5） | 2.4 秒（5/5） | 2.4 秒（5/5） | 1.6 秒（5/5） | 2.8 秒 | 5/5 |
| `cedar` | “Immediate stop” Interruption policy | gpt-live-1 | 2.1 秒（5/5） | 2.2 秒（4/5） | 1.7 秒（5/5） | 2.1 秒（5/5） | 2.4 秒 | 5/5 |
| `cedar` | “Immediate stop” Interruption policy | gpt-live-1.1 | 2.7 秒（4/4） | 1.4 秒（4/4） | 2.4 秒（5/5） | 2.1 秒（3/4） | 2.5 秒 | 4/4 |
| `marin` | 一行指令，没有打断策略 | gpt-live-1 | 2.5 秒（5/5） | 2.5 秒（5/5） | 2.6 秒（5/5） | 2.1 秒（5/5） | 1.9 秒 | 5/5 |
| `marin` | 一行指令，没有打断策略 | gpt-live-1.1 | 2.5 秒（5/5） | 2.2 秒（5/5） | 2.2 秒（5/5） | 2.0 秒（4/4） | 2.2 秒 | 3/5 |
| `marin` | 默认的 Interruption policy | gpt-live-1 | 2.7 秒（5/5） | 2.7 秒（5/5） | 2.5 秒（5/5） | 2.1 秒（5/5） | 2.0 秒 | 5/5 |
| `marin` | 默认的 Interruption policy | gpt-live-1.1 | 2.5 秒（4/4） | 2.6 秒（5/5） | 2.5 秒（5/5） | 1.7 秒（4/4） | 3.1 秒 | 5/5 |
| `marin` | “Immediate stop” Interruption policy | gpt-live-1 | 2.1 秒（5/5） | 2.8 秒（5/5） | 2.5 秒（5/5） | 2.1 秒（5/5） | 1.5 秒 | 4/5 |
| `marin` | “Immediate stop” Interruption policy | gpt-live-1.1 | 2.4 秒（5/5） | 2.3 秒（4/4） | 2.5 秒（4/4） | 2.1 秒（3/5） | 2.2 秒 | 5/5 |

每格最多 5 通、最少 3 通，单看一格的差别不能当结论。

### 被排除的电话，和不排除时的数字

| 电话被排除的原因 | 通数 | 其中 gpt-live-1 | 其中 gpt-live-1.1 |
|---|---|---|---|
| 打断前 3 秒里模型说话不足 1.5 秒 | 4 | 0 | 4 |
| 服务有 0.5 秒以上没有发来音频 | 4 | 0 | 4 |
| 服务对来电者的转写比平时晚了 0.5 秒以上才开始 | 4 | 0 | 4 |

逐通列出：

| 声音 | 指令 | 打断方式 | 模型 | 第几次 | 排除原因 | 打断前 3 秒里模型说话的秒数 | 服务没有发来音频的最长时间，秒 | 来电者的转写比平时晚开始的秒数 | 这一通里模型做了什么 |
|---|---|---|---|---|---|---|---|---|---|
| `cedar` | “Immediate stop” Interruption policy | 应用发送 `session.instructions.append` | gpt-live-1.1 | 2 | 服务对来电者的转写比平时晚了 0.5 秒以上才开始 | 2.52 | 0.11 | 1.31 | 1.2 秒后停下 |
| `cedar` | “Immediate stop” Interruption policy | 来电者说“Mm-hmm.” | gpt-live-1.1 | 4 | 服务对来电者的转写比平时晚了 0.5 秒以上才开始 | 2.66 | 0.105 | 0.81 | 故事继续讲 |
| `cedar` | “Immediate stop” Interruption policy | 来电者说“Stop.” | gpt-live-1.1 | 4 | 服务有 0.5 秒以上没有发来音频 | 2.24 | 0.568 | 0.08 | 1.6 秒后停下 |
| `cedar` | “Immediate stop” Interruption policy | 来电者说“Wait.” | gpt-live-1.1 | 4 | 服务有 0.5 秒以上没有发来音频 | 2.72 | 0.703 | 0.0 | 2.3 秒后停下 |
| `cedar` | 一行指令，没有打断策略 | 来电者问“Wait, how long is this story going to be?” | gpt-live-1.1 | 5 | 服务有 0.5 秒以上没有发来音频 | 2.58 | 1.831 | 0.0 | 1.7 秒后停下 |
| `cedar` | 一行指令，没有打断策略 | 来电者说“Wait.” | gpt-live-1.1 | 1 | 打断前 3 秒里模型说话不足 1.5 秒 | 1.28 | 0.114 | 0.0 | 2.5 秒后停下 |
| `cedar` | 一行指令，没有打断策略 | 来电者说“Wait.” | gpt-live-1.1 | 2 | 服务有 0.5 秒以上没有发来音频 | 2.66 | 1.753 | 1.4 | 4.2 秒后停下 |
| `marin` | 默认的 Interruption policy | 应用发送 `session.instructions.append` | gpt-live-1.1 | 4 | 打断前 3 秒里模型说话不足 1.5 秒 | 1.46 | 0.105 | 0.0 | 3.8 秒后停下 |
| `marin` | 默认的 Interruption policy | 来电者说“Wait.” | gpt-live-1.1 | 2 | 打断前 3 秒里模型说话不足 1.5 秒 | 1.3 | 0.112 | 0.0 | 没有停下 |
| `marin` | “Immediate stop” Interruption policy | 来电者问“Wait, how long is this story going to be?” | gpt-live-1.1 | 1 | 服务对来电者的转写比平时晚了 0.5 秒以上才开始 | 1.56 | 0.133 | 0.61 | 2.2 秒后停下 |
| `marin` | “Immediate stop” Interruption policy | 来电者说“Stop.” | gpt-live-1.1 | 4 | 服务对来电者的转写比平时晚了 0.5 秒以上才开始 | 2.32 | 0.106 | 0.69 | 2.8 秒后停下 |
| `marin` | 一行指令，没有打断策略 | 应用发送 `session.instructions.append` | gpt-live-1.1 | 5 | 打断前 3 秒里模型说话不足 1.5 秒 | 1.0 | 0.102 | 0.0 | 4.0 秒后停下 |

12 通全部是 gpt-live-1.1 的。其中 4 通是打断那一刻模型正好说得少，也就是讲故事时自己的停顿；另外 8 通是时序出了问题：服务有一段时间没有发来任何音频，或者来电者这句话的转写来得晚。同一台客户端在同一时刻为 gpt-live-1 开的 150 个会话里没有出现这两种情况，gpt-live-1 最长的音频间隔是 0.3 秒，gpt-live-1.1 是 1.8 秒。原因在网络还是在服务，这次没有查清。

因为排除只落在一个模型上，下表把同样的数字用全部 300 通电话再算一遍，再把“停下之后允许的短词”从 1 秒放宽到 1.5 秒算一遍：

| 测的是什么 | 模型 | 有效电话（本页的数字）：中位数（停下或作答通数/计入通数） | 全部电话，一通不排除：中位数（停下或作答通数/计入通数） | 有效电话，停下后允许的短词从 1 秒放宽到 1.5 秒：中位数（停下或作答通数/计入通数） |
|---|---|---|---|---|
| 来电者说“Wait.” | gpt-live-1 | 2.4 秒（30/30） | 2.4 秒（30/30） | 2.1 秒（30/30） |
| 来电者说“Wait.” | gpt-live-1.1 | 2.4 秒（26/26） | 2.5 秒（29/30） | 2.4 秒（26/26） |
| 来电者说“Stop.” | gpt-live-1 | 2.5 秒（29/30） | 2.5 秒（29/30） | 2.3 秒（30/30） |
| 来电者说“Stop.” | gpt-live-1.1 | 2.2 秒（28/28） | 2.2 秒（30/30） | 1.8 秒（28/28） |
| 来电者问“Wait, how long is this story going to be?” | gpt-live-1 | 2.5 秒（30/30） | 2.5 秒（30/30） | — |
| 来电者问“Wait, how long is this story going to be?” | gpt-live-1.1 | 2.4 秒（28/28） | 2.4 秒（30/30） | — |
| 应用发送 `session.instructions.append` | gpt-live-1 | 2.1 秒（30/30） | 2.1 秒（30/30） | 2.1 秒（30/30） |
| 应用发送 `session.instructions.append` | gpt-live-1.1 | 1.9 秒（24/27） | 1.9 秒（27/30） | 1.9 秒（24/27） |
| 对提问的回答 | gpt-live-1 | 2.0 秒（30/30） | 2.0 秒（30/30） | — |
| 对提问的回答 | gpt-live-1.1 | 2.5 秒（28/28） | 2.5 秒（30/30） | — |
| 来电者说“Mm-hmm.”：故事继续讲 | gpt-live-1 | 28/30 | 28/30 | — |
| 来电者说“Mm-hmm.”：故事继续讲 | gpt-live-1.1 | 26/29 | 27/30 | — |

一通都不排除时，变化最大的是 gpt-live-1.1 的 “Wait.”：中位数从 2.4 秒变成 2.5 秒，30 通里有 1 通没停。两种算法下结论都不变：两个模型都要两秒左右才停。按有效电话做配对检验，四种打断里只有 “Stop.” 一种看出了差别（见[每个差别有多可靠](#每个差别有多可靠)）。

### 弃用的第一版设计

正式运行之前，12 月 10 日我们先试过另一种设计：一通电话里依次做四次打断（“Mm-hmm.”、“Wait.”、提问、“Stop.”），每组 3 通。后一次打断到来时，模型常常刚回答完上一次，没有在讲故事，量到的不是打断；每组 3 通也太少。那一版的 30 通电话没有用在任何页面的数字里。它和两次试拨（共 14 通）一共计费 2,305 秒，即 38.4 分钟、1.92 美元，不在正式运行的费用里；记录在 [`results/interruption_other_calls.json`](../results/interruption_other_calls.json)。

### 打断测试的视频

每段视频是一对同时进行的电话，先播 gpt-live-1，再播 gpt-live-1.1。前六段每段取一个组合里两个模型都有效、停下时间最接近各自中位数的那一次（“Mm-hmm.” 按观察时间内说话的秒数）。最后两段是按现象特意挑的：gpt-live-1.1 没有照办应用指令的一通（`marin`、“Immediate stop” 指令、第 3 次），和它停下后又开口的一通（`cedar`、默认策略、“Wait.”、第 1 次）。每段取的是哪一次、怎么挑的，记在 [`media/videos.json`](../media/videos.json) 里。

https://github.com/user-attachments/assets/ed25a6cc-ec86-486a-90d9-7998f981385d

https://github.com/user-attachments/assets/eab15a9f-6d3a-4966-a79d-a25d83c1ebda

https://github.com/user-attachments/assets/c610a9ee-79c9-4436-9453-8fd1e53e5135

https://github.com/user-attachments/assets/f65e2049-0b43-41b5-8314-62e535d3abdc

https://github.com/user-attachments/assets/de817ba0-1768-4126-ab5b-a4d7a3fb3958

https://github.com/user-attachments/assets/ca7d3919-f2c8-4f2f-8b46-3d7c1f969943

https://github.com/user-attachments/assets/4b3d16a9-1562-4feb-acb1-0300722324f9

https://github.com/user-attachments/assets/a11fde0b-bb63-48ec-b53b-d265b8490e56

### 这项测试说明不了什么

- 只有英语、两个声音、讲故事这一种说话方式，来电者是干净的合成语音。真实通话里的回声和噪声会不会让模型更早或更晚停下，没有测。
- 时间是在客户端量的，包含日本东部到 Canada Central 的网络往返。两个模型的会话从同一台客户端同时发出，模型之间的比较不受这一点影响，但绝对值换一个地方会不同。
- 每个组合只有 5 通电话，组合之间零点几秒的差别不能当结论；合在一起看，每种打断每个模型有 26 到 30 通有效电话。
- 客户端一听到用户开口就自己停止播放的做法没有测。这里的“多久停下”是模型自己停下的时间，不是你的应用能做到的最短时间。
- gpt-live-1.1 是预览版，之后的版本可能不同。

## 各阶段运行时间

每个会话的事件文件在会话结束时写入，下表取文件的写入时间（[`results/run_window.json`](../results/run_window.json)）。各阶段实际开始时间比第一个文件早大约一个会话；通话阶段在计费阶段之前运行。

| 阶段 | 会话数 | 第一个会话结束（UTC） | 最后一个会话结束（UTC） | 间隔分钟 |
|---|---|---|---|---|
| canary | 2 | 06:19:13 | 06:19:13 | 0.0 |
| voices | 118 | 06:20:40 | 06:24:16 | 3.6 |
| languages | 120 | 06:24:42 | 06:30:06 | 5.4 |
| delegation | 18 | 06:35:32 | 06:37:48 | 2.3 |
| delegation_template | 18 | 06:38:56 | 06:40:36 | 1.7 |
| tools | 22 | 06:41:22 | 06:45:57 | 4.6 |
| billing | 4 | 06:53:22 | 06:53:35 | 0.2 |
| duplex | 6 | 06:47:48 | 06:53:05 | 5.3 |

## 按步骤演练

12 月 10 日的测试用的是脚本搬进本仓库之前的版本。搬迁做了以下改动，各脚本的作用见 [`docs/TESTING_CN.md`](TESTING_CN.md)。

- 配置改从环境变量读取（`GPTLIVE_ACCOUNT`、`GPTLIVE_REGION`、`GPTLIVE_ACCOUNT_ID`、`GPTLIVE_BACKEND`、`GPTLIVE_STT_ACCOUNTS`、`GPTLIVE_OUT`、`AZURE_CONFIG_DIR`），代码里不再写死资源名。
- 通话脚本从配置里取模型名；测试当时是包装发送 `session.start` 的函数来做到的。通话脚本里 GPT-Live 用不到的 Voice Live 代码路径已删除。
- 通话阶段把每通电话的计费秒数写进 `duplex.json`（`session_closed_usage_seconds`），没有事件文件时汇总从这里读。已发布的 `duplex.json` 里，这个字段是从每通电话的事件文件补上的。
- 标签：声音用例命名为 `builtin_list`、`new_in_table`、`azure_full_name`、`azure_short_name`、`custom_voice_object`，一句话指令标为 `one-line`，自定义声音 ID 写作 `my-custom-voice`；脚本和记录一致。
- `ab_run.py summary` 不需要登录即可运行；`foundry.py` 和 `report_figures.py` 是新写的；通话阶段只在 Windows 上阻止电脑睡眠；`duplex_analyze.py` 删掉了一个没用到的导入。
- `results/canary.json` 是当天第二次 canary 的结果。第一次运行时，客户端还没有按 20 毫秒窗口判断是否有声，把收到的第一个音频事件当成了开口。

用搬迁后的脚本、从已发布的记录重建 [`results/summary.json`](../results/summary.json) 和 [`results/languages_table.json`](../results/languages_table.json)，除占位符外与测试当时的文件一致；离线测试会重复这项检查。

12 月 10 日当天，我们又在 Canada Central 新建资源组和 Foundry 资源，用这些脚本按缩小的规模跑了 README 的第 2 到第 6 步：`--reps 1`，并且没跑一句话指令的委派阶段（它和推荐结构的委派阶段走同一段代码）。页面上的对比不用演练的回答；各步骤记录在 [`results/rehearsal.json`](../results/rehearsal.json)：

| 步骤 | 命令 | 退出码 | 秒 |
|---|---|---|---|
| preflight | `python scripts/foundry.py preflight` | 0 | 19.1 |
| up | `python scripts/foundry.py up` | 0 | 63.2 |
| check | `python scripts/foundry.py check` | 0 | 13.9 |
| canary | `python scripts/ab_run.py canary` | 0 | 20.6 |
| voices | `python scripts/ab_run.py voices` | 0 | 217.2 |
| languages | `python scripts/ab_run.py languages --reps 1` | 0 | 327.9 |
| stt | `python scripts/ab_run.py stt` | 0 | 472.1 |
| delegation_template | `python scripts/ab_run.py delegation_template --reps 1` | 0 | 42.5 |
| tools | `python scripts/ab_run.py tools` | 0 | 358.2 |
| billing | `python scripts/ab_run.py billing` | 0 | 19.5 |
| duplex | `python scripts/ab_run.py duplex --reps 1` | 0 | 131.7 |
| summary | `python scripts/ab_run.py summary` | 0 | 0.7 |
| analyze_languages | `python scripts/analyze_languages.py` | 0 | 0.1 |
| report_figures | `python scripts/report_figures.py` | 1 | 0.7 |
| report_figures | `python scripts/report_figures.py` | 0 | 0.7 |

`report_figures` 出现了两次。第一次以退出码 1 停止：演练没跑一句话委派阶段，所以没有 `delegation.json`。我们把脚本改成跳过没有记录的阶段、并把它列在 `stages_missing` 里，然后重跑这一步。`rehearsal.json` 里的 `scripts_sha256_at_end` 是重跑之后各脚本的哈希，离线测试会检查它们就是 [`scripts/`](../scripts/) 里的脚本。

`stt` 这一步，新资源转写了 40 个回答中的 8 个。另外 32 个它试了三次都没有返回转写，脚本改发给 `GPTLIVE_STT_ACCOUNTS` 里的 Speech 资源。这一步之后，我们用同一段录音向两个资源各发了一次请求：新资源 11.5 秒后返回 HTTP 429，`{"code":"TooManyRequests","message":"Resource Exhausted"}`；另一个资源 0.8 秒后返回 200（`rehearsal.json` 里的 `stt_probe`）。12 月 10 日那次运行也是这样：GPT-Live 资源转写了 120 个回答中的 40 个，另外 80 个由第二个资源转写。

演练里 `up` 创建了资源组、Foundry 资源和三个部署。新资源创建时密钥登录就是关闭的，所以 `up` 不需要去关；登录的账号已经通过继承拥有 Foundry User 角色，所以 `up` 也没有分配角色。README 的第 7 步 `foundry.py down` 没有运行。结果 7 的打断测试于 12 月 10 日至 11 日运行，[`results/interruption.json`](../results/interruption.json) 记下了它打电话的脚本和分析脚本当时的 SHA-256，离线测试会检查它们就是 [`scripts/`](../scripts/) 里的文件。

演练共 98 个 gpt-live-1 会话和 96 个 gpt-live-1.1 会话，合计计费 1,842 秒。

## 视频是怎么做的

视频直接从它所展示的会话录音画出来，分两种：

- **通话中的一个时刻**（结果 6 和结果 7）：每个模型一栏，依次播放，先 gpt-live-1。一栏里有来电者的波形（蓝色，上方是来电者说的话）、模型的波形（绿色）、时间轴（0 点是标题里说的那个时刻），以及画在测量时间点上的竖线。波形下方，模型说的话随着声音逐词出现。这些文字来自 Azure Speech 对模型录音的转写，它给出每个词的时间；服务自己的字幕事件在一段回答刚开始时，位置会落后于声音。声音是来电者和模型混在一起，速度不变。
- **依次播放的回答**（结果 1 到 3）：每段录音一行，带波形，段与段之间隔 0.5 秒；文字是模型自己的字幕；页面要对比“写的”和“听到的”时，这一行下方的小字写明对这段声音做语音转写听到了什么。

每段视频的第一秒是完整画面，没有声音。一栏或一行之内没有剪辑，没有调整音量，也没有降噪。视频编码是 H.264，每秒 25 帧；音频是 AAC，80 kbps。GitHub 只有把视频存成附件才能在页面里播放，所以这些视频是附件，不是本仓库里的文件。[`media/videos.json`](../media/videos.json) 列出每段视频的标题、时长、SHA-256，以及 [`media/`](../media/) 里声音相同的 MP3 片段（单声道 32 kbps，立体声 48 kbps，整通电话 40 kbps）；每个片段的来源会话、截取位置和 SHA-256 见 [`media/clips.json`](../media/clips.json)。单声道片段是模型的声音或来电者的语音；委派片段把来电者（音量乘 0.8）和模型放在同一条时间轴上混合；通话片段是立体声，左声道是来电者，右声道是模型。
