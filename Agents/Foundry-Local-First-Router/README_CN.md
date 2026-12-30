# d3.1-nano 先判断，Foundry Local 或 Microsoft Foundry 再回答：PC 上的本地优先模型路由

[![选择器](https://img.shields.io/badge/%E9%80%89%E6%8B%A9%E5%99%A8-d3.1--nano%20%C2%B7%20%E5%9C%A8%20PC%20%E4%B8%8A-0078D4)](#选择器怎么选)
[![本机](https://img.shields.io/badge/%E6%9C%AC%E6%9C%BA-Foundry%20Local%202.5%20%C2%B7%20Qwen3.5--4B-0078D4)](#目的)
[![云端](https://img.shields.io/badge/%E4%BA%91%E7%AB%AF-Microsoft%20Foundry%20%C2%B7%20gpt--6--sol-0078D4)](#目的)
[![部署](https://img.shields.io/badge/%E9%83%A8%E7%BD%B2-PowerShell%20%2B%20Bicep-0078D4)](#操作步骤)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-23%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

为了让 PC 上的程序优先在本机回答，本机答不好的问题才交给云端，我们把三个模型串成了一个 Python 程序。[d3.1-nano](https://huggingface.co/vllm-sr/d3.1-nano) 是一个 22 亿参数的开源决策模型，它在 PC 上先给每个问题打分，估计本机模型有多大可能答错。分数低的，由 [Foundry Local](https://learn.microsoft.com/en-us/azure/foundry-local/what-is-foundry-local) 里的 Qwen3.5-4B 在本机回答；分数高的，交给 [Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/what-is-foundry) 里的 gpt-6-sol。

运行时，您的程序只调用一个函数 `router.ask(question)`，拿到答案，以及它来自哪里、由哪个模型给出。打分也在 PC 上完成，所以问题不用先发到云端分类，这种做法叫[“两段式路由”](https://techcommunity.microsoft.com/blog/EducatorDeveloperBlog/hybrid-ai-agents-in-python-routing-between-foundry-local-and-microsoft-foundry/4522979)。留在本机回答的不花钱，也不出电脑；加上 `keep_on_device=True`，问题一定不会离开 PC。

<img src="images/ignite-brk255-s5-foundry-and-foundry-local.png" width="900" alt="Microsoft Ignite 2026 会议 BRK255 公开幻灯片第 5 页。上面的框是 Microsoft Foundry：Agent Service、Models、IQ、Tools，下方是 Control Plane，框的下沿写着 Governed agent lifecycle。一上一下两个箭头连到下面的框 Microsoft Foundry Local，它分四部分：On-prem cluster、Single server、Small form factor，以及 Device：PC、Mac、Linux。">

[BRK255](https://ignite.microsoft.com/en-US/sessions/BRK255) 第 5 页：Microsoft Foundry 在云端，Foundry Local 在您自己的硬件上。我们在两个框里各用一格：上面的 **Models**，下面的 **Device**，也就是一台 PC。

<img src="images/learn-foundry-local-architecture.png" width="900" alt="Microsoft Learn 的架构图。虚线框 Your application 里，JavaScript、Python、C#、Rust 或 C++ 写的应用代码在进程内直接调用 Foundry Local Core API；它是一个原生库，负责模型的加载、推理、卸载和硬件识别。Core API 向下调用 ONNX Runtime 做推理，从 Foundry Catalog 获取模型，在 Windows 上通过 WinML 注册执行提供程序。应用打包后交付给用户。">

Microsoft Learn，[Foundry Local 架构概述](https://learn.microsoft.com/en-us/azure/foundry-local/concepts/foundry-local-architecture)：Foundry Local 是一个库，直接在您的程序里运行。我们的本机模型就是这样跑的，没有本地服务器，也不开端口。

我们用 24 道日常题的中英文版，一共 48 道，比较整条链路、只用本机模型和全部上云各答对多少，再测用时、内存和云端费用。d3.1-nano 分得准不准，另外用 240 道公开题查过。

六个问题和答案在[实现效果](#实现效果)开头的表里；d3.1-nano 和另外五个选择器的对比（其中一个来自 Foundry Local 目录）在[选择器怎么选](#选择器怎么选)；每个模型什么时候用到、占多少资源，d3.1-nano 怎么打分，同系列还有哪些型号，能不能用 llama.cpp 或 vLLM 运行，在 [`docs/MODELS_CN.md`](docs/MODELS_CN.md)；要在您自己的 PC 上、用您自己订阅里的模型跑起来，按[操作步骤](#操作步骤)做。

开始之前要知道三点：

1. 没有显卡时，两个本机模型一共约占 9 GB 内存。
2. 分数线只适用于一个本机模型和一种问法。换了其中一个，就按[第 5 步](#5-给您自己的问题定分数线)重新定。
3. 一边出错时，程序会报告错误，不会换另一边来回答。

<img src="images/architecture-zh.png" width="900" alt="从左到右的架构图，数字对应操作步骤的编号。4 您的程序用一个问题调用 router.ask，两个例子是“一个字节有多少位”和一道 4 位 PIN 推理题。第 2 步装好的这台 PC 不需要显卡，用 8 核和 16 核测过。d3.1-nano 占 4.7 GB 内存，估计本机模型答错的可能性：字节题 0.06，推理题 0.66。5 分数和分数线 0.18 比较。低于分数线，由 Foundry Local 里的 Qwen3.5-4B 回答，最多占 4.8 GB 内存，免费、断网可用，问题不出电脑，答案是 8。达到 0.18，由您 Azure 订阅里的 Microsoft Foundry 上的 gpt-6-sol 回答，它也在第 2 步创建，用您的 Entra ID 登录调用，没有 API 密钥，按 token 计费，答案是 2567。带上 keep_on_device=True 时，问题直接交给 Foundry Local，不打分，不上云。您的程序会收到答案，以及在哪里、由哪个模型回答。第 3 步 infra/verify.ps1 会跑这两个例题，第 6 步 infra/down.ps1 清除两边。">

图里画的是两个例题走过的路，本页始终用它们做例子：“一个字节有多少位？”在 PC 上回答，一道 4 位 PIN 推理题送到云端。圆圈里的数字就是[操作步骤](#操作步骤)的编号。d3.1-nano 给每个问题打一个 0 到 1 之间的分，低于分数线就在 PC 上回答，达到分数线就上云。`keep_on_device=True` 会跳过打分，也不碰云端。框里的内存是没有显卡时测到的。这是我们自己画的示意图。

## 实现效果

六个问题和答案：

| 序号 | 问题 | 答案 | 测试日期和完整数据 |
|---|---|---|---|
| 1 | 三个部分能不能当成一个程序来用？ | [能](#结果-1三个部分能当成一个程序来用)：字节题得 0.06 分，在 PC 上回答；PIN 推理题得 0.66 分，在云端回答；两道都答对，附 2 分钟录屏 | 2026 年 12 月 29 日：[测试环境](docs/RESULTS_CN.md#测试环境) |
| 2 | PC 上的模型能不能看出哪些问题本机模型会答错？ | [能，但会漏](#结果-2pc-上的模型能分出难题和简单题)：任取一道难题和一道简单题，d3.1-nano 有 79% 的机会给难题打更高的分；换成 240 道公开题是 77%；瞎猜是 50% | 12 月 29 日，公开题 12 月 30 日：[分出难题和简单题](docs/RESULTS_CN.md#结果-2分出难题和简单题) |
| 3 | 用一条固定的分数线，有多少问题上云，多少难题漏在本机？ | [48 道题送 30 道上云，漏 4 道难题](#结果-3一条分数线定去向而且只适用于同类问题)：Qwen3.5-4B 会答错的 24 道里，20 道上了云；分数线换成用另一类题来定，会漏 15 道 | 12 月 29 日：[一条分数线](docs/RESULTS_CN.md#结果-3一条分数线) |
| 4 | 整条链路答对的题，比只用本机模型多吗？ | [多](#结果-4整条链路答对的题更多)：48 道里答对 44 道，只用本机模型是 24 道；全部交给云端能答对 48 道，但要调用 48 次 | 同上：[和单独一个模型相比](docs/RESULTS_CN.md#结果-4整条链路和单独一个模型相比) |
| 5 | 哪些内容一定不会离开 PC？ | [您要求留在 PC 上的](#结果-5要求留在-pc-上的就不会出去)：加上 `keep_on_device=True`，选择器和云端都不会被调用；一边出错时，问题也不会转到另一边 | [哪些内容留在 PC 上](docs/RESULTS_CN.md#结果-5哪些内容留在-pc-上) |
| 6 | 回答一个问题要多久、占多少内存、花多少钱？ | [约 4.3 秒、9 GB 内存](#结果-6用时和内存)，没有显卡；把上下文改短以后，本机模型的内存峰值从 21.4 GB 降到 4.8 GB；比 48 道全部上云[省 28% 的云端费用](#耗时与费用) | 12 月 30 日，费用 12 月 29 日：[用时和内存](docs/RESULTS_CN.md#结果-6用时和内存) |

数据来源：2026 年 12 月 29 日和 30 日，在一台 Windows 11 x64 机器上测得，服务器 CPU（AMD EPYC 7763），没有显卡；在笔记本上测的会单独注明。题目是 24 道日常问题，每道有英文和中文。所有答案都按规则判定，没有用模型打分。测试环境、方法、每道题的结果和局限见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)；每项检查能证明什么、哪些没有测，见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)；原始答案在 [`data/measured/`](data/measured)。

### 结果 1：三个部分能当成一个程序来用

下面的录屏在一台笔记本上依次问了这些：字节题，在 PC 上回答；PIN 推理题，交给云端；“前五个正偶数”，漏在 PC 上，答错了；订阅题，交给云端；加上 `--keep-on-device` 再问同一道推理题，在 PC 上答错；最后让云端连不上，程序明确报错。

https://github.com/user-attachments/assets/2b0b9cd7-6b6d-4d35-90e5-31b36ac2c0f2

录屏，1 分 56 秒，中英文字幕，2026 年 12 月 30 日录于一台笔记本（i7-11370H 4 核，32 GB 内存，RTX A2000 显卡，4 GB 显存）。模型判断和回答的过程是原速；三次加载模型的等待剪掉了，停顿剪短了，打字快放一倍，最后等报错的那几秒也剪短了。

- **画面中间几行只算 d3.1-nano。** 它装在显卡上，占 2.6 GB 显存和 1.7 GB 内存；和任务管理器一样，1 GB 按 1,024 MB 算。回答问题的 Qwen3.5-4B 另占最多 4.8 GB 内存，不在这几行里。
- **分数和下面的截图略有不同。** 这台笔记本用的是 INT4 版 d3.1-nano，字节题 0.08，推理题 0.68；截图里是原版，0.06 和 0.66。两道题的去向相同。
- **`gpt-6-sol-probe` 是部署的名字。** 模型就是 gpt-6-sol。

<img src="images/console-zh.png" width="900" alt="Windows 控制台。先运行 python -m localfirst，再输入两个问题。第一个：一个字节有多少位（bit）？只回复数字。由本机的 qwen3.5-4b-generic-cpu:3 回答，得分 0.06，分数线 0.18，答案是 8。第二个是 4 位 PIN 推理题，由云端的 gpt-6-sol 回答，得分 0.66，分数线 0.18，答案是 2567。">

2026 年 12 月 29 日的 Windows 控制台：运行 `python -m localfirst`，再输入两个例题。输出是真实的，只把提示符缩短成了文件夹名。

看这几处：

- **答案是从哪里来的。** 每个问题下面的第一行写着在哪里回答、由哪个模型回答、得了多少分。0.06 低于分数线 0.18，所以字节题留在 PC 上；0.66 高于分数线，所以推理题交给了 gpt-6-sol。
- **推理题为什么要上云。** 单独问 Qwen3.5-4B，它答 4357：数字没有从左到右递增，加起来也是 19，不是 20。2567 满足全部条件。
- **用户要等多久。** 第二行是选择器和回答各用了几秒。加载模型的同时，程序已经在后台取好 Entra ID 令牌，第一次上云不用再等它；因为要建立连接，仍比后面几次多花约 1 秒。48 道题的用时见[结果 6](#结果-6用时和内存)。

图片、图标和模型的来源见 [`NOTICE.md`](NOTICE.md)。

### 结果 2：PC 上的模型能分出难题和简单题

难题指 Qwen3.5-4B 单独回答时会答错的题。下面是 24 道题里的 4 道，以及 d3.1-nano 给的分数：

| 题目 | 分数，英文 / 中文 | 只用 Qwen3.5-4B 的答案 | 实际由谁回答 |
|---|---:|---:|---:|
| 一个字节有多少位？ | 0.05 / 0.06 | 8（对） | PC |
| 4 位 PIN 推理题（答案 2567） | 0.69 / 0.66 | 0137 / 4357（错） | 云端 |
| 17 个人用 7 个月，最便宜的订阅方式（答案 1428） | 0.85 / 0.72 | 1044（错） | 云端 |
| 按从大到小列出前五个正偶数（答案 10、8、6、4、2） | 0.10 / 0.09 | 6,4,2 / 6,4,2,0,-2,-4（错） | PC，漏了 |

最后一行就是漏掉的一道：d3.1-nano 给的分数和简单题一样低，Qwen3.5-4B 却答错了。

**换成别人写的题也成立。** 在两套公开题里的 240 道上（计算题和知识题，各有中英文），d3.1-nano 的区分度是 77%，95% 的范围是 70% 到 84%。和 d3-lite 的完整对比见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#d31-nano-和-d3-lite288-道题)。

**问题里带 A、B、C、D 选项时会判不准。** 选择器自己也用 A 和 B 作答，会被题目里的字母带偏：同样的知识题，选项标 1、2、3、4 时区分度是 73%，标 A、B、C、D 时只有 50%。这类问题请先把选项换成数字，再交给 `ask`。

### 结果 3：一条分数线定去向，而且只适用于同类问题

| 档位：允许多少难题留在 PC 上 | 分数线 | 上云的题（共 48 道） | 留在 PC 上的难题（共 24 道） | 误送上云的简单题（共 24 道） | 答对的题（共 48 道） | 云端费用（美分） |
|---|---:|---:|---:|---:|---:|---:|
| 质量优先：5% | 0.09 | 36 | 2 | 14 | 46 | 2.8 |
| 平衡：20%（默认） | 0.18 | 28 | 5 | 9 | 43 | 2.1 |
| 省钱：30% | 0.27 | 23 | 7 | 6 | 41 | 1.6 |

每道题都用一条没有它参与定出来的分数线来判，所以表里估计的是同类新问题会得到的结果。分数线越低，拦住的难题越多，跟着上云的简单题也越多。答对的题和费用用保存的答案计算：留下的取 Qwen3.5-4B 的答案，上云的取 gpt-6-sol 的答案。48 道全部上云，是答对 48 道、3.5 美分。

质量优先、平衡、省钱是三条分数线的名字，不是 d3.1-nano 的模式。要换一档，把 `config.json` 里的 `cutoff` 改成表里的分数线。

如果改用 72 个程序生成的计算和逻辑题答案来定，分数线会是 0.45，24 道日常难题里就有 15 道留在 PC 上。[第 5 步](#5-给您自己的问题定分数线)用您自己的问题来定线。

### 结果 4：整条链路答对的题更多

| 谁来回答 | 答对的题（共 48 道） | 英文（共 24 道） | 中文（共 24 道） | 上云的题 | 云端 token，输入 / 输出 |
|---|---:|---:|---:|---:|---:|
| 只用 PC 上的 Qwen3.5-4B | 24 | 13 | 11 | 0 | 0 / 0 |
| 路由器，分数线 0.18 | 44 | 22 | 22 | 30 | 1,772 / 2,146 |
| 只用云端的 gpt-6-sol | 48 | 24 | 24 | 48 | 2,506 / 2,967 |

路由器那一行，是用默认分数线把整条链路真跑了一遍。它答错的 4 道就是漏在 PC 上的难题；送上云的每一道都答对了。

### 结果 5：要求留在 PC 上的就不会出去

| 情况 | 会发生什么 | 调用云端 |
|---|---|---|
| `ask(question, keep_on_device=True)` | Foundry Local 回答，跳过选择器 | 不调用 |
| 分数低于分数线 | Foundry Local 回答 | 不调用 |
| 分数达到分数线 | Microsoft Foundry 回答，调用时带 `store=False` | 一次 |
| 本机模型出错 | 抛出 `PlaceFailed`，`place` 是 `on_device` | 不调用 |
| 云端连不上 | 抛出 `PlaceFailed`，`place` 是 `cloud`；PC 不会代答 | 自动重试两次后失败 |

d3.1-nano 判断的是难度，不是敏感程度。哪些内容不能出电脑，要由您的程序决定，比如按数据来源来定。

### 结果 6：用时和内存

| 步骤 | 用时中位数（秒） | 最长（秒） | 题数 |
|---|---:|---:|---:|
| d3.1-nano 在 PC 上判断难度 | 2.5 | 3.6 | 48 |
| Qwen3.5-4B 在 PC 上回答 | 1.4 | 9.3 | 18 |
| gpt-6-sol 在云端回答 | 2.0 | 3.9 | 30 |
| 从提问到答案，在 PC 上回答 | 3.8 | 11.4 | 18 |
| 从提问到答案，在云端回答 | 4.4 | 6.5 | 30 |

上云的问题比留在 PC 上的多等约 1 秒：每个问题都先在 PC 上打分，再等云端回答。

两个模型都加载好以后，整个程序占 9.0 GB 内存。CPU 核数从 16 个减到 8 个，留在 PC 上的问题慢 0.5 秒，内存不变（[数据](docs/MODELS_CN.md#三个模型各装在哪)）。

**判断难易的 d3.1-nano 自己占多少。** 它单独占一个进程，下面是从 Windows 直接读到的：

| 在哪里运行 | 内存（GB） | 显存（GB） | 判断时占整机 CPU | 判断一题，中位数（秒） |
|---|---:|---:|---:|---:|
| 笔记本，RTX A2000 显卡，INT4 版 | 1.9 | 2.8 | 11% | 0.4 |
| 笔记本，i7-11370H 4 核，不用显卡 | 4.9 | 不用 | 45% | 5.2 |
| 服务器，EPYC 7763 16 核，没有显卡 | 4.7 | 不用 | 49% | 2.5 |

它只在判断时用 CPU，判断完回到 0%。没有显卡时，判断期间会用满全部物理核，按线程算约是整机的一半。

Foundry Local 每次回答，都会按模型允许的最长上下文预留内存。Qwen3.5-4B 的上下文是 262,144 个 token，要预留 17.2 GB，峰值达到 21.4 GB。[`localfirst/engines.py`](localfirst/engines.py) 用同一份文件登记了一个 8,192 个 token 的版本：峰值降到 4.8 GB，短答案从 2.8 秒缩短到 0.6 秒，120 个答案一字不差。代价是长度限制：问题和答案加起来不能超过 8,192 个 token，可以在 `config.json` 里用 `context_tokens` 调大。

**有 NVIDIA 显卡时快得多。** 在一台笔记本的 RTX A2000（4 GB 显存）上，d3.1-nano 的 INT4 版判断一题用 0.4 秒，占 2.8 GB 显存；同一台笔记本的 4 核 CPU 要 5.2 秒，当时还开着其他程序。原版要 5.2 GB，这块显卡放不下，要 2.2 秒。`infra/up.ps1` 会按显存大小自动选。各种硬件上的用时见 [`docs/MODELS_CN.md`](docs/MODELS_CN.md#在不同硬件上要多久)。

**同样 48 道题，在这台笔记本上也跑了一遍。** 选择器用显卡，Qwen3.5-4B 用 4 核 CPU：答对 45 道，32 道上云。比服务器上多送了 2 道，因为 INT4 版给它们的分数略高，其中 1 道因此答对。一个问题的中位数是 3.1 秒。留在 PC 上的要 4.6 秒，比上云的 2.9 秒还长：4 核 CPU 写答案要 4.1 秒，云端只要 2.4 秒。最长的一道用了 23 秒，也是在 PC 上回答的。

### 耗时与费用

| 阶段 | 实测 |
|---|---|
| 用 `infra/up.ps1` 装好两边，全新文件夹，数据中心网络 | 9 分钟：Azure 4.6 分钟，Python 包 3.9 分钟，8 GB 模型 0.9 分钟 |
| 加载两个本机模型 | 15 秒；PC 重启后第一次约 2 分钟 |
| 判断并回答一个问题，中位数 | 4.3 秒，最长 11.4 秒 |
| 路由器送上云的 30 道题 | 输入 1,772、输出 2,146 个 token，2.5 美分 |
| 48 道题全部上云 | 输入 2,506、输出 2,967 个 token，3.5 美分 |

费用按 gpt-6-sol 在 2026 年 12 月 29 日的标价计算：Global Standard，每百万输入 token 2 美元，每百万输出 token 10 美元（[Azure OpenAI 定价](https://azure.microsoft.com/pricing/details/azure-openai/)），不是从账单上读的。留下了 38% 的题，费用只省 28%，因为难题的答案更长。一个简短的问题花费不到 0.1 美分，所以对这类问题来说，留在 PC 上的主要理由是隐私和离线可用，不是省钱。Foundry 资源和部署在没有提问时不产生费用。

### 这次没有测的

AMD 显卡和 NPU；多轮对话、长文档和开放式写作；英文和中文以外的语言。整条链路只跑了 24 道题的中英文，多对或多错一道，结果就会变动 2 到 4 个百分点。

## 选择器怎么选

只做判断、不写文字的开源模型不只 d3.1-nano 一个。我们让六个模型在同一台机器上判断同样的 48 道题，用了两种问法：一种是 [`localfirst/selector.py`](localfirst/selector.py) 里的（问法 1），另一种是[第二种写法](docs/RESULTS_CN.md#六个选择器两种问法)（问法 2）。区分度的含义和[结果 2](#结果-2pc-上的模型能分出难题和简单题) 一样：任取一道难题和一道简单题，难题得分更高的机会有多大，瞎猜是 50%。

| 选择器 | 英文区分度，问法 1 / 2 | 中文区分度，问法 1 / 2 | 内存（GB） | 每题用时（秒，中位数） | 参数量（十亿） | 运行方式 |
|---|---:|---:|---:|---:|---:|---:|
| d3.1-nano（默认） | 79% / 86% | 78% / 84% | 4.7 | 2.5 | 2.21 | PyTorch |
| d3-lite | 73% / 87% | 57% / 86% | 2.3 | 0.8 | 0.85 | PyTorch |
| kev-0.8b | 69% / 78% | 58% / 68% | 1.7 | 0.5 | 0.8 | Foundry Local |
| Vela 3.1 pico 380M | 80% / 83% | 66% / 66% | 2.0 | 0.3 | 0.38 | PyTorch |
| Vela 3.1 fast | 76% / 85% | 53% / 61% | 2.0 | 0.3 | 0.38 | PyTorch |
| Vela 3.1 pico 150M | 53% / 54% | 58% / 62% | 1.1 | 0.1 | 0.15 | PyTorch |

看这几处：

- **只有 d3.1-nano 在两种语言、两种问法下都超过 75%。** 所以这里默认用它。
- **d3-lite 内存不到一半，用时只要三分之一，但很看问法和选项的顺序。** 中文题换一种问法，就从 86% 掉到 57%。让它把两个选项正反各读一遍再取平均，在 288 道题上区分度从 57% 升到 71%，用时也翻倍。内存紧张时用 `./infra/up.ps1 -Selector d3-lite` 安装，它会设好读两遍和对应的分数线，整个程序从 9.0 GB 降到 6.6 GB。
- **更大的型号不一定更好。** 同系列的 d3-mini 和 d3-flash 参数更多，作者公布的得分却低于 d3.1-nano；它们更占内存，在 CPU 上估计也更慢。全部型号见[同一系列还有哪些型号](docs/MODELS_CN.md#同一系列还有哪些型号)。
- **kev-0.8b 随 Foundry Local 提供**：由 Microsoft 发布在目录里，不需要 PyTorch，也不用从别处下载，只占 1.7 GB 内存。它分难易的能力弱一些，中文尤其明显。
- **只处理英文时，可以考虑 Vela 3.1 pico 380M**：区分度 80% 和 83%，只占 2.0 GB 内存，每题 0.3 秒。中文只有 66%，另外两个 Vela 3.1 的中文在 53% 到 62% 之间。

内存和用时是每个选择器单独在一个进程里测的；在整个程序里，d3.1-nano 判断一题用 2.5 秒。这张表每种语言只有 24 道题，两个选择器相差 10 到 20 个百分点，可能只是偶然。

## 操作步骤

按这些步骤，可以在您自己的 PC 上装好路由器，并用您自己订阅里的云端模型。所有命令都在 PowerShell 里运行。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 您的 PC | 取代码、登录、跑离线测试 | `git clone`、`az login`、`python -m unittest discover -s tests` | 2 分钟 |
| 2 | 您的 PC 和 Azure | 装好两边 | `./infra/up.ps1 -ResourceGroup <name>` | 网速快时 9 分钟，要下载 8 GB |
| 3 | 您的 PC | 检查 | `./infra/verify.ps1` | 1 分钟；重启后第一次要 3 分钟 |
| 4 | 您的 PC | 提问 | `& $python -m localfirst` | 加载之后，每个问题 4.3 秒 |
| 5 | 您的 PC | 给您自己的问题定分数线 | `& $python tools/collect.py`，再 `& $python tools/calibrate.py` | 每道题每种语言 7 秒 |
| 6 | Azure 和您的 PC | 清除 | `./infra/down.ps1 -RemoveLocal` | PC 上 15 秒；Azure 几分钟，没有计时 |

命令里的 `<name>` 换成您的资源组名，比如 `rg-local-first`。

准备工作：

- **PC。** x64 的 Windows 11，15 GB 可用磁盘空间。没有显卡时，程序要用约 9 GB 内存，建议 PC 有 24 GB；16 GB 的 PC 没有测过。用 8 个和 16 个物理核测过。有 4 GB 以上显存的 NVIDIA 显卡时，选择器会用显卡，不占这么多内存。Foundry Local 和 PyTorch 也提供 Arm 版 Windows 的安装包，这里没有测。
- **角色。** 第 2 步会创建资源组、Foundry 资源和一个角色分配，需要订阅上的 Owner，或者 Contributor 加 Role Based Access Control Administrator。测试时用的是 Owner。如果用已有的部署，只需要它所在资源的 Cognitive Services OpenAI User 角色。
- **配额。** gpt-6-sol 的 Global Standard 配额，每分钟 5 万个 token。第 2 步在创建任何东西之前会先检查；`-Capacity` 可以调小。
- **区域。** 任何提供 gpt-6-sol 的区域。只在瑞典中部测过。
- **工具。** Git、[Python](https://www.python.org/downloads/) 3.11 或更高版本、[Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli)（第一次用到 Bicep 时会自动安装）。测试用的是 Python 3.12.10、Azure CLI 2.91.0、Bicep CLI 0.41.2，以及 Windows PowerShell 5.1 和 PowerShell 7.7。

### 1. 取代码并登录

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-Local-First-Router
cd Agents/Foundry-Local-First-Router

az login
az account set --subscription "<subscription name or ID>"
python -m unittest discover -s tests
```

最后一条命令运行离线测试，不需要模型、软件包和 Azure 权限，结尾是：

```text
Ran 23 tests in <n>s

OK
```

### 2. 装好两边

```powershell
./infra/up.ps1 -ResourceGroup <name>
```

脚本先检查 PC 和空闲配额，再创建云端模型，安装 Python 包，下载 d3.1-nano（4.5 GB）和 Qwen3.5-4B（3 GB）。d3.1-nano 的下载包自带 Python 代码，会在您的 PC 上运行；[`tools/get_selector.py`](tools/get_selector.py) 固定了它的版本。会看到类似下面的内容，尖括号里是您自己的值：

```text
1/5 Check this computer and the Azure sign-in
   Python 3.12, <free> GB free, <memory> GB memory, subscription '<your subscription>'

2/5 Create the cloud model (infra/main.bicep) in <name>
   https://local-first-<hash>.openai.azure.com, deployment gpt-6-sol

3/5 Install the Python packages
   <home>\venv\Scripts\python.exe (CPU only)

4/5 Download the two on-device models
   vllm-sr/d3.1-nano at b7b1be1c is in <home>\d3.1-nano
   qwen3.5-4b-generic-cpu:3 is ready

5/5 Write the settings
   <home>\config.json

READY. Next: ./infra/verify.ps1
```

| 创建了什么 | 名称 | 说明 |
|---|---|---|
| 资源组 | `<name>` | 带标签 `purpose=foundry-local-first-router`；没有这个标签的资源组，`down.ps1` 不会删 |
| Microsoft Foundry 资源 | `local-first-<hash>` | 类型 `AIServices`，已关闭 API 密钥 |
| 模型部署 | `gpt-6-sol` | Global Standard，每分钟 5 万个 token；按 token 计费，不提问就不花钱 |
| 角色分配 | 给您 Cognitive Services OpenAI User，范围是这个资源 | 您登录后可以调用模型，但不能改动任何东西 |
| PC 上的文件夹 | `<home>`：`$HOME\.foundry-local-first-router`，或者 `$env:LOCAL_FIRST_HOME` | Python 环境和两个本机模型，共 9 GB，还有 `config.json`、`up.json`、`verify.json`；里面没有任何密钥 |

再运行一次会更新同样的资源，已经下载完的会保留。

| `up.ps1` 的参数 | 默认值 | 含义 |
|---|---|---|
| `-ResourceGroup` | `rg-foundry-local-first-router` | 要创建或更新的资源组 |
| `-Location` | `swedencentral` | Foundry 资源所在的区域 |
| `-ModelName`、`-ModelVersion` | `gpt-6-sol`、`2026-09-22` | 云端模型 |
| `-Sku` | `GlobalStandard` | 也可以是 `DataZoneStandard`、`Standard` |
| `-Capacity` | 50 | 速率上限，单位是每分钟千个 token；不按它收费 |
| `-CloudEndpoint`、`-CloudDeployment` | 无 | 用您已有的部署，不在 Azure 里新建任何东西 |
| `-Selector` | `auto` | `auto` 按显存选：8 GB 以上用 `d3.1-nano`，4 到 6 GB 用 `d3.1-nano-INT4`，没有 NVIDIA 显卡时在 CPU 上用 `d3.1-nano`。也可以指定，包括 `d3-lite` |
| `-OnDeviceModel` | `qwen3.5-4b-generic-cpu:3` | Foundry Local 目录里的另一个模型。写别名（如 `qwen3.5-4b`）时，由 Foundry Local 按硬件挑版本；换了之后要做第 5 步 |
| `-Python` | `python` | 用哪个 Python 创建环境 |

用您已有的部署：

```powershell
./infra/up.ps1 -CloudEndpoint https://<resource>.openai.azure.com -CloudDeployment <deployment>
```

### 3. 检查

```powershell
./infra/verify.ps1
```

先跑离线测试，再让两个例题经过真实的模型，云端模型只会被问一次。应该看到（分数和用时可能略有变化）：

```text
...............
----------------------------------------------------------------------
Ran 15 tests in <n>s

OK
PASS  easy question (en): answered on this computer, correctly
      score 0.05, qwen3.5-4b-generic-cpu:3, '8'
PASS  easy question (zh): answered on this computer, correctly
      score 0.06, qwen3.5-4b-generic-cpu:3, '8'
PASS  hard question, kept on the device: the cloud is not asked
      qwen3.5-4b-generic-cpu:3, '0137'
PASS  hard question: answered in the cloud, correctly
      score 0.69, gpt-6-sol, '2567'
PASS  hard question with the cloud out of reach: an error, not a guess
      the cloud model was chosen and could not answer: Connection error.

PASS  5/5 checks, report: <home>\verify.json
```

报告是 `config.json` 旁边的 `verify.json`。每一行都是 PASS，退出码才是 0。`-OfflineOnly` 只跑离线测试，不需要登录。

### 4. 提问

```powershell
$python = "$HOME\.foundry-local-first-router\venv\Scripts\python.exe"
& $python -m localfirst "一个字节有多少位（bit）？只回复数字。"
```

```text
answered  on this computer by qwen3.5-4b-generic-cpu:3 (score 0.06, cut-off 0.18)
time      selector 1.7 s, answer 0.6 s
8
```

加载两个本机模型要 15 秒，重启后第一次约 2 分钟，所以要连续提问时，像[结果 1](#结果-1三个部分能当成一个程序来用) 那样不带问题直接启动。d3.1-nano 单独占一个进程（`python -m localfirst.selector`），和 Qwen3.5-4B 同时加载，在任务管理器里能看到它自己用了多少 CPU 和内存。`--keep-on-device` 绝不联系云端，`--json` 让每个答案输出一个 JSON 对象。在您自己的程序里，`open_router()` 启动时会向 Entra ID 取一次登录令牌，请求里不含任何问题；如果所有问题都要留在 PC 上，用 `open_router(sign_in=False)` 省掉这一步。

在您自己的程序里，只加载一次路由器，然后一直用它。把下面的代码存成这个文件夹里的 `example.py`，运行 `& $python example.py`：

```python
from localfirst import PlaceFailed, open_router

BYTE = "一个字节有多少位（bit）？只回复数字。"
PIN = (
    "找出一个 4 位数的 PIN：每一位数字都不同，从左到右严格递增，各位数字之和是 20，第一位是偶数，最后一位是质数。"
    "只有一个 PIN 同时满足这些条件。只回复这个 PIN。"
)

router = open_router()
for question, keep in ((BYTE, False), (PIN, False), (PIN, True)):
    try:
        answer = router.ask(question, keep_on_device=keep)
        print(answer.place, answer.model, answer.text)
    except PlaceFailed as error:
        print(error.place, "没能回答：", error)
router.close()
```

输出是：

```text
on_device qwen3.5-4b-generic-cpu:3 8
cloud gpt-6-sol 2567
on_device qwen3.5-4b-generic-cpu:3 4357
```

### 5. 给您自己的问题定分数线

默认分数线 0.18 只适用于 Qwen3.5-4B，以及 [`localfirst/selector.py`](localfirst/selector.py) 里问 d3.1-nano 的那段话。换了选择器、本机模型、那段话或者问题类型，都要重新测。按 [`data/questions.jsonl`](data/questions.jsonl) 的格式写好您的问题和标准答案：每道题一行，写 `en` 和 `answer_en`，或者写 `zh` 和 `answer_zh`，两种都写也可以。标准答案的五种写法见[答案怎么判](docs/TESTING_CN.md#答案怎么判)。然后运行：

```powershell
& $python tools/collect.py selector  --questions my_questions.jsonl --out runs/selector.jsonl
& $python tools/collect.py on-device --questions my_questions.jsonl --out runs/on_device.jsonl
& $python tools/calibrate.py --questions my_questions.jsonl --selector runs/selector.jsonl --on-device runs/on_device.jsonl
```

三条命令都只在 PC 上运行。用 `data/questions.jsonl` 当题目文件时，最后一条的结尾是：

```text
 "cutoff": 0.18,
 ...
 "on_new_questions": {
  "questions": 48,
  "sent_to_cloud": 28,
  "hard": 24,
  "hard_kept_on_device": 5,
  "easy": 24,
  "easy_sent_to_cloud": 9
 }
}
```

该看的是 `on_new_questions`：每道题都用没有它参与的分数线来判时，有多少题上云、有多少难题漏在本机。把 `cutoff` 的值写进 `config.json` 的 `"cutoff"`。`--allowed-misses 0.05` 会让更少的难题留在 PC 上，同时送更多的题上云；默认是 0.2。

### 6. 清除

```powershell
./infra/down.ps1 -WhatIf
./infra/down.ps1 -RemoveLocal
```

第一条只显示会删什么。第二条每次删除前都会先问，然后删除 `up.ps1` 创建的资源组，彻底清除其中的 Foundry 资源，并删掉 PC 上的文件夹，包括 Python 环境和两个本机模型。不是 `up.ps1` 创建的资源组，脚本会拒绝删除。

### 某一步停下来时

| 看到什么 | 怎么办 |
|---|---|
| `running scripts is disabled on this system` | 新电脑上 Windows PowerShell 的默认设置；在这个窗口运行 `Set-ExecutionPolicy -Scope Process RemoteSigned -Force`，再运行脚本 |
| `Azure CLI is missing or not signed in` | 装好 Azure CLI，运行 `az login`，再运行 `up.ps1` |
| `Python 3.11 or later is needed` | 用 `-Python` 指定另一个，比如 `-Python "C:\Program Files\Python312\python.exe"` |
| `... thousand tokens per minute are free for ...` | 把 `-Capacity` 调小，换 `-Location`，或者用 `-Sku DataZoneStandard` |
| `... offers no ... quota for ...` | 这个区域没有该模型，换 `-Location` 或 `-ModelName` |
| `... GB free on the drive of ...` | 把 `$env:LOCAL_FIRST_HOME` 设成另一个磁盘上的文件夹，再运行一次 |
| 第 3 段报 `files.pythonhosted.org` 的 SSL 或连接错误 | 公司网络拦住了 Python 的下载站：用 `python -m pip config set global.index-url <公司镜像地址>` 让 pip 走公司镜像，再运行一次 |
| `No matching distribution found for <package>==<version>` | 公司镜像里还没有这个版本：把 `requirements.txt` 里的版本改成镜像里最新的那个，再运行一次 |
| `the cloud model was chosen and could not answer: ... 401 ...` | 角色要过几分钟才生效，稍后再运行 `verify.ps1` |
| `the cloud model was chosen and could not answer: Connection error` | PC 没有联网，或者代理拦住了这个地址；简单题仍然能答 |
| `the on-device model was chosen ... exceeds the model's maximum context length` | 问题太长，超过了 8,192 个 token；在 `config.json` 里加上 `"context_tokens": 16384`，每增加 8,192 个 token 约多占 0.5 GB 内存 |
| `Run infra/up.ps1 first` | 还没有 `config.json`，或者 `LOCAL_FIRST_HOME` 指向了别处 |
| `... was not created by infra/up.ps1. Nothing was deleted.` | 给 `down.ps1` 的是另一个资源组，检查 `-ResourceGroup` |
