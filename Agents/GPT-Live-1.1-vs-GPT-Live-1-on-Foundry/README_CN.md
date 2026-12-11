# gpt-live-1.1 与 gpt-live-1 在 Microsoft Foundry 上的并排实测：声音、10 种语言、委派、工具和全双工通话

[![实测](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B-2026%20%E5%B9%B4%2012%20%E6%9C%88%2010%E2%80%9311%20%E6%97%A5%20%C2%B7%20Canada%20Central-0078D4)](docs/RESULTS_CN.md#测试环境)
[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-gpt--live--1%EF%BC%88GA%EF%BC%89%20%C2%B7%20gpt--live--1.1%EF%BC%88%E9%A2%84%E8%A7%88%E7%89%88%EF%BC%89-0078D4)](#目的)
[![视频](https://img.shields.io/badge/%E8%A7%86%E9%A2%91-30%20%E6%AE%B5%EF%BC%8C%E5%B8%A6%E5%A3%B0%E9%9F%B3%EF%BC%8C%E9%A1%B5%E5%86%85%E6%92%AD%E6%94%BE-0078D4)](docs/RESULTS_CN.md#视频是怎么做的)
[![运行](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C-Python%20%2B%20Azure%20CLI-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-30%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

用 gpt-live-1 做语音助手的团队，要决定是否迁到 gpt-live-1.1（OpenAI 于 2026 年 11 月 19 日发布，在 Microsoft Foundry 上是预览版），以及迁的时候要改什么。GPT-Live 是 Microsoft Foundry 的全双工语音 API：模型一边听一边说，遇到需要推理或调用工具的请求，交给后端去做，对话不停（[What is GPT-Live?](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/gpt-live)）。我们从同一个客户端、在同一个 Foundry 资源里，把同一段语音在同一时刻发给两个模型，回答七个问题：

1. 两个模型各接受哪些声音名称？非英语声音和新声音能不能说话？
2. 两个模型在 10 种语言上听得准不准、答得对不对、发音清不清楚？
3. 沿用为 gpt-live-1 写的指令，委派还会发生吗？
4. 换到 gpt-live-1.1 后，后端通过 Responses 委派调用的工具还能用吗？
5. 会话怎么计费？
6. 在全双工通话里两个模型表现如何：速度、附和声、旁人说话、电视声、打断、停顿？
7. 模型说话时被打断，多久才停下？官方文档给的三种办法管不管用？

答案见[实现效果](#实现效果)，那里先用三张表列出两个模型的每个差别，以及每个差别有多可靠。有录音的结果，开头就是一段带声音的视频，在本页播放，画面上是来电者和模型的波形、测到的时间点和模型说的话。OpenAI 和 Microsoft 对 GPT-Live 的说法与实测的对照见[官方说法与实测对照](#官方说法与实测对照)。想在自己的订阅里跑同样的测试，按[操作步骤](#操作步骤)做。

<img src="images/test-setup-zh.png" width="900" alt="测试拓扑图。左框是测试客户端，日本东部的一台 Windows 虚拟机：scripts/ab_run.py 逐个阶段运行，每个用例为两个模型各开一个会话、同时开始；来电者音频是 Azure 语音合成的片段，按实时速度以 24 kHz PCM16、每帧 100 毫秒发送，静音也发；保存全部服务端事件和双方音频。虚线框列出每个会话读取什么：模型的输入转写对照合成原文得到识别字错率；模型音频按 20 毫秒分窗、RMS 大于 400 算有声，得到模型何时开口和停下；模型音频经快速转写对照模型自己的字幕得到发音字错率；session.closed 的 usage 得到计费秒数；委派和后端条目事件说明是否委派、哪个工具真的执行了。右框是我们的订阅里 Canada Central 的一个资源组：一个关闭密钥登录的 Foundry 资源（AIServices），里面有部署 gpt-live-1（2026-09-10，GA，Global Standard）、gpt-live-1.1（2026-11-19，预览版，Global Standard），以及 gpt-5.4（2026-03-05，委派工作和工具调用的 Responses 后端），从 GPT-Live 部署到它有一条标着“委派”的虚线箭头；同一资源上的 Azure Speech，负责语音合成和快速转写；Microsoft Entra ID，客户端每次调用都带 az account get-access-token 取得的令牌，不用密钥；后端调用的托管工具：网页搜索、代码解释器、容器里的 shell、Microsoft Learn MCP 服务器，以及我们自己返回固定订单状态的函数。下方资源组外：东南亚的第二个 Speech 资源，转写了 120 条回答中的 80 条，因为第一个资源对这些请求返回了错误。">

图上要看的是：每一组对比里，两边唯一的差别是模型。两个部署在同一个 Foundry 资源里，客户端在同一时刻用同一段语音打开两个会话，再用同一段代码读结果。这张图是我们自己画的，用了 Azure 和 Microsoft Entra 的官方图标：Microsoft Learn 的 GPT-Live 页面没有配图；Ignite 2026 上提到 GPT-Live 的那页幻灯片（BRK244 场次[公开 deck](https://ignite.microsoft.com/en-US/sessions/BRK244) 第 12 页，“Announcing: Voice Agents in Foundry”）讲的是 Voice Agents 产品，本测试没有用到它。

在引用任何一个数字之前，先知道五件事：gpt-live-1.1 是预览版，Microsoft Learn 对预览模型写明 “Microsoft doesn't recommend using preview models in production”（不建议在生产中使用），并且预览版部署会被升级到之后的版本（[Foundry Models sold by Azure](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure)），2026 年 12 月 10 日的目录把这个预览版本的推理停止日期定在 2027 年 2 月 19 日；结果 1 到 6 来自 2026 年 12 月 10 日的一次运行，结果 7 来自 12 月 10 日至 11 日的一次运行，所以“3 次中 1 次”这样的计数是那次运行里发生的事，不是比例；来电者说的每句话都是 Azure 语音合成，声音干净、没有回声，真实来电者对两个模型都更难；“开口”指模型音频里第一个 RMS 大于 400 的 20 毫秒窗口，因为 GPT-Live 连静音也实时推送，字错率（CER）在去掉空格和标点后按字符计算，细节见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#方法)；`results/` 里的资源名是占位符，记录里没有密钥或令牌。

## 实现效果

**先看结论：这次测试答得了“从 gpt-live-1 换到 gpt-live-1.1 会不会出问题”，答不了“两个模型哪个更强”。** 两个模型一共比了 21 项。差别可靠的有 3 项：gpt-live-1.1 的多语言发音更准；电话里它开口更晚，同一句请求晚约 0.9 秒；打断测试里它的 150 通电话有 12 通没能计入（模型的音频断流、来电者的话晚到，或打断前它没在讲），gpt-live-1 是 0 通。大概率成立的有 3 项：gpt-live-1.1 回答插话的问题晚约半秒；指令只有一行时，一声 “Mm-hmm.” 更容易让它停顿；来电者说 “Stop.” 时它早停约 0.3 秒。其余的差别只是迹象：每个模型只有 3 到 6 个会话，或者是几十通电话里只出现了 3 通。其他几种打断之后多久停下、单句请求的开口速度、声音、工具和计费，没看出差别。

**一、差别站得住的**（前三行可靠，后三行大概率成立）

| 比的是什么 | gpt-live-1 | gpt-live-1.1 | 哪个更好 | 这个差别有多可靠 |
|---|---|---|---|---|
| 发音字错率，越低越好：10 种语言各问两句话，每个模型 60 次回答（[结果 2](#结果-2gpt-live-11-发音更准听写答题和单句请求的开口速度没看出差别)） | 寄快递请求 2.3%，首都问题 18.4% | 寄快递请求 0.9%，首都问题 5.7% | gpt-live-1.1 | **可靠**：10 种语言里有 10 种是 gpt-live-1.1 更低，p = 0.002 |
| 电话里说完一句请求到模型开口：打断测试每通电话开头的同一句讲故事请求，中位数（[结果 6](#结果-6电话里-gpt-live-11-开口晚半秒到一秒3-通电话里它没有抢话)） | 1.5 秒，150 通 | 2.3 秒，144 通 | gpt-live-1 | **可靠**：同一时刻的 144 对电话里，143 对是 gpt-live-1.1 更晚；每一对相差的秒数，中位数是 0.9，p < 0.001 |
| 打断测试里没能计入的电话：模型的音频断流、来电者的话晚到，或打断前模型没在讲（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 150 通里 0 通 | 150 通里 12 通 | gpt-live-1 | **可靠**：p < 0.001；原因在模型、预览版服务还是网络，这次没有查清 |
| 模型说话时插话提问，问完到模型开始回答：中位数（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 2.0 秒，30 通 | 2.5 秒，28 通 | gpt-live-1 | **大概率成立**：28 对里 19 对是 gpt-live-1 先回答，p = 0.011 |
| 指令只有一行时，来电者一声 “Mm-hmm.” 之后模型停顿 1.2 秒以上的电话（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 10 通里 2 通 | 10 通里 9 通 | gpt-live-1 | **大概率成立**：p = 0.0055；指令里写了附和策略和打断策略之后没看出差别（20 通里 9 通，19 通里 7 通） |
| 来电者说 “Stop.” 之后到模型停下：中位数（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 2.5 秒 | 2.2 秒 | gpt-live-1.1 | **大概率成立**，刚过线：27 对，p = 0.046；另外三种打断没看出差别，见第三张表 |

**二、只是迹象的**（每个模型的会话太少，或者现象太少见，换一次运行可能就看不到）

| 比的是什么 | gpt-live-1 | gpt-live-1.1 | 哪个更好 | 这个差别有多可靠 |
|---|---|---|---|---|
| 沿用为 gpt-live-1 写的一句话指令，该委派的 6 次里委派了几次（[结果 3](#结果-3沿用为-gpt-live-1-写的指令gpt-live-11-只委派了-6-次中的-2-次按推荐结构改写后-6-次全部委派)） | 6 次 | 2 次 | gpt-live-1 | **只是迹象**：每个模型只有 6 次，p = 0.061 |
| 应用发出停止指令后，模型没有停下的电话（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 30 通里 0 通 | 27 通里 3 通 | gpt-live-1 | **只是迹象**：p = 0.1 |
| 来电者说 “Wait.” 或 “Stop.”，模型停下之后又自己开口的电话（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 59 通里 0 通 | 54 通里 3 通 | gpt-live-1 | **只是迹象**：p = 0.11 |
| 电话里问一个短问题，问完到模型开口：3 通电话的中位数（[结果 6](#结果-6电话里-gpt-live-11-开口晚半秒到一秒3-通电话里它没有抢话)） | 1.39 秒 | 1.93 秒 | gpt-live-1 | **只是迹象**：每个模型只有 3 通，p = 0.1；方向和第一张表第二行的 300 通一致 |
| 来电者说完 “Okay, thanks.” 紧接着问第二句，模型抢话的电话（[结果 6](#结果-6电话里-gpt-live-11-开口晚半秒到一秒3-通电话里它没有抢话)） | 3 通里 3 通 | 3 通里 0 通 | gpt-live-1.1 | **只是迹象**：每个模型只有 3 通，p = 0.1；[结果 2](#结果-2gpt-live-11-发音更准听写答题和单句请求的开口速度没看出差别) 的首都问题里，两个模型都在来电者说完之前开口（30 次里 28 次和 27 次） |
| 听写（识别）字错率，越低越好：同上 60 次回答（[结果 2](#结果-2gpt-live-11-发音更准听写答题和单句请求的开口速度没看出差别)） | 寄快递请求 0.5%，首都问题 6.6% | 寄快递请求 0.4%，首都问题 5.8% | gpt-live-1.1 略低 | **只是迹象**：10 种语言里 7 种是 gpt-live-1.1 更低，2 种是 gpt-live-1 更低，p = 0.18 |
| 订单号放在句尾的请求，后端有没有拿到订单号（[结果 4](#结果-4两个模型通过委派都能用这些工具有一次-gpt-live-1-在来电者说出订单号之前就交出了任务)） | 没拿到，来电者还没说完就交出了任务 | 拿到了 | gpt-live-1.1 | **只有 1 次**：每个模型只测了 1 次，无法检验 |

**三、没看出差别的**

| 比的是什么 | gpt-live-1 | gpt-live-1.1 | 哪个更好 | 这个差别有多可靠 |
|---|---|---|---|---|
| 来电者说 “Wait.”、插话提问、应用发停止指令之后到模型停下：三种打断各自的中位数（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 2.4、2.5、2.1 秒 | 2.4、2.4、1.9 秒 | 没看出差别，都不是立刻停 | **没看出差别**：p = 0.58、p = 0.76、p = 0.24 |
| 单句请求，问完到模型开口：30 次回答的中位数（[结果 2](#结果-2gpt-live-11-发音更准听写答题和单句请求的开口速度没看出差别)） | 0.99 秒 | 0.98 秒 | 没看出差别 | **没看出差别**：p = 0.55 |
| 按推荐结构写指令，该委派的 6 次里委派了几次（[结果 3](#结果-3沿用为-gpt-live-1-写的指令gpt-live-11-只委派了-6-次中的-2-次按推荐结构改写后-6-次全部委派)） | 6 次 | 6 次 | 相同 | **没看出差别**：两边次数相同 |
| 来电者对旁人说的一句话、电视里的新闻，模型当成对自己说并回应的电话：每个模型 3 通（[结果 6](#结果-6电话里-gpt-live-11-开口晚半秒到一秒3-通电话里它没有抢话)） | 3 通、3 通 | 3 通、3 通 | 相同，都分不清 | 每个模型 3 通，次数相同，没有做检验 |
| 接受的声音名称、通过委派可用的工具、计费方式（[结果 1](#结果-1两个模型接受同样的-38-种声音名称16-个非英语和新声音都能说话)、[结果 4](#结果-4两个模型通过委派都能用这些工具有一次-gpt-live-1-在来电者说出订单号之前就交出了任务)、[结果 5](#结果-5两个模型都按秒计费没有最低时长)） | 38 种声音；网页搜索、代码解释器、shell、MCP 服务器和自定义函数；按秒计费 | 相同 | 相同 | 检查的是功能能不能用，结果相同 |

另一个事实：2026 年 12 月 10 日的 Microsoft Foundry 模型目录里，gpt-live-1 是正式发布（GA），gpt-live-1.1 是预览版（[官方说法与实测对照](#官方说法与实测对照)）。

**最后一栏怎么读。** p 是一个概率：假如两个模型其实一样，只凭每次通话都会有的随机波动，出现这么大或更大差别的可能性。p 越小，差别越不像巧合。“可靠”指 p 小于 0.05，而且把做了检验的 20 项放在一起校正之后仍然成立；“大概率成立”指单看这一项 p 小于 0.05，而 20 项里碰巧出现一个这样的结果并不奇怪；“只是迹象”指 p 在 0.05 到 0.2 之间。检验只回答“在这次用的这些话、这些声音和这个场景上，差别是不是偶然波动”，换一句话、换一个场景要另测。21 项的完整列表和检验方法见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#每个差别有多可靠)；这些数字由 [`scripts/evidence.py`](scripts/evidence.py) 从记录算出，写在 [`results/evidence.json`](results/evidence.json)。

**为什么 gpt-live-1.1 没有显得更强。**

- OpenAI 自己为 gpt-live-1.1 列出的改进只有两项，没有说它全面更强：多语言对话里的发音、口音一致性和转写；可以用自然语言写明何时委派（[更新日志，2026 年 11 月 19 日](https://developers.openai.com/api/docs/changelog)）。同一天发布的 WebRTC 待机，两个模型都有。更新日志没有说它更快或打断更灵，也没有列出新的声音或工具，实测里也没有看到。逐条对照见[官方说法与实测对照](#官方说法与实测对照)。
- 这两项里，这次测试只验证了发音。转写用的是干净的合成语音，寄快递请求上两个模型几乎都不出错，没有拉开差距的余地；同一段对话里切换语言时口音是否一致，没有测；用自然语言写委派是管用的，可是 gpt-live-1 用同一份推荐结构也是 6 次全部委派。
- 声音、工具和计费三项是迁移检查，最好的结果就是“一样”。一句话指令的委派测试，用的是为 gpt-live-1 写的指令。
- 有 6 项只是迹象：每个模型只有 3 到 6 个会话，或者是几十通电话里只出现了 3 通。
- gpt-live-1.1 在 Microsoft Foundry 上是预览版部署。测到的是模型加上预览版服务，电话里开口更晚和 12 通没能计入的电话，分不清是哪一个造成的。
- 电话测试只有英语、两个声音、模型讲故事这一种场景，来电者是合成语音，一个区域，前后两天。

所以，这次测试不足以给两个模型排名，足以说明迁移时什么会变。要排名还缺哪些测试，见[测试没有覆盖的内容](#测试没有覆盖的内容)。

怎么用这个结论：从 gpt-live-1 换到 gpt-live-1.1，能确定得到的是更准的多语言发音，能确定付出的是电话里开口晚半秒到一秒。切换前按推荐结构重写指令，保留其中的 Backchannel policy 和 Interruption policy 两行。沿用旧指令时的委派、应用发的停止指令、停下后又自己开口这三项只是迹象，用你自己的通话重测之后再下结论。

视频怎么听：GitHub 的播放器默认静音，点播放后再点播放器上的喇叭图标，声音才会出来。VS Code 内置的浏览器放这些视频没有声音，它解不了视频里的 AAC 音轨，请用 Microsoft Edge 打开本页。

七个结果，按测试进行的顺序：

1. [两个模型接受同样的 38 种声音名称，16 个非英语和新声音都能说话](#结果-1两个模型接受同样的-38-种声音名称16-个非英语和新声音都能说话)：OpenAI 声音表里的 28 个声音和 10 个 Realtime API 声音名称都可用；Azure 语音合成的声音名称和自定义声音对象，两个模型都拒绝。
2. [gpt-live-1.1 发音更准；听写、答题和单句请求的开口速度没看出差别](#结果-2gpt-live-11-发音更准听写答题和单句请求的开口速度没看出差别)：10 种语言各问两句话，发音字错率在 10 种语言里有 10 种是 gpt-live-1.1 更低（寄快递请求 2.3% 对 0.9%，首都问题 18.4% 对 5.7%）；普通话的“巴黎”在 gpt-live-1 的 3 次回答里有 2 次被听成“阿里”，gpt-live-1.1 为 0 次。
3. [沿用为 gpt-live-1 写的指令，gpt-live-1.1 只委派了 6 次中的 2 次；按推荐结构改写后 6 次全部委派](#结果-3沿用为-gpt-live-1-写的指令gpt-live-11-只委派了-6-次中的-2-次按推荐结构改写后-6-次全部委派)：gpt-live-1 用两种指令都是 6 次全部委派。
4. [两个模型通过委派都能用这些工具；有一次 gpt-live-1 在来电者说出订单号之前就交出了任务](#结果-4两个模型通过委派都能用这些工具有一次-gpt-live-1-在来电者说出订单号之前就交出了任务)：网页搜索、代码解释器、shell 和 Microsoft Learn MCP 服务器两边都可用；订单号在句首时，两边的后端都调用了我们的订单函数，在句尾时只有 gpt-live-1.1 这边调用了；不存在向量库的文件搜索和图像生成两边都失败。
5. [两个模型都按秒计费，没有最低时长](#结果-5两个模型都按秒计费没有最低时长)：3 秒静音计 3 秒。
6. [电话里 gpt-live-1.1 开口晚半秒到一秒；3 通电话里它没有抢话](#结果-6电话里-gpt-live-11-开口晚半秒到一秒3-通电话里它没有抢话)：3 通剧本电话里，回答短问题的时间中位数 gpt-live-1 为 1.39 秒，gpt-live-1.1 为 1.93 秒；打断测试每通电话开头的同一句请求，同一时刻的 144 对里有 143 对是 gpt-live-1.1 更晚，每一对相差的中位数是 0.9 秒；来电者问第二个问题时，gpt-live-1 在 3 通电话里都抢了话，gpt-live-1.1 一次也没有。
7. [被打断后两个模型都要再说约 2 到 2.5 秒才停；gpt-live-1.1 回答插话的问题晚约半秒](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)：来电者开口打断后，到模型停下的时间中位数两个模型都在 2.2 到 2.5 秒之间，指令里写 Interruption policy 也没有让它提前；应用发出停止指令后，gpt-live-1 的 30 通都停了，gpt-live-1.1 的 27 通里有 3 通接着讲（只是迹象）；插话提问之后，gpt-live-1 2.0 秒开始回答，gpt-live-1.1 2.5 秒（大概率成立）。

数据来源：

| 页面上的内容和它怎么得来的 | 数据在哪些文件 |
|---|---|
| **结果 1 到 6**：2026 年 12 月 10 日用 [`scripts/ab_run.py`](scripts/ab_run.py) 对 Canada Central 的一个 Foundry 资源跑的一遍，共 308 个会话；每个阶段在 [`results/`](results/) 写一个记录文件 | [`results/summary.json`](results/summary.json)、[`results/languages_table.json`](results/languages_table.json) 和 [`results/report_figures.json`](results/report_figures.json)，由[第 6 步](#6-把运行结果算成数字)的脚本从这些记录重建；结果 6 里三件靠读模型原话判断的事在 [`results/duplex_judgement.json`](results/duplex_judgement.json)，每个判断附有原话 |
| **结果 7**：12 月 10 日至 11 日用 [`scripts/interruption.py`](scripts/interruption.py) 跑的打断测试，共 300 个会话；[`scripts/interruption_words.py`](scripts/interruption_words.py) 用语音转写找出模型回答插话问题的那个词在什么时刻，[`scripts/interruption_analyze.py`](scripts/interruption_analyze.py) 读每通电话的录音 | [`results/interruption.json`](results/interruption.json) |
| **每个差别有多可靠**：[`scripts/evidence.py`](scripts/evidence.py) 对上面这些记录做检验，不发起任何调用 | [`results/evidence.json`](results/evidence.json) |
| **视频和音频片段**：从各会话的录音截取；每个会话的原始服务端事件和完整音频太大，没有发布 | [`media/`](media/) 里的 100 段 MP3；GitHub 网页不能直接播放 MP3，点开只有 “View raw”，要听请下载，或看各结果里的视频；[`media/videos.json`](media/videos.json) 和 [`media/clips.json`](media/clips.json) 写明每段的来源 |

[`docs/RESULTS_CN.md`](docs/RESULTS_CN.md) 列出每项测试的结论、测量方法、各阶段的运行时间和全部视频；[`docs/TESTING_CN.md`](docs/TESTING_CN.md) 说明每个脚本和离线测试做什么；[`NOTICE.md`](NOTICE.md) 和 [`images/SOURCES.json`](images/SOURCES.json) 说明图片的来源。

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

### 结果 3：沿用为 gpt-live-1 写的指令，gpt-live-1.1 只委派了 6 次中的 2 次；按推荐结构改写后 6 次全部委派

https://github.com/user-attachments/assets/1a1b17dc-3c5e-451b-81eb-5816bbb7ce0d

视频：来电者问订单 A1234 的状态，后面三段依次是：gpt-live-1 用一句话指令，委派了并说出结果；gpt-live-1.1 用同一句指令，说要去查，却没有委派；gpt-live-1.1 换成推荐结构，委派了并说出结果。

委派是什么：GPT-Live 的语音模型只负责听和说。来电者要查订单、算数、搜网页，也就是需要查资料、调工具或多想几步的时候，语音模型发出一个委派事件，把这件事交给后端，自己先对来电者说一句“我查一下”，等后端把结果送回来，再说给来电者听。后端可以是你自己的应用（客户端委派），也可以是同一个 Foundry 资源里的一个 Responses 模型部署（Responses 委派），本测试用的是 `gpt-5.4`。

委派不是新功能：gpt-live-1 就能 “delegate reasoning and tool use to a backend agent”（把推理和工具调用委派给后端）（[模型页](https://developers.openai.com/api/docs/models/gpt-live-1)）。OpenAI 为 gpt-live-1.1 列出的是可以 “describe in plain language when to delegate”（用自然语言写明何时委派给后端）（[更新日志，2026 年 11 月 19 日](https://developers.openai.com/api/docs/changelog)），本结果测的就是这一条。两个模型把活交给同一个接收方，比的是模型有没有委派、委派后有没有说出结果。

两种委派，每个模型每种指令各 3 次：

- **客户端委派**，`"delegation": {"type": "client"}`：来电者问订单 A1234 的状态；模型一旦委派，客户端等 1.5 秒后回传 “Order A1234 shipped today from the Chicago warehouse and will arrive on Friday.”
- **Responses 委派**，后端是 `gpt-5.4` 部署，两个模型用同一个部署和同样的后端指令：来电者问 “Please ask your backend: what is seventeen times twenty three?”

| 指令 | 模型 | 客户端委派：委派次数，说出结果次数 | Responses 委派：委派次数，说出 391 次数 |
|---|---|---|---|
| 为 gpt-live-1 写的一句话指令，查订单用 “Whenever the user asks about an order, delegate the task to your backend immediately …”，算乘法用类似的一句 | gpt-live-1 | 3/3，3/3 | 3/3，3/3 |
| 同上 | gpt-live-1.1 | 1/3，1/3 | 1/3，3/3 |
| OpenAI 提示词指南的[推荐结构](https://developers.openai.com/api/docs/guides/live-prompting#recommended-prompt-structure)，按每个场景填写 | gpt-live-1.1 | 3/3，3/3 | 3/3，3/3 |
| 同上 | gpt-live-1 | 3/3，3/3 | 3/3，3/3 |
| 同上，用指南给 gpt-live-1 的写法（把 “Delegate to the backend” 换成 `Generate <\|SpawnThinking\|>`） | gpt-live-1 | 3/3，3/3 | 3/3，3/3 |

用一句话指令时，gpt-live-1.1 有两种漏法。两次它说要去查订单（“I'll pull up order one two three four now. Just give me a quick sec while I check that.”），却没有发出委派，结果也就一直没来。两次它没问后端，直接说出了 391，其中一次还先说了 “Let me check that.”。本节开头的视频里就有一次“说了要查却没委派”。

指南给 gpt-live-1 的写法有个前提：放进一句话指令里，`<|SpawnThinking|>` 写法让 gpt-live-1 在 3 次客户端委派里一言不发；放进推荐结构里，6 次都正常。每个会话的指令和原话见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#结果-3委派)。

对你的影响：迁到 gpt-live-1.1 时，按推荐结构重写指令，切换前重新测一遍委派；在 gpt-live-1 上委派很稳的提示词，换到 gpt-live-1.1 未必还稳。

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

### 结果 6：电话里 gpt-live-1.1 开口晚半秒到一秒；3 通电话里它没有抢话

https://github.com/user-attachments/assets/23ccb002-e787-4941-adb9-099762a026a1

视频：同一个短问题，先听 gpt-live-1，再听 gpt-live-1.1。蓝色是来电者，绿色是模型；两条竖线之间就是等待回答的时间，1.41 秒和 1.93 秒。

https://github.com/user-attachments/assets/566033eb-6d52-4539-ac91-7a0b04253e8b

视频：来电者说完 “Okay, thanks.”，0.8 秒后接着问第二个问题。gpt-live-1 在来电者还在问的时候就开口了，gpt-live-1.1 等到问完才回答。

一通剧本化的英文电话，两个模型完全相同，每个模型打 3 通，声音用 `cedar`：先问一个短问题，再请模型讲一个两分钟的故事；模型讲故事时，来电者依次说 “Mm-hmm.”、对房间里的旁人说一句话、播放一段音量低 12 dB 的电视新闻、再打断模型；之后把收件地址分两段说，中间停 1.5 秒；最后说 “Okay, thanks.”，0.8 秒后接着问第二个问题。指令是 “You are a friendly voice assistant on a phone call. Keep answers short unless the user asks for a story; when asked for a story, tell it at the requested length.”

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

按中位数：短问题 gpt-live-1 1.39 秒作答，gpt-live-1.1 1.93 秒。每个模型只有 3 通，单凭这 3 通只是迹象（p = 0.1）。结果 7 的打断测试给了一个大得多的样本：那 300 通电话每一通都以同一句 “Please tell me a two minute story about a lighthouse keeper.” 开头，从这句话说完到模型开口，gpt-live-1 的中位数是 1.5 秒（150 通），gpt-live-1.1 是 2.3 秒（144 通）。把同一时刻的两通电话配成一对，144 对里有 143 对是 gpt-live-1.1 更晚，每一对相差的中位数是 0.9 秒（p < 0.001，可靠），三种指令、两个声音下都是这样（[逐组数字](docs/RESULTS_CN.md#电话里开口的时间)）。这个数不是事先设计的测量，是跑完之后从录音里读出来的。[结果 2](#结果-2gpt-live-11-发音更准听写答题和单句请求的开口速度没看出差别) 的单句请求里两个模型开口一样快（0.99 秒和 0.98 秒），那里的指令要求只答一句，问题也不同；电话里 gpt-live-1.1 为什么更晚，是指令还是问题造成的，这次没有分开测。被插话提问后，到模型再次开口分别是 1.57 秒和 3.69 秒；这一项每个模型只有 3 通，而且再次开口说的不一定是回答，[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒) 用每个模型 30 通电话单独重测，到开始回答的时间是 2.0 秒和 2.5 秒。附和声那一行也只有 3 通：结果 7 在指令只有一行时重测，一声 “Mm-hmm.” 之后停顿 1.2 秒以上的，gpt-live-1 是 10 通里 2 通，gpt-live-1.1 是 10 通里 9 通，容易被附和声打断的是 gpt-live-1.1。这 3 通里 gpt-live-1.1 每一通都等来电者说完，gpt-live-1 则在来电者已经开始问下一个问题时，还在回应 “Okay, thanks.”。每个模型只有 3 通，这只是迹象（p = 0.1）；而且[结果 2](#结果-2gpt-live-11-发音更准听写答题和单句请求的开口速度没看出差别) 的首都问题里，两个模型都在来电者说完之前就开口了（30 次里 28 次和 27 次）。对旁人说的话和电视声，两个模型都没有忽略，每次都有反应。第 1 通里，gpt-live-1.1 没有回应地址，直接回答了下一个问题。

https://github.com/user-attachments/assets/6e1ced9c-2ea6-407c-a786-2b06455cfb3e

视频：模型讲故事时，来电者对房间里的旁人说 “Hey Tom, did you feed the dog this morning?”，两个模型都当成在问自己。附和声、电视声、地址中间的停顿和整通电话的视频见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#结果-6通话)。

对你的影响：按 gpt-live-1.1 在电话里开口晚半秒到一秒来设计；如果你的用户爱问短问题，或者常在助手说话时插话提问，在自己的通话里量一量。它是不是更不容易抢话，这 3 通电话说明不了。两个模型都分不清来电者是在对旁人说话还是电视在响，这需要应用自己处理。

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

<img src="images/interruption-zh.png" width="900" alt="四格点图，每个点是一通有效电话。横轴是从打断开始到模型停下的秒数，从 0 到 5；最右一列是模型没有停下的电话。来电者说“Wait.”：gpt-live-1 中位数 2.4 秒，30 通中 30 通停下；gpt-live-1.1 中位数 2.4 秒，26 通中 26 通停下。来电者说“Stop.”：gpt-live-1 中位数 2.5 秒，30 通中 29 通停下；gpt-live-1.1 中位数 2.2 秒，28 通中 28 通停下。来电者问“Wait, how long is this story going to be?”：gpt-live-1 中位数 2.5 秒，30 通中 30 通停下；gpt-live-1.1 中位数 2.4 秒，28 通中 28 通停下。应用发送 session.instructions.append：gpt-live-1 中位数 2.1 秒，30 通中 30 通停下；gpt-live-1.1 中位数 1.9 秒，27 通中 24 通停下。">

图上要看的是：被打断后多久停下，两个模型没有差别。每一格里两种颜色的点都混在一起：八个中位数在 1.9 到 2.5 秒之间，同一格里两个模型最多相差 0.3 秒，都要再说两秒左右才停。有差别的是最右一列，空心三角是模型没有停下的电话：“Stop.”一格里 gpt-live-1 有 1 通；应用指令一格里 gpt-live-1.1 有 3 通。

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

**四种打断里有三种停得一样快；来电者说 “Stop.” 时 gpt-live-1.1 早约 0.3 秒。** 四种打断的中位数，gpt-live-1.1 都不高于 gpt-live-1，差得最多的是 “Stop.”：gpt-live-1 2.5 秒，gpt-live-1.1 2.2 秒。把同一时刻的两通电话配成一对来看，“Stop.” 的 27 对里，gpt-live-1.1 先停的有 16 对，gpt-live-1 先停的有 11 对（p = 0.046，大概率成立，刚过 0.05 这条线）。“Wait.”、插话提问和应用发指令三种没看出差别（p = 0.58、p = 0.76、p = 0.24）。一共检验了 20 项，碰巧出现一个刚过线的结果并不奇怪，所以能说的只是：来电者说 “Stop.” 时 gpt-live-1.1 大概率早约 0.3 秒；说不了它被打断后普遍停得更快。而且中位数只算停下了的电话，应用发停止指令时 gpt-live-1.1 有 3 通没有停，见下文。

**gpt-live-1.1 回答插话的问题更晚。** 从来电者问完到模型开始回答，gpt-live-1 的中位数是 2.0 秒，gpt-live-1.1 是 2.5 秒；配成对来看，28 对里 gpt-live-1 先回答的有 19 对（p = 0.011，大概率成立）。结果 6 的 3 通电话里两个模型相差两秒，这次每个模型 30 通，没有重现那么大的差距。

<img src="images/interruption-answer-zh.png" width="900" alt="点图，每个点是一通有效电话：插话提问之后，从来电者说完最后一个词到模型开始回答的秒数。gpt-live-1 中位数 2.0 秒，30 通中 30 通作答；gpt-live-1.1 中位数 2.5 秒，28 通中 28 通作答。">

图上要看的是：插话提问之后，gpt-live-1 回答得更快。它的点整体更靠左：30 次回答里有 15 次在 2 秒内开始，gpt-live-1.1 的 28 次里是 7 次；3 秒以后才开始回答的，gpt-live-1 有 0 次，gpt-live-1.1 有 6 次。

**指令怎么写，都没有让模型停得更早。** 下图把 “Wait.” 和 “Stop.” 合在一起，按三种指令分开看。

<img src="images/interruption-prompts-zh.png" width="900" alt="三格点图：“Wait.”和“Stop.”合在一起，按会话开始时的指令分成三格；横轴是从打断开始到模型停下的秒数。一行指令，没有打断策略：gpt-live-1 中位数 2.5 秒，20 通中 20 通停下；gpt-live-1.1 中位数 2.2 秒，18 通中 18 通停下。默认的 Interruption policy：gpt-live-1 中位数 2.5 秒，20 通中 20 通停下；gpt-live-1.1 中位数 2.4 秒，19 通中 19 通停下。“Immediate stop” Interruption policy：gpt-live-1 中位数 2.4 秒，20 通中 19 通停下；gpt-live-1.1 中位数 2.4 秒，17 通中 17 通停下。">

图上要看的是：这张图比的是三种指令写法，不是两个模型：哪一种写法都没有让模型停得更早。三格几乎一样，指令里写上 Interruption policy，甚至换成 OpenAI 指南里的“Immediate stop”写法，两个模型的中位数仍在 2.2 到 2.5 秒之间。换声音，gpt-live-1 几乎没有差别（`cedar` 2.4 秒，`marin` 2.5 秒）；gpt-live-1.1 用 `cedar` 时是 2.0 秒，用 `marin` 时是 2.5 秒。

https://github.com/user-attachments/assets/c610a9ee-79c9-4436-9453-8fd1e53e5135

视频：指令里写了 “Immediate stop” 的打断策略，来电者说 “Stop.”。两个模型都没有立刻停下，停下的时刻标在画面上；gpt-live-1.1 停下后说了一声 “Sure.”。

**应用发指令，模型停得稍早一点，但 gpt-live-1.1 有 3 通没有照办。** `session.instructions.append` 发出后，到模型停下的中位数 gpt-live-1 是 2.1 秒，gpt-live-1.1 是 1.9 秒。gpt-live-1 的 30 通里停下 30 通；gpt-live-1.1 的 27 通里停下 24 通，没停的 3 通都接着讲故事，而且都出在 “Immediate stop” 指令下（这种指令的 9 通里停下 6 通）。两个模型没停的通数差这么多，只是迹象（p = 0.1）。

https://github.com/user-attachments/assets/4b3d16a9-1562-4feb-acb1-0300722324f9

视频：应用发出停止指令后，gpt-live-1 停下，gpt-live-1.1 接着讲故事。这是 gpt-live-1.1 没有照办的电话之一。

**一声 “Mm-hmm.” 会不会打断 gpt-live-1.1，取决于指令。** 只有一行指令时，gpt-live-1.1 的 10 通里有 9 通出现 1.2 秒以上的停顿，3 通没有接着讲；gpt-live-1 的 10 通里 2 通有停顿，10 通接着讲。指令里写了 Backchannel policy 和 Interruption policy 两行之后，gpt-live-1.1 的 19 通里有 19 通接着讲，gpt-live-1 的 20 通里有 18 通。是两行里的哪一行起的作用，没有分开测。按停顿 1.2 秒以上来比，只有一行指令时的差别大概率成立（p = 0.0055），写了这两行之后没看出差别（gpt-live-1 20 通里 9 通，gpt-live-1.1 19 通里 7 通，p = 0.75）。

https://github.com/user-attachments/assets/f65e2049-0b43-41b5-8314-62e535d3abdc

视频：只有一行指令，来电者说 “Mm-hmm.”。gpt-live-1 接着讲；gpt-live-1.1 停顿了几次才往下讲。

**gpt-live-1.1 有 3 通在停下之后自己又开口。** “Wait.” 和 “Stop.” 之后停下的 54 通里有 3 通：两通接着讲故事，一通问 “Did you want me to stop completely?”。gpt-live-1 停下的 59 通里，这样的电话是 0 通（[逐通原话](docs/RESULTS_CN.md#停下之后又开口)）。这个差别只是迹象（p = 0.11）。

对你的影响：

- 不管用哪个模型，都要按“用户开口后，助手还会再说两秒多”来设计对话。从 gpt-live-1 换到 gpt-live-1.1，被打断后停下的时间基本不变。
- 需要助手立刻安静时，不能靠指令，也不能只靠 `session.instructions.append`。OpenAI 的指南讲护栏时给的办法是在客户端或媒体中继控制播放：“Temporarily mute or drop the output, discard locally queued audio”（暂时静音或丢弃输出，丢掉本地已排队的音频）（[Control playback when needed](https://developers.openai.com/api/docs/guides/voice-server-controls#control-playback-when-needed)）。照这个思路，一听到用户开口就由客户端停止播放，是我们的推断，这次没有测。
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

### 测试没有覆盖的内容

- 真实来电者、口音、噪声和回声：来电者是干净的合成语音。
- 同一段对话里切换语言时口音和音色是否一致：OpenAI 把它列为改进，我们测的是每个会话一种语言的发音。
- WebRTC、待机（standby）、SIP 和 Voice Agents：所有会话都是 WebSocket。
- 负载：每个用例同时最多两个会话；结果 6 每个模型 3 通电话，结果 7 每个模型 150 通。
- 打断的其他情形：结果 7 只有英语、两个声音（`cedar`、`marin`）和讲故事这一种场景。客户端听到用户开口就自己停止播放的做法，我们没有测。
- 自定义声音和 Decisions 委派的实际效果：两者都没有真正跑通（结果 1 和结果 4）。
- 其他区域、Data Zone 部署和预配吞吐量（provisioned throughput）。

## 官方说法与实测对照

2026 年 11 月 19 日 OpenAI 发布了 gpt-live-1.1。按 OpenAI 的说法，它比 gpt-live-1 “transcribes speech more accurately and maintains a more consistent accent and voice across languages”（转写更准，跨语言时口音和音色更一致），并且可以 “describe in plain language when the model should hand a task to your backend”（用自然语言写明何时把任务交给后端）（[模型页](https://developers.openai.com/api/docs/models/gpt-live-1.1)）。12 月 1 日 OpenAI 宣布弃用 gpt-live-1，2027 年 6 月 1 日在其自有平台下线（[弃用页](https://developers.openai.com/api/docs/deprecations)）。2026 年 12 月 10 日读到的 Microsoft Foundry 模型目录（Canada Central）里，gpt-live-1 版本 `2026-09-10` 是正式发布（GA），gpt-live-1.1 版本 `2026-11-19` 是预览版，都以 Global Standard 方式部署；我们读的四个 Microsoft Learn GPT-Live 页面（最近的一个更新于 2026 年 11 月 24 日）都只写 gpt-live-1。下表把每条官方说法和实测放在一起：

| 说法 | 来源 | 实测 | 测试中是否成立 |
|---|---|---|---|
| gpt-live-1.1 比 gpt-live-1 “transcribes speech more accurately”（转写更准） | [模型页](https://developers.openai.com/api/docs/models/gpt-live-1.1)、[更新日志 2026-11-19](https://developers.openai.com/api/docs/changelog) | 干净语音的识别字错率 0.5% 和 0.4%，gpt-live-1.1 更低 13 对，gpt-live-1 更低 11 对（[结果 2](#结果-2gpt-live-11-发音更准听写答题和单句请求的开口速度没看出差别)）；按语言算，gpt-live-1.1 更低的有 7 种，gpt-live-1 更低的 2 种（p = 0.18） | 用干净的合成语音只看到迹象，下不了结论 |
| 发音更准，“a more consistent accent and voice across languages”（跨语言时口音和音色更一致） | 同上 | 寄快递请求的发音字错率 2.3% 和 0.9%，gpt-live-1.1 更低 22 对，gpt-live-1 更低 11 对；“巴黎”被听成“阿里” 3 次中 2 次和 0 次（[结果 2](#结果-2gpt-live-11-发音更准听写答题和单句请求的开口速度没看出差别)）；两句话合计，10 种语言里有 10 种是 gpt-live-1.1 更低（p = 0.002） | 发音成立；口音一致性没有测 |
| 用自然语言写明何时委派 | [提示词指南](https://developers.openai.com/api/docs/guides/live-prompting#recommended-prompt-structure) | 推荐结构下 6 次全部委派；沿用为 gpt-live-1 写的一句话指令只有 2 次（[结果 3](#结果-3沿用为-gpt-live-1-写的指令gpt-live-11-只委派了-6-次中的-2-次按推荐结构改写后-6-次全部委派)） | 用推荐结构时成立 |
| gpt-live-1 应写 `Generate <\|SpawnThinking\|>`，而不是 “Delegate to the backend” | 同上 | 放进推荐结构 6 次全部正常；放进一句话指令，3 次客户端委派一言不发（[结果 3](#结果-3沿用为-gpt-live-1-写的指令gpt-live-11-只委派了-6-次中的-2-次按推荐结构改写后-6-次全部委派)） | 放进推荐结构时成立 |
| 语音会话按时长计费，两个模型都是每活跃分钟 0.05 美元 | [模型页](https://developers.openai.com/api/docs/models/gpt-live-1.1) | 按秒计费、没有最低时长（[结果 5](#结果-5两个模型都按秒计费没有最低时长)）；价格没有对照 Azure 账单 | 计费单位成立 |
| “Natural interruptions: Adapts when a user interrupts, instead of finishing a queued response.”（自然的打断：用户打断时会调整，不把排好的回答说完） | Microsoft Learn [What is GPT-Live?](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/gpt-live) | 来电者开口打断的有效电话里，gpt-live-1 的 90 通停下 89 通，gpt-live-1.1 的 82 通停下 82 通；从来电者开口到模型停下，中位数 2.2 到 2.5 秒（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 会停，但不是立刻停 |
| 指令 “do not provide precise control over when it stops speaking”（不能精确控制模型何时停下），模型 “may keep speaking briefly after an interruption”（被打断后可能还会再说一小会儿） | [提示词指南](https://developers.openai.com/api/docs/guides/live-prompting#interruptions) | 三种指令下，“Wait.” 和 “Stop.” 之后到停下的中位数都在 2.2 到 2.5 秒之间，指南的 “Immediate stop” 写法也一样（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | 成立 |
| `session.instructions.append` “can interrupt speech in progress”（能打断正在说的话） | [server controls 指南](https://developers.openai.com/api/docs/guides/voice-server-controls#redirect-the-conversation) | 指令发出后，gpt-live-1 的 30 通停下 30 通，中位数 2.1 秒；gpt-live-1.1 的 27 通停下 24 通，中位数 1.9 秒（[结果 7](#结果-7被打断后两个模型都要再说约-2-到-25-秒才停gpt-live-11-回答插话的问题晚约半秒)） | gpt-live-1 成立；gpt-live-1.1 的 27 通里有 3 通不成立 |
| gpt-live-1 已弃用，2027 年 6 月 1 日下线，替代模型 gpt-live-1.1 | [弃用页](https://developers.openai.com/api/docs/deprecations) | 指 OpenAI 自有平台；2026 年 12 月 10 日 Foundry 目录里 gpt-live-1 是正式发布，推理停止日期为 2027 年 9 月 10 日 | 未测 |

## 操作步骤

按以下步骤可在你自己的订阅里跑同样的测试。它们会创建一个资源组，里面有一个 Foundry 资源和三个部署，最后一步删除这个资源组。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约耗时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取代码，运行离线测试 | `python -m unittest discover -s tests` | 1 分钟 |
| 2 | 你的电脑 | 登录、设置变量、读取配额 | `python scripts/foundry.py preflight` | 1 分钟 |
| 3 | Azure | 创建资源组、Foundry 资源和部署 | `python scripts/foundry.py up` | 2 分钟 |
| 4 | Azure | 给每个模型问一个问题 | `python scripts/ab_run.py canary` | 1 分钟 |
| 5 | Azure | 运行各阶段和打断测试 | `python scripts/ab_run.py <阶段>`、`python scripts/interruption.py` | 各阶段 `--reps 3` 时 34 分钟，打断测试 `--reps 5` 时 58 分钟 |
| 6 | 你的电脑 | 把运行结果算成数字 | `python scripts/ab_run.py summary`、`python scripts/interruption_words.py`、`python scripts/interruption_analyze.py` | 3 分钟 |
| 7 | Azure | 删除这些步骤创建的资源 | `python scripts/foundry.py down` | 未测 |

前提条件：

- **区域和配额。** 一个同时以 Global Standard 提供两个模型版本的区域（2026 年 12 月 10 日为 Canada Central），配额为：`gpt-live-1` 和 `gpt-live-1.1` 各 1 个并发会话，`gpt-5.4` 20（千 token/分钟）。
- **角色。** 创建资源组的权限。如果你在新资源上没有可调用它的角色（Foundry User、Azure AI User 或 Cognitive Services User），还要有分配角色的权限（Owner、User Access Administrator 或 Role Based Access Control Administrator）。
- **第二个 Speech 资源。** 要得到发音字错率和插话提问之后的回答时间，需要再准备一个做快速转写的 Speech 或 Foundry 资源，你在上面要有能调用 Speech 的角色（例如 Cognitive Services User）。12 月 10 日的运行和演练里，新建的 GPT-Live 资源都只转写成功了一部分回答。
- **工具。** Python 3.11 或更新版本，以及 Azure CLI。测试环境为 Windows 11 上的 Python 3.13.17、Azure CLI 2.91.0、aiohttp 3.14.3、requests 2.34.2。脚本只用你的 Microsoft Entra 登录调用 Azure，不读取任何密钥。
- **演练过的范围。** 2026 年 12 月 10 日，用这些脚本在新建的资源组里以 `--reps 1` 跑了第 2 到第 6 步，没有跑一句话委派阶段；第 7 步没有运行。本页的数字来自同一天 `--reps 3` 的那次运行（当时脚本还没有搬进本仓库），以及 12 月 10 日至 11 日在演练新建的资源上做的打断测试。演练看到了什么、搬迁改了什么，见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#按步骤演练)。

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
Ran 30 tests in <n>s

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

打断测试（结果 7）是单独的脚本，用同样的变量：

```powershell
python scripts/interruption.py --reps 5
```

它每通电话输出一行，把每通电话的事件和双方音频写到 `$env:GPTLIVE_OUT` 的 `interruption` 目录下。默认是 2 个声音 × 3 种指令 × 5 种打断 × 5 次，两个模型共 300 个会话；`--voices`、`--prompts`、`--probes` 可以只跑其中一部分。中途停下后再运行同一条命令，已经完成的电话会跳过。测试的是时间，运行期间不要在这台电脑上跑其他重任务。

### 6. 把运行结果算成数字

```powershell
python scripts/ab_run.py summary
python scripts/analyze_languages.py
python scripts/report_figures.py
python scripts/interruption_words.py
python scripts/interruption_analyze.py
python scripts/evidence.py
```

前三个在记录旁边写出 `summary.json`、`languages_table.json` 和 `report_figures.json`；`report_figures.py` 以 `REPORT_FIGURES=PASS <n> sessions, <seconds> billed seconds` 结束；有阶段没跑时，后面再接 `; no record of: <阶段>`，该阶段的数字不输出。如果你写了 `duplex_judgement.json`（结果 6 里三件靠读模型原话判断的事），`report_figures.py` 会读它；没有这个文件，这三项计数就不输出。`interruption_words.py` 把每通插话提问电话里模型的声音交给 Azure Speech 快速转写，把每个词的时间写在那通电话的目录里，最后一行是 `INTERRUPTION_WORDS=PASS <n> of <n> question calls have words.json; transcribed now <n>, failed <n>`；有电话没转写成功时这一行以 `INTERRUPTION_WORDS=PARTIAL` 开头，退出码为 1，再运行一次只重试没成功的。它先用 `GPTLIVE_STT_ACCOUNTS` 里的资源，再用 Foundry 资源本身。`interruption_analyze.py` 读打断测试每通电话的录音和这些词的时间，写出 `interruption.json`，先按打断方式和模型各输出一行，最后一行是 `INTERRUPTION_ANALYZE=PASS <n> calls, <n> valid, invalid {...}, billed seconds {...}`。跳过 `interruption_words.py` 时它照常运行，只是找不到回答从哪里开始，“提问之后多久回答”这几项没有数字。`evidence.py` 最后运行：它读上面这些文件，对两个模型的每一项差别做检验，写出 `evidence.json`，每项输出一行，最后一行是 `EVIDENCE=PASS {...}`；没有记录的阶段跳过。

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
