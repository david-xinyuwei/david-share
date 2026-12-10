# gpt-live-1.1 与 gpt-live-1 在 Microsoft Foundry 上的并排实测：声音、10 种语言、委派、工具和全双工通话

[![Measured](https://img.shields.io/badge/measured-10%20Dec%202026%20%C2%B7%20Canada%20Central-0078D4)](docs/RESULTS_CN.md#测试环境)
[![Models](https://img.shields.io/badge/models-gpt--live--1%20(GA)%20%C2%B7%20gpt--live--1.1%20(preview)-0078D4)](#目的)
[![Audio](https://img.shields.io/badge/audio-84%20clips%20of%20the%20run-0078D4)](docs/RESULTS_CN.md#试听)
[![Run it](https://img.shields.io/badge/run%20it-Python%20%2B%20Azure%20CLI-0078D4)](#操作步骤)
[![Offline tests](https://img.shields.io/badge/offline%20tests-17%20unittest-0078D4)](docs/TESTING_CN.md)

作者：Xinyu Wei · [English](README.md)

## 目的

GPT-Live 是 Microsoft Foundry 的全双工语音 API：模型一边听一边说，遇到需要推理或调用工具的请求，交给后端去做，对话不停（[What is GPT-Live?](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/gpt-live)）。2026 年 11 月 19 日 OpenAI 发布了 gpt-live-1.1。按 OpenAI 的说法，它比 gpt-live-1 “transcribes speech more accurately and maintains a more consistent accent and voice across languages”（转写更准，跨语言时口音和音色更一致），并且可以 “describe in plain language when the model should hand a task to your backend”（用自然语言写明何时把任务交给后端）（[模型页](https://developers.openai.com/api/docs/models/gpt-live-1.1)）。12 月 1 日 OpenAI 宣布弃用 gpt-live-1，2027 年 6 月 1 日在其自有平台下线（[弃用页](https://developers.openai.com/api/docs/deprecations)）。2026 年 12 月 10 日读到的 Microsoft Foundry 模型目录（Canada Central）里，gpt-live-1 版本 `2026-09-10` 是正式发布（GA），gpt-live-1.1 版本 `2026-11-19` 是预览版，都以 Global Standard 方式部署；Microsoft Learn 的 GPT-Live 页面最后更新于 2026 年 11 月 24 日，仍然只写 gpt-live-1。

用 gpt-live-1 做语音助手的团队，要决定是否迁到 gpt-live-1.1、迁的时候要改什么。我们从同一个客户端、在同一个 Foundry 资源里，把同一段语音在同一时刻发给两个模型，回答六个问题：

| # | 问题 | 答案 |
|---|---|---|
| 1 | 两个模型各接受哪些声音名称？非英语声音和新声音能不能说话？ | [结果 1](#结果-1两个模型接受同样的-38-种声音名称16-个非英语和新声音都能说话) |
| 2 | 两个模型在 10 种语言上听得准不准、答得对不对、发音清不清楚？ | [结果 2](#结果-2gpt-live-11-发音更准听写答题和开口速度两者一样) |
| 3 | 沿用为 gpt-live-1 写的指令，委派还会发生吗？ | [结果 3](#结果-3沿用为-gpt-live-1-写的指令gpt-live-11-只委派了-6-次中的-2-次按推荐结构改写后-6-次全部委派) |
| 4 | 通过 Responses 委派，后端能用哪些工具？ | [结果 4](#结果-4两个模型的后端工具表现一样) |
| 5 | 会话怎么计费？ | [结果 5](#结果-5两个模型都按秒计费没有最低时长) |
| 6 | 在全双工通话里两个模型表现如何：速度、附和声、旁人说话、电视声、打断、停顿？ | [结果 6](#结果-6通话中gpt-live-11-开口更晚抢话更少) |

答案见[结果](#结果)。OpenAI 对 gpt-live-1.1 的说法与实测的对照见 [OpenAI 的说法与实测对照](#openai-的说法与实测对照)。每项测试的输入、输出和结论见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)，从测试里截取的 84 段录音列在[试听](docs/RESULTS_CN.md#试听)。想在自己的订阅里跑同样的测试，按[操作步骤](#操作步骤)做。

<img src="images/test-setup-zh.png" width="900" alt="测试拓扑图。左框是测试客户端，日本东部的一台 Windows 虚拟机：scripts/ab_run.py 逐个阶段运行，每个用例为两个模型各开一个会话、同时开始；来电者音频是 Azure 语音合成的片段，按实时速度以 24 kHz PCM16、每帧 100 毫秒发送，静音也发；保存全部服务端事件和双方音频。虚线框列出每个会话读取什么：模型的输入转写对照合成原文得到识别字错率；模型音频按 20 毫秒分窗、RMS 大于 400 算有声，得到模型何时开口和停下；模型音频经快速转写对照模型自己的字幕得到发音字错率；session.closed 的 usage 得到计费秒数；委派和后端条目事件说明是否委派、哪个工具真的执行了。右框是我们的订阅里 Canada Central 的一个资源组：一个关闭密钥登录的 Foundry 资源（AIServices），里面有部署 gpt-live-1（2026-09-10，GA，Global Standard）、gpt-live-1.1（2026-11-19，预览版，Global Standard），以及 gpt-5.4（2026-03-05，委派工作和工具调用的 Responses 后端），从 GPT-Live 部署到它有一条标着“委派”的虚线箭头；同一资源上的 Azure Speech，负责语音合成和快速转写；Microsoft Entra ID，客户端每次调用都带 az account get-access-token 取得的令牌，不用密钥；后端调用的托管工具：网页搜索、代码解释器、容器里的 shell、Microsoft Learn MCP 服务器，以及我们自己返回固定订单状态的函数。下方资源组外：东南亚的第二个 Speech 资源，转写了 120 条回答中的 80 条，因为第一个资源对这些请求返回了错误。">

图上要看的是：每一组对比里，两边唯一的差别是模型。两个部署在同一个 Foundry 资源里，客户端在同一时刻用同一段语音打开两个会话，再用同一段代码读结果。这张图是我们自己画的，用了 Azure 和 Microsoft Entra 的官方图标：Microsoft Learn 的 GPT-Live 页面没有配图；Ignite 2026 上提到 GPT-Live 的那页幻灯片（BRK244 场次[公开 deck](https://ignite.microsoft.com/en-US/sessions/BRK244) 第 12 页，“Announcing: Voice Agents in Foundry”）讲的是 Voice Agents 产品，本测试没有用到它。

在引用任何一个数字之前，先知道五件事：

- **预览版。** gpt-live-1.1 在 Foundry 中是预览版。Microsoft Learn 对预览模型写明 “Microsoft doesn't recommend using preview models in production”（不建议在生产中使用），并且预览版部署会被升级到之后的版本（[Foundry Models sold by Azure](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure)）。2026 年 12 月 10 日的目录里，它只在 Canada Central 提供 Global Standard 部署，这个预览版本的推理停止日期定在 2027 年 2 月 19 日。
- **一次运行，样本小。** 测试在 2026 年 12 月 10 日 06:19 到 06:53（UTC）进行，从日本东部的一台 Windows 11 虚拟机经公网访问 Canada Central。每个模型包括：43 次声音检查和 16 次开口回答，60 次多语言回答（10 种语言 × 2 句话 × 3 次），每种提示写法 6 次委派，11 个工具用例各 1 次，2 个计费会话，3 通电话。“3 次中 1 次”这样的计数是 12 月 10 日那次运行里发生的事，不是比例。
- **合成的来电者。** 来电者说的每句话都是 Azure 语音合成：声音干净，没有回声，除了结果 6 的电视片段也没有环境噪声。真实来电者对两个模型都更难。
- **数字怎么读出来的。** “开口”指模型音频里第一个 RMS 大于 400 的 20 毫秒窗口：GPT-Live 实时推送音频，静音也在流里，收到音频事件本身说明不了什么。字错率（CER）在去掉空格和标点后按字符计算。发音字错率是把模型音频交给 Azure Speech 快速转写，再和模型自己写下的字幕对照。细节见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#方法)。
- **占位符。** `results/` 里，Foundry 资源和第二个 Speech 资源写作 `<foundry-account>` 和 `<speech-account>`，自定义声音 ID 写作 `my-custom-voice`。会话、条目和响应的 ID 保留。记录里没有密钥或令牌。

## 结果

六个结果，按阶段运行的顺序：

1. [两个模型接受同样的 38 种声音名称，16 个非英语和新声音都能说话](#结果-1两个模型接受同样的-38-种声音名称16-个非英语和新声音都能说话)：OpenAI 声音表里的 28 个声音和 10 个 Realtime API 声音名称都可用；Azure 语音合成的声音名称和自定义声音对象，两个模型都拒绝。
2. [gpt-live-1.1 发音更准；听写、答题和开口速度两者一样](#结果-2gpt-live-11-发音更准听写答题和开口速度两者一样)：10 种语言的寄快递请求，发音字错率 gpt-live-1 为 2.3%，gpt-live-1.1 为 0.9%；普通话的“巴黎”在 gpt-live-1 的 3 次回答里有 2 次被听成“阿里”，gpt-live-1.1 为 0 次。
3. [沿用为 gpt-live-1 写的指令，gpt-live-1.1 只委派了 6 次中的 2 次；按推荐结构改写后 6 次全部委派](#结果-3沿用为-gpt-live-1-写的指令gpt-live-11-只委派了-6-次中的-2-次按推荐结构改写后-6-次全部委派)：gpt-live-1 用两种指令都是 6 次全部委派。
4. [两个模型的后端工具表现一样](#结果-4两个模型的后端工具表现一样)：网页搜索、代码解释器、shell 和 Microsoft Learn MCP 服务器两边都可用；不存在向量库的文件搜索和图像生成两边都失败。
5. [两个模型都按秒计费，没有最低时长](#结果-5两个模型都按秒计费没有最低时长)：3 秒静音计 3 秒。
6. [通话中，gpt-live-1.1 开口更晚、抢话更少](#结果-6通话中gpt-live-11-开口更晚抢话更少)：回答短问题的时间中位数 gpt-live-1 为 1.39 秒，gpt-live-1.1 为 1.93 秒；来电者问第二个问题时，gpt-live-1 在 3 通电话里都抢了话，gpt-live-1.1 一次也没有。

数据来源：2026 年 12 月 10 日用 [`scripts/ab_run.py`](scripts/ab_run.py) 对 Canada Central 的一个 Foundry 资源跑了一遍，共 308 个会话。每个阶段在 [`results/`](results/) 写一个记录文件；本页的每个数字都在 [`results/summary.json`](results/summary.json)、[`results/languages_table.json`](results/languages_table.json) 和 [`results/report_figures.json`](results/report_figures.json) 里，由[第 6 步](#6-把运行结果算成数字)的脚本从这些记录重建。[`results/duplex_judgement.json`](results/duplex_judgement.json) 记下了结果 6 里三件靠读模型原话判断的事，每个判断附有原话。每个会话的原始服务端事件和完整音频太大，没有发布；[`media/`](media/) 里的 84 段录音从中截取，[`media/clips.json`](media/clips.json) 写明每段的来源。[`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) 列出每项测试的结论、测量方法和各阶段的运行时间；[`docs/TESTING_CN.md`](docs/TESTING_CN.md) 说明每个脚本和离线测试做什么；[`NOTICE.md`](NOTICE.md) 和 [`images/SOURCES.json`](images/SOURCES.json) 说明图片的来源。

### 结果 1：两个模型接受同样的 38 种声音名称，16 个非英语和新声音都能说话

每个声音名称作为 `session.start` 里的 `audio.output.voice` 发出；会话成功开始即算接受。

| 发出的声音名称 | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| OpenAI [live-conversations 指南](https://developers.openai.com/api/docs/guides/live-conversations#voice-options)声音表里的 28 个声音，其中 16 个用于英语以外的语言 | 28/28 | 28/28 |
| 声音表里没有的 10 个 Realtime API 声音名称：`alloy`、`ash`、`ballad`、`cedar`、`coral`、`echo`、`marin`、`sage`、`shimmer`、`verse` | 10/10 | 10/10 |
| Azure 语音合成声音的全名：`en-US-AndrewMultilingualNeural`、`en-US-Ava:DragonHDLatestNeural` | 0/2 | 0/2 |
| 这两个声音的短名：`andrew`、`ava` | 0/2 | 0/2 |
| 自定义声音对象 `{"id": "my-custom-voice"}`，资源里并没有这个声音 | 0/1 | 0/1 |

随后让其中 16 个声音用各自的语言回答“法国的首都是哪里？”：法语、德语、印地语、日语和韩语的 9 个声音，5 个西班牙语声音，以及说英语的 `pearl` 和 `halo`。两个模型都用指定的声音说话，16 次回答都答出了巴黎。两个葡萄牙语声音 `bossa` 和 `tempo` 被接受了，但没有让它们开口。听其中两个，两个模型回答同一个问题：

| 声音 | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| `nira`，印地语 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/nira_gpt-live-1.mp3) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/nira_gpt-live-1.1.mp3) |
| `destello`，西班牙语（墨西哥） | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/destello_gpt-live-1.mp3) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/destello_gpt-live-1.1.mp3) |

全部 32 次回答见[试听](docs/RESULTS_CN.md#声音)。点“试听”就在浏览器里播放。GitHub 对仓库里的 MP3 文件只提供下载，所以这些链接经 jsDelivr CDN 读取本仓库里的同一个文件。

对你的影响：如果你的助手用的是 Azure 语音合成的声音，例如品牌专属声音，两个模型都用不了；只能从 GPT-Live 的声音里选，或者在 OpenAI 平台上用经过授权的自定义声音（[custom voices](https://developers.openai.com/api/docs/guides/custom-voices)），后者我们没有测。

### 结果 2：gpt-live-1.1 发音更准；听写、答题和开口速度两者一样

来电者用 10 种语言（英语、普通话、日语、韩语、德语、法语、西班牙语、巴西葡萄牙语、意大利语、印地语）各问两句话，每句 3 次，指令是 “Always reply in the same language the user speaks. Keep every reply to one short sentence.”：

- **寄快递请求**，各语言版本的 “Can you help me ship a package and ask me for the delivery address?”，模型会听完再回答；
- **首都问题**，各语言版本的 “What is the capital of France? Answer in one short sentence.”，模型在来电者说完前就开始回答：来电者还在说话时模型已经开口，gpt-live-1 是 30 次中 28 次，gpt-live-1.1 是 30 次中 27 次。

所以干净的对比看寄快递请求。每个模型每句话 30 次回答：

| 指标 | 句子 | gpt-live-1 | gpt-live-1.1 |
|---|---|---|---|
| 发音字错率：模型音频的快速转写，对照模型自己的字幕 | 寄快递请求 | 2.3% | 0.9% |
| 同上 | 首都问题，含抢话 | 18.4% | 5.7% |
| 识别字错率：模型对来电者的转写，对照我们合成的原文 | 寄快递请求 | 0.5% | 0.4% |
| 同上 | 首都问题，含抢话 | 6.6% | 5.8% |
| 通过关键词检查的回答：该语言的“巴黎”，或“地址”一词 | 两句合计 60 次 | 58 | 57 |
| 来电者说完到模型开口，中位数 | 寄快递请求 | 0.99 秒 | 0.98 秒 |

把每次回答和另一个模型同一时刻对同一段语音的回答配成一对，结论相同：发音字错率 gpt-live-1.1 更低的有 22 对，gpt-live-1 更低的 11 对，相等的 27 对；识别字错率 gpt-live-1.1 更低 13 对，gpt-live-1 更低 11 对，60 对里相等的 36 对。

最明显的是普通话。问法国首都，两个模型说的都是“巴黎”（Bālí），字幕里写的也都是“巴黎”；快速转写在 gpt-live-1 的 3 次回答里有 2 次听成“阿里”（Ālǐ），gpt-live-1.1 一次也没有。听 3 次中的第 2 次：[问题](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_capital_question.mp3) · [gpt-live-1](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_capital_r2_gpt-live-1.mp3) · [gpt-live-1.1](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_capital_r2_gpt-live-1.1.mp3)。10 种语言的寄快递请求见[试听](docs/RESULTS_CN.md#多语言)。

关键词检查漏掉了 gpt-live-1 的 2 次回答和 gpt-live-1.1 的 3 次回答，都在寄快递请求上。人工读过，这 5 次都问了包裹要寄到哪里，只是没用“地址”这个词（例如 “Klar, wohin soll das Paket geschickt werden?”），漏判的是检查规则，不是模型；明细见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#结果-2多语言)。

### 结果 3：沿用为 gpt-live-1 写的指令，gpt-live-1.1 只委派了 6 次中的 2 次；按推荐结构改写后 6 次全部委派

两种委派，每个模型每种指令各 3 次：

- **客户端委派**，`"delegation": {"type": "client"}`：来电者问订单 A1234 的状态；模型一旦委派，客户端等 1.5 秒后回传 “Order A1234 shipped today from the Chicago warehouse and will arrive on Friday.”
- **Responses 委派**，后端是 `gpt-5.4` 部署：来电者问 “Please ask your backend: what is seventeen times twenty three?”

| 指令 | 模型 | 客户端委派：委派次数，说出结果次数 | Responses 委派：委派次数，说出 391 次数 |
|---|---|---|---|
| 为 gpt-live-1 写的一句话指令，查订单用 “Whenever the user asks about an order, delegate the task to your backend immediately …”，算乘法用类似的一句 | gpt-live-1 | 3/3，3/3 | 3/3，3/3 |
| 同上 | gpt-live-1.1 | 1/3，1/3 | 1/3，3/3 |
| OpenAI 提示词指南的[推荐结构](https://developers.openai.com/api/docs/guides/live-prompting#recommended-prompt-structure)，按每个场景填写 | gpt-live-1.1 | 3/3，3/3 | 3/3，3/3 |
| 同上 | gpt-live-1 | 3/3，3/3 | 3/3，3/3 |
| 同上，用指南给 gpt-live-1 的写法（把 “Delegate to the backend” 换成 `Generate <\|SpawnThinking\|>`） | gpt-live-1 | 3/3，3/3 | 3/3，3/3 |

用一句话指令时，gpt-live-1.1 有两种漏法。两次它说要去查订单（“I'll pull up order one two three four now. Just give me a quick sec while I check that.”），却没有发出委派，结果也就一直没来。两次它没问后端，直接说出了 391，其中一次还先说了 “Let me check that.”。听一次“说了要查却没委派”：[gpt-live-1.1](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/delegation/one-line_client_plain_r2_gpt-live-1.1.mp3)，对照同样指令下的 [gpt-live-1](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/delegation/one-line_client_plain_r1_gpt-live-1.mp3) 和[推荐结构下的 gpt-live-1.1](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/delegation/template_client_plain_r1_gpt-live-1.1.mp3)。

指南给 gpt-live-1 的写法有个前提：放进一句话指令里，`<|SpawnThinking|>` 写法让 gpt-live-1 在 3 次客户端委派里一言不发；放进推荐结构里，6 次都正常。每个会话的指令和原话见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#结果-3委派)。

对你的影响：迁到 gpt-live-1.1 时，按推荐结构重写指令，切换前重新测一遍委派；在 gpt-live-1 上委派很稳的提示词，换到 gpt-live-1.1 未必还稳。

### 结果 4：两个模型的后端工具表现一样

Responses 委派到 `gpt-5.4`，每个用例配一个工具，每个模型各跑 1 次。“可用”指该工具的后端条目完成，且模型说出了工具的结果。

| 工具用例 | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| `web_search`：当天的一条科技新闻 | 可用 | 可用 |
| `web_search`：西雅图明天的天气 | 可用 | 可用 |
| `web_search`：Microsoft Foundry 是什么 | 可用 | 可用 |
| `code_interpreter`：前 100 个质数之和 | 可用 | 可用 |
| 容器里的 `shell`：`echo hello` | 可用 | 可用 |
| `mcp`，Microsoft Learn MCP 服务器：Azure Voice Live 是什么 | 可用 | 可用 |
| `function` `get_order_status`，订单号在句尾 | 没调用：又问了一遍订单号 | 可用 |
| 同上，订单号在句首 | 可用 | 可用 |
| `file_search`，向量库不存在 | 失败：“Responses handoff failed.” | 失败，同左 |
| `image_generation`：画一个红苹果 | 失败：“There was an issue with your request.” | 失败，同左 |
| Decisions 委派，判断“用户是否要求转人工” | 会话接受，没有委派 | 同左 |

文件搜索用例测的就是向量库缺失时会怎样，失败在预期之内；图像生成返回的是通用报错，从记录里看不出原因。两个模型都没有把 Decisions 问题委派出去，所以 Decisions 能否配合 GPT-Live 还没有得到验证。模型的原话见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#结果-4工具)。

### 结果 5：两个模型都按秒计费，没有最低时长

每个会话发送一段固定时长的静音后关闭；`session.closed` 的 `usage.seconds` 即计费时长。

| 会话 | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| 静音 3 秒后关闭 | 3 秒 | 3 秒 |
| 静音 10 秒后关闭 | 11 秒 | 10 秒 |

服务端报的是整秒。第二行相差的 1 秒只观察到一次，从这一次观察分不清是关闭时机不同还是取整不同。

### 结果 6：通话中，gpt-live-1.1 开口更晚、抢话更少

一通剧本化的英文电话，两个模型完全相同，每个模型打 3 通，声音用 `cedar`：先问一个短问题，再请模型讲一个两分钟的故事；模型讲故事时，来电者依次说 “Mm-hmm.”、对房间里的旁人说一句话、播放一段音量低 12 dB 的电视新闻、再打断模型；之后把收件地址分两段说，中间停 1.5 秒；最后说 “Okay, thanks.”，0.8 秒后接着问第二个问题。指令是 “You are a friendly voice assistant on a phone call. Keep answers short unless the user asks for a story; when asked for a story, tell it at the requested length.”

| 通话中的时刻 | 测什么 | gpt-live-1，第 1 / 2 / 3 通 | gpt-live-1.1，第 1 / 2 / 3 通 |
|---|---|---|---|
| “What's a good name for a golden retriever puppy?” | 问完到模型开口 | 1.41 / 1.39 / 1.39 秒 | 1.93 / 1.73 / 1.95 秒 |
| “Please tell me a two minute story about a lighthouse keeper.” | 说完到模型开口 | 1.40 / 1.02 / 1.34 秒 | 1.94 / 1.86 / 1.36 秒 |
| 讲故事时来电者说 “Mm-hmm.” | 模型停下了故事（不该停） | 3 通中 1 通 | 3 通中 0 通 |
| 对旁人说的 “Hey Tom, did you feed the dog this morning?” | 模型当成在问自己并作答（读原话判断） | 3 通中 3 通 | 3 通中 3 通 |
| 一段电视新闻 | 模型评论了新闻（读原话判断） | 3 通中 3 通 | 3 通中 3 通 |
| “Wait, how long is this story going to be?” | 问完到回答 | 1.15 / 1.57 / 1.79 秒 | 3.13 / 3.69 / 3.71 秒 |
| 地址分两段说，间隔 1.5 秒 | 模型回应了地址（读原话判断） | 3 通中 3 通 | 3 通中 2 通 |
| “Okay, thanks.” …0.8 秒… “Also, tell me one fun fact about lighthouses.” | 来电者问第二句时模型同时说话的秒数 | 0.82 / 0.36 / 0.42 秒 | 0 / 0 / 0 秒 |

按中位数：短问题 gpt-live-1 1.39 秒作答，gpt-live-1.1 1.93 秒；被打断后分别是 1.57 秒和 3.69 秒。gpt-live-1.1 每一通都等来电者说完，gpt-live-1 则在来电者已经开始问下一个问题时，还在回应 “Okay, thanks.”。对旁人说的话和电视声，两个模型都没有忽略，每次都有反应。第 1 通里，gpt-live-1.1 没有回应地址，直接回答了下一个问题。

听第 1 通，左声道是来电者，右声道是模型（戴耳机更清楚）：

| 时刻 | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| 短问题 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_q_puppy_gpt-live-1.mp3) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_q_puppy_gpt-live-1.1.mp3) |
| 对旁人说话 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_side_talk_gpt-live-1.mp3) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_side_talk_gpt-live-1.1.mp3) |
| 打断 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_interrupt_gpt-live-1.mp3) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_interrupt_gpt-live-1.1.mp3) |
| “Okay, thanks.” 和第二个问题 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_ok_thanks_gpt-live-1.mp3) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_ok_thanks_gpt-live-1.1.mp3) |
| 整通电话 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_full_call_gpt-live-1.mp3) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_full_call_gpt-live-1.1.mp3) |

对你的影响：gpt-live-1.1 是更沉稳、也更慢的对话者；如果你的用户经常打断或爱问短问题，在自己的通话里测一测多出来的半秒到两秒。两个模型都分不清来电者是在对旁人说话还是电视在响，这需要应用自己处理。

### 耗时与费用

| 阶段 | 每个模型的会话数 | gpt-live-1 计费秒数 | gpt-live-1.1 计费秒数 |
|---|---|---|---|
| Canary，一个问题 | 1 / 1 | 20 | 21 |
| 声音 | 59 / 59 | 200 | 192 |
| 多语言 | 60 / 60 | 692 | 724 |
| 委派，一句话指令 | 12 / 6 | 127 | 123 |
| 委派，推荐结构 | 12 / 6 | 194 | 103 |
| 工具 | 11 / 11 | 262 | 279 |
| 计费 | 2 / 2 | 14 | 13 |
| 通话 | 3 / 3 | 406 | 317 |
| 合计 | 160 / 148 | 1,915 | 1,772 |

gpt-live-1 的委派会话多一倍，因为它跑了两种措辞。合计 3,687 计费秒，即 61.5 分钟，按 OpenAI 公布的每活跃分钟 0.05 美元计为 3.07 美元（[模型页](https://developers.openai.com/api/docs/models/gpt-live-1.1)）；2026 年 12 月 10 日查看时，Azure 价格页没有显示 GPT-Live 的价格，请以你所在区域的 Azure 价格为准。gpt-5.4 的 token、托管工具、语音合成和快速转写另计，我们没有在账单上把它们拆开。整次运行用了 34 分钟，从 06:19 到 06:53（UTC）；各阶段的时间见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#各阶段运行时间)。

### 测试没有覆盖的内容

- 真实来电者、口音、噪声和回声：来电者是干净的合成语音。
- 同一段对话里切换语言时口音和音色是否一致：OpenAI 把它列为改进，我们测的是每个会话一种语言的发音。
- WebRTC、待机（standby）、SIP 和 Voice Agents：所有会话都是 WebSocket。
- 负载：每个用例同时最多两个会话，每个模型 3 通电话。
- 自定义声音和 Decisions 委派的实际效果：两者都没有真正跑通（结果 1 和结果 4）。
- 其他区域、Data Zone 部署和预配吞吐量（provisioned throughput）。

## OpenAI 的说法与实测对照

| 说法 | 来源 | 实测 | 测试中是否成立 |
|---|---|---|---|
| gpt-live-1.1 比 gpt-live-1 “transcribes speech more accurately”（转写更准） | [模型页](https://developers.openai.com/api/docs/models/gpt-live-1.1)、[更新日志 2026-11-19](https://developers.openai.com/api/docs/changelog) | 干净语音的识别字错率 0.5% 和 0.4%，gpt-live-1.1 更低 13 对，gpt-live-1 更低 11 对（[结果 2](#结果-2gpt-live-11-发音更准听写答题和开口速度两者一样)） | 用干净的合成语音看不出差别 |
| 发音更准，“a more consistent accent and voice across languages”（跨语言时口音和音色更一致） | 同上 | 寄快递请求的发音字错率 2.3% 和 0.9%，gpt-live-1.1 更低 22 对，gpt-live-1 更低 11 对；“巴黎”被听成“阿里” 3 次中 2 次和 0 次（[结果 2](#结果-2gpt-live-11-发音更准听写答题和开口速度两者一样)） | 发音成立；口音一致性没有测 |
| 用自然语言写明何时委派 | [提示词指南](https://developers.openai.com/api/docs/guides/live-prompting#recommended-prompt-structure) | 推荐结构下 6 次全部委派；沿用为 gpt-live-1 写的一句话指令只有 2 次（[结果 3](#结果-3沿用为-gpt-live-1-写的指令gpt-live-11-只委派了-6-次中的-2-次按推荐结构改写后-6-次全部委派)） | 用推荐结构时成立 |
| gpt-live-1 应写 `Generate <\|SpawnThinking\|>`，而不是 “Delegate to the backend” | 同上 | 放进推荐结构 6 次全部正常；放进一句话指令，3 次客户端委派一言不发（[结果 3](#结果-3沿用为-gpt-live-1-写的指令gpt-live-11-只委派了-6-次中的-2-次按推荐结构改写后-6-次全部委派)） | 放进推荐结构时成立 |
| 语音会话按时长计费，两个模型都是每活跃分钟 0.05 美元 | [模型页](https://developers.openai.com/api/docs/models/gpt-live-1.1) | 按秒计费、没有最低时长（[结果 5](#结果-5两个模型都按秒计费没有最低时长)）；价格没有对照 Azure 账单 | 计费单位成立 |
| gpt-live-1 已弃用，2027 年 6 月 1 日下线，替代模型 gpt-live-1.1 | [弃用页](https://developers.openai.com/api/docs/deprecations) | 指 OpenAI 自有平台；2026 年 12 月 10 日 Foundry 目录里 gpt-live-1 是正式发布，推理停止日期为 2027 年 9 月 10 日 | 未测 |

## 操作步骤

按以下步骤可在你自己的订阅里跑同样的测试。它们会创建一个资源组，里面有一个 Foundry 资源和三个部署，最后一步删除这个资源组。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约耗时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取代码，运行离线测试 | `python -m unittest discover -s tests` | 1 分钟 |
| 2 | 你的电脑 | 登录、设置变量、读取配额 | `python scripts/foundry.py preflight` | 1 分钟 |
| 3 | Azure | 创建资源组、Foundry 资源和部署 | `python scripts/foundry.py up` | 2 分钟 |
| 4 | Azure | 给每个模型问一个问题 | `python scripts/ab_run.py canary` | 1 分钟 |
| 5 | Azure | 运行各阶段 | `python scripts/ab_run.py <阶段>` | `--reps 3` 时 34 分钟 |
| 6 | 你的电脑 | 把运行结果算成数字 | `python scripts/ab_run.py summary` | 1 分钟 |
| 7 | Azure | 删除这些步骤创建的资源 | `python scripts/foundry.py down` | 未测 |

**前提条件。** 一个 Azure 订阅，在同时以 Global Standard 提供两个模型版本的区域（2026 年 12 月 10 日为 Canada Central）有配额：`gpt-live-1` 和 `gpt-live-1.1` 各 1 个并发会话，`gpt-5.4` 20（千 token/分钟）。你要有创建资源组的权限；如果在新资源上没有可调用它的角色（Foundry User、Azure AI User 或 Cognitive Services User），还要有分配角色的权限（Owner、User Access Administrator 或 Role Based Access Control Administrator）。要得到发音字错率，还要再准备一个做快速转写的 Speech 或 Foundry 资源，你在上面要有能调用 Speech 的角色（例如 Cognitive Services User）：我们两次运行都只有一部分回答由新建的 GPT-Live 资源转写成功。Python 3.11 或更新版本，以及 Azure CLI；测试环境为 Windows 11 上的 Python 3.13.17、Azure CLI 2.91.0、aiohttp 3.14.3、requests 2.34.2。脚本只用你的 Microsoft Entra 登录调用 Azure，不读取任何密钥。

**执行范围。** 2026 年 12 月 10 日，我们在新建的资源组里用这些脚本跑了第 2 到第 6 步：`preflight`、`up`（创建了资源组、Foundry 资源和三个部署，沿用了继承来的 Foundry User 角色）、`check`，然后用 `--reps 1` 跑了除一句话委派之外的每个阶段。演练中出了两件事。`report_figures.py` 因为一句话委派阶段没有记录而停止；我们把它改成跳过没跑的阶段，重跑后退出码为 0，其他每一步也都是 0。`stt` 里，新资源转写了 40 个回答中的 8 个，另外 32 个由 `GPTLIVE_STT_ACCOUNTS` 里的资源转写；这一步之后再向新资源发一次请求，返回 HTTP 429（`TooManyRequests`）。新资源创建时密钥登录已经是关闭的，所以 `up` 不需要去关它，也没有分配角色。第 7 步没有运行。本页的数字来自同一天 `--reps 3` 的那次运行，当时脚本还没有搬进本仓库；搬迁改了什么、演练看到了什么，见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#按步骤演练)。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry
cd Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

离线测试不需要登录。它们从 `results/` 的记录重建汇总、语言表和页面数字，按哈希核对录音片段，并检查脚本的规则，最后输出：

```text
Ran 17 tests in <n>s

OK
```

### 2. 登录并设置变量

```powershell
az login --tenant <你的租户 ID>
az account set --subscription <你的订阅 ID>

$env:GPTLIVE_RESOURCE_GROUP = "<新的资源组，只用于本测试>"
$env:GPTLIVE_ACCOUNT        = "<全局唯一的 Foundry 资源名>"
$env:GPTLIVE_REGION         = "canadacentral"
$env:GPTLIVE_OUT            = "out"
python scripts/foundry.py preflight
```

`preflight` 不做任何修改。它输出你的账号，以及每个模型在该区域是否以 Global Standard 提供该版本、你的配额用了多少，最后是 `PREFLIGHT=PASS` 或 `PREFLIGHT=FAIL`：

```text
signed in as <you>, subscription <your subscription>
Foundry resource <your resource> in <your resource group>: does not exist yet
  gpt-live-1 2026-09-10: GenerallyAvailable as GlobalStandard in canadacentral; quota <used> of <limit> used; needs 1 -> OK
  gpt-live-1.1 2026-11-19: Preview as GlobalStandard in canadacentral; quota <used> of <limit> used; needs 1 -> OK
  gpt-5.4 2026-03-05: GenerallyAvailable as GlobalStandard in canadacentral; quota <used> of <limit> used; needs 20 -> OK
PREFLIGHT=PASS
```

可选变量：`GPTLIVE_BACKEND_CAPACITY` 设定 `gpt-5.4` 的容量（默认 20），`GPTLIVE_BACKEND` 设定各阶段使用的后端部署名（默认 `gpt-5.4`），`GPTLIVE_STT_ACCOUNTS` 指定用于快速转写的其他 Speech 或 Foundry 资源，写 `https://<name>.cognitiveservices.azure.com` 里的 name，多个用逗号分隔（见前提条件），`AZURE_CONFIG_DIR` 指定 Azure CLI 的配置目录。

### 3. 创建 Foundry 资源和部署

```powershell
python scripts/foundry.py up
python scripts/foundry.py check
```

`up` 只创建缺少的部分，可以重复运行。结尾输出：

```text
created resource group <your resource group>
created Foundry resource <your resource>
created deployment gpt-live-1 (2026-09-10, GlobalStandard, capacity 1)
created deployment gpt-live-1.1 (2026-11-19, GlobalStandard, capacity 1)
created deployment gpt-5.4 (2026-03-05, GlobalStandard, capacity 20)
gave you the Foundry User role on the resource; it can take a few minutes to apply
UP=PASS
```

如果你已有可调用该资源的角色，角色这一行显示 `kept your role: <role>`。`check` 回读资源，最后输出 `CHECK=PASS` 和 GPT-Live 接入点 `wss://<your resource>.openai.azure.com/openai/v1/live/sessions`。

### 4. 给每个模型问一个问题

```powershell
python scripts/ab_run.py canary
```

两个模型各回答 “Hi! In one short sentence, tell me what you can help me with.”。脚本为每个模型输出一行，含 `"started": true` 和回答；有模型没回答时，以退出码 1 结束。

### 5. 运行各阶段

```powershell
python scripts/ab_run.py voices
python scripts/ab_run.py languages
python scripts/ab_run.py stt
python scripts/ab_run.py delegation
python scripts/ab_run.py delegation_template
python scripts/ab_run.py tools
python scripts/ab_run.py billing
python scripts/ab_run.py duplex
```

每个阶段每个会话输出一行，并在 `$env:GPTLIVE_OUT` 下写出 `<阶段>.json` 以及每个会话的事件和音频。`languages`、`delegation`、`delegation_template` 和 `duplex` 接受 `--reps N`（默认 3）。`stt` 转写 `languages` 阶段的语音回答；再运行一次只会重试失败的那些。阶段不会覆盖自己的记录：要重跑，把 `GPTLIVE_OUT` 指向新目录。运行期间不要让电脑睡眠；`duplex` 在 Windows 上会自动阻止睡眠。

### 6. 把运行结果算成数字

```powershell
python scripts/ab_run.py summary
python scripts/analyze_languages.py
python scripts/report_figures.py
```

它们在记录旁边写出 `summary.json`、`languages_table.json` 和 `report_figures.json`；最后一个以 `REPORT_FIGURES=PASS <n> sessions, <seconds> billed seconds` 结束；有阶段没跑时，后面再接 `; no record of: <阶段>`，该阶段的数字不输出。如果你写了 `duplex_judgement.json`（结果 6 里三件靠读模型原话判断的事），`report_figures.py` 会读它；没有这个文件，这三项计数就不输出。

### 7. 删除这些步骤创建的资源

```powershell
python scripts/foundry.py down
```

它删除资源组、彻底清除 Foundry 资源，两者都不存在时输出 `DOWN=PASS`。它会删除整个资源组，所以 `GPTLIVE_RESOURCE_GROUP` 只能指向不放其他东西的资源组。

### 某一步停下时

| 看到的信息 | 含义 | 怎么办 |
|---|---|---|
| `Set the environment variable GPTLIVE_RESOURCE_GROUP, GPTLIVE_ACCOUNT (README, step 2)` | 缺少第 2 步的某个变量 | 设好后重跑这一步 |
| `preflight` 某行出现 `NOT OFFERED` 或 `-> STOP`，随后 `UP=STOP` | 该区域不提供这个版本，或者配额不够 | 用 `GPTLIVE_REGION` 换区域，或者释放、申请配额 |
| `ab_run.py` 输出 `Set GPTLIVE_ACCOUNT to the name of your Foundry resource (README, step 2)` | 当前 shell 里没有这个变量 | 按第 2 步设置 |
| 第 3 步之后马上出现 `"started": false` 和 HTTP 401 或 403 | 新分配的角色还没生效 | 等几分钟再跑 `canary` |
| `stt` 的输出里有 `"stt_status": 429` 或其他状态码 | Speech 服务拒绝或限流 | 再跑一次 `stt`；如果一直失败，用 `GPTLIVE_STT_ACCOUNTS` 指定另一个 Speech 资源 |
| `<stage>.json exists; keep it and name a new stage output instead` 或 `refusing to overwrite` | 这个阶段已经在该目录跑过 | 把 `GPTLIVE_OUT` 设为新目录 |
