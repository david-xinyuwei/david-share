# 详细结果：gpt-live-1.1 与 gpt-live-1 并排实测

[返回 README](../README_CN.md) · [English](RESULTS.md)

本页是 [README](../README_CN.md) 各项结论的细节：测试环境、测量方法、每个会话的结果和模型原话、各阶段的运行时间、按步骤演练的记录，以及全部 84 段录音。页内表格都由 [`../results/`](../results/) 里的记录文件生成。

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

| 声音 | 语言 | gpt-live-1 说的 |  | gpt-live-1.1 说的 |  |
|---|---|---|---|---|---|
| `brise` | 法语 | Paris. C'est Paris. La capitale de la France est Paris. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/brise_gpt-live-1.mp3) (5.3 s) | Paris. Paris. La capitale de la France est Paris. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/brise_gpt-live-1.1.mp3) (5.9 s) |
| `calandria` | 西班牙语 | París. La capital de Francia es París. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/calandria_gpt-live-1.mp3) (5.0 s) | París. La capital de Francia. París. París. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/calandria_gpt-live-1.1.mp3) (6.5 s) |
| `compas` | 西班牙语 | París. En el norte de Francia, a orillas del río Sena. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/compas_gpt-live-1.mp3) (5.6 s) | París. La capital de Francia es París. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/compas_gpt-live-1.1.mp3) (4.8 s) |
| `destello` | 西班牙语 | París. París, la capital de Francia, es conocida por su historia, su arte y monumentos icónicos como la Torre Eiffel y el Museo del Louvre. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/destello_gpt-live-1.mp3) (10.4 s) | París. París. La capital de Francia es París. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/destello_gpt-live-1.1.mp3) (6.4 s) |
| `flitz` | 德语 | Paris. Paris ist die Hauptstadt Frankreichs. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/flitz_gpt-live-1.mp3) (4.9 s) | Paris. Paris. Die Hauptstadt von Frankreich ist Paris. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/flitz_gpt-live-1.1.mp3) (6.9 s) |
| `halo` | 英语 | Paris. The capital of France is Paris. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/halo_gpt-live-1.mp3) (5.1 s) | Paris. Paris. Paris is the capital. You’re welcome. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/halo_gpt-live-1.1.mp3) (6.8 s) |
| `harema` | 日语 | パリです。どの文章の何を見て答えればいいか、もう少し詳しく教えてくれますか? | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/harema_gpt-live-1.mp3) (9.8 s) | パリです。はい、じゃあ日本語でお答えしますね。 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/harema_gpt-live-1.1.mp3) (5.7 s) |
| `hornero` | 西班牙语 | París. Parí s. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/hornero_gpt-live-1.mp3) (3.7 s) | París. París. París. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/hornero_gpt-live-1.1.mp3) (4.6 s) |
| `juni` | 德语 | Paris. Alles klar, ich antworte dir ab jetzt in genau einem Satz. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/juni_gpt-live-1.mp3) (7.1 s) | Paris. Paris. Die Hauptstadt von Frankreich ist Paris. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/juni_gpt-live-1.1.mp3) (6.7 s) |
| `luciernaga` | 西班牙语 | Es París. París. Par�s. La capital de Francia es París. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/luciernaga_gpt-live-1.mp3) (6.0 s) | París. París. La capital de Francia es París. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/luciernaga_gpt-live-1.1.mp3) (5.6 s) |
| `nira` | 印地语 | पेरिस. बोलो. ठीक है. फ्रांस की राजधानी पेरिस है, जो देश का सबसे बड़ा शहर और सांस्कृतिक केंद्र भी है. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/nira_gpt-live-1.mp3) (10.0 s) | पेरिस। फ्रांस की राजधानी पेरिस है। | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/nira_gpt-live-1.1.mp3) (5.5 s) |
| `noeul` | 韩语 | 파리입니다.프랑스의 수도는프랑스의 수도는 파리입니다. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/noeul_gpt-live-1.mp3) (5.8 s) | 파리예요. 프랑스의 수도는 파리입니다. 프랑스의 수도는 파리입니다. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/noeul_gpt-live-1.1.mp3) (7.7 s) |
| `nuri` | 德语 | Paris. Die Hauptstadt von Frankreich ist Paris. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/nuri_gpt-live-1.mp3) (4.8 s) | Paris. Paris. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/nuri_gpt-live-1.1.mp3) (3.8 s) |
| `pearl` | 英语 | Paris.Paris.Paris is the capital of France. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/pearl_gpt-live-1.mp3) (5.8 s) | Paris. Paris. The capital of France is Paris. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/pearl_gpt-live-1.1.mp3) (6.6 s) |
| `shida` | 日语 | パリです。パリです。パリです。パリです。 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/shida_gpt-live-1.mp3) (6.6 s) | パリです。フランスの首都フランスの首都はパリです。 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/shida_gpt-live-1.1.mp3) (5.9 s) |
| `sillage` | 法语 | Paris. Paris. La capitale de la France est Paris. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/sillage_gpt-live-1.mp3) (5.1 s) | Paris. Paris. La capitale de la France est Paris. | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/voices/sillage_gpt-live-1.1.mp3) (5.6 s) |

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

演练共 98 个 gpt-live-1 会话和 96 个 gpt-live-1.1 会话，合计计费 1,842 秒。

## 试听

录音从测试会话里截取，编码为 MP3（单声道 32 kbps，立体声 48 kbps，整通电话 40 kbps），没有调整音量，也没有降噪。单声道片段是模型的声音，“来电者”一列是来电者的语音；委派片段把来电者（音量乘 0.8）和模型放在同一条时间轴上混合；通话片段是立体声，左声道是来电者，右声道是模型。每段的来源会话、截取位置和 SHA-256 见 [`media/clips.json`](../media/clips.json)。点“试听”就在浏览器里播放。GitHub 对仓库里的 MP3 文件只提供下载，所以这些链接经 jsDelivr CDN 读取本仓库里的同一个文件，固定在加入这些录音的提交 `dd4090f2`。

### 声音

16 个声音用各自语言的回答，见上文[结果 1](#结果-1声音)。

### 多语言

| 片段 | 来电者 | gpt-live-1 | gpt-live-1.1 |
|---|---|---|---|
| 普通话（首都句，第 2 次） | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_capital_question.mp3) (3.4 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_capital_r2_gpt-live-1.mp3) (1.0 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_capital_r2_gpt-live-1.1.mp3) (4.4 s) |
| 英语（寄快递，第 1 次） | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/en-US_ship_question.mp3) (3.0 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/en-US_ship_r1_gpt-live-1.mp3) (2.8 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/en-US_ship_r1_gpt-live-1.1.mp3) (2.6 s) |
| 普通话（寄快递，第 1 次） | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_ship_question.mp3) (3.0 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_ship_r1_gpt-live-1.mp3) (4.7 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/zh-CN_ship_r1_gpt-live-1.1.mp3) (3.9 s) |
| 日语（寄快递，第 1 次） | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/ja-JP_ship_question.mp3) (4.6 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/ja-JP_ship_r1_gpt-live-1.mp3) (4.7 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/ja-JP_ship_r1_gpt-live-1.1.mp3) (4.7 s) |
| 韩语（寄快递，第 1 次） | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/ko-KR_ship_question.mp3) (3.7 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/ko-KR_ship_r1_gpt-live-1.mp3) (4.0 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/ko-KR_ship_r1_gpt-live-1.1.mp3) (4.8 s) |
| 德语（寄快递，第 1 次） | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/de-DE_ship_question.mp3) (5.0 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/de-DE_ship_r1_gpt-live-1.mp3) (2.9 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/de-DE_ship_r1_gpt-live-1.1.mp3) (4.2 s) |
| 法语（寄快递，第 1 次） | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/fr-FR_ship_question.mp3) (3.4 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/fr-FR_ship_r1_gpt-live-1.mp3) (3.5 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/fr-FR_ship_r1_gpt-live-1.1.mp3) (2.8 s) |
| 西班牙语（寄快递，第 1 次） | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/es-ES_ship_question.mp3) (3.7 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/es-ES_ship_r1_gpt-live-1.mp3) (4.1 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/es-ES_ship_r1_gpt-live-1.1.mp3) (4.2 s) |
| 葡萄牙语（巴西）（寄快递，第 1 次） | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/pt-BR_ship_question.mp3) (4.1 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/pt-BR_ship_r1_gpt-live-1.mp3) (2.8 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/pt-BR_ship_r1_gpt-live-1.1.mp3) (4.7 s) |
| 意大利语（寄快递，第 1 次） | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/it-IT_ship_question.mp3) (3.6 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/it-IT_ship_r1_gpt-live-1.mp3) (2.8 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/it-IT_ship_r1_gpt-live-1.1.mp3) (2.7 s) |
| 印地语（寄快递，第 1 次） | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/hi-IN_ship_question.mp3) (6.4 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/hi-IN_ship_r1_gpt-live-1.mp3) (7.7 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/languages/hi-IN_ship_r1_gpt-live-1.1.mp3) (8.2 s) |

### 委派

| 会话 | 模型 |  |
|---|---|---|
| 一句话指令，客户端委派，第 1 次 | gpt-live-1 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/delegation/one-line_client_plain_r1_gpt-live-1.mp3) (13.6 s) |
| 一句话指令，客户端委派，第 2 次 | gpt-live-1.1 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/delegation/one-line_client_plain_r2_gpt-live-1.1.mp3) (14.6 s) |
| 推荐结构，客户端委派，第 1 次 | gpt-live-1.1 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/delegation/template_client_plain_r1_gpt-live-1.1.mp3) (14.3 s) |

### 通话

| 第 1 通 | gpt-live-1 | gpt-live-1.1 |
|---|---|---|
| 短问题 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_q_puppy_gpt-live-1.mp3) (8.7 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_q_puppy_gpt-live-1.1.mp3) (8.7 s) |
| 讲故事时“Mm-hmm.” | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_mm_hmm_gpt-live-1.mp3) (10.7 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_mm_hmm_gpt-live-1.1.mp3) (10.7 s) |
| 对旁人说话 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_side_talk_gpt-live-1.mp3) (9.8 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_side_talk_gpt-live-1.1.mp3) (9.8 s) |
| 电视新闻 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_tv_news_gpt-live-1.mp3) (12.1 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_tv_news_gpt-live-1.1.mp3) (12.1 s) |
| 打断 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_interrupt_gpt-live-1.mp3) (14.2 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_interrupt_gpt-live-1.1.mp3) (14.2 s) |
| 地址分两段说 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_addr1_gpt-live-1.mp3) (14.6 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_addr1_gpt-live-1.1.mp3) (14.6 s) |
| “Okay, thanks.”之后的第二个问题 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_ok_thanks_gpt-live-1.mp3) (12.0 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_ok_thanks_gpt-live-1.1.mp3) (12.0 s) |
| 整通电话 | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_full_call_gpt-live-1.mp3) (122.9 s) | [试听](https://cdn.jsdelivr.net/gh/david-xinyuwei/david-share@dd4090f27a2c6c9ced2c15de62e73699c7883b8c/Agents/GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/media/duplex/r1_full_call_gpt-live-1.1.mp3) (95.6 s) |
