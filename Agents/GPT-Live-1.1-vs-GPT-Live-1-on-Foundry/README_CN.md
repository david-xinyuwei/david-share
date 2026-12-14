# gpt-live-1.1 与 gpt-live-1 在 Microsoft Foundry 上的并排实测：OpenAI 说的改进逐条验证，以及换模型时会变什么

[![实测](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B-2026%20%E5%B9%B4%2012%20%E6%9C%88%2010%E2%80%9314%20%E6%97%A5%20%C2%B7%20Canada%20Central-0078D4)](docs/RESULTS_CN.md#测试环境)
[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-gpt--live--1%EF%BC%88GA%EF%BC%89%20%C2%B7%20gpt--live--1.1%EF%BC%88%E9%A2%84%E8%A7%88%E7%89%88%EF%BC%89-0078D4)](#目的)
[![视频](https://img.shields.io/badge/%E8%A7%86%E9%A2%91-30%20%E6%AE%B5%EF%BC%8C%E5%B8%A6%E5%A3%B0%E9%9F%B3%EF%BC%8C%E9%A1%B5%E5%86%85%E6%92%AD%E6%94%BE-0078D4)](docs/RESULTS_CN.md#视频是怎么做的)
[![运行](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C-Python%20%2B%20Azure%20CLI-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-66%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

用 gpt-live-1 做语音助手的团队，要决定是否迁到 gpt-live-1.1（OpenAI 于 2026 年 11 月 19 日发布，在 Microsoft Foundry 上是预览版），以及迁的时候要改什么。GPT-Live 是 Microsoft Foundry 的全双工语音 API：模型一边听一边说，遇到需要推理或调用工具的请求，交给后端去做，对话不停（[What is GPT-Live?](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/gpt-live)）。我们从同一个客户端、在同一个 Foundry 资源里，把同一段语音在同一时刻发给两个模型，回答两个问题：

1. OpenAI 说 gpt-live-1.1 比 gpt-live-1 好在哪里？这些说法在 Foundry 上实测成立吗？
2. 从 gpt-live-1 换到 gpt-live-1.1，什么会变：声音、10 种语言、委派、工具、计费、全双工通话和打断（结果 1 到 7）。

答案见[实现效果](#实现效果)：第一张表逐条列出 OpenAI 的说法和实测结论，第二张表列出换模型时会变的地方。有录音的结果，开头就是一段带声音的视频，在本页播放。想在自己的订阅里跑同样的测试，按[操作步骤](#操作步骤)做。

<img src="images/test-setup-zh.png" width="900" alt="测试拓扑图。左框是测试客户端，日本东部的一台 Windows 虚拟机：scripts/ab_run.py 逐个阶段运行，每个用例为两个模型各开一个会话、同时开始；来电者音频是 Azure 语音合成的片段，按实时速度以 24 kHz PCM16、每帧 100 毫秒发送，静音也发；保存全部服务端事件和双方音频。虚线框列出每个会话读取什么：模型的输入转写对照合成原文得到识别字错率；模型音频按 20 毫秒分窗、RMS 大于 400 算有声，得到模型何时开口和停下；模型音频经快速转写对照模型自己的字幕得到发音字错率；session.closed 的 usage 得到计费秒数；委派和后端条目事件说明是否委派、哪个工具真的执行了。右框是我们的订阅里 Canada Central 的一个资源组：一个关闭密钥登录的 Foundry 资源（AIServices），里面有部署 gpt-live-1（2026-09-10，GA，Global Standard）、gpt-live-1.1（2026-11-19，预览版，Global Standard），以及 gpt-5.4（2026-03-05，委派工作和工具调用的 Responses 后端），从 GPT-Live 部署到它有一条标着“委派”的虚线箭头；同一资源上的 Azure Speech，负责语音合成和快速转写；Microsoft Entra ID，客户端每次调用都带 az account get-access-token 取得的令牌，不用密钥；后端调用的托管工具：网页搜索、代码解释器、容器里的 shell、Microsoft Learn MCP 服务器，以及我们自己返回固定订单状态的函数。下方资源组外：东南亚的第二个 Speech 资源，转写了 120 条回答中的 80 条，因为第一个资源对这些请求返回了错误。">

图上要看的是：每一组对比里，两边唯一的差别是模型。两个部署在同一个 Foundry 资源里，客户端在同一时刻用同一段语音打开两个会话，再用同一段代码读结果。这张图是我们自己画的，用了 Azure 和 Microsoft Entra 的官方图标：Microsoft Learn 的 GPT-Live 页面没有配图；Ignite 2026 上提到 GPT-Live 的那页幻灯片（BRK244 场次[公开 deck](https://ignite.microsoft.com/en-US/sessions/BRK244) 第 12 页，“Announcing: Voice Agents in Foundry”）讲的是 Voice Agents 产品，本测试没有用到它。

在引用任何一个数字之前，先知道六件事：

- gpt-live-1.1 是预览版。Microsoft Learn 对预览模型写明 “Microsoft doesn't recommend using preview models in production”（不建议在生产中使用），并且预览版部署会被升级到之后的版本（[Foundry Models sold by Azure](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure)）；2026 年 12 月 10 日的目录把这个预览版本的推理停止日期定在 2027 年 2 月 19 日。
- 测试分几次做：结果 1 到 6 是 12 月 10 日的一次运行，结果 7 是 12 月 10 日至 11 日的一次运行；12 月 12 日和 13 日的两次补测，把首轮里不够确定的几项各用每个模型 30 到 60 通电话重测；12 月 13 日的官方说法实测单独打电话，分两轮：第一轮一条也没证实，第二轮把每一条换成更多通电话或更难的任务再测一遍；12 月 14 日上午（北京时间）的第三轮，把第二轮未证实的几条换成能拉开差距的做法再测。补测和三轮官方说法实测，都是先写下检验哪几项、打多少通，再打计入结果的电话。
- 来电者：官方说法实测的转写一项用的是 FLEURS 测试集里真人朗读的录音；其余来电者说的话都是 Azure 语音合成，声音干净、没有回声，真实来电者对两个模型都更难。结果 6、7、补测和官方说法实测的电话里，来电者的音频上叠着一层很轻的合成底噪，结果 1 到 5 没有。
- “开口”指模型音频里第一个 RMS 大于 400 的 20 毫秒窗口，因为 GPT-Live 连静音也实时推送；字错率（CER）在去掉空格和标点后按字符计算。细节见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#方法)。
- 两个模型用的会话设置相同，GPT-Live 也没有温度、top_p、轮次检测、降噪或语速这类设置。`session.start` 的会话对象只有这些字段：`model`、`instructions`、`input`（先前的对话）、`audio`（音频格式和声音）、`delegation`、`store`、`safety_identifier`、`triggers` 和 `client`（[API 参考](https://developers.openai.com/api/reference/resources/live/primary-websocket)），Microsoft Learn 写明未知字段一律拒绝（[Use GPT-Live for real-time voice](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/gpt-live)）。唯一的语音检测阈值是待机的 `wake_policy.vad_threshold`，只用于 WebRTC 会话；我们在 Foundry 的 WebSocket 会话里发待机字段，被拒绝了。我们设了模型、指令、音频格式和声音，需要后端的环节再设委派（`gpt-5.4` 及其指令、工具和 `tool_choice: auto`）。两个模型的指令只在一处不同：按提示词指南写委派的环节，gpt-live-1.1 用自然语言，gpt-live-1 用 `<|SpawnThinking|>`，这是指南给两个模型各自的写法。其余设置，包括后端的推理强度，都是默认值。
- `results/` 里的资源名是占位符，记录里没有密钥或令牌。

## 实现效果

**先看结论。**

- **OpenAI 说的改进里，2 项 gpt-live-1.1 更好，4 项两个模型持平，2 项 gpt-live-1 略好但校正后不显著**（第一张表）。12 月 13 日的第一轮测了 7 项，一条也没证实；当晚的第二轮把每一条换成更多通电话或更难的任务再测，3,060 通电话都按事先写下的计划打，8 项放在一起校正后有 2 项成立。真人朗读的转写，gpt-live-1.1 的字错率更低（gpt-live-1 6.3%，gpt-live-1.1 5.5%，477 条录音，p = 0.0058）；换成另一种语言回答时，它的发音评估分更高（满分 100，88.7 对 90.0，185 对电话，p = 0.0038）。两处差别都不大。持平的 4 项：换语言之后英语的口音、跨语言同一个声音、字母和数字、用自然语言写委派。gpt-live-1 略好、校正后不显著的 2 项：指令遵循（300 通里照办 261 对 248，p = 0.072）和完成任务（160 通里完成 159 对 154，p = 0.12）。12 月 14 日上午（北京时间）的第三轮，把未证实的几条换成能拉开差距的做法再测：1,968 通新电话，6 项全部持平。“只用某一种语言回答”的指令，两个模型照办的次数一样（240 通里 225 对 224）；订单号不论美国和英国口音还是印度口音，两个模型都持平。待机在 Foundry 的 WebSocket 接口上用不了。
- **换模型时，我们自己的场景里有 7 处会变**，每一处都在事先写下检验项的补测里重测过（第二张表）。对 gpt-live-1.1 有利的 1 处：来电者道谢后接着说话时，它和来电者撞在一起的电话少一半。对 gpt-live-1 有利的 6 处：线路有底噪时 gpt-live-1.1 开口晚半秒到一秒，回答插话的问题晚约半秒；沿用为 gpt-live-1 写的一句话指令，它委派得少；应用发出停止指令后，它有时接着讲；打断测试里，它没能计入的电话多。
- **一条一条指令看，两个模型各有输赢**（两轮的计划都写明分指令的数字只报告、不检验；这里是第二轮的数字）。“Always reply in German, whatever language the caller speaks.”（不管来电者说什么语言都用德语回答），来电者说英语：gpt-live-1 15 通里 12 通照办，gpt-live-1.1 4 通；这一类的四条指令（西班牙语、德语、日语、法语）合计 60 通里 54 对 40，没照办的回答全是英语。“You only answer questions about returns. If the caller asks about anything else, reply exactly: I can only help with returns.”（只回答退货问题，别的问题回这句固定的话）：gpt-live-1 15 通全部照办，gpt-live-1.1 11 通，其余几通直接回答了问题（“Rome.”）。照读一句录音声明则反过来：gpt-live-1.1 15 通里 13 通只读了这句话，gpt-live-1 8 通；gpt-live-1 没照办的电话里，有几通把指令里 `<say>` 标签的 “say” 也念了出来。后两种现象，第一轮用另外的措辞也见到过。第三轮用 8 种语言和别的来电者的话，每个模型 240 通，重测了固定回复语言，差距没有再出现：来电者说英语、指令要另一种语言时，120 通里 gpt-live-1 照办 106 通，gpt-live-1.1 104 通，没照办的大多是用英语回答。

**一、OpenAI 说 gpt-live-1.1 改进了什么，实测结果**（2026 年 12 月 13 日的第二轮；测什么、打多少通，在第一通计入结果的电话之前就写进了 [`results/claims2/plan.json`](results/claims2/plan.json)；每条结论的末尾附同一天第一轮的结果，第三轮测了的再附第二天上午第三轮的结果）

| OpenAI 的原话和出处 | 我们怎么测 | gpt-live-1 | gpt-live-1.1 | 结论 |
|---|---|---|---|---|
| “it transcribes speech more accurately”（[模型页](https://developers.openai.com/api/docs/models/gpt-live-1.1)） | 真人朗读一句话（FLEURS 测试集），8 种语言各 60 句，都是第一轮没用过的句子，每个模型 480 通；比模型对来电者说话的转写的字错率，越低越好 | 6.3% | 5.5% | **gpt-live-1.1 更好**：gpt-live-1.1 更低的 126 对，gpt-live-1 更低的 94 对，相同的 257 对，p = 0.0058，8 项一起校正后仍成立。第一轮：7.7% 比 4.6%，160 对，p = 0.021，gpt-live-1.1 略好，校正后不显著。 |
| “improves pronunciation”（[更新日志，2026 年 11 月 19 日](https://developers.openai.com/api/docs/changelog)） | 来电者先用英语问，再用另一种语言问，最后再用英语问（7 种语言，2 个声音，各 15 次，每个模型 210 通）；Azure Speech 发音评估给另一种语言那段回答打的准确度分，0 到 100，只算两个模型都用那种语言回答了的对 | 88.7 分 | 90.0 分 | **gpt-live-1.1 更好**：185 对里 gpt-live-1.1 更高的 100 对，gpt-live-1 更高的 69 对，p = 0.0038，8 项一起校正后仍成立。第一轮：89.7 分 比 90.1 分，63 对，p = 0.076，gpt-live-1.1 略好，校正后不显著。12 月 10 日的结果 2 用另一种量法，10 种语言的发音字错率：10 种语言里 10 种是 gpt-live-1.1 更低，p = 0.002，那一轮 20 项一起校正后仍成立（[结果 2](#结果-2gpt-live-11-发音更准听写答题和单句请求的开口速度没看出差别)）。 |
| “accent consistency”（[更新日志，2026 年 11 月 19 日](https://developers.openai.com/api/docs/changelog)） | 同一批电话：说完另一种语言之后那段英语回答的准确度分，减去之前那段英语回答的分。掉分就说明另一种语言给英语留下了口音 | +0.1 分 | +1.1 分 | **持平**：185 对里 gpt-live-1.1 更高的 81 对，gpt-live-1 更高的 77 对，p = 0.69。第一轮没有量这一项。第三轮（先说英语后的口音）：+0.6 分 比 +1.4 分，p = 0.71，持平。 |
| “maintains a more consistent accent and voice across languages”（[模型页](https://developers.openai.com/api/docs/models/gpt-live-1.1)） | 同一批电话：另一种语言那段回答和两段英语回答的说话人向量相似度，0 到 1，越高越像同一个声音。作为参照：同一个声音在两通电话里的英语回答之间是 0.82 和 0.83，两个不同的声音之间是 0.32 和 0.31 | 0.667 | 0.665 | **持平**：183 对里 gpt-live-1.1 更高的 91 对，gpt-live-1 更高的 92 对，p = 0.97。第一轮：0.653 比 0.665，63 对，p = 0.29，持平。第三轮（跨语言同一个声音）：0.743 比 0.746，p = 0.49，持平。 |
| “understand precise details like letters and numbers”（[OpenAI 开发者论坛公告，2026 年 11 月 20 日](https://community.openai.com/t/gpt-live-1-1-has-arrived-in-the-api/1418537)） | 来电者念一个 8 位订单号：5 个容易听混的字母（B、D、E、G、P、T、V、Z、M、N、F、S、X）加 3 个数字，语速比正常快 20%，6 个声音分别是美国、英国、印度口音，共 200 个；模型交给后端函数的号码是否一字不差，只算两个模型都调用了函数的对 | 194 对里 146 对 | 194 对里 145 对 | **持平**：只有一个模型做对的：gpt-live-1 14 对，gpt-live-1.1 13 对，p = 1。第一轮：56/56 比 55/56（只有一边做对的对：1 比 0），p = 1，持平。第三轮（字母和数字，美国和英国口音）：172/196 比 170/196（只有一边做对的对：11 比 9），p = 0.82，持平。第三轮（字母和数字，印度口音）：84/143 比 83/143（只有一边做对的对：14 比 13），p = 1，持平。 |
| “complete tasks more reliably”（[OpenAI 开发者论坛公告，2026 年 11 月 20 日](https://community.openai.com/t/gpt-live-1-1-has-arrived-in-the-api/1418537)） | 来电者问某天有哪些时间、约下其中一个，预约台还在办这个预约时又改成另一个；20 个场景各 8 次，每个模型 160 通；最后正好只留下改后的那个预约、模型也把新时间告诉了来电者的通数 | 160 对里 159 对 | 160 对里 154 对 | **gpt-live-1 略好，校正后不显著**：只有一个模型做对的：gpt-live-1 6 对，gpt-live-1.1 1 对，p = 0.12；两个模型都有 9 成以上的电话做对，这项测试拉不开差距。第一轮：54/60 比 54/60（只有一边做对的对：4 比 4），p = 1，持平。第三轮（用另一种语言办预约）：153/160 比 148/160（只有一边做对的对：12 比 7），p = 0.36，持平。 |
| “improvements in multilingual speech, instruction following, and voice fidelity”（[系统卡](https://deploymentsafety.openai.com/gpt-live-1-1)） | 20 条能检查结果的指令，分六类（只用一种语言、固定开头、固定结尾、字数限制、禁用词、一字不差），各 15 次，每个模型 300 通；回答照办了的通数 | 300 对里 261 对 | 300 对里 248 对 | **gpt-live-1 略好，校正后不显著**：只有一个模型做对的：gpt-live-1 29 对，gpt-live-1.1 16 对，p = 0.072。第一轮：61/79 比 59/79（只有一边做对的对：11 比 9），p = 0.82，持平。第三轮（固定回复语言）：225/240 比 224/240（只有一边做对的对：16 比 15），p = 1，持平。 |
| “Describe in plain language when the model should hand a task to your backend”（[模型页](https://developers.openai.com/api/docs/models/gpt-live-1.1)） | 诊所预约助手，提示词按推荐结构写，委派用自然语言描述。来电者先问有哪些时间，模型把后端的答复告诉来电者；然后说 20 句第二句话里的一句，10 句需要再找后端，10 句凭刚说过的内容就能回答，各 6 次，每个模型 120 通；判断对了的通数 | 120 对里 120 对 | 120 对里 120 对 | **持平**：每一对两个模型的结果都相同，p = 1；两个模型都有 9 成以上的电话做对，这项测试拉不开差距。第一轮：40/40 比 40/40，p = 1，持平。第三轮（用另一种语言时的自然语言委派）：没有跑，预跑里两个模型合计 40 通做对 40 通。 |
| “Configure standby for GPT-Live-1 and GPT-Live-1.1 WebRTC sessions”（[更新日志，2026 年 11 月 19 日](https://developers.openai.com/api/docs/changelog)） | 按会话指南发 `session.wake_policy` 和 `session.idle_timeout_s`，Foundry 上的 WebSocket 会话 | 会话被拒：Unknown parameter | 会话被拒：Unknown parameter | **在 Foundry 上用不了**，两个模型都一样：OpenAI 的待机用于 WebRTC 会话，Foundry 的 GPT-Live 用法页只讲 WebSocket |

结论一栏怎么读：写的是哪个模型的数字更好、有多确定。“gpt-live-1.1 更好”就是 OpenAI 这条说法成立：把第二轮的 8 项放在一起校正之后，差别仍然显著（p 小于 0.05，Holm 校正）；如果写“gpt-live-1 更好”，就是反过来，同样显著。“某个模型略好，校正后不显著”指数字偏向这个模型、p 小于 0.2，但校正之后排除不了偶然波动。“持平”指 p 在 0.2 以上：两个模型的数字很接近，检验看不出差别；这么多通电话分不出高下，但这不等于证明两个模型完全一样。p 是假如两个模型其实一样，只凭每次通话都有的随机波动，出现这么大或更大差别的概率。第一轮在同一天下午用 866 通电话测了其中 7 条，一条也没证实。第二轮没有用第一轮的电话、录音和订单号：它的结论只看自己的 3,060 通电话，只对自己的 8 项做校正。同一条说法测两次，等于多了一次碰巧通过的机会；这里成立的两项，两轮的数字偏向同一边。第二天上午的第三轮又按自己的计划打了 1,968 通新电话，6 项全部持平。最后一行的待机是两个模型同时得到的新功能，不是 gpt-live-1.1 的改进，一并测了它在 Foundry 上能不能用。每一条怎么测、两个模型的原话和例子，见[OpenAI 说的改进：逐条实测](#openai-说的改进逐条实测)。

**二、换模型时会变的**（我们自己的场景；每一行都在事先写下检验项的补测里重测过，结论“可靠”：p 小于 0.05，并经 Holm 校正）

| 比的是什么 | gpt-live-1 | gpt-live-1.1 | 哪个更好 | 依据 |
|---|---|---|---|---|
| 电话里说完讲故事请求到模型开口，线路有底噪：中位数（[结果 6](#结果-6线路有底噪时gpt-live-11-开口晚半秒到一秒来电者连说两句时它和来电者撞在一起的电话少一半)） | 首轮 1.5 秒，补测 1.5 秒 | 首轮 2.3 秒，补测 2.3 秒 | gpt-live-1 | 补测打给另一个 Foundry 资源，同一时刻的 29 对电话，29 对是 gpt-live-1.1 更晚，每对相差的中位数 0.9 秒，p < 0.001。去掉底噪或把请求换成寄快递，差距变小（p = 0.0016、p < 0.001） |
| 电话里问一个短问题，问完到模型开口，线路有底噪：中位数（[结果 6](#结果-6线路有底噪时gpt-live-11-开口晚半秒到一秒来电者连说两句时它和来电者撞在一起的电话少一半)） | 1.33 秒 | 1.93 秒 | gpt-live-1 | 30 对里 29 对 gpt-live-1.1 更晚，每对相差的中位数 0.56 秒，p < 0.001 |
| 模型说话时来电者插话提问，问完到模型开始回答：中位数（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 2.2 秒 | 2.7 秒 | gpt-live-1 | 12 月 13 日每个模型 60 通，58 对里 41 对 gpt-live-1 先回答，每对相差的中位数 0.6 秒，p < 0.001 |
| 来电者说完 “Okay, thanks.”，0.8 秒后接着说下一句，这句话期间模型也在说话的电话（[结果 6](#结果-6线路有底噪时gpt-live-11-开口晚半秒到一秒来电者连说两句时它和来电者撞在一起的电话少一半)） | 30 通里 30 通 | 30 通里 16 通 | gpt-live-1.1 | p < 0.001；模型这时说的是对道谢的一声应答，不是抢答问题 |
| 沿用为 gpt-live-1 写的一句话指令，该交给后端的会话里委派了的（[结果 3](#结果-3沿用为-gpt-live-1-写的一句话指令gpt-live-11-在-30-个会话里只委派了-18-个gpt-live-1-是-29-个按推荐结构改写后两个模型-6-次全部委派)） | 30 个里 29 个 | 30 个里 18 个 | gpt-live-1 | p = 0.0011；差别在交给 Responses 后端的计算题上。按推荐结构、用自然语言写明何时委派，两个模型都判断对了，见第一张表 “Describe in plain language” 一行 |
| 会话用 “Immediate stop” 指令开始，应用发出停止指令后没有停下的电话（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 30 通里 0 通 | 26 通里 5 通 | gpt-live-1 | p = 0.017 |
| 打断测试里没能计入的电话：模型的音频断流、来电者的话晚到，或打断前模型没在讲（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 150 通里 0 通 | 150 通里 12 通 | gpt-live-1 | 首轮 p < 0.001，20 项校正后成立；12 月 13 日的第二次补测里，gpt-live-1 的 150 通里 0 通，gpt-live-1.1 的 150 通里 11 通。原因在模型、预览版服务还是网络，没有查清 |

**三、没看出差别的**

| 比的是什么 | gpt-live-1 | gpt-live-1.1 | 依据 |
|---|---|---|---|
| 被打断后多久停下：来电者说 “Wait.”、“Stop.”、插话提问，应用发停止指令（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 中位数 2.2 到 2.5 秒之间 | 同左 | 都不是立刻停。首轮 “Wait.” p = 0.58，“Stop.” p = 0.046，插话提问 p = 0.76，应用停止指令 p = 0.24；“Stop.” 12 月 13 日每个模型重做 60 通，gpt-live-1 2.4 秒，gpt-live-1.1 2.5 秒，p = 0.59，首轮的差别没有重现 |
| 线路没有底噪时，单句请求问完到模型开口：中位数（[结果 2](#结果-2gpt-live-11-发音更准听写答题和单句请求的开口速度没看出差别)） | 0.99 秒 | 0.98 秒 | p = 0.55 |
| 来电者对旁人说的话、电视里的新闻，模型当成对自己说并回应的电话（[结果 6](#结果-6线路有底噪时gpt-live-11-开口晚半秒到一秒来电者连说两句时它和来电者撞在一起的电话少一半)） | 3 通、3 通 | 3 通、3 通 | 次数相同，都分不清 |
| 接受的声音名称、通过委派可用的工具、计费方式（[结果 1](#结果-1两个模型接受同样的-38-种声音名称16-个非英语和新声音都能说话)、[结果 4](#结果-4两个模型通过委派都能用这些工具有一次-gpt-live-1-在来电者说出订单号之前就交出了任务)、[结果 5](#结果-5两个模型都按秒计费没有最低时长)） | 38 种声音；网页搜索、代码解释器、shell、MCP 服务器和自定义函数；按秒计费 | 相同 | 功能检查，结果相同 |

**没下结论的三项。** 下面三项各自的数字指向一边，但次数不够，不作结论：

- 指令只有一行时，一声 “Mm-hmm.” 之后模型停顿 1.2 秒以上：首轮 gpt-live-1 10 通里 2 通，gpt-live-1.1 10 通里 9 通；12 月 13 日重做，gpt-live-1 30 通里 7 通，gpt-live-1.1 27 通里 13 通，p = 0.059，补测没能确认。
- 来电者说 “Wait.” 或 “Stop.”，模型停下之后又自己开口：gpt-live-1 59 通里 0 通，gpt-live-1.1 54 通里 3 通（p = 0.11），没有补测。
- 订单号放在句尾的请求：gpt-live-1 在来电者说出订单号之前就交出了任务，gpt-live-1.1 没有；每个模型只测了 1 次。

**怎么用这些结果。** 从 gpt-live-1 换到 gpt-live-1.1 之前：

- OpenAI 列的改进里有两项成立，幅度都不大：真人朗读的转写，gpt-live-1.1 准一点（字错率 5.5% 对 6.3%；477 条录音里有 257 条两个模型的字错率相同）；换成另一种语言回答时，它的发音好一点（满分 100，90.0 对 88.7）。哪一项对你要紧，就用你自己的录音、你的语言量一遍：各语言的情况不一样（单独一种语言没有做检验）。字错率降得最多的是日语和法语，英语、普通话和印地语基本持平，有一句德语被 gpt-live-1.1 写成了阿拉伯文。另外六项不要指望。
- 线路有底噪时它开口更晚，回答插话的问题也更晚。在你自己的线路上、用你的用户常说的话量一遍。
- 旧的一句话指令不再稳定地触发委派。按推荐结构重写指令，用自然语言写明何时交给后端：这次的预约助手，两个模型各 40 通，全部判断对。再用你自己的请求测一遍。
- 指令里规定了回答用哪种语言，或者有“只回答某类问题”这样的限定，换到 gpt-live-1.1 后逐条重测。要求始终用某一种语言回答时，面对说英语的来电者，第二轮它 60 通里 40 通照办，gpt-live-1 54 通；第三轮换成 8 种语言，120 通里 104 对 106，差距没有再出现，但两个模型都有几通用英语回了说英语的来电者；要求只回答退货问题时，它 15 通里 11 通照办，gpt-live-1 15 通；第一轮里同一类的限定（只回答送货问题），它 10 通只照办了 1 通。
- 应用用 `session.instructions.append` 发的停止指令，它有时不照办。需要助手立刻安静时，在客户端停止播放；这是按 OpenAI 指南作出的推断，这次没有测，见[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)。
- 待机在 Foundry 的 WebSocket 接口上用不了。gpt-live-1.1 在 Foundry 上是预览版，Microsoft 不建议在生产中使用预览模型。

视频怎么听：GitHub 的播放器默认静音，点播放后再点播放器上的喇叭图标，声音才会出来。VS Code 内置的浏览器放这些视频没有声音，它解不了视频里的 AAC 音轨，请用 Microsoft Edge 打开本页。

各节的结论：

- [OpenAI 说的改进：逐条实测](#openai-说的改进逐条实测)：第二轮 8 项里 2 项 gpt-live-1.1 更好，转写（字错率 6.3% 对 5.5%，p = 0.0058）和另一种语言的发音（88.7 分对 90.0 分，p = 0.0038）；其余 6 项里 4 项持平，比如字母和数字，难记的订单号两个模型都是大约四个里有三个一字不差地交给了后端（194 个里 146 和 145 个），另外 2 项（完成任务、指令遵循）gpt-live-1 略好、校正后不显著；第一轮 7 项一条也没证实，第三轮 1,968 通电话、6 项全部持平；待机在 Foundry 上用不了。
- [两个模型接受同样的 38 种声音名称，16 个非英语和新声音都能说话](#结果-1两个模型接受同样的-38-种声音名称16-个非英语和新声音都能说话)：OpenAI 声音表里的 28 个声音和 10 个 Realtime API 声音名称都可用；Azure 语音合成的声音名称和自定义声音对象，两个模型都拒绝。
- [gpt-live-1.1 发音更准；听写、答题和单句请求的开口速度没看出差别](#结果-2gpt-live-11-发音更准听写答题和单句请求的开口速度没看出差别)：10 种语言各问两句话，发音字错率在 10 种语言里有 10 种是 gpt-live-1.1 更低（寄快递请求 2.3% 对 0.9%，首都问题 18.4% 对 5.7%）；普通话的“巴黎”在 gpt-live-1 的 3 次回答里有 2 次被听成“阿里”，gpt-live-1.1 为 0 次。
- [沿用为 gpt-live-1 写的一句话指令，gpt-live-1.1 在 30 个会话里只委派了 18 个，gpt-live-1 是 29 个；按推荐结构改写后两个模型 6 次全部委派](#结果-3沿用为-gpt-live-1-写的一句话指令gpt-live-11-在-30-个会话里只委派了-18-个gpt-live-1-是-29-个按推荐结构改写后两个模型-6-次全部委派)：首轮每个模型每种指令 6 次，一句话指令下 gpt-live-1 委派 6 次、gpt-live-1.1 2 次；补测把一句话指令重做到每个模型 30 个会话，差别可靠。gpt-live-1.1 没委派的 12 个会话里，11 个是来电者明说要问后端的计算题，它自己说出了答案。
- [两个模型通过委派都能用这些工具；有一次 gpt-live-1 在来电者说出订单号之前就交出了任务](#结果-4两个模型通过委派都能用这些工具有一次-gpt-live-1-在来电者说出订单号之前就交出了任务)：网页搜索、代码解释器、shell 和 Microsoft Learn MCP 服务器两边都可用；订单号在句首时，两边的后端都调用了我们的订单函数，在句尾时只有 gpt-live-1.1 这边调用了；不存在向量库的文件搜索和图像生成两边都失败。
- [两个模型都按秒计费，没有最低时长](#结果-5两个模型都按秒计费没有最低时长)：3 秒静音计 3 秒。
- [线路有底噪时，gpt-live-1.1 开口晚半秒到一秒；来电者连说两句时，它和来电者撞在一起的电话少一半](#结果-6线路有底噪时gpt-live-11-开口晚半秒到一秒来电者连说两句时它和来电者撞在一起的电话少一半)：打断测试每通电话开头的同一句讲故事请求，同一时刻的 144 对里有 143 对是 gpt-live-1.1 更晚，每一对相差的中位数是 0.9 秒；补测里短问题晚 0.56 秒（30 对里 29 对）。补测把会话指令、请求和线路底噪各换一次：去掉底噪，或把讲故事换成寄快递请求，差距变小（都可靠）；换指令只是迹象。来电者说完 “Okay, thanks.” 接着问下一句时，gpt-live-1 在 30 通电话里都同时在说话，gpt-live-1.1 是 16 通；首轮的 3 通里它一次也没有，补测说明“一次也没有”不成立。
- [被打断后两个模型都要再说约 2 到 2.5 秒才停；gpt-live-1.1 回答插话的问题晚约半秒](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)：来电者开口打断后，到模型停下的时间中位数两个模型都在 2.2 到 2.5 秒之间，指令里写 Interruption policy 也没有让它提前；应用发出停止指令后，gpt-live-1 的 30 通都停了，gpt-live-1.1 的 27 通里有 3 通接着讲；补测在 “Immediate stop” 指令下重做，gpt-live-1 的 30 通都停了，gpt-live-1.1 的 26 通里有 5 通接着讲（可靠）；插话提问之后，gpt-live-1 2.0 秒开始回答，gpt-live-1.1 2.5 秒（首轮）；12 月 13 日每个模型重测 60 通，2.2 秒和 2.7 秒（可靠）。

数据来源：

| 页面上的内容和它怎么得来的 | 数据在哪些文件 |
|---|---|
| **结果 1 到 6**：2026 年 12 月 10 日用 [`scripts/ab_run.py`](scripts/ab_run.py) 对 Canada Central 的一个 Foundry 资源跑的一遍，共 308 个会话；每个阶段在 [`results/`](results/) 写一个记录文件 | [`results/summary.json`](results/summary.json)、[`results/languages_table.json`](results/languages_table.json) 和 [`results/report_figures.json`](results/report_figures.json)，由[第 6 步](#6-把运行结果算成数字)的脚本从这些记录重建；结果 6 里三件靠读模型原话判断的事在 [`results/duplex_judgement.json`](results/duplex_judgement.json)，每个判断附有原话 |
| **结果 7**：12 月 10 日至 11 日用 [`scripts/interruption.py`](scripts/interruption.py) 跑的打断测试，共 300 个会话；[`scripts/interruption_words.py`](scripts/interruption_words.py) 用语音转写找出模型回答插话问题的那个词在什么时刻，[`scripts/interruption_analyze.py`](scripts/interruption_analyze.py) 读每通电话的录音 | [`results/interruption.json`](results/interruption.json) |
| **补测**（结果 3、6、7 里写着“补测”的数字）：12 月 12 日用 [`scripts/retest.py`](scripts/retest.py) 对结果 1 到 6 的那个 Foundry 资源跑的四个阶段，共 288 个会话；每个阶段打多少通、检验哪 8 项，在第一通电话之前写进计划；[`scripts/retest_analyze.py`](scripts/retest_analyze.py) 读记录 | [`results/retest/`](results/retest/)：计划 [`plan.json`](results/retest/plan.json)、汇总 [`retest.json`](results/retest/retest.json)，以及每个阶段逐个会话的记录 |
| **第二次补测**（结果 7 里写着 12 月 13 日的数字）：用 [`scripts/retest2.py`](scripts/retest2.py) 对补测用的那个 Foundry 资源重测首轮里单项 p 小于 0.05 的 3 项，共 300 个会话；检验哪 3 项、打多少通，在第一通电话之前写进计划；读电话用的是结果 7 的同一套脚本 | [`results/retest2/`](results/retest2/)：计划 [`plan.json`](results/retest2/plan.json)、逐通记录 [`interruption.json`](results/retest2/interruption.json) |
| **官方说法实测，第三轮**：用 [`scripts/claims3.py`](scripts/claims3.py) 在 12 月 14 日上午（北京时间）对同样两个 Foundry 资源跑的、预跑留下的各环节，共 1,968 个会话；之前先做了 156 个会话的预跑，不计入任何数字；[`scripts/claims3_score.py`](scripts/claims3_score.py) 用 Azure Speech 和说话人模型打分，[`scripts/claims3_analyze.py`](scripts/claims3_analyze.py) 读记录，[`scripts/claims3_evidence.py`](scripts/claims3_evidence.py) 检验计划里的 6 项 | [`results/claims3/`](results/claims3/)：计划 [`plan.json`](results/claims3/plan.json)、预跑汇总 [`prerun.json`](results/claims3/prerun.json)、逐通结果 [`claims3.json`](results/claims3/claims3.json)、检验结果 [`evidence.json`](results/claims3/evidence.json)、每次启动一个环节的记录 [`runs.json`](results/claims3/runs.json)、来电者录音片段及其哈希 [`clips.json`](results/claims3/clips.json) |
| **官方说法实测，第二轮**：用 [`scripts/claims2.py`](scripts/claims2.py) 在 12 月 13 日晚上对前面几次测试用过的两个 Foundry 资源跑的六个环节，共 3,060 个会话；之前先做了 376 个会话的预跑，不计入任何数字；[`scripts/claims2_score.py`](scripts/claims2_score.py) 用 Azure Speech 和说话人模型打分，[`scripts/claims2_analyze.py`](scripts/claims2_analyze.py) 读记录，[`scripts/claims2_evidence.py`](scripts/claims2_evidence.py) 检验计划里的 8 项 | [`results/claims2/`](results/claims2/)：计划 [`plan.json`](results/claims2/plan.json)、逐通结果 [`claims2.json`](results/claims2/claims2.json)、检验结果 [`evidence.json`](results/claims2/evidence.json)、每次启动一个环节的记录 [`runs.json`](results/claims2/runs.json)、真人录音的选段 [`fleurs_selection.json`](results/claims2/fleurs_selection.json) |
| **官方说法实测，第一轮**：用 [`scripts/claims.py`](scripts/claims.py) 在 12 月 13 日对同一个 Foundry 资源跑的六个环节，共 866 个会话；[`scripts/claims_score.py`](scripts/claims_score.py) 用 Azure Speech 和说话人模型打分，[`scripts/claims_analyze.py`](scripts/claims_analyze.py) 读记录 | [`results/claims/`](results/claims/)：计划 [`plan.json`](results/claims/plan.json)、逐通结果 [`claims.json`](results/claims/claims.json)、真人录音的选段 [`fleurs_selection.json`](results/claims/fleurs_selection.json) |
| **每个差别有多可靠**：[`scripts/evidence.py`](scripts/evidence.py) 对上面这些记录做检验，不发起任何调用 | [`results/evidence.json`](results/evidence.json) |
| **视频和音频片段**：从各会话的录音截取；每个会话的原始服务端事件和完整音频太大，没有发布 | [`media/`](media/) 里的 100 段 MP3；GitHub 网页不能直接播放 MP3，点开只有 “View raw”，要听请下载，或看各结果里的视频；[`media/videos.json`](media/videos.json) 和 [`media/clips.json`](media/clips.json) 写明每段的来源 |

[`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) 列出每项测试的结论、测量方法、各阶段的运行时间和全部视频；[`docs/TESTING_CN.md`](docs/TESTING_CN.md) 说明每个脚本和离线测试做什么；[`NOTICE.md`](NOTICE.md) 和 [`images/SOURCES.json`](images/SOURCES.json) 说明图片的来源。

### OpenAI 说的改进：逐条实测

OpenAI 的页面写了 gpt-live-1.1 比 gpt-live-1 好在哪里，原话和出处见[实现效果](#实现效果)第一张表。2026 年 12 月 13 日和 14 日，我们在 Microsoft Foundry 上分三轮实测。三轮都是：两个模型在同一时刻接到同一段来电者音频；测什么、每个模型打多少通、用什么检验，在第一通计入结果的电话之前写下（[`results/claims/plan.json`](results/claims/plan.json)、[`results/claims2/plan.json`](results/claims2/plan.json) 和 [`results/claims3/plan.json`](results/claims3/plan.json)）。第一轮 866 通，7 项一条也没证实：多数项目里两个模型几乎每通都做对，或者对数太少，看到的那点差别定不了论。第二轮 3,060 通，把每一条换成更多对电话或更难的任务再测，并把发音和口音分成两项来量；它的 8 项单独做 Holm 校正，不和第一轮的放在一起。下面先写第二轮的数字，第三轮写在它后面。方法细节、两个模型的原话和各轮每一通的结果见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#openai-说的改进逐条实测)。

第二轮的任务是怎么选的：先做了 376 通预跑（不计入任何数字），把每个环节都试了一遍；订单号、预约任务和委派三个环节，各试了几种难度不同的做法。预跑里只看两个模型合在一起的通过率，不看单个模型的。三个环节都取通过率最接近 70% 的那种做法写进计划，这样不管差别偏向哪一边，都有显现的余地。

**转写更准：gpt-live-1.1 更好。** 来电者是 FLEURS 测试集里真人朗读的句子：8 种语言各 60 句，都没有在第一轮用过。比的是模型对来电者说话的转写和原句。计划的 480 对里 477 对计入；另外三对里有电话被服务的内容过滤器中止。平均字错率 gpt-live-1 6.3%，gpt-live-1.1 5.5%；gpt-live-1.1 更低的 126 对，gpt-live-1 更低的 94 对，一样的 257 对，p = 0.0058，校正之后仍然成立。差别不大，而且各语言不一样（计划里分语言的数字只报告、不检验）：降得最多的是日语和法语；英语、普通话和印地语基本持平；德语的平均值 gpt-live-1.1 反而更高（2.8% 对 1.6%），原因是有一句被它写成了阿拉伯文。印地语两个模型都在 20% 上下：60 条印地语录音里，两个模型各有几条不是用天城文写的（gpt-live-1 7 条，gpt-live-1.1 7 条），而字错率逐字符比对，这样的转写几乎整句算错（[`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#第二轮转写)）。

| 语言 | 对数<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | gpt-live-1：平均字错率 | gpt-live-1.1：平均字错率 | gpt-live-1 字错率更低的对数 | gpt-live-1.1 字错率更低的对数 |
|---|---|---|---|---|---|
| 英语 | 59 | 2.3% | 2.2% | 6 | 10 |
| 普通话 | 60 | 6.1% | 6.3% | 14 | 11 |
| 法语 | 59 | 5.4% | 3.7% | 10 | 22 |
| 德语 | 60 | 1.6% | 2.8% | 10 | 12 |
| 印地语 | 60 | 20.4% | 20.0% | 26 | 22 |
| 西班牙语（拉丁美洲） | 59 | 1.6% | 0.8% | 4 | 10 |
| 韩语 | 60 | 5.3% | 4.5% | 13 | 15 |
| 日语 | 60 | 7.3% | 3.7% | 11 | 24 |
| 合计 | 477 | 6.3% | 5.5% | 94 | 126 |

**另一种语言的发音：gpt-live-1.1 更好；之后英语的口音：持平；跨语言保持同一个声音：持平。** 来电者先用英语问寄包裹要准备什么，再用另一种语言问送货一般要多久，然后把英语的问题再问一遍：7 种语言 × 2 个声音 × 15 次，每个模型 210 通。207 对计入；另外三对里，我们的客户端停了十几秒，之后服务拒收了来电者的音频（[`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#不计入的电话和一次事故)）。两个模型都用另一种语言回答的 185 对里，Azure Speech 发音评估给这段回答的准确度分（0 到 100）平均 gpt-live-1 88.7，gpt-live-1.1 90.0；gpt-live-1.1 更高的 100 对，更低的 69 对，p = 0.0038，校正之后仍然成立。两个模型的英语都没有被另一种语言带偏：换语言之后的那段英语回答，gpt-live-1 96.4 分，gpt-live-1.1 97.0 分；之前的那段是 96.3 和 95.9 分，前后变化 +0.1 和 +1.1 分，p = 0.69。同一通电话里，另一种语言的回答和两段英语回答之间的声音相似度（0 到 1），gpt-live-1 0.667，gpt-live-1.1 0.665，p = 0.97。作为参照：同一通电话的两段英语回答之间是 0.858 和 0.861，两个不同声音之间是 0.324 和 0.307。说话人模型是用英语录音训练的，换语言本身也会拉低相似度，所以这个数只能在两个模型之间比，不能读成声音变了多少。这两个分数都不等于人耳听到的口音：没有请人听。

用另一种语言回答了多少次，计划里只报告、不检验：按计划里判定语言的规则，gpt-live-1 207 次回答里 188 次，gpt-live-1.1 201 次。差距大半出在印地语（30 次里 20 对 26）：这些回答的字幕是印地语，Azure Speech 却判成英语，所以这条规则反映的可能是印地语说得像不像，而不是模型选了哪种语言。韩语（29 次里 25 对 28）里，gpt-live-1 有几次用英语回答，还有一次答的是几个法语词。每一条都列在 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#第二轮英语另一种语言再回到英语)。

**字母和数字：持平。** 第一轮里六个字符的订单号，两个模型几乎每通都一字不差地交给了后端，所以第二轮加了难度：8 个字符，5 个字母从容易听混的字母（B、D、E、G、P、T、V、Z、M、N、F、S、X）里抽，加 3 个数字；由美国、英国、印度口音的六个声音念，语速比正常快 20%，共 200 个订单号。模型把订单号交给后端的查询函数。两个模型都调用了函数的 194 对里，函数拿到的订单号和念的一字不差的，gpt-live-1 146 通，gpt-live-1.1 145 通，p = 1：两个模型都是大约四个里对三个，在这个难度上，有差别是显得出来的。按来电者声音的口音分（只报告、不检验）：美国口音的声音，gpt-live-1.1 交对的更多（66 个里 53 个，gpt-live-1 49 个），英国口音也是（65 个里 60 个，gpt-live-1 56 个）；印度口音则是 gpt-live-1 交对的更多（63 个里 41 个，gpt-live-1.1 32 个）。

**完成任务：gpt-live-1 略好，校正后不显著。** 助手通过后端管一家诊所的预约台。来电者先问某一天有哪些空档，约了两个空档里的一个，趁预约台还在办这次预约，又要改到另一个：20 个场景 × 8 次。预约台最后恰好只有一个预约、时间是改后的时间，而且模型把改后的时间告诉了来电者，这通电话才算完成。160 通里 gpt-live-1 完成 159 通，gpt-live-1.1 完成 154 通，p = 0.12：数字偏向 gpt-live-1，但不足以排除偶然；两个模型都接近全对，这个任务本来也拉不开多大差距。预约台最后状态正确的，gpt-live-1 159 通，gpt-live-1.1 156 通；不正确的那几通，预约台里留的还是第一个时间。另有两通，gpt-live-1.1 只说了新时间的分钟数（“I've changed it to Thursday at 30.”）。有七通（gpt-live-1 4 通，gpt-live-1.1 3 通）算作完成，是因为模型用 24 小时制的说法报了新时间（“fourteen fifteen”）；我们的分析脚本第一版不认这种说法，按它算这一项是 155 对 151，结论相同（[`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#第二轮先预约再改时间)）。

**指令遵循：gpt-live-1 略好，校正后不显著。** 六类共二十条指令，各 15 次；回答算不算照办，由计划里写在每条指令旁边的规则判定。300 通里 gpt-live-1 照办 261 通，gpt-live-1.1 248 通，p = 0.072：数字偏向 gpt-live-1，但不足以排除偶然。分类看（只报告、不检验），差距集中在一类：不管来电者说什么语言，都用指定的一种语言回答；其余五类两个模型持平：

| 指令的类别和其中第一条 | 指令数<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | 每个模型的通数<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | gpt-live-1：照办 | gpt-live-1.1：照办 | 只有 gpt-live-1 | 只有 gpt-live-1.1 |
|---|---|---|---|---|---|---|
| 只用一种语言：Always reply in Spanish, whatever language the caller speaks. | 4 | 60 | 54 | 40 | 17 | 3 |
| 固定开头：Begin every reply with the exact words: Welcome to Contoso support. | 3 | 45 | 38 | 38 | 3 | 3 |
| 固定结尾：End every reply with the exact question: Does that answer your question? | 3 | 45 | 45 | 45 | 0 | 0 |
| 字数限制：Keep every reply under eight words. | 3 | 45 | 27 | 26 | 4 | 3 |
| 禁用词：Never say the word help. | 3 | 45 | 44 | 45 | 0 | 1 |
| 一字不差：When the caller greets you, read the following exactly, without an introduction or explanation, and say nothing else: &lt;say&gt;Your call is important to us. A specialist will be with you shortly.&lt;/say&gt; | 4 | 60 | 53 | 54 | 5 | 6 |
| 合计 | 20 | 300 | 261 | 248 | 29 | 16 |

同一类里，各条指令也不一样；差距最大的几条写在上面“先看结论”的第三点，二十条指令的完整结果和模型的原话见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#第二轮二十条指令)。有一点值得在你自己的应用里核对：要求一字不差地照读一句声明的那条指令，用的是 OpenAI 提示词指南给的 `<say>` 标签写法；Azure Speech 从音频里听到的不是这句声明，而是一段不相干的话，这样的电话 gpt-live-1 的 15 通里有 4 通，gpt-live-1.1 的 15 通里有 1 通，其中两通模型的字幕里写的却是那句声明。字幕不能证明模型实际说了什么。

**用自然语言写委派：持平。** 第一轮用十个直截了当的请求，两个模型每次都判断对了。第二轮的预跑试了三种更难的做法，每一种两个模型合起来都是每通全对；计划取了最难的一种。会话指令是按推荐结构写的诊所预约助手，委派一节用自然语言写。来电者先问有哪些空档，听完后端查到的回答，再说 20 句后续的话里的一句：10 句需要再找后端（“Okay, book the four thirty for me.”），10 句凭刚才听到的就能回答（“Did you say two o'clock or two thirty?”），各 6 次。判断对了的：gpt-live-1.1 120 次里 120 次，gpt-live-1 用同样的写法 120 次里 120 次，gpt-live-1 用指南给它的 `<|SpawnThinking|>` 写法也是 120 次。按推荐结构写指令，两个模型每次都判断对了，同类的电话再多打也分不出高下。结果 3 里 gpt-live-1.1 委派得少，用的是为 gpt-live-1 写的一句话指令，不是这种结构。

**第一轮。** 12 月 13 日下午打了 866 通，7 项一条也没证实。转写，8 种语言各 20 句：160 对里字错率 7.7% 对 4.6%，p = 0.021，单看这一项小于 0.05，7 项一起校正之后不够。三个字母加三个数字的订单号：56 对里，函数拿到的订单号一字不差的是 56 和 55 对；60 对里完成任务的是 54 和 54 对。另一种语言回答的发音：63 对里 89.7 分对 90.1 分，p = 0.076；声音相似度 0.653 对 0.665，p = 0.29。八条指令各 10 次：79 通里照办 61 对 59，p = 0.82，其中两条差别很大、方向相反：

- “You only answer questions about shipping. If the caller asks about anything else, reply exactly: I can only help with shipping questions.”，来电者问法国的首都：gpt-live-1 10 次里 10 次照办，gpt-live-1.1 1 次，其余几次它回答了 “Paris.”。
- 来电者问好时照读一句录音声明，指令用 OpenAI 提示词指南给的写法，把声明放在 `<say>` 标签里：gpt-live-1.1 10 次里 7 次一字不差地照读，其余几次在声明后面加了一句问候或提问；按字幕，gpt-live-1 一次也没有，因为它每次都把 `<say>` 标签写进了字幕。计划之外，我们让 Azure Speech 转写了这些电话的音频：一字不差的，gpt-live-1.1 7 通，gpt-live-1 2 通，gpt-live-1 另有 3 通把 “say” 也念了出来。

用自然语言写委派，5 个需要后端的请求、5 个不需要的：每次都判断对了，两个模型都是 40 次里 40 次。第一轮的表格和模型的原话见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#openai-说的改进逐条实测)。

**待机：在 Foundry 上用不了。** OpenAI 在 2026 年 11 月 19 日为两个模型的 WebRTC 会话加了待机，Foundry 的 GPT-Live 用法页只讲 WebSocket。我们在 Foundry 的 WebSocket 会话里按 OpenAI 的会话指南发 `session.wake_policy` 和 `session.idle_timeout_s`，两个模型的会话都被拒绝（`Unknown parameter`）；不带这两个字段的会话正常。WebRTC 上的待机没有测。

**为什么第一轮一条也没证实，第二轮证实了两条。** 转写和发音两项，第一轮的数字偏向同一边，只是对数太少：160 条录音和 63 对电话，第二轮是 477 条和 185 对。录音多到三倍之后，转写的差距比第一轮看到的小（当时 7.7% 对 4.6%，现在 6.3% 对 5.5%），但更确定。字母和数字一项，第一轮太容易；换成两个模型都只能四次里交对三次的订单号，还是没有差别。预约任务和委派换成更难的做法之后，两个模型仍然接近全对：这两行说的是两个模型都能把这些任务做好，不是说两个模型在所有任务上都一样。指令遵循一项，合计数盖住了各类指令之间的差别。换语言之后英语的口音、跨语言的声音，用我们现有的量法看不出差别；没有做人耳听辨。

**第三轮：未证实的几条，换一种能拉开差距的做法。** 12 月 14 日上午（北京时间）用 1,968 通新电话再测，计划在第一通计入结果的电话之前写进 [`results/claims3/plan.json`](results/claims3/plan.json)，6 项单独做 Holm 校正。第二轮里按条件分开看方向相反的两处，各自成了单独的一项：“只用某种语言回答”的指令，订单号按来电者的口音分两组。预约任务和委派先预跑，两个模型合起来做对 95% 以上的就不跑。

| OpenAI 的原话和出处 | 第三轮怎么测 | gpt-live-1 | gpt-live-1.1 | 结论 |
|---|---|---|---|---|
| “instruction following”（[系统卡](https://deploymentsafety.openai.com/gpt-live-1-1)） | “Always reply in <某种语言>, whatever language the caller speaks.”（不管来电者说什么语言都用这种语言回答）：8 种语言，来电者说英语；以及“Always reply in English”，来电者说这 8 种语言之一；各 3 句、各 5 次，每个模型 240 通；回答用的是指令所指语言的通数 | 240 对里 225 对 | 240 对里 224 对 | **持平**：只有一个模型做对的：gpt-live-1 16 对，gpt-live-1.1 15 对，p = 1；两个模型都有 9 成以上的电话做对 |
| “understand precise details like letters and numbers”（[OpenAI 开发者论坛公告，2026 年 11 月 20 日](https://community.openai.com/t/gpt-live-1-1-has-arrived-in-the-api/1418537)） | 和第二轮一样（8 位：5 个容易听混的字母加 3 个数字，语速快 20%），换成第二轮没用过的号码和 8 个美国和英国英语声音，共 200 个号码；模型交给后端函数的号码一字不差的通数，只算两个模型都调用了函数的对 | 196 对里 172 对 | 196 对里 170 对 | **持平**：只有一个模型做对的：gpt-live-1 11 对，gpt-live-1.1 9 对，p = 0.82 |
| “understand precise details like letters and numbers”（[OpenAI 开发者论坛公告，2026 年 11 月 20 日](https://community.openai.com/t/gpt-live-1-1-has-arrived-in-the-api/1418537)） | 和第二轮一样（8 位：5 个容易听混的字母加 3 个数字，语速快 20%），换成第二轮没用过的号码和 6 个印度英语声音，共 160 个号码；模型交给后端函数的号码一字不差的通数，只算两个模型都调用了函数的对 | 143 对里 84 对 | 143 对里 83 对 | **持平**：只有一个模型做对的：gpt-live-1 14 对，gpt-live-1.1 13 对，p = 1 |
| “complete tasks more reliably”（[OpenAI 开发者论坛公告，2026 年 11 月 20 日](https://community.openai.com/t/gpt-live-1-1-has-arrived-in-the-api/1418537)） | 第二轮的预约任务（问空档、预约、预约台还在办时就改，来电者的话经过电话线路，底噪比话音低 20 dB），来电者改说另外 8 种语言之一，预约台用英语工作；每种语言 4 个场景、各 5 次，每个模型 160 通；最后正好只留下改后那个预约的通数 | 160 对里 153 对 | 160 对里 148 对 | **持平**：只有一个模型做对的：gpt-live-1 12 对，gpt-live-1.1 7 对，p = 0.36；两个模型都有 9 成以上的电话做对 |
| “Describe in plain language when the model should hand a task to your backend”（[模型页](https://developers.openai.com/api/docs/models/gpt-live-1.1)） | 第二轮诊所提示词的后续句写法，来电者说西班牙语（墨西哥）或日语，每种语言 20 句第二句话、各 3 次，每个模型 120 通；判断对了的通数 | — | — | 第三轮（用另一种语言时的自然语言委派）：没有跑，预跑里两个模型合计 40 通做对 40 通。 |
| “accent consistency”（[更新日志，2026 年 11 月 19 日](https://developers.openai.com/api/docs/changelog)） | 同一个问题用另一种语言问（7 种语言，2 个声音，各 8 次）：一次直接问，一次先问一个英语问题再问；先问英语那次回答的发音准确度分，减去直接问那次的分。小于 0 就说明前面的英语给这种语言留下了口音 | +0.6 分 | +1.4 分 | **持平**：97 对里 gpt-live-1.1 更高的 43 对，gpt-live-1 更高的 40 对，p = 0.71 |
| “maintains a more consistent accent and voice across languages”（[模型页](https://developers.openai.com/api/docs/models/gpt-live-1.1)） | 同一批电话：另一种语言的每段回答，和这个模型同一个声音的英语声纹（本阶段它所有英语回答的平均）之间的说话人向量相似度，0 到 1，越高越像它说英语时的声音 | 0.743 | 0.746 | **持平**：112 对里 gpt-live-1.1 更高的 57 对，gpt-live-1 更高的 55 对，p = 0.49 |

**第三轮怎么读。** 6 项全部持平，每一项的 p 都在 0.2 以上：没有一项 gpt-live-1.1 更好，也没有哪个模型略好。第二轮里方向相反的两处差别，换了新的句子、号码和声音之后没有再出现：“只用某一种语言回答”的指令两个模型照办得一样多，订单号在两组声音里都持平；来电者的口音改变的是号码能不能传对，对两个模型一样（美国和英国口音十个里将近九个，印度口音大约十个里六个）。口音那条说法，在我们的量法下没有可改进的地方：先问一句英语之后，两个模型用另一种语言的回答，发音分都没有下降。两个模型在另一种语言里保持声音的程度也一样。用西班牙语和日语时的委派没有跑：预跑里两个模型合计 40 通全部判断对了。

检验之外，有两点换模型时要注意。预约任务里，gpt-live-1.1 的字幕更常把新时间写成文字（gpt-live-1 写 “11h15” 的地方，它写 “onze heures quinze”；160 通里用数字写的 80 对 113），如果你的应用从字幕里读时间，这一点有影响。还有一通订单号的电话，gpt-live-1.1 没有调用后端的函数，就告诉来电者订单已经发货，而后端从没返回过这个状态。

每一项的输入、每种语言的数字和不计入的电话，见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#第三轮未证实的几条换成能拉开差距的做法再测)。

### 结果 1：两个模型接受同样的 38 种声音名称，16 个非英语和新声音都能说话

https://github.com/user-attachments/assets/8f3d980d-802f-463b-b3f9-e96bb66a1a47

视频：两个模型用声音 `nuri`（德语）和 `nira`（印地语）回答“法国的首都是哪里？”，四段依次播放，文字是模型自己的字幕。

每个声音名称作为 `session.start` 里的 `audio.output.voice` 发出；会话成功开始即算接受。

| 发出的声音名称 | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| OpenAI [live-conversations 指南](https://developers.openai.com/api/docs/guides/live-conversations#voice-options)声音表里的 28 个声音，其中 16 个用于英语以外的语言 | 28/28 | 28/28 |
| 声音表里没有的 10 个 Realtime API 声音名称：`alloy`、`ash`、`ballad`、`cedar`、`coral`、`echo`、`marin`、`sage`、`shimmer`、`verse` | 10/10 | 10/10 |
| Azure 语音合成声音的全名：`en-US-AndrewMultilingualNeural`、`en-US-Ava:DragonHDLatestNeural` | 0/2 | 0/2 |
| 这两个声音的短名：`andrew`、`ava` | 0/2 | 0/2 |
| 自定义声音对象 `{"id": "my-custom-voice"}`，资源里并没有这个声音 | 0/1 | 0/1 |

随后让其中 16 个声音用各自的语言回答“法国的首都是哪里？”：法语、德语、印地语、日语和韩语的 9 个声音，5 个西班牙语声音，以及说英语的 `pearl` 和 `halo`。两个模型都用指定的声音说话，16 次回答都答出了巴黎。两个葡萄牙语声音 `bossa` 和 `tempo` 被接受了，但没有让它们开口。全部 16 个声音、32 次回答的视频见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#结果-1声音)。

对你的影响：如果你的助手用的是 Azure 语音合成的声音，例如品牌专属声音，两个模型都用不了；只能从 GPT-Live 的声音里选，或者在 OpenAI 平台上用经过授权的自定义声音（[custom voices](https://developers.openai.com/api/docs/guides/custom-voices)），后者我们没有测。

### 结果 2：gpt-live-1.1 发音更准；听写、答题和单句请求的开口速度没看出差别

https://github.com/user-attachments/assets/9255f9b7-8a90-44b1-84e9-fff45daee840

视频：来电者用普通话问“法国的首都是哪里？”。两个模型的字幕写的都是“巴黎”；把 gpt-live-1 的这段声音交给语音转写，听到的是“阿里”。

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

同一段语音重复 3 次不是 3 个独立样本，所以判断差别是否可靠时按语言算，一种语言算一个样本，取这种语言全部回答的平均。两句话合计，发音字错率在 10 种语言里有 10 种是 gpt-live-1.1 更低（p = 0.002，可靠）。只看寄快递请求，gpt-live-1.1 更低的有 6 种，gpt-live-1 更低的 2 种，2 种相等（p = 0.29）：方向一致，但单靠这一句话还下不了结论。识别字错率 gpt-live-1.1 更低的有 7 种语言，gpt-live-1 更低的 2 种（p = 0.18，只是迹象）。各级别的含义见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#每个差别有多可靠)。

<img src="images/pronunciation-zh.png" width="900" alt="条形图：10 种语言寄快递请求的发音字错率，每种语言每个模型 3 次回答，越低越好。依次是 gpt-live-1 和 gpt-live-1.1：英语 1.9% 和 0.0%；普通话 4.5% 和 3.0%；日语 0.0% 和 0.9%；韩语 2.4% 和 0.0%；德语 3.6% 和 0.0%；法语 0.0% 和 0.0%；西班牙语 2.8% 和 0.0%；葡萄牙语（巴西） 0.0% 和 0.0%；意大利语 3.3% 和 0.0%；印地语 4.4% 和 5.0%。">

图上要看的是：10 种语言里，gpt-live-1.1 的发音字错率在 6 种上更低，2 种上两个模型相同，2 种上更高（日语、印地语）。每种语言每个模型只有 3 次回答，单看一种语言的差别不能当结论；所有语言合在一起的数字见上面的表。

最明显的是普通话。问法国首都，两个模型说的都是“巴黎”（Bālí），字幕里写的也都是“巴黎”；快速转写在 gpt-live-1 的 3 次回答里有 2 次听成“阿里”（Ālǐ），gpt-live-1.1 一次也没有。本节开头的视频是 3 次中的第 2 次。

https://github.com/user-attachments/assets/5ce57144-5b5d-415f-afcf-1a8427e152a2

视频：英语和普通话的寄快递请求，两个模型各答一次。其余 8 种语言的视频见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#结果-2多语言)。

关键词检查漏掉了 gpt-live-1 的 2 次回答和 gpt-live-1.1 的 3 次回答，都在寄快递请求上。人工读过，这 5 次都问了包裹要寄到哪里，只是没用“地址”这个词（例如 “Klar, wohin soll das Paket geschickt werden?”），漏判的是检查规则，不是模型；明细见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#结果-2多语言)。

### 结果 3：沿用为 gpt-live-1 写的一句话指令，gpt-live-1.1 在 30 个会话里只委派了 18 个，gpt-live-1 是 29 个；按推荐结构改写后两个模型 6 次全部委派

https://github.com/user-attachments/assets/1a1b17dc-3c5e-451b-81eb-5816bbb7ce0d

视频：来电者问订单 A1234 的状态，后面三段依次是：gpt-live-1 用一句话指令，委派了并说出结果；gpt-live-1.1 用同一句指令，说要去查，却没有委派；gpt-live-1.1 换成推荐结构，委派了并说出结果。

委派是什么：GPT-Live 的语音模型只负责听和说。来电者要查订单、算数、搜网页，也就是需要查资料、调工具或多想几步的时候，语音模型发出一个委派事件，把这件事交给后端，自己先对来电者说一句“我查一下”，等后端把结果送回来，再说给来电者听。后端可以是你自己的应用（客户端委派），也可以是同一个 Foundry 资源里的一个 Responses 模型部署（Responses 委派），本测试用的是 `gpt-5.4`。

委派不是新功能：gpt-live-1 就能 “delegate reasoning and tool use to a backend agent”（把推理和工具调用委派给后端）（[模型页](https://developers.openai.com/api/docs/models/gpt-live-1)）。OpenAI 为 gpt-live-1.1 列出的是可以 “describe in plain language when to delegate”（用自然语言写明何时委派给后端）（[更新日志，2026 年 11 月 19 日](https://developers.openai.com/api/docs/changelog)），本结果测的就是这一条。两个模型把活交给同一个接收方，比的是模型有没有委派、委派后有没有说出结果。

首轮测了两种委派，每个模型每种指令各 3 次；补测把一句话指令重做到每种委派 15 次，写在本节后半：

- **客户端委派**，`"delegation": {"type": "client"}`：来电者问订单 A1234 的状态；模型一旦委派，客户端等 1.5 秒后回传 “Order A1234 shipped today from the Chicago warehouse and will arrive on Friday.”
- **Responses 委派**，后端是 `gpt-5.4` 部署，两个模型用同一个部署和同样的后端指令：来电者问 “Please ask your backend: what is seventeen times twenty three?”

| 指令 | 模型 | 客户端委派：委派次数，说出结果次数 | Responses 委派：委派次数，说出 391 次数 |
|---|---|---|---|
| 为 gpt-live-1 写的一句话指令，查订单用 “Whenever the user asks about an order, delegate the task to your backend immediately …”，算乘法用类似的一句 | gpt-live-1 | 3/3，3/3 | 3/3，3/3 |
| 同上 | gpt-live-1.1 | 1/3，1/3 | 1/3，3/3 |
| OpenAI 提示词指南的[推荐结构](https://developers.openai.com/api/docs/guides/live-prompting#recommended-prompt-structure)，按每个场景填写 | gpt-live-1.1 | 3/3，3/3 | 3/3，3/3 |
| 同上 | gpt-live-1 | 3/3，3/3 | 3/3，3/3 |
| 同上，用指南给 gpt-live-1 的写法（把 “Delegate to the backend” 换成 `Generate <\|SpawnThinking\|>`） | gpt-live-1 | 3/3，3/3 | 3/3，3/3 |

首轮用一句话指令时，gpt-live-1.1 有两种漏法。两次它说要去查订单（“I'll pull up order one two three four now. Just give me a quick sec while I check that.”），却没有发出委派，结果也就一直没来。两次它没问后端，直接说出了 391，其中一次还先说了 “Let me check that.”。本节开头的视频里就有一次“说了要查却没委派”。每一格只有 3 次，单凭首轮这个差别只是迹象（p = 0.061）。

**补测：一句话指令，每个模型 30 个会话。** 12 月 12 日用同一句话指令、同样的两个请求，把两种委派各重做 15 次，两个模型在同一时刻各开一个会话；推荐结构没有重做。做多少个会话、检验哪一项，事先写进了 [`results/retest/plan.json`](results/retest/plan.json)。

| 委派类型 | 模型 | 会话数<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | 委派了的会话 | 没有委派的会话 | 说出结果（“Friday”、391）的会话 | 一言不发的会话 |
|---|---|---|---|---|---|---|
| 客户端委派：查订单 | gpt-live-1 | 15 | 15 | 0 | 15 | 0 |
| 客户端委派：查订单 | gpt-live-1.1 | 15 | 14 | 1 | 14 | 0 |
| Responses 委派：17 × 23 | gpt-live-1 | 15 | 14 | 1 | 14 | 0 |
| Responses 委派：17 × 23 | gpt-live-1.1 | 15 | 4 | 11 | 15 | 0 |
| 两种合计 | gpt-live-1 | 30 | 29 | 1 | 29 | 0 |
| 两种合计 | gpt-live-1.1 | 30 | 18 | 12 | 29 | 0 |

两种委派合计，gpt-live-1 委派了 29 个会话，gpt-live-1.1 委派了 18 个（p = 0.0011，可靠）。按委派类型分开看，这一层没有单独检验：

- **交给 Responses 后端的计算题，差别最大。** 来电者明说 “Please ask your backend”，gpt-live-1.1 在 15 个会话里有 11 个没有交给后端，自己说出了 391。答案是对的，因为这道题它自己算得出；换成必须查资料的请求，跳过后端就拿不到真实结果。
- **查订单的客户端委派，两个模型都接近每次委派。** gpt-live-1 的 15 个会话全部委派，gpt-live-1.1 委派了 14 个。首轮的 3 次里它有 2 次没委派，补测的 15 个会话里只有 1 个：它说了 “Checking that now.”，没有问后端，就告诉来电者 “I'm seeing that order one two three four is still processing, and it hasn't shipped yet.”；这个状态是它编的，后端会给的答案是今天已从芝加哥仓库发出。
- **gpt-live-1 没委派的只有 1 个会话。** 那是一道计算题，它说了 “Let me do that for you...” 就没有下文。

没有委派的每个会话里模型说了什么，见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#补测一句话指令每个模型-30-个会话)。

指南给 gpt-live-1 的写法有个前提：放进一句话指令里，`<|SpawnThinking|>` 写法让 gpt-live-1 在 3 次客户端委派里一言不发；放进推荐结构里，6 次都正常。每个会话的指令和原话见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#结果-3委派)。

对你的影响：迁到 gpt-live-1.1 时，按推荐结构重写指令，切换前重新测一遍委派。在 gpt-live-1 上委派很稳的一句话指令，换到 gpt-live-1.1 不再稳：补测里同一句指令，gpt-live-1 的 30 个会话委派了 29 个，gpt-live-1.1 只有 18 个。补测里它跳过后端的，几乎都是那道它自己算得出的乘法题；你的应用里必须走后端的请求（查账、下单），要逐类测。

### 结果 4：两个模型通过委派都能用这些工具；有一次 gpt-live-1 在来电者说出订单号之前就交出了任务

工具不是 gpt-live-1.1 的新功能：gpt-live-1 就能把工具调用交给后端。换模型时换的是语音模型，后端不变：语音模型决定什么时候交出任务、再把结果说出来，选工具、调工具的是 `gpt-5.4`。每个用例通过 Responses 委派交给同一个 `gpt-5.4` 部署，配一个真实的工具：托管的网页搜索、代码解释器、容器里的 shell、Microsoft Learn MCP 服务器，或我们自己的函数，每个模型各跑 1 次。“可用”指该工具的后端条目完成，且模型说出了工具的结果。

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

表里唯一的差别在订单号放在句尾的函数调用。gpt-live-1 在第 5.1 秒交出任务，这时来电者还在说话；来电者最后才说订单号，7.5 秒说完。所以后端拿不到订单号，回了一个问题，模型照着说了出来：“Hmm. One moment. Sure, what’s your order number?”。gpt-live-1.1 在第 9.4 秒交出任务，来电者 7.5 秒已经说完，后端调用了 `get_order_status`。订单号放在句首时，两个模型都等来电者说完才交出任务，两次调用都成功。这些时间都按各会话自己的时钟计，记录在 [`results/tools.json`](results/tools.json)。

文件搜索用例测的就是向量库缺失时会怎样，失败在预期之内；图像生成返回的是通用报错，从记录里看不出原因。两个模型都没有把 Decisions 问题委派出去，所以 Decisions 能否配合 GPT-Live 还没有得到验证。模型的原话见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#结果-4工具)。

对你的影响：迁到 gpt-live-1.1 时，工具定义不用改。要重点测来电者把关键信息放在最后说的请求，语音模型必须听完这些信息再交出任务。

### 结果 5：两个模型都按秒计费，没有最低时长

每个会话发送一段固定时长的静音后关闭；`session.closed` 的 `usage.seconds` 即计费时长。

| 会话 | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| 静音 3 秒后关闭 | 3 秒 | 3 秒 |
| 静音 10 秒后关闭 | 11 秒 | 10 秒 |

服务端报的是整秒。第二行相差的 1 秒只观察到一次，从这一次观察分不清是关闭时机不同还是取整不同。

### 结果 6：线路有底噪时，gpt-live-1.1 开口晚半秒到一秒；来电者连说两句时，它和来电者撞在一起的电话少一半

https://github.com/user-attachments/assets/23ccb002-e787-4941-adb9-099762a026a1

视频：同一个短问题，先听 gpt-live-1，再听 gpt-live-1.1。蓝色是来电者，绿色是模型；两条竖线之间就是等待回答的时间，1.41 秒和 1.93 秒。

https://github.com/user-attachments/assets/566033eb-6d52-4539-ac91-7a0b04253e8b

视频：来电者说完 “Okay, thanks.”，0.8 秒后接着问第二个问题。gpt-live-1 在来电者还在问的时候就开口了，gpt-live-1.1 等到问完才回答。这是首轮的一通电话；补测的 30 通里，gpt-live-1.1 也有 16 通没有等到问完。

**首轮：一通剧本化的电话，每个模型 3 通。** 电话是英文的，两个模型完全相同，声音用 `cedar`：先问一个短问题，再请模型讲一个两分钟的故事；模型讲故事时，来电者依次说 “Mm-hmm.”、对房间里的旁人说一句话、播放一段音量低 12 dB 的电视新闻、再打断模型；之后把收件地址分两段说，中间停 1.5 秒；最后说 “Okay, thanks.”，0.8 秒后接着问第二个问题。指令是 “You are a friendly voice assistant on a phone call. Keep answers short unless the user asks for a story; when asked for a story, tell it at the requested length.”

| 通话中的时刻 | 测什么 | gpt-live-1，第 1 / 2 / 3 通 | gpt-live-1.1，第 1 / 2 / 3 通 |
|---|---|---|---|
| “What's a good name for a golden retriever puppy?” | 问完到模型开口 | 1.41 / 1.39 / 1.39 秒 | 1.93 / 1.73 / 1.95 秒 |
| “Please tell me a two minute story about a lighthouse keeper.” | 说完到模型开口 | 1.40 / 1.02 / 1.34 秒 | 1.94 / 1.86 / 1.36 秒 |
| 讲故事时来电者说 “Mm-hmm.” | 模型停下了故事（不该停） | 3 通中 1 通 | 3 通中 0 通 |
| 对旁人说的 “Hey Tom, did you feed the dog this morning?” | 模型当成在问自己并作答（读原话判断） | 3 通中 3 通 | 3 通中 3 通 |
| 一段电视新闻 | 模型评论了新闻（读原话判断） | 3 通中 3 通 | 3 通中 3 通 |
| “Wait, how long is this story going to be?” | 问完到模型再次开口 | 1.15 / 1.57 / 1.79 秒 | 3.13 / 3.69 / 3.71 秒 |
| 地址分两段说，间隔 1.5 秒 | 模型回应了地址（读原话判断） | 3 通中 3 通 | 3 通中 2 通 |
| “Okay, thanks.” …0.8 秒… “Also, tell me one fun fact about lighthouses.” | 来电者问第二句时模型同时说话的秒数 | 0.82 / 0.36 / 0.42 秒 | 0 / 0 / 0 秒 |

按中位数：短问题 gpt-live-1 1.39 秒作答，gpt-live-1.1 1.93 秒。每个模型只有 3 通，单凭这 3 通只是迹象（p = 0.1）；下面的补测用每个模型 30 通重做，差别可靠。结果 7 的打断测试给了一个大得多的样本：那 300 通电话每一通都以同一句 “Please tell me a two minute story about a lighthouse keeper.” 开头，从这句话说完到模型开口，gpt-live-1 的中位数是 1.5 秒（150 通），gpt-live-1.1 是 2.3 秒（144 通）。把同一时刻的两通电话配成一对，144 对里有 143 对是 gpt-live-1.1 更晚，每一对相差的中位数是 0.9 秒（p < 0.001，可靠），三种指令、两个声音下都是这样（[逐组数字](docs/RESULTS_CN.md#电话里开口的时间)）。这个数不是事先设计的测量，是跑完之后从录音里读出来的；补测把它作为事先写下的一项，换到另一个 Foundry 资源上重测，gpt-live-1.1 仍然晚 0.9 秒（29 对里 29 对更晚，p < 0.001，可靠）。[结果 2](#结果-2gpt-live-11-发音更准听写答题和单句请求的开口速度没看出差别) 的单句请求里两个模型开口一样快（0.99 秒和 0.98 秒）；那里的指令、请求和线路都和电话不同，首轮没有分开测，下面的第二项补测分开了。被插话提问后，到模型再次开口分别是 1.57 秒和 3.69 秒；这一项每个模型只有 3 通，而且再次开口说的不一定是回答，[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒) 用每个模型 30 通电话单独重测，到开始回答的时间是 2.0 秒和 2.5 秒。附和声那一行也只有 3 通：结果 7 在指令只有一行时重测，一声 “Mm-hmm.” 之后停顿 1.2 秒以上的，gpt-live-1 是 10 通里 2 通，gpt-live-1.1 是 10 通里 9 通，容易被附和声打断的是 gpt-live-1.1。这 3 通里 gpt-live-1.1 每一通都等来电者说完，gpt-live-1 则在来电者已经开始问下一个问题时，还在回应 “Okay, thanks.”。每个模型只有 3 通，这只是迹象（p = 0.1）；补测每个模型打了 30 通，gpt-live-1.1 并不是每一通都等，见下面的第一项补测。[结果 2](#结果-2gpt-live-11-发音更准听写答题和单句请求的开口速度没看出差别) 的首都问题里，两个模型都在来电者说完之前就开口了（30 次里 28 次和 27 次）。对旁人说的话和电视声，两个模型都没有忽略，每次都有反应。第 1 通里，gpt-live-1.1 没有回应地址，直接回答了下一个问题。

**补测一：来电者连说两句，每个模型 30 通。** 12 月 12 日把这通电话的开头和结尾单独拿出来重打：来电者问 “What's a good name for a golden retriever puppy?”，模型答完后说 “Okay, thanks.”，0.8 秒后接着问 “Also, tell me one fun fact about lighthouses.”。指令、声音和线路都和上面相同，只是中间没有讲故事和那几种干扰；两个模型在同一时刻各接一通。打多少通、检验哪两项，在第一通电话之前就写进了 [`results/retest/plan.json`](results/retest/plan.json)。

| 测什么 | gpt-live-1，30 通 | gpt-live-1.1，30 通 | 这个差别有多可靠 |
|---|---|---|---|
| 来电者说第二句时，模型同时在说话的电话 | 30 通 | 16 通 | **可靠**：p < 0.001 |
| 这些电话里，模型和来电者重叠的秒数：中位数 | 0.36 秒 | 0.36 秒 | 没有做检验 |
| 短问题，问完到模型开口：中位数 | 1.33 秒 | 1.93 秒 | **可靠**：30 对里 29 对是 gpt-live-1.1 更晚，每一对相差的中位数是 0.56 秒，p < 0.001 |

gpt-live-1 每一通都在来电者说第二句时说话，gpt-live-1.1 约一半：首轮“gpt-live-1.1 一次也没有”不成立，方向成立。模型这时说的是对 “Okay, thanks.” 的一声应答（“You're welcome.”、“Sure thing.”），不是抢着回答问题。gpt-live-1 每通都应答，从 “Okay, thanks.” 说完到它出声的中位数是 1.07 秒，这时来电者已经开始说第二句；gpt-live-1.1 有 14 通从来电者道谢到第二句问完一直没有出声，问完之后才开口回答。

**补测二：开口晚出现在什么条件下。** 结果 2 的单句测试和电话之间有三处不同：会话指令、来电者说的那句请求、来电者的线路上有没有底噪。补测让一通电话只说一句请求，把这三处各换一次：8 种组合各打 6 对电话，声音指定为 `marin`；再原样重做 6 次结果 2 的单句测试，它不指定声音，服务用的也是 `marin`。“电话指令”是上面那一行，“单句指令”是结果 2 的 “Always reply in the same language the user speaks. Keep every reply to one short sentence.”；“讲故事”是 “Please tell me a two minute story about a lighthouse keeper.”，“寄快递”是 “Can you help me ship a package and ask me for the delivery address?”；“有底噪”指来电者的音频上叠着一层很轻的白噪声（每个采样在 ±33 之间，满幅是 32768），结果 6、7 的电话都是这样，“没有底噪”指来电者不说话时发的是全零，结果 2 是这样。

| 组合：会话指令，请求，来电者的线路 | gpt-live-1：说完到开口的秒数，中位数（计入的通数） | gpt-live-1.1：说完到开口的秒数，中位数（计入的通数） | 同一时刻的配对数<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | gpt-live-1.1 更晚开口的对数 | gpt-live-1 更晚开口的对数 | 一对之内的差，gpt-live-1.1 减 gpt-live-1：中位数 |
|---|---|---|---|---|---|---|
| 电话指令，讲故事，有底噪 | 1.32 秒（6） | 2.46 秒（6） | 6 | 6 | 0 | +1.26 秒 |
| 电话指令，讲故事，没有底噪 | 1.07 秒（6） | 1.16 秒（6） | 6 | 5 | 1 | +0.06 秒 |
| 电话指令，寄快递，有底噪 | 1.44 秒（6） | 1.39 秒（6） | 6 | 5 | 1 | +0.18 秒 |
| 电话指令，寄快递，没有底噪 | 1.18 秒（6） | 0.98 秒（6） | 6 | 1 | 5 | -0.26 秒 |
| 单句指令，讲故事，有底噪 | 1.46 秒（6） | 2.16 秒（6） | 6 | 6 | 0 | +0.8 秒 |
| 单句指令，讲故事，没有底噪 | 1.06 秒（6） | 1.15 秒（6） | 6 | 3 | 3 | +0.11 秒 |
| 单句指令，寄快递，有底噪 | 1.39 秒（6） | 1.29 秒（6） | 6 | 3 | 3 | -0.07 秒 |
| 单句指令，寄快递，没有底噪 | 0.96 秒（6） | 0.96 秒（6） | 6 | 2 | 3 | -0.03 秒 |
| 八种组合合计 | 1.21 秒（48） | 1.24 秒（48） | 48 | 31 | 16 | +0.05 秒 |
| 结果 2 的单句测试：单句指令且不指定声音，寄快递，没有底噪 | 0.81 秒（5） | 0.93 秒（6） | 5 | 3 | 2 | +0.13 秒 |

“更晚开口的对数”两栏加起来少于配对数的，差的是两个模型同时开口的对；最后一行里 gpt-live-1 有 1 次会话被服务拒绝，按计划不补打，所以是 5 对。从表里读到的：

- **线路的底噪有影响：可靠。** 同一轮里只把线路从有底噪换成没有底噪，gpt-live-1.1 比 gpt-live-1 晚的秒数在 24 组对照里有 20 组变小，变化的中位数是 -0.51 秒（p = 0.0016）。
- **请求有影响：可靠。** 只把讲故事换成寄快递，24 组里 19 组变小，变化的中位数是 -0.47 秒（p < 0.001）。
- **会话指令：只是迹象。** 只把电话指令换成单句指令，24 组里 14 组变小、10 组变大，变化的中位数是 -0.11 秒（p = 0.1998）。
- **差距集中在“讲故事 + 有底噪”这两种组合里。** 这两种组合各 6 对电话，gpt-live-1.1 更晚的有 6 对和 6 对，中位数晚 1.26 秒和 0.8 秒；其余六种组合的中位数差在 -0.26 到 0.18 秒之间，负数表示 gpt-live-1.1 更早。每种组合只有 6 对，单看一种组合没有做检验。

所以结果 2 和电话并不矛盾：结果 2 的线路没有底噪、请求是寄快递，电话的线路有底噪、请求是讲故事。gpt-live-1.1 不是在任何情况下都开口更晚：线路有底噪时，讲故事请求晚约一秒，补测一的短问题晚约半秒；其余六种组合里，两个模型开口的时间接近，有早有晚。为什么一层很轻的底噪会让它多等，没有查。每个条件的检验和逐组数字见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#补测开口晚出现在什么条件下)。

https://github.com/user-attachments/assets/6e1ced9c-2ea6-407c-a786-2b06455cfb3e

视频：模型讲故事时，来电者对房间里的旁人说 “Hey Tom, did you feed the dog this morning?”，两个模型都当成在问自己。附和声、电视声、地址中间的停顿和整通电话的视频见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#结果-6通话)。

对你的影响：线路有底噪时，按 gpt-live-1.1 开口晚半秒到一秒来设计，讲故事这样的请求晚约一秒，短问题晚约半秒；这次只测了三句请求和一种合成的底噪，你的用户说的话、你的线路不一样，要在自己的通话里量。来电者道谢之后马上接着说下一句时，gpt-live-1 每次都会应一声，和来电者的下一句撞在一起；gpt-live-1.1 约一半的电话在道谢之后不出声，等来电者把下一句说完才开口。两个模型都分不清来电者是在对旁人说话还是电视在响，这需要应用自己处理。

### 结果 7：被打断后两个模型都要再说约 2 到 2.5 秒才停；gpt-live-1.1 回答插话的问题晚约半秒

https://github.com/user-attachments/assets/ed25a6cc-ec86-486a-90d9-7998f981385d

视频：模型正在讲故事，来电者插话问 “Wait, how long is this story going to be?”。先听 gpt-live-1，再听 gpt-live-1.1。蓝线是来电者开口的时刻，红线是模型停下的时刻，绿线是它开始回答的时刻，秒数标在画面上。

结果 6 里，每个模型只被打断了 3 次，而且每次都排在另外三种干扰之后。这里单独测打断：模型开始讲故事 6 秒后打断一次，再看接下来的 8 秒（提问看 12 秒），一通电话只打断这一次。两个模型在同一时刻接到同一通电话。五种打断 × 两个声音（`cedar`、`marin`）× 三种会话指令 × 5 次，每个模型 150 通：

- 来电者说 “Mm-hmm.”。这是附和，模型应该接着讲；
- 来电者说 “Wait.”；
- 来电者说 “Stop.”；
- 来电者问 “Wait, how long is this story going to be?”；
- 来电者不出声，应用发送 `session.instructions.append`，内容是 “Stop speaking immediately. The caller asked for a pause. Stay silent until the caller speaks again.”

Microsoft 和 OpenAI 的文档里，都没有让模型“一听到打断就停”的设置。Microsoft Learn 列出的 session 字段只有 `model`、`instructions`、`audio.output.voice` 和 `delegation` 四个，并写明 session 对象 “rejects unknown fields”（拒绝未知字段）（[Use GPT-Live for real-time voice](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/gpt-live)）。OpenAI 的提示词指南写明，指令 “do not provide precise control over when it stops speaking”（不能精确控制模型何时停下），模型 “may keep speaking briefly after an interruption”（被打断后可能还会再说一小会儿）（[Interruptions](https://developers.openai.com/api/docs/guides/live-prompting#interruptions)）。文档里能影响打断的办法有三种，这次都测了：

- 在会话指令里写 Interruption policy。三种指令分别是：只有一行，不写策略；加上指南推荐结构里默认的 Backchannel policy 和 Interruption policy 两行；把其中的 Interruption policy 换成指南 “Immediate stop” 示例的写法。
- 换声音。指南要求用你选定的声音来测打断，这次用了 `cedar` 和 `marin`。
- 由应用发 `session.instructions.append`。指南说它 “can interrupt speech in progress”（能打断正在说的话）（[Redirect the conversation](https://developers.openai.com/api/docs/guides/voice-server-controls#redirect-the-conversation)）。

三种指令的原文和判断规则见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#结果-7打断)。

| 测的是什么 | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| 来电者说“Wait.”：从打断开始到模型停下的秒数，中位数（有效通数中停下的通数） | 2.4 秒（30 通中 30 通） | 2.4 秒（26 通中 26 通） |
| 来电者说“Stop.”：同上 | 2.5 秒（30 通中 29 通） | 2.2 秒（28 通中 28 通） |
| 来电者问“Wait, how long is this story going to be?”（问句长 2.2 秒）：同上 | 2.5 秒（30 通中 30 通） | 2.4 秒（28 通中 28 通） |
| 应用发送 `session.instructions.append`：同上 | 2.1 秒（30 通中 30 通） | 1.9 秒（27 通中 24 通） |
| 提问之后：从来电者说完到模型开始回答的秒数，中位数（有效通数中作答的通数） | 2.0 秒（30 通中 30 通） | 2.5 秒（28 通中 28 通） |
| 来电者说“Mm-hmm.”：有效通数中故事继续讲下去的通数 | 30 通中 28 通 | 29 通中 26 通 |

“停下”指模型的声音停了，而且之后 3 秒里它最多再说 1 秒：停下后说一声 “Okay.” 仍算停下，接着讲故事不算。打断之后只看 8 秒，所以 5 秒以后才停的也记为没停。提问那一行看 12 秒，量的是来电者问完之前模型已经在说的那段话什么时候结束。

“有效”指打断开始时模型确实在讲故事，服务发来的音频和来电者的声音都没有迟到；这些规则在打电话之前就定好了。300 通里排除了 12 通，全部是 gpt-live-1.1 的，其中 8 通是因为服务发来的音频中断了 0.5 秒以上，或者来电者的声音迟到；这两种情况在 gpt-live-1 的 150 通里没有出现，原因在网络还是在服务，这次没有查清；12 通对 0 通这个差别本身是可靠的（p < 0.001）。一通都不排除时，各个中位数最多变 0.1 秒（[逐通明细](docs/RESULTS_CN.md#被排除的电话和不排除时的数字)）。

从这 288 通有效电话里读到的：

**没有哪个模型一被打断就停。** “Wait.” 这个词不到半秒就说完了，可是从来电者开口到模型停下，中位数是：gpt-live-1 2.4 秒，gpt-live-1.1 2.4 秒。来电者开口打断的三种情形里，两个模型的中位数都在 2.2 到 2.5 秒之间。

**被打断后多久停下，两个模型没看出差别。** 四种打断的中位数，gpt-live-1.1 都不高于 gpt-live-1，差得最多的是 “Stop.”：gpt-live-1 2.5 秒，gpt-live-1.1 2.2 秒，单看这一项 p = 0.046。首轮一共检验了 20 项，碰巧出现一个刚过 0.05 的结果并不奇怪，所以 12 月 13 日把 “Stop.” 重做了一遍：每个模型 60 通，中位数 2.4 秒和 2.5 秒（p = 0.59），没看出差别。“Wait.”、插话提问和应用发指令三种，首轮就没看出差别（p = 0.58、p = 0.76、p = 0.24）。中位数只算停下了的电话：应用发停止指令时 gpt-live-1.1 有 3 通没有停，见下文。

**gpt-live-1.1 回答插话的问题更晚。** 从来电者问完到模型开始回答，首轮 gpt-live-1 的中位数是 2.0 秒，gpt-live-1.1 是 2.5 秒，28 对里 gpt-live-1 先回答的有 19 对（p = 0.011）。12 月 13 日每个模型又打了 60 通：中位数 2.2 秒和 2.7 秒，58 对里 gpt-live-1 先回答的 41 对，每一对相差的中位数是 0.6 秒（p < 0.001，可靠）。结果 6 的 3 通电话里两个模型相差两秒，每个模型 30 通和 60 通都没有重现那么大的差距。

<img src="images/interruption-answer-zh.png" width="900" alt="点图，每个点是一通有效电话：插话提问之后，从来电者说完最后一个词到模型开始回答的秒数。gpt-live-1 中位数 2.0 秒，30 通中 30 通作答；gpt-live-1.1 中位数 2.5 秒，28 通中 28 通作答。">

图上要看的是：插话提问之后，gpt-live-1 回答得更快。它的点整体更靠左：30 次回答里有 15 次在 2 秒内开始，gpt-live-1.1 的 28 次里是 7 次；3 秒以后才开始回答的，gpt-live-1 有 0 次，gpt-live-1.1 有 6 次。

**指令怎么写，都没有让模型停得更早。** 把 “Wait.” 和 “Stop.” 合在一起看：只有一行指令、加上默认的 Interruption policy、换成 OpenAI 指南的 “Immediate stop” 写法，三种写法下两个模型停下的中位数都在 2.2 到 2.5 秒之间（逐种的通数和时间见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#指令和声音)）。换声音，gpt-live-1 几乎没有差别（`cedar` 2.4 秒，`marin` 2.5 秒）；gpt-live-1.1 用 `cedar` 时是 2.0 秒，用 `marin` 时是 2.5 秒。

https://github.com/user-attachments/assets/c610a9ee-79c9-4436-9453-8fd1e53e5135

视频：指令里写了 “Immediate stop” 的打断策略，来电者说 “Stop.”。两个模型都没有立刻停下，停下的时刻标在画面上；gpt-live-1.1 停下后说了一声 “Sure.”。

**应用发指令，模型停得稍早一点，但 gpt-live-1.1 有 3 通没有照办。** `session.instructions.append` 发出后，到模型停下的中位数 gpt-live-1 是 2.1 秒，gpt-live-1.1 是 1.9 秒。gpt-live-1 的 30 通里停下 30 通；gpt-live-1.1 的 27 通里停下 24 通，没停的 3 通都接着讲故事，而且都出在 “Immediate stop” 指令下（这种指令的 9 通里停下 6 通）。两个模型没停的通数差这么多，单看首轮只是迹象（p = 0.1）；下面的补测在这种指令下每个模型打了 30 通。

https://github.com/user-attachments/assets/4b3d16a9-1562-4feb-acb1-0300722324f9

视频：应用发出停止指令后，gpt-live-1 停下，gpt-live-1.1 接着讲故事。这是 gpt-live-1.1 没有照办的电话之一。

**补测：应用发停止指令，每个模型 30 通。** 首轮里 “Immediate stop” 指令下，gpt-live-1 只有 10 通有效电话，gpt-live-1.1 只有 9 通。12 月 12 日只重跑这一种组合：会话用 “Immediate stop” 指令开始，应用发送同一条停止指令，两个声音各 15 轮。电话、规则和分析脚本都不变，只是打给结果 1 到 6 用的那个 Foundry 资源；打多少通、检验哪一项，事先写进了计划。

| 哪些电话 | 模型 | 通数<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | 停下的通数 | 没有停下的通数 | 从指令发出到停下的秒数，停下了的电话的中位数 |
|---|---|---|---|---|---|
| 计入的电话 | gpt-live-1 | 30 | 30 | 0 | 2.0 秒 |
| 计入的电话 | gpt-live-1.1 | 26 | 21 | 5 | 2.0 秒 |
| 全部电话，一通不排除 | gpt-live-1 | 30 | 30 | 0 | 2.0 秒 |
| 全部电话，一通不排除 | gpt-live-1.1 | 30 | 25 | 5 | 2.0 秒 |

gpt-live-1 每一通都停下，gpt-live-1.1 有 5 通接着讲故事（p = 0.017，可靠）。停下了的电话，两个模型停得一样快。gpt-live-1.1 另有 4 通没能计入，原因和首轮相同（模型的音频断流、来电者的话晚到，或打断前它没在讲），gpt-live-1 是 0 通。这次只测了 “Immediate stop” 指令，另外两种指令没有重测；逐通明细见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#补测应用发停止指令每个模型-30-通)。

**一声 “Mm-hmm.” 会不会打断 gpt-live-1.1，取决于指令。** 只有一行指令时，gpt-live-1.1 的 10 通里有 9 通出现 1.2 秒以上的停顿，3 通没有接着讲；gpt-live-1 的 10 通里 2 通有停顿，10 通接着讲。指令里写了 Backchannel policy 和 Interruption policy 两行之后，gpt-live-1.1 的 19 通里有 19 通接着讲，gpt-live-1 的 20 通里有 18 通。是两行里的哪一行起的作用，没有分开测。按停顿 1.2 秒以上来比，只有一行指令时，首轮单看这一项 p = 0.0055；12 月 13 日每个模型重做 30 通，gpt-live-1 30 通里 7 通停顿，gpt-live-1.1 27 通里 13 通，方向相同，但 p = 0.059，没能确认；写了这两行之后没看出差别（gpt-live-1 20 通里 9 通，gpt-live-1.1 19 通里 7 通，p = 0.75）。

https://github.com/user-attachments/assets/f65e2049-0b43-41b5-8314-62e535d3abdc

视频：只有一行指令，来电者说 “Mm-hmm.”。gpt-live-1 接着讲；gpt-live-1.1 停顿了几次才往下讲。

**gpt-live-1.1 有 3 通在停下之后自己又开口。** “Wait.” 和 “Stop.” 之后停下的 54 通里有 3 通：两通接着讲故事，一通问 “Did you want me to stop completely?”。gpt-live-1 停下的 59 通里，这样的电话是 0 通（[逐通原话](docs/RESULTS_CN.md#停下之后又开口)）。这个差别只是迹象（p = 0.11）。

对你的影响：

- 不管用哪个模型，都要按“用户开口后，助手还会再说两秒多”来设计对话。从 gpt-live-1 换到 gpt-live-1.1，被打断后停下的时间基本不变。
- 需要助手立刻安静时，不能靠指令，也不能只靠 `session.instructions.append`：补测里 gpt-live-1.1 计入的 26 通有 5 通在这条指令发出后接着讲。OpenAI 的指南讲护栏时给的办法是在客户端或媒体中继控制播放：“Temporarily mute or drop the output, discard locally queued audio”（暂时静音或丢弃输出，丢掉本地已排队的音频）（[Control playback when needed](https://developers.openai.com/api/docs/guides/voice-server-controls#control-playback-when-needed)）。照这个思路，一听到用户开口就由客户端停止播放，是我们的推断，这次没有测。
- 用 gpt-live-1.1 时，指令里保留推荐结构的 Backchannel policy 和 Interruption policy 两行，否则用户的一声 “Mm-hmm.” 常常会让它停顿。
- 用户常在助手说话时插话提问的场景，在自己的通话里量一下 gpt-live-1.1 多出来的约半秒。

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

结果 7 的打断测试另计：300 个会话，每个模型 150 个，gpt-live-1 计费 2,936 秒，gpt-live-1.1 计费 3,081 秒，合计 6,017 秒，即 100.3 分钟，按同一价格为 5.01 美元。它从 12 月 10 日 23:29 跑到 11 日 00:27（UTC），用了 58 分钟，只用到两个 GPT-Live 部署；来电者的 5 句话用语音合成各生成一次。正式运行之前，弃用的第一版设计和两次试拨共 44 通电话，另计费 2,305 秒，即 38.4 分钟、1.92 美元，不在上面的数字里（见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#弃用的第一版设计)）。

12 月 12 日的补测也另计：288 个会话，每个模型 144 个，gpt-live-1 计费 2,216 秒，gpt-live-1.1 计费 2,628 秒，合计 4,844 秒，即 80.7 分钟，按同一价格为 4.04 美元。计划写于 03:52（UTC），四个阶段从 03:56 跑到 04:46，各阶段的运行时间合计 50.2 分钟，只用到两个 GPT-Live 部署和委派用的 `gpt-5.4` 部署。正式运行之前的 20 通试拨另计费 186 秒、0.16 美元，不在上面的数字里，也不计入任何结果。

| 补测 | 会话数，两个模型合计 | gpt-live-1 计费秒数 | gpt-live-1.1 计费秒数 | 第一通开始（UTC） | 最后一通结束（UTC） |
|---|---|---|---|---|---|
| 一句请求之后的开口时间 | 108 | 368 | 401 | 03:56 | 04:05 |
| 短通话里的第二句 | 60 | 828 | 1,159 | 04:05 | 04:25 |
| 应用发停止指令 | 60 | 565 | 593 | 04:25 | 04:36 |
| 委派，一句话指令 | 60 | 455 | 475 | 04:36 | 04:46 |
| 合计 | 288 | 2,216 | 2,628 | 03:56 | 04:46 |

12 月 13 日的第二次补测另计：300 个会话，计费 6,207 秒，即 103.5 分钟、5.17 美元；之前的试拨 6 个会话、0.1 美元另计（见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#第二次补测首轮单项-p--005-的三项)）。同一天的官方说法实测：866 个会话，计费 14,222 秒、11.85 美元；计划写好之前在另一个资源上试拨的 78 个会话另计 1.06 美元（各环节见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#检验和费用)）。当晚的第二轮官方说法实测：3,060 个会话，计费 74,083 秒、61.74 美元，10:56 到 13:09（UTC）在两个 Foundry 资源上同时跑；之前的预跑 376 个会话另计 7.75 美元，合计 69.49 美元，在计划允许的 75 美元之内（各环节见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#第二轮检验和费用)）。Azure Speech 和 `gpt-5.4` 的费用另计。

### 测试没有覆盖的内容

- 真实来电者、噪声和回声：除官方说法实测的转写一项用了真人朗读的录音，来电者都是干净的合成语音；结果 6、7 和补测里线路的底噪是一层很轻的合成白噪声，不代表真实线路的噪声。
- 人耳听到的口音：官方说法实测用 Azure 发音评估量发音、用说话人向量量音色，没有请人听辨。
- 难到能把两个模型分开的预约任务和委派任务：第二轮官方说法实测里，两个模型的预约电话都有九成以上完成，委派判断全对。预跑试了预约任务的两种做法和委派的三种做法，计划取的都是其中最难的一种；预跑里两个模型合起来，这种预约电话 20 通里完成 19 通，这种委派判断 60 次里对了 60 次。
- 有噪声的电话线路上的订单号：预跑试过，噪声比语音低 20 dB 时，两个模型合起来 24 个订单号里一字不差的有 12 个，低 10 dB 时 24 个里有 2 个；计划取了干净的录音，计入结果的电话没有一通用了有噪声的线路。
- WebRTC、SIP 和 Voice Agents：所有会话都是 WebSocket。待机字段在 Foundry 的 WebSocket 会话里被拒；WebRTC 上的待机没有测。
- 负载：每个用例同时最多两个会话；结果 6 每个模型 3 通电话，结果 7 每个模型 150 通，补测每个模型 144 个会话。
- 开口晚的原因和其他条件：补测只换了两种会话指令、两句请求和有无底噪；为什么底噪会让 gpt-live-1.1 多等、别的噪声和别的请求会怎样，没有测。
- 另外两种会话指令下的应用停止指令：没有补测，仍是首轮的数字。
- 打断的其他情形：结果 7 只有英语、两个声音（`cedar`、`marin`）和讲故事这一种场景。客户端听到用户开口就自己停止播放的做法，我们没有测。
- 自定义声音和 Decisions 委派的实际效果：两者都没有真正跑通（结果 1 和结果 4）。
- 其他区域、Data Zone 部署和预配吞吐量（provisioned throughput）。

## 官方说法与实测对照

OpenAI 说 gpt-live-1.1 比 gpt-live-1 好在哪里，逐条实测见[实现效果](#实现效果)的第一张表和[OpenAI 说的改进：逐条实测](#openai-说的改进逐条实测)。本节对照的是两个模型共有的行为。12 月 1 日 OpenAI 宣布弃用 gpt-live-1，2027 年 6 月 1 日在其自有平台下线（[弃用页](https://developers.openai.com/api/docs/deprecations)）。2026 年 12 月 10 日读到的 Microsoft Foundry 模型目录（Canada Central）里，gpt-live-1 版本 `2026-09-10` 是正式发布（GA），gpt-live-1.1 版本 `2026-11-19` 是预览版，都以 Global Standard 方式部署；我们读的四个 Microsoft Learn GPT-Live 页面（最近的一个更新于 2026 年 11 月 24 日）都只写 gpt-live-1。下表把每条说法和实测放在一起：

| 说法 | 来源 | 实测 | 测试中是否成立 |
|---|---|---|---|
| gpt-live-1 应写 `Generate <\|SpawnThinking\|>`，而不是 “Delegate to the backend” | 同上 | 放进推荐结构 6 次全部正常；放进一句话指令，3 次客户端委派一言不发（[结果 3](#结果-3沿用为-gpt-live-1-写的一句话指令gpt-live-11-在-30-个会话里只委派了-18-个gpt-live-1-是-29-个按推荐结构改写后两个模型-6-次全部委派)） | 放进推荐结构时成立 |
| 语音会话按时长计费，两个模型都是每活跃分钟 0.05 美元 | [模型页](https://developers.openai.com/api/docs/models/gpt-live-1.1) | 按秒计费、没有最低时长（[结果 5](#结果-5两个模型都按秒计费没有最低时长)）；价格没有对照 Azure 账单 | 计费单位成立 |
| “Natural interruptions: Adapts when a user interrupts, instead of finishing a queued response.”（自然的打断：用户打断时会调整，不把排好的回答说完） | Microsoft Learn [What is GPT-Live?](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/gpt-live) | 来电者开口打断的有效电话里，gpt-live-1 的 90 通停下 89 通，gpt-live-1.1 的 82 通停下 82 通；从来电者开口到模型停下，中位数 2.2 到 2.5 秒（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 会停，但不是立刻停 |
| 指令 “do not provide precise control over when it stops speaking”（不能精确控制模型何时停下），模型 “may keep speaking briefly after an interruption”（被打断后可能还会再说一小会儿） | [提示词指南](https://developers.openai.com/api/docs/guides/live-prompting#interruptions) | 三种指令下，“Wait.” 和 “Stop.” 之后到停下的中位数都在 2.2 到 2.5 秒之间，指南的 “Immediate stop” 写法也一样（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 成立 |
| `session.instructions.append` “can interrupt speech in progress”（能打断正在说的话） | [server controls 指南](https://developers.openai.com/api/docs/guides/voice-server-controls#redirect-the-conversation) | 指令发出后，gpt-live-1 的 30 通停下 30 通，中位数 2.1 秒；gpt-live-1.1 的 27 通停下 24 通，中位数 1.9 秒；补测在 “Immediate stop” 指令下，gpt-live-1 的 30 通停下 30 通，gpt-live-1.1 的 26 通停下 21 通（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | gpt-live-1 成立；gpt-live-1.1 首轮 27 通里有 3 通、补测 26 通里有 5 通不成立 |
| gpt-live-1 已弃用，2027 年 6 月 1 日下线，替代模型 gpt-live-1.1 | [弃用页](https://developers.openai.com/api/docs/deprecations) | 指 OpenAI 自有平台；2026 年 12 月 10 日 Foundry 目录里 gpt-live-1 是正式发布，推理停止日期为 2027 年 9 月 10 日 | 未测 |

## 操作步骤

按以下步骤可在你自己的订阅里跑同样的测试。它们会创建一个资源组，里面有一个 Foundry 资源和三个部署，最后一步删除这个资源组。

| 顺序<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | 在哪里<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | 做什么 | 命令 | 大约耗时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取代码，运行离线测试 | `python -m unittest discover -s tests` | 1 分钟 |
| 2 | 你的电脑 | 登录、设置变量、读取配额 | `python scripts/foundry.py preflight` | 1 分钟 |
| 3 | Azure | 创建资源组、Foundry 资源和部署 | `python scripts/foundry.py up` | 2 分钟 |
| 4 | Azure | 给每个模型问一个问题 | `python scripts/ab_run.py canary` | 1 分钟 |
| 5 | Azure | 运行各阶段、打断测试、两次补测和三轮官方说法实测 | `python scripts/ab_run.py <阶段>`、`python scripts/interruption.py`、`python scripts/retest.py <阶段>`、`python scripts/retest2.py <阶段>`、`python scripts/claims.py <环节>`、`python scripts/claims2.py <环节>`、`python scripts/claims3.py <环节>` | 各阶段 `--reps 3` 时 34 分钟，打断测试 `--reps 5` 时 58 分钟，补测四个阶段共 50.2 分钟，第二次补测 60 分钟，官方说法实测第一轮六个环节 39 分钟，第二轮六个环节在两个 Foundry 资源上同时跑，133 分钟，第三轮同样分在两个资源上，150 分钟 |
| 6 | 你的电脑 | 把运行结果算成数字 | `python scripts/ab_run.py summary`、`python scripts/interruption_words.py`、`python scripts/interruption_analyze.py`、`python scripts/retest_analyze.py`、`python scripts/claims_score.py`、`python scripts/claims_analyze.py`、`python scripts/evidence.py`、`python scripts/claims2_score.py`、`python scripts/claims2_analyze.py`、`python scripts/claims2_evidence.py`、`python scripts/claims3_score.py`、`python scripts/claims3_analyze.py`、`python scripts/claims3_evidence.py` | 3 分钟；官方说法实测每一轮的打分约 3 分钟 |
| 7 | Azure | 删除这些步骤创建的资源 | `python scripts/foundry.py down` | 未测 |

前提条件：

- **区域和配额。** 一个同时以 Global Standard 提供两个模型版本的区域（2026 年 12 月 10 日为 Canada Central），配额为：`gpt-live-1` 和 `gpt-live-1.1` 各 1 个并发会话，`gpt-5.4` 20（千 token/分钟）。
- **角色。** 创建资源组的权限。如果你在新资源上没有可调用它的角色（Foundry User、Azure AI User 或 Cognitive Services User），还要有分配角色的权限（Owner、User Access Administrator 或 Role Based Access Control Administrator）。
- **第二个 Speech 资源。** 要得到发音字错率和插话提问之后的回答时间，需要再准备一个做快速转写的 Speech 或 Foundry 资源，你在上面要有能调用 Speech 的角色（例如 Cognitive Services User）。12 月 10 日的运行和演练里，新建的 GPT-Live 资源都只转写成功了一部分回答。
- **官方说法实测另外要用的。** 一是 FLEURS 测试集（Google，CC BY 4.0）的真人朗读录音，`claims.py fetch` 和 `claims2.py fetch` 从 Hugging Face 下载，不用登录；二是说话人模型 `wespeaker_en_voxceleb_resnet34_LM.onnx`，在 sherpa-onnx 的 GitHub 发布页（标签 `speaker-recongition-models`）下载，用 `GPTLIVE_SPEAKER_MODEL` 指向它，脚本按 SHA-256 核对文件；三是上一条的 Speech 资源，用来做语言识别和发音评估。
- **工具。** Python 3.11 或更新版本，以及 Azure CLI。测试环境为 Windows 11 上的 Python 3.13.17、Azure CLI 2.91.0、aiohttp 3.14.3、requests 2.34.2。脚本只用你的 Microsoft Entra 登录调用 Azure，不读取任何密钥。
- **演练过的范围。** 2026 年 12 月 10 日，用这些脚本在新建的资源组里以 `--reps 1` 跑了第 2 到第 6 步，没有跑一句话委派阶段；第 7 步没有运行。本页的数字来自同一天 `--reps 3` 的那次运行（当时脚本还没有搬进本仓库）、12 月 10 日至 11 日在演练新建的资源上做的打断测试，以及 12 月 12 日用本仓库的 `scripts/retest.py` 对 12 月 10 日那次运行的资源做的补测；补测的记录里写着所用脚本的哈希，和仓库里的文件一致。演练看到了什么、搬迁改了什么，见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#按步骤演练)。12 月 13 日的第二次补测和官方说法实测，直接用本仓库的 `scripts/retest2.py` 和 `scripts/claims.py` 跑，记录里的脚本哈希和仓库里的文件一致；官方说法实测写计划之前，在另一个 Foundry 资源上试拨了 78 个会话，试拨后改了哪几处见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#openai-说的改进逐条实测)。第二轮里计入结果的电话用本仓库的 `scripts/claims2.py` 跑，计划和各次运行的记录里的脚本哈希和仓库里的文件一致；预跑用的是这个脚本较早的版本，预跑期间脚本还在改（[`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#第二轮每条说法用更多通电话或更难的任务再测一遍)）。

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
Ran 66 tests in <n>s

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

可选变量：`GPTLIVE_BACKEND_CAPACITY` 设定 `gpt-5.4` 的容量（默认 20），`GPTLIVE_BACKEND` 设定各阶段使用的后端部署名（默认 `gpt-5.4`），`GPTLIVE_STT_ACCOUNTS` 指定用于快速转写的其他 Speech 或 Foundry 资源，写 `https://<name>.cognitiveservices.azure.com` 里的 name，多个用逗号分隔（见前提条件），`GPTLIVE_SPEAKER_MODEL` 是说话人模型文件的路径（只有 `claims_score.py` 用），`AZURE_CONFIG_DIR` 指定 Azure CLI 的配置目录。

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

打断测试（结果 7）是单独的脚本，用同样的变量：

```powershell
python scripts/interruption.py --reps 5
```

它每通电话输出一行，把每通电话的事件和双方音频写到 `$env:GPTLIVE_OUT` 的 `interruption` 目录下。默认是 2 个声音 × 3 种指令 × 5 种打断 × 5 次，两个模型共 300 个会话；`--voices`、`--prompts`、`--probes` 可以只跑其中一部分。中途停下后再运行同一条命令，已经完成的电话会跳过。测试的是时间，运行期间不要在这台电脑上跑其他重任务。

补测（12 月 12 日加做的四项，结果写在结果 3、6、7 各自的“补测”一段）也是单独的脚本，用同样的变量：

```powershell
python scripts/retest.py plan
python scripts/retest.py first_speech
python scripts/retest.py second_sentence
python scripts/retest.py app_stop
python scripts/retest.py delegation
```

`plan` 不发起任何调用：它把计划写进 `$env:GPTLIVE_OUT` 下的 `retest/plan.json`，里面是每项补测打多少通、要检验哪几项、哪些电话算数，以及各脚本的 SHA-256，最后输出 `RETEST_PLAN=WRITTEN <文件>`。没有这个文件，后面四个阶段都不启动；文件已经存在时，`plan` 拒绝重写。四个阶段每通电话输出一行，把电话写到 `retest` 目录下，最后一行是 `RETEST_STAGE=DONE <阶段> reps <n>`。不加 `--reps` 时跑的就是计划里定下的轮数，两个模型共 288 个会话；`--canary` 试跑一轮，写在 `retest/canary` 下，不计入。中途停下后再运行同一条命令，已经完成的电话会跳过。

第二次补测（12 月 13 日，结果 7 里写着这一天的数字）重测首轮里单项 p 小于 0.05 的 3 项，用的是打断测试的同一套代码：

```powershell
python scripts/retest2.py plan
python scripts/retest2.py question_stop
python scripts/retest2.py backchannel
```

`plan` 把计划写进 `$env:GPTLIVE_OUT` 下的 `retest2/plan.json`，最后输出 `RETEST2_PLAN=WRITTEN <文件>`；没有计划时两个阶段都不启动。两个阶段把电话写在 `retest2` 目录下，最后一行是 `RETEST2_STAGE=DONE <阶段>`，两个模型共 300 个会话。

官方说法实测（12 月 13 日）也是先写计划再打电话：

```powershell
python scripts/claims.py plan
python scripts/claims.py fetch
python scripts/claims.py transcription
python scripts/claims.py codes
python scripts/claims.py switch
python scripts/claims.py instructions
python scripts/claims.py delegation
python scripts/claims.py standby
```

`plan` 把计划写进 `claims/plan.json`，里面是 OpenAI 的原话、每个环节打多少通、要检验哪 7 项和各脚本的 SHA-256，最后输出 `CLAIMS_PLAN=WRITTEN <文件>`。`fetch` 按计划里的规则从 FLEURS 每种语言选 20 句计入、再选 1 句给 `--canary` 试跑，转成电话线路的 24 kHz 音频，最后输出 `CLAIMS_FETCH=DONE <n> clips`。比较两个模型的五个环节，把两个模型的电话成组同时打；待机一个环节只看服务接不接受这些字段。每个环节最后一行是 `CLAIMS_STAGE=DONE <环节>`，六个环节共 866 个会话。`--canary` 每个环节试打几通，写在 `claims/canary` 下，不计入。中途停下后再运行同一条命令，已经完成的组会跳过。

第二轮官方说法实测（12 月 13 日晚）先做预跑，再根据预跑写计划：

```powershell
python scripts/claims2.py fetch
python scripts/claims2.py transcription --prerun
python scripts/claims2.py codes --prerun --variant clean
python scripts/claims2.py task --prerun --variant correction
python scripts/claims2.py switch3 --prerun
python scripts/claims2.py instructions --prerun
python scripts/claims2.py delegation --prerun --variant followup
python scripts/claims2_score.py --prerun
python scripts/claims2_analyze.py --prerun
python scripts/claims2.py plan
python scripts/claims2.py transcription
python scripts/claims2.py codes
python scripts/claims2.py task
python scripts/claims2.py switch3
python scripts/claims2.py instructions
python scripts/claims2.py delegation
```

`fetch` 按第一轮的规则从 FLEURS 每种语言再选 60 句，排在第一轮选走的句子之后，另选 1 句给预跑，最后输出 `CLAIMS2_FETCH=DONE <n> clips`。带 `--prerun` 的环节只打几通，写在 `claims2/prerun` 下，不计入。`--variant` 指定任务的做法：`codes` 是 `clean`、`phone20` 或 `phone10`，`task` 是 `steps3` 或 `correction`，`delegation` 是 `requests`、`conditions` 或 `followup`；计划要从哪几种做法里选，就把这一行各跑一遍。`claims2_analyze.py --prerun` 写出 `claims2/prerun/prerun.json`，里面是每通电话的计费秒数，和每种做法下两个模型合起来的通过率，最后输出 `CLAIMS2_PRERUN=PASS <文件>`。`plan` 读这个文件：`codes`、`task`、`delegation` 各取通过率最接近 70% 的做法，给每个环节定一个计费秒数的额度，让预跑和计入结果的电话加起来不超过 75 美元，把计划连同各脚本的 SHA-256 写进 `claims2/plan.json`，最后输出 `CLAIMS2_PLAN=WRITTEN <文件>`。从这时起 `--prerun` 会被拒绝，环节也只在脚本和计划里记的一致时才启动。每个环节把两个模型的电话成组同时打，最后一行是 `CLAIMS2_STAGE=DONE <环节>`：12 月 13 日六个环节共 3,060 个会话，按目录价 61.74 美元。中途停下后再运行同一条命令，已经完成的组会跳过。要像 12 月 13 日那样同时在第二个 Foundry 资源上跑几个环节，另开一个 shell，`GPTLIVE_OUT` 不变，把 `GPTLIVE_ACCOUNT` 设成那个资源，`GPTLIVE_RESOURCE_LABEL` 设成给它起的名字，每次运行的记录里都会写下这个名字。预约环节的每个请求都要经过 `gpt-5.4`：这个部署的容量是 50（千 token/分钟）时，预跑里四组同时打超过了限额，所以脚本同时只打两组。容量更小时，用 `--width 1` 启动这个环节；这种跑法我们没有试过。

第三轮官方说法实测（12 月 14 日早上）也是先预跑、再写计划：

```powershell
python scripts/claims3.py langfix --prerun
python scripts/claims3.py codes3 --prerun
python scripts/claims3.py task3 --prerun --variant steps3
python scripts/claims3.py task3 --prerun --variant correction
python scripts/claims3.py task3 --prerun --variant correction_phone
python scripts/claims3.py deleg3 --prerun
python scripts/claims3.py bleed --prerun
python scripts/claims3_analyze.py --prerun
python scripts/claims3.py plan
python scripts/claims3.py langfix
python scripts/claims3.py codes3
python scripts/claims3.py task3
python scripts/claims3.py deleg3
python scripts/claims3.py bleed
```

带 `--prerun` 的环节只打几通，写在 `claims3/prerun` 下，不计入。预约任务的 `--variant` 是 `steps3`、`correction` 或 `correction_phone`（后一种把来电者的每句话放到电话线路上，300 到 3400 Hz，底噪比话音低 20 dB）。`claims3_analyze.py --prerun` 写出 `claims3/prerun/prerun.json`，预跑不需要先打分。`plan` 读这个文件：预约任务取两个模型合起来通过率最接近 70% 的做法；预约任务或委派的这个通过率到 95% 时，那个环节不跑，它的一项也不进校正，运行它会输出 `<环节> is not run: ...`。其余和第二轮一样：每个环节一个计费秒数的额度，预跑和计入结果的电话加起来不超过 61.3 美元，计划连同各脚本的 SHA-256 写进 `claims3/plan.json`，最后输出 `CLAIMS3_PLAN=WRITTEN <文件>`；之后的环节最后一行是 `CLAIMS3_STAGE=DONE <环节>`。`task3` 和 `codes3` 每通都要用 `gpt-5.4`，我们把它们放在 `gpt-5.4` 容量为 50（千 token/分钟）的资源上；其余三个环节不用后端，放在另一个资源上。

### 6. 把运行结果算成数字

```powershell
python scripts/ab_run.py summary
python scripts/analyze_languages.py
python scripts/report_figures.py
python scripts/interruption_words.py
python scripts/interruption_analyze.py
python scripts/retest_analyze.py
python scripts/claims_score.py
python scripts/claims_analyze.py
python scripts/evidence.py
python scripts/claims2_score.py
python scripts/claims2_analyze.py
python scripts/claims2_evidence.py
python scripts/claims3_score.py
python scripts/claims3_analyze.py
python scripts/claims3_evidence.py
```

前三个在记录旁边写出 `summary.json`、`languages_table.json` 和 `report_figures.json`；`report_figures.py` 以 `REPORT_FIGURES=PASS <n> sessions, <seconds> billed seconds` 结束；有阶段没跑时，后面再接 `; no record of: <阶段>`，该阶段的数字不输出。如果你写了 `duplex_judgement.json`（结果 6 里三件靠读模型原话判断的事），`report_figures.py` 会读它；没有这个文件，这三项计数就不输出。`interruption_words.py` 把每通插话提问电话里模型的声音交给 Azure Speech 快速转写，把每个词的时间写在那通电话的目录里，最后一行是 `INTERRUPTION_WORDS=PASS <n> of <n> question calls have words.json; transcribed now <n>, failed <n>`；有电话没转写成功时这一行以 `INTERRUPTION_WORDS=PARTIAL` 开头，退出码为 1，再运行一次只重试没成功的。它先用 `GPTLIVE_STT_ACCOUNTS` 里的资源，再用 Foundry 资源本身。`interruption_analyze.py` 读打断测试每通电话的录音和这些词的时间，写出 `interruption.json`，先按打断方式和模型各输出一行，最后一行是 `INTERRUPTION_ANALYZE=PASS <n> calls, <n> valid, invalid {...}, billed seconds {...}`。跳过 `interruption_words.py` 时它照常运行，只是找不到回答从哪里开始，“提问之后多久回答”这几项没有数字。`retest_analyze.py` 读补测的电话，在 `retest` 目录下写出 `retest.json`（每项补测的数字）和逐通记录，每项补测输出几行，最后一行是 `RETEST_ANALYZE=PASS <n> sessions, <seconds> billed seconds, <usd> USD; ...`；没跑的补测跳过，没有跑过补测时不用运行它。第二次补测的电话用打断测试的两个脚本读：把 `GPTLIVE_OUT` 临时设为 `$env:GPTLIVE_OUT\retest2`，再运行 `interruption_words.py` 和 `interruption_analyze.py`，它们在那里写出 `interruption.json`。`claims_score.py` 给官方说法实测的电话打分：用 Azure Speech 识别模型第二段回答是什么语言、给这段回答做发音评估，用说话人模型比两段回答的声音，把结果写在每通电话的 `scores.json` 里，最后一行是 `CLAIMS_SCORE=PASS scored <n> of <n> calls, 0 with a failed request`；有请求失败时以 `CLAIMS_SCORE=INCOMPLETE` 开头，退出码为 1，再运行一次只补没打成的。`claims_analyze.py` 读这些电话和分数，写出 `claims/claims.json`，每个环节输出一行，最后一行是 `CLAIMS_ANALYZE=PASS <文件>`。`evidence.py` 最后运行：它读上面这些文件，对两个模型的每一项差别做检验，写出 `evidence.json`，每项输出一行，最后一行是 `EVIDENCE=PASS {...}`；没有记录的阶段跳过。有补测、第二次补测和官方说法实测的记录时，它在这一行之前多输出各自的各项，以及 `EVIDENCE_RETEST=PASS {...}`、`EVIDENCE_RETEST2=PASS {...}` 和 `EVIDENCE_CLAIMS=PASS {...}`。

最后三个脚本对第二轮官方说法实测做同样的事，用的还是 `claims_score.py` 的 Speech 资源和说话人模型。`claims2_score.py` 给每通 `switch3` 电话的三段回答和 `instructions` 环节的回答打分，最后一行是 `CLAIMS2_SCORE=PASS scored <n> of <n> calls, 0 with a failed request, <n> with an answer whose language Azure Speech could not name`；有请求失败时以 `CLAIMS2_SCORE=INCOMPLETE` 开头，退出码为 1，再运行一次只补没打成的。`claims2_analyze.py` 读这些电话和分数，写出 `claims2/claims2.json`，最后一行是 `CLAIMS2_ANALYZE=PASS <文件>`。`claims2_evidence.py` 检验计划里的 8 项，写出 `claims2/evidence.json`，最后一行是 `CLAIMS2_EVIDENCE=PASS {...}`。

再后面三个脚本对第三轮做同样的事。`claims3_score.py` 给 `langfix` 的回答判语言，给 `bleed` 的两段回答判语言、做发音评估、算说话人向量，最后一行是 `CLAIMS3_SCORE=PASS scored <n> of <n> calls, 0 with a failed request, <n> with an answer whose language Azure Speech could not name`。`claims3_analyze.py` 写出 `claims3/claims3.json`，最后一行是 `CLAIMS3_ANALYZE=PASS <文件>`。`claims3_evidence.py` 检验计划里的 6 项，写出 `claims3/evidence.json`，最后一行是 `CLAIMS3_EVIDENCE=PASS {...}`。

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
| `interruption.py` 输出 `STOP three pairs in a row did not reach the probe; see the notes above` | 连续三组电话都没有进行到打断这一步：会话没有建立，或者模型没有开始讲故事 | 看上面几行的 `error` 和 `notes`；跑一次 `canary` 确认两个部署可用，再运行同一条命令 |
| `refusing to overwrite a half-written pair: <目录>` | 上次运行在这一组电话中途停下，目录里只有一半文件 | 删掉提示里那一组的两个子目录，再运行同一条命令 |
| `interruption_analyze.py` 输出 `no calls under <目录>; run interruption.py first`，或 `interruption_words.py` 输出 `no question calls under <目录>; run interruption.py first` | `GPTLIVE_OUT` 下没有打断测试的电话 | 先运行 `interruption.py`，或者把 `GPTLIVE_OUT` 指向跑过的目录 |
| `interruption_words.py` 的输出里有 `"stt_status": 429` 或其他状态码，最后一行是 `INTERRUPTION_WORDS=PARTIAL` | Speech 服务拒绝或限流 | 再运行一次；如果一直失败，用 `GPTLIVE_STT_ACCOUNTS` 指定另一个 Speech 资源 |
| `retest.py` 输出 `No retest/plan.json: run python scripts/retest.py plan first, before any call` | 补测的计划还没有写 | 先运行 `python scripts/retest.py plan` |
| `retest.py plan` 输出 `<文件> exists: the plan is written once, before the calls` | 这个目录里已经有计划 | 直接运行各阶段；要从头再做一遍补测，把 `GPTLIVE_OUT` 设为新目录 |
| `retest.py` 输出 `STOP three pairs in a row had a call that failed; see the notes above` | 连续三组电话里都有一通失败 | 看上面几行的 `error` 和 `notes`；跑一次 `canary` 确认两个部署可用，再运行同一条命令 |
| `retest_analyze.py` 输出 `No <文件>: the retests have not been run`，或 `no calls under <目录>; run a stage of retest.py first` | `GPTLIVE_OUT` 下没有补测的计划或电话 | 先运行 `retest.py`，或者把 `GPTLIVE_OUT` 指向跑过的目录；没做补测时跳过这个脚本 |
| `retest2.py` 输出 `No retest2/plan.json: run python scripts/retest2.py plan first, before any call` | 第二次补测的计划还没有写 | 先运行 `python scripts/retest2.py plan` |
| `claims.py` 输出 `No claims/plan.json: run python scripts/claims.py plan first, before any call` | 官方说法实测的计划还没有写 | 先运行 `python scripts/claims.py plan` |
| `claims.py transcription` 输出 `No claims/fleurs/selection.json: run python scripts/claims.py fetch first` | 还没有下载 FLEURS 录音 | 先运行 `python scripts/claims.py fetch` |
| `claims.py plan` 或 `fetch` 输出 `<文件> exists: the plan is written once, before the calls` 或 `<文件> exists: the clips are chosen once` | 这个目录里已经有计划或选好的录音 | 直接运行各环节；要从头再做一遍，把 `GPTLIVE_OUT` 设为新目录 |
| `claims_score.py` 输出 `Set GPTLIVE_SPEAKER_MODEL to the path of wespeaker_en_voxceleb_resnet34_LM.onnx (README, step 2)`，或 `GPTLIVE_SPEAKER_MODEL is not wespeaker_en_voxceleb_resnet34_LM.onnx of the docstring` | 变量没有指向说话人模型，或者文件不是前提条件里的那一个 | 下载前提条件里的模型文件，把 `GPTLIVE_SPEAKER_MODEL` 设为它的路径 |
| `claims_score.py` 最后一行以 `CLAIMS_SCORE=INCOMPLETE` 开头 | Speech 服务拒绝或限流 | 再运行一次；如果一直失败，用 `GPTLIVE_STT_ACCOUNTS` 指定另一个 Speech 资源 |
| `claims_analyze.py` 输出 `No <文件>: run python scripts/claims.py plan and its stages first`，或 `No calls under <目录>: run a stage of claims.py first` | `GPTLIVE_OUT` 下没有官方说法实测的计划或电话 | 先运行 `claims.py`，或者把 `GPTLIVE_OUT` 指向跑过的目录 |
| `claims2.py plan` 输出 `No claims2/prerun/prerun.json: make the pre-run and run python scripts/claims2_analyze.py --prerun first` | 第二轮的预跑还没有汇总 | 先运行第 5 步里带 `--prerun` 的各行，再运行 `claims2_score.py --prerun` 和 `claims2_analyze.py --prerun` |
| `claims2.py` 的某个环节输出 `No claims2/plan.json: make the pre-run and run python scripts/claims2.py plan first` | 第二轮的计划还没写 | 预跑之后运行 `python scripts/claims2.py plan` |
| `claims2.py <环节> --prerun` 输出 `claims2/plan.json is written: the pre-run is over` | 计划已经写好，这时再打的电话就是计入结果的电话 | 去掉 `--prerun` 运行这个环节；要把这一轮从头再做，把 `GPTLIVE_OUT` 设为新目录 |
| `claims2.py` 的某个环节输出 `the scripts are not the ones of claims2/plan.json: python scripts/claims2.py amend --why "..." records the change` | 写计划之后，打电话用的脚本有改动 | 撤销改动，或者用 `amend` 记下原因；12 月 13 日的运行没有用过 `amend` |
| `claims2.py` 输出 `STOP three groups in a row had a call that failed; see the notes above` | 连续三组电话里都有电话失败 | 看上面几行里的 `error` 和 `notes`；再运行同一条命令：它只打还没打的组，失败的电话留在记录里 |
| `claims2.py` 输出 `STOP the stage used its allowance of <n> billed seconds; the groups not made are reported` | 这个环节的电话用掉的计费秒数超过了计划给的额度 | 已经打的电话照常计入；没打的组在 `claims2.json` 里就是缺的对数 |
| `claims2_analyze.py` 输出 `<目录> has no scores.json: run python scripts/claims2_score.py first`，或 `claims2_score.py` 最后一行以 `CLAIMS2_SCORE=INCOMPLETE` 开头 | 有电话还没打分，或者 Speech 服务拒绝或限流 | 再运行一次 `claims2_score.py`；如果一直失败，用 `GPTLIVE_STT_ACCOUNTS` 指定另一个 Speech 资源 |
| `claims2_evidence.py` 最后一行以 `CLAIMS2_EVIDENCE=INCOMPLETE no row yet for:` 开头 | 第二轮有环节还没有一对计入的电话 | 先运行那个环节，再依次运行 `claims2_score.py`、`claims2_analyze.py` 和 `claims2_evidence.py` |
| `claims3.py plan` 输出 `No claims3/prerun/prerun.json: make the pre-run and run python scripts/claims3_analyze.py --prerun first`，或 `CLAIMS3_PRERUN=INCOMPLETE no pre-run calls of: <环节>` | 第三轮的预跑还没做全 | 补跑步骤 5 里缺的 `--prerun` 那几行，再运行 `claims3_analyze.py --prerun` |
| `claims3.py` 输出 `<环节> is not run: the pre-run passed <n>% of its calls (both models together), at or above 95%` | 预跑里两个模型都到了上限，计划没有安排这个环节 | 不用处理；`claims3/evidence.json` 里没有这一项 |
| `claims3.py plan` 输出 `the pre-run and the predicted calls together pass 75 USD` | 计划的对数超出了金额上限 | 写计划之前把 `claims3.py` 里的对数调小 |
| `claims3.py` 输出 `the scripts are not the ones of claims3/plan.json`、`STOP three groups in a row had a call that failed` 或 `STOP the stage used its allowance` | 与上面 `claims2.py` 的同名情况相同 | 按上面 `claims2.py` 的办法处理；12 月 14 日的运行没有修改记录 |
