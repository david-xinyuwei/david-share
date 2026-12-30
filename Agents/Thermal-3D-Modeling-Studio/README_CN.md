# 热管理 3D 建模工坊：Azure OpenAI GPT-6.3 Astra 写建模代码，OpenCascade 出 STEP

[![Model](https://img.shields.io/badge/model-GPT--6.3%20Astra%202026--12--11-0078D4)](#目的)
[![Deploy](https://img.shields.io/badge/deploy-Bicep%20%2B%20one%20script-0078D4)](#操作步骤)
[![CAD kernel](https://img.shields.io/badge/CAD-CadQuery%202.8%20%C2%B7%20OpenCascade-0078D4)](#本页用到的术语)
[![Scenarios](https://img.shields.io/badge/scenarios-20%20%C2%B7%20English%20%2B%20Chinese-0078D4)](#实现效果)
[![Offline tests](https://img.shields.io/badge/offline%20tests-15%20repo%20%2B%20104%20Python%20%2B%2043%20Node-0078D4)](docs/TESTING_CN.md)

作者：Xinyu Wei · [English](README.md)

## 目的

为了让热管理研发工程师在打开 SolidWorks 之前就能看到零件，我们做了一个 3D 建模工坊。工程师给出一句话或一张二维图纸，Microsoft Foundry 上的 GPT-6.3 Astra（Astra 系列里最新的 [Azure OpenAI 推理模型](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/reasoning)）写出建模代码。几分钟后，浏览器里就有了能转动、能剖开看的 3D 模型；工坊还能建出 STEP 实体，体积和质量按几何精确算出。

想改就接着说，比如“流道改成 8 道”，模型会在上一版上改。工坊有两种部署方式，都由本仓库的脚本完成：装在一台 Azure 虚拟机上，或者作为 Microsoft Foundry 的[托管代理（hosted agent）](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents#hosted-agents)运行，也就是在 Agent Service 上运行的容器化 agent 应用。

<img src="images/official-blog-gpt-6-3-astra.jpg" width="900" alt="Microsoft Foundry Blog 2026 年 12 月 15 日文章的封面图（英文）：GPT-6.3 Astra，Available now in Microsoft Foundry，带 Microsoft 标志，背景是星空。">

Microsoft Foundry Blog 2026 年 12 月 15 日的文章《[GPT-6.3 Astra is broadly available in Microsoft Foundry](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/gpt-6-3-astra-is-broadly-available-in-microsoft-foundry/4582566)》的封面图。文中说这个模型“在写代码、工程和专业分析上更强”，列出的用途里有工程设计：“把 3D 模型变成 2D 工程图，按仿真结果改进设计”。这套工坊走的是反方向：从一句话或一张图纸，到 3D 模型和 STEP 实体。

**要解决的问题。** 热管理研发工程师开一个新零件，手里往往只有一句话或一张二维图纸：「320 × 180 × 12 mm 的铝制水冷板，6 道 S 形流道」、一个电子膨胀阀阀体、一个带泵和阀的集成模块。打开 SolidWorks 之前，团队想先把这个想法转起来看看，估一下质量和换热面积，对比两个版本，再拿去评审。文生图、文生网格模型给出的是一张图或一个网格，没有尺寸、没有质量，也没有 STEP 文件。

这个工坊换了个做法：让 Microsoft Foundry 上的 **GPT-6.3 Astra** 写代码，而不是画图。**轨 A** 里它写一整页 three.js 代码，浏览器渲染成可交互的概念模型；**轨 B** 里它写一段 CadQuery 脚本，由 **OpenCascade** 内核建成 STEP 实体，体积和质量按精确几何算出。每次出结果后，模型会自己再检查一遍，发现明显的错就在同一次任务里改好，工程师不用再提一次修改（见[结果 7](#结果-7自检)）。图像模型只用来出展示图（轨 C、轨 D）。

工坊由本仓库替你部署。一个脚本 `infra/up.ps1` 创建 Azure 资源（模型部署、托管身份及其角色、网络和一台 Ubuntu 虚拟机），把工坊装到虚拟机上并通过 HTTPS 对外服务；`infra/verify.ps1` 从外部检查部署结果，`infra/down.ps1` 删除全部资源（见[操作步骤](#操作步骤)）。第二个脚本 `infra/up-hosted.ps1` 不用虚拟机部署同一套工坊：作为 Microsoft Foundry 托管代理（hosted agent）运行，前面放一个 Azure Container Apps 上的 Web 前端（见[第 2b 步](#2b-或者部署成-microsoft-foundry-托管代理)）；同样用 `verify.ps1` 检查、`down.ps1` 删除。

本仓库回答七个问题：

1. **GPT-6.3 Astra** 能不能写出可交互的 three.js 概念模型，并由 **OpenCascade**（通过 CadQuery）把同一个零件建成精确 STEP 实体和对齐的渲染图？
2. 工坊能不能开箱覆盖多种工程零件，而且不必先调用实时模型就能打开查看？
3. 工程师能不能在浏览器里直接剖切并隔离查看 B-rep 实体的内部流道和单个部件？
4. 能不能用单个脚本把整套工坊部署到 Azure、通过 HTTPS 验证全链路，并彻底清理？
5. 渲染图能不能把零件画在它真实的安装位置——由联网检索找到，而不是人工写死的场景？
6. 同一套工坊能不能不用虚拟机、作为 Microsoft Foundry 托管代理运行，并通过同样的检查？
7. 实时生成的结果出错时，工坊能不能自己发现并改好？

七个问题的答案在[实现效果](#实现效果)。要在自己的订阅里部署、检查和删除这套工坊，按[操作步骤](#操作步骤)做。每层测试查什么见 [docs/TESTING_CN.md](docs/TESTING_CN.md)，第三方许可和图片来源见 [NOTICE.md](NOTICE.md)。

| 交付内容 | 位置 | 用途 |
|---|---|---|
| 自动化部署 | `infra/`：`main.bicep`、`up.ps1`、`verify.ps1`、`down.ps1`、`vm-install.sh` | 创建全部 Azure 资源和虚拟机，安装工坊并通过 HTTPS 对外服务，从外部检查，最后删除 |
| 托管代理版 | `infra/`：`hosted.bicep`、`up-hosted.ps1`、`deploy_agent.py`；`studio/hosted/` | 不用虚拟机，把同一套工坊作为 Microsoft Foundry 托管代理运行，前面是 Azure Container Apps 上的 Web 前端；两部分的分工和实测见 [studio/hosted/README.md](studio/hosted/README.md)（英文） |
| 工坊应用 | `studio/`：FastAPI 后端 + 浏览器前端 | 应用本体；20 张场景卡片分三组（热管理部件、笔记本 · 消费电子制造、通用产品），中英文界面 |
| 提示词、输出契约与自检规则 | `studio/scenarios.py`；`studio/app.py` 里的 `CAD_PROMPT`、`CHECK_RULES`、`SOLID_RULES` | 看清 GPT-6.3 收到的规则：three.js 网页分四个标记区块输出，CadQuery 脚本要定义 `PARTS` / `MATERIALS`，以及自检时什么算错 |
| CAD 执行器 | `studio/cad_runner.py` | 安全执行模型写的 CadQuery：白名单检查、单独进程、导出 STEP / STL / GLB、自动锐边倒钝，并为自检测量实体 |
| 40 份已保存的 3D 网页 | `studio/cache/` | 不调用 Azure 也能秒开每个场景：GPT-6.3 用中文写的 20 页，以及只把文字译成英文的同样 20 页 |
| 20 个已保存的 CadQuery 脚本，中英文各一份 | `studio/cad_saved/`、`studio/cad_saved_en/` | 不调用模型就能建出全部示例的 STEP 实体；脚本是 GPT-6.3 写的原文，每个中文脚本旁边的 `.json` 记录了推理强度、尝试次数、耗时和 token |
| 16 个参考脚本（15 个手写），中英文各一份 | `studio/cad_examples/`、`studio/cad_examples_en/` | 改用参考实体，不用已保存的（`pregen_cad.py --reference`）；`coldplate.py` 同时是模型提示词里的示例；`nb_drawing2d.py` 是 GPT-6.2 以前写的，不是手写 |
| 虚拟机安装脚本 | `studio/deploy/` | `infra/vm-install.sh` 在虚拟机上调用的主机初始化和安装脚本，以及 nginx 和 systemd 配置；`deploy.ps1` 通过 SSH 把本地工作副本推到已有的虚拟机 |
| 测试 | `tests/test_offline.py`、`studio/tests/` | 离线检查你的副本；每层测试查什么，见 [docs/TESTING_CN.md](docs/TESTING_CN.md) |

开始之前要知道七点（含这个工坊不是什么）：

- 两种运行方式都在 2026 年 12 月 26 日用 `gpt-6.3-astra`（`2026-12-11`）部署并检查过：虚拟机版在 `eastus2`，托管代理版在 `swedencentral`、Web 前端在 `northeurope`。图像模型用的是 `gpt-image-2.5-flare`，因为测试订阅里默认的 `gpt-image-2.5-sunburst` 没有空余配额。版本：CadQuery `2.8.0`（`cadquery-ocp` `7.9.3.1.1`）、Azure CLI `2.91.0`、Windows 11 上的 PowerShell `7.7.0`；`infra/*.ps1` 没有在 macOS 和 Linux 上测试过。20 个已保存的示例由 GPT-6.3 Astra 在 2026 年 12 月 24 日至 26 日用推理强度 `xhigh` 生成。
- 轨 A 模型旁边的工程量是 GPT-6.3 自己估的。轨 B 的体积、质量、包络和表面积是精确计算的，但算的是 GPT-6.3 按描述建出的实体：没有公差和图纸的概念件，不是经过校核的设计。
- 20 个已保存的示例里，网页代码和 CadQuery 脚本全部由 GPT-6.3 写成。有三样不是它写的：5 个网页从 `studio/static/assets/` 加载的车身和笔记本外壳，所有网页共用的材质和灯光库 `studio/static/studio-kit.js`，以及由 CAD 执行器加上的锐边倒钝。另外，每次生成 STEP 的提示词里都有一份手写脚本 `studio/cad_examples/coldplate.py` 做示例。所以想看模型从零写的水平，请看山地车、无人机或你自己的零件，不要看水冷板。
- 自检是同一个模型再看一遍，加上 CAD 内核的实测数据。它用来拦住明显做错的结果；它不对照图纸核对尺寸，不校核强度，也不判断能不能加工。
- gpt-image 出的图是示意图，模型可能改动比例和细节。轨 C 里和 STEP 对得上的是工程渲染图。
- **装车 / 装机场景** 把零件放到联网检索找到的真实安装位置，但场景仍然是图像模型画的：周围环境只说明零件装在哪里，不对应某一款具体产品。页面会在提示词下面列出检索来源。
- 一次实时调用要等几分钟并按 token 计费。虚拟机运行期间按小时计费；托管代理版里，Web 前端运行期间计费，每位访客的代理会话在算力运行期间计费。浏览 20 个已保存的示例不调用任何模型。

| 职责 | Microsoft Foundry | 本仓库 | 你 |
|---|---|---|---|
| 模型 | 运行 GPT-6.3 Astra（通过 Responses API 调用，包括它的联网检索工具）、gpt-image-2.5，以及可选的 MAI-Image-2.6 和 MAI-Image-2.7 | 提示词、输出契约和自检规则；`infra/main.bicep` 或 `infra/hosted.bicep` 创建模型部署 | 配额；支付 token 费用 |
| 运行工坊 | 运行托管代理的容器，每个登录的浏览器一个沙箱（托管代理版） | 应用、CAD 执行器，以及创建虚拟机并安装工坊、或构建镜像并创建托管代理和 Web 前端的部署脚本 | 一个能创建资源、能分配角色的 Azure 订阅；虚拟机、或 Web 前端和代理会话运行期间的费用 |
| 工程决策 | — | 生成实体的精确 B-rep 数据；拦住明显做错结果的自检 | 设计评审、公差、发布 |

<img src="images/architecture-zh.png" width="900" alt="系统架构：四条轨经过浏览器、Azure 虚拟机和 Microsoft Foundry。轨 A：浏览器运行 GPT-6.3 写的 three.js 网页，后端组装提示词并流式转发 GPT-6.3 Astra 的回答，模型再看成品截图、修改明显的问题。轨 B：CAD 执行器检查并执行 GPT-6.3 写的 CadQuery 脚本，由 OpenCascade 导出 STEP 并实测实体，模型按报错和自检结果修改，最多 3 版。轨 C：gpt-image-2.5 重画截图，工程渲染器直接渲染 STEP 网格、不调模型。轨 D：gpt-image-2.5 或 MAI-Image-2.6 出概念图。模型调用使用虚拟机的托管身份。">

图里画的是：四条轨各经过哪些组件、哪些代码是我们写的、各调用哪个模型；图中的虚拟机和 Foundry 一侧都由 `infra/up.ps1` 创建。这是原创解释图。图上没画：**装车 / 装机场景** 出图前要先做的那次联网检索（见下面第 3 条）。

### 一次请求怎么走

1. **轨 A：3D 模型。** 浏览器把对话发到 `/api/generate`。后端加上系统提示词（输出契约 + 该场景的建模规范），通过 SSE 把 GPT-6.3 Astra 的回答流式转给浏览器。GPT-6.3 按四个标记区块输出：`<<<SUMMARY>>>` 摘要、`<<<HTML>>>` 里一整页 three.js 代码、`<<<METRICS>>>` 里 JSON 格式的工程量，以及 3 条后续建议。HTML 区块一结束，浏览器就在沙箱 iframe 里开始渲染，工程量接着往下流。对话里保留最近 3 轮模型回答，所以说「流道改成 8 道」就是在上一版上改。回答中途被服务掐断时，后端会在同一次请求里自动重新要一次，网页上会写明。**自检：** 画面出来后，网页把截图发到 `/api/selfcheck`，由同一个模型用推理强度 `low` 独立看两遍，两遍都说有问题才算数；这时网页隔 4 秒再拍一张重新检查，避免因为截得太早而白改一版。仍有问题，就把问题作为下一条消息发回 GPT-6.3，最多改 2 次，最后留在屏幕上的是问题最少的一版。
2. **轨 B：CAD 实体。** 点 **生成 STEP**，同一个零件发到 `/api/cad`：你的需求和图纸、GPT-6.3 的摘要、three.js 网页的场景代码，以及从网页模型表面取的一批点。GPT-6.3 按这个场景的坐标轴写一段 CadQuery 脚本，单个零件分 2–12 个命名部件，整套系统分 12–30 个。`cad_runner.py` 先解析，白名单之外的一律拒绝（只允许 `cadquery`、`math` 等少数标准模块，不允许 `open`、`exec` 和导出函数），再放进一个不带服务器 Azure 配置的单独 Python 进程执行，用 R0.3–1.2 mm 圆角给锐边倒钝，导出 `model.step`（带部件名的装配体）、`model.stl`、`model.glb` 和 `parts.json`。体积、质量、包络和表面积由 OpenCascade 按精确几何计算。脚本报错时，错误信息回传给 GPT-6.3 改写。**自检：** 脚本跑通后，服务器先拿实体和网页上取的点比对，如果左右镜像过来才对得上，就交回 GPT-6.3 重做；内核再测每个实体是否有效、是否封闭，以及哪些部件没有碰到任何其他部件；模型拿这些实测数据、部件清单和外形尺寸对照你的需求，同样看两遍。实体无效或两遍都确认有问题，就像报错一样交回 GPT-6.3 改。报错、自检发现的问题和被掐断的回答，合计最多 3 次。
3. **轨 C：渲染图。** **生成渲染图** 把当前 3D 视图的 WebGL 截图交给 gpt-image-2.5（`images.edit`），按旁边选的 **风格** 重画：**工作室产品图**、**展会灯光**、**爆炸图海报**、**剖切示意** 或 **装车 / 装机场景**。选 **剖切示意** 时，截图拍的是已经剖开的实体。画的不是实物零件的卡片（APS 智能排程）上，需要实物的几种风格会变灰。选 **装车 / 装机场景** 时，后端先让 GPT-6.3 部署通过 Responses API 的 `web_search` 工具查这类零件实际装在哪里，把返回的一小段场景写进图像提示词，页面同时显示这段场景和来源。每张卡片可以限定检索范围（`studio/scenarios.py` 里的 `web_search`）；检索失败时改用卡片自带的场景。设置了 `MAI_RENDER_MODEL` 时，**MAI 渲染图** 标签页把同一张截图交给 MAI-Image-2.7。工程渲染图则用 three.js 直接画 STEP 的网格，和 STEP 轮廓线用的是同一个相机，所以两者重合，全程不经过图像模型。
4. **轨 D：概念图。** 还没有 3D 的时候，一句话先变成一张概念图（gpt-image-2.5，或可以先上网检索再画的 MAI-Image-2.6）；点 **用这张图建 3D** 就把它作为参考图附到轨 A 的请求里。
5. **方案书。** **生成方案书** 用 python-docx 把需求、截图、工程量和 STEP 信息排成 Word 文档，再调用一次 GPT-6.3 写方案要点、风险和下一步。
6. **登录与密钥。** 访客登录工坊后，所有模型调用都走服务器自己的连接。虚拟机上，后端用托管身份换取 Microsoft Entra 令牌；托管代理里用代理自己的身份；本机用 `az login`。浏览器拿不到任何密钥或令牌。

在服务器的 `.env` 里设 `SELF_CHECK=0`，两处自检都会关掉。

### 两种运行方式：虚拟机或 Microsoft Foundry 托管代理

两种方式运行同一份 `studio/` 代码，页面也一样；区别在于后端跑在哪里、浏览器怎么访问到它。

| 运行方式 | 虚拟机：`infra/up.ps1`（第 2 步） | Microsoft Foundry 托管代理：`infra/up-hosted.ps1`（第 2b 步） |
|---|---|---|
| `studio/app.py` 跑在哪里 | Ubuntu 24.04 虚拟机上的 systemd 服务，前面是 nginx | Microsoft Foundry Agent Service 以托管代理方式运行的容器里：每个登录的浏览器一个沙箱（4 个 vCPU、8 GiB） |
| 浏览器打开的是 | 虚拟机的 HTTPS 地址 | Azure Container Apps 上的 Web 前端：它提供页面、登录和预生成示例，把每个实时请求转给代理 |
| 调用模型的身份 | 虚拟机的托管身份 | 代理自己的身份；Web 前端的身份只能调用代理 |
| 实时运行写出的文件（STEP、渲染图） | 虚拟机磁盘 | 会话自己的存储 |
| 代码怎么到位 | 虚拟机从本仓库下载 `studio/`，自己建 20 个示例的 STEP 实体 | 在你的 Azure Container Registry 里构建的三个镜像：依赖、数据（three.js 和 20 个示例的 STEP 实体）、代码 |
| 没人用时什么在计费 | 虚拟机 | Web 前端的一个副本；代理会话在最后一次请求 30 分钟后停止算力 |

```mermaid
flowchart LR
    B["浏览器"] -->|"HTTPS，登录 Cookie"| F["Web 前端<br/>Azure Container Apps<br/>studio/hosted/front_main.py"]
    F -->|"POST invocations，Entra 令牌<br/>角色 Foundry Agent Consumer<br/>每个登录的浏览器一个会话"| A["托管代理 thermal-3d-studio<br/>Microsoft Foundry Agent Service<br/>studio/hosted/agent_main.py 运行 studio/app.py"]
    A -->|"代理身份的 Entra 令牌<br/>角色 Cognitive Services OpenAI User"| M["模型部署<br/>gpt-6.3-astra、gpt-image-2.5-sunburst"]
    R["Azure Container Registry<br/>镜像 base、data、code"] -.->|"AcrPull，按身份拉取"| F
    R -.->|"AcrPull，按身份拉取"| A
```

为什么要 Web 前端：托管代理的端点只接受 Microsoft Entra 令牌，也不转发 Cookie，浏览器没法直接打开。前端保留页面和登录，把工坊的每个 API 调用通过 Invocations 协议转给代理；代理的回答（包括流式输出）原样返回。每个登录的浏览器有自己的代理会话，别的身份用不了。两部分运行同一个镜像（`STUDIO_ROLE=front` 选择前端角色）。这些说法背后的实测和发现的限制见 [studio/hosted/README.md](studio/hosted/README.md)（英文）。

### 本页用到的术语

| 术语 | 在这里的意思 |
|---|---|
| three.js、WebGL | 一个 JavaScript 3D 库，以及它调用的浏览器绘图接口；轨 A 的产出就是一页 three.js 代码 |
| B-rep（边界表示） | CAD 描述实体的方法：用精确的面（平面、圆柱面、自由曲面）围成一个封闭的体，面与面相交得到边。一个 Ø6 mm 的孔是半径 3 mm 的圆柱面，而不是一圈三角形 |
| OpenCascade（OCCT） | 开源几何内核：构建 B-rep 实体，做布尔运算和圆角，读写 STEP |
| CadQuery | 用 Python 代码描述零件的库，底层调用 OpenCascade |
| STEP（`.step`，ISO 10303） | CAD 软件之间交换模型的标准格式；把精确的 B-rep 和部件名带进 SolidWorks、NX、Creo |
| STL、GLB（glTF） | 三角网格格式。STL 用于 3D 打印和预览；GLB 用于网页，带材质和部件树。工坊通过 STEP 导出的 GLB 来显示 STEP |
| 工程渲染图 | 用 three.js 直接画出的 STEP 网格图片，不经过图像模型，和 STEP 对得上 |
| 联网检索（web search） | Azure OpenAI Responses API 的 `web_search` 工具：模型检索公开网页，回答时附上来源。它由 Web IQ 提供，可能产生额外费用，数据可能被发送到 Azure 合规边界之外（[Microsoft Learn](https://learn.microsoft.com/azure/foundry/openai/how-to/web-search)） |
| 推理强度（reasoning effort） | GPT-6.3 回答前思考多久：gpt-6.3-astra 接受 `low`、`medium`、`high`、`xhigh`。`.env.example` 把服务器默认值设为 `low`；发送按钮旁的下拉框可以按次修改。已保存的示例用的是 `xhigh` |
| 已保存的示例 | GPT-6.3 事先为某个场景做好、随工坊一起交付的 3D 网页和 STEP 实体；打开它不调用模型 |
| 自检 | 实时结果交给访客之前，工坊自己先看一遍：同一个模型用推理强度 `low` 找明显的错，看两遍，两遍都确认的问题在同一次任务里改好 |
| SSE（服务器推送事件） | 后端把 token、进度和心跳持续推给浏览器的通道 |
| Bicep | Azure 用来声明资源的语言；`infra/main.bicep` 列出工坊需要的全部资源 |
| 托管身份（managed identity） | Azure 分配给虚拟机的身份。工坊用它换取 Microsoft Entra 令牌来调用模型，所以任何地方都不存密钥 |
| Run Command | 通过 Azure 控制面在虚拟机里执行脚本；`up.ps1` 用它安装工坊，不需要 SSH 连接 |
| 托管代理（hosted agent） | Microsoft Foundry Agent Service 替你运行的容器镜像；每个会话有自己的沙箱和存储，调用方带 Microsoft Entra 令牌通过 Foundry 项目的端点访问它 |
| Invocations 协议 | 托管代理处理普通 HTTP 请求的协议：调用方把请求体 POST 到代理的 `invocations` 端点，代理的回答原样返回，包括流式输出 |
| Azure Container Apps | Azure 的无服务器容器服务；托管代理版的 Web 前端跑在这里 |

## 实现效果

七个结果：

1. [四条轨产出与两段讲解录屏](#结果-1四条轨产出与两段讲解录屏)：热管理集成模块走完四条轨（STEP 实体分 6 个部件、共 202 个体，其中板式换热器有 20 片换热板片和 2 块端板），以及两段英文讲解录屏。
2. [更多场景](#结果-2更多场景)：三组共 20 个场景，每个场景都有 GPT-6.3 写的 3D 网页和 CadQuery 脚本，中英文各一份。
3. [实体可以怎么看](#结果-3实体可以怎么看)：剖切平面与独显选中直接作用在 320 × 180 × 12 mm 电池水冷板 STEP 导出的 GLB 网格上。
4. [自动化 Azure 部署、外部验证与离线检查](#结果-4自动化-azure-部署外部验证与离线检查)：`infra/up.ps1` 部署一台新虚拟机约需 18 min，随后 `infra/verify.ps1 -Full` 的 10 项 HTTPS 检查全部通过；15 项仓库离线测试、104 个 Python 单元测试和 43 个 Node 前端测试全部通过。
5. [渲染风格与装机场景](#结果-5渲染风格与装机场景)：电子膨胀阀按 5 种渲染风格中的 4 种出图；装机场景先联网检索这类阀实际装在哪里，引用了 6 份资料。
6. [作为 Microsoft Foundry 托管代理运行](#结果-6作为-microsoft-foundry-托管代理运行)：由 `infra/up-hosted.ps1` 部署，不用虚拟机；通过 Web 前端，`infra/verify.ps1 -Full` 的 10 项检查和七步浏览器走查全部通过。
7. [自检](#结果-7自检)：测试时故意放进去的 120 处错，它报出 98 处；40 个正常结果里误报 1 个。一块真实的水冷板第一版把六条流道做成了一条，交付之前就改好了。

数据来源：[`studio/cache/`](studio/cache/) 里的 20 页网页和 [`studio/cad_saved/`](studio/cad_saved/) 里的 20 个脚本由 `gpt-6.3-astra`（`2026-12-11`）在 2026 年 12 月 24 日至 26 日用推理强度 `xhigh` 写出，其中 9 个脚本是 26 日重写的（原因见[结果 7](#结果-7自检)）；英文版是同一批网页和脚本，只由模型翻译了文字，代码和数字不变。截图、渲染图和架构图在 [`images/`](images/)（来源与第三方许可见 [`NOTICE.md`](NOTICE.md)）。部署、检查和自检的数字来自 2026 年 12 月 26 日在两套由 [`infra/`](infra/) 部署的环境上的运行。three.js r160 的 SHA-256 锁定清单在 [`tools/vendor_three.py`](tools/vendor_three.py)，每层测试的说明在 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：四条轨产出与两段讲解录屏

下面是 20 个场景之一「热管理集成模块」在工坊里的样子。截图拍自已保存的示例，没有调用模型；gpt-image 效果图是通过工坊的渲染链路调用一次生成的。所有图片都没有修过。

| 轨 A：GPT-6.3 写的 three.js 网页（已保存的示例） | 轨 B：由 GPT-6.3 写的脚本建出的 STEP 实体，四视图 |
|---|---|
| <img src="images/track-a-concept-zh.jpg" width="440" alt="中文界面里的热管理集成模块，打开的是已保存的示例。来源栏写着「当前模型：预生成示例（本次未调用 GPT-6.3）」；视口里是 GPT-6.3 写的 three.js 概念模型：深色歧管上装着板式换热器、电子阀、水泵和两个快插接头，左上角是模型自己写的面板，列出各部件质量，并带剖视、爆炸和自动旋转按钮。"> | <img src="images/track-b-brep-quad-zh.jpg" width="440" alt="同一场景的 STEP 实体，四视图显示顶视、透视、前视和右视。徽标写着「预生成 B-rep 实体（与 STEP 一致）」；大纲列出工程塑料歧管、五通电子水阀、电子水泵、板式换热器和供、回水快插接头；外形 298 × 150 × 196 mm。"> |

| 轨 C：gpt-image-2.5 重画的 3D 截图（示意） | 轨 C：STEP 网格的工程渲染图，青色线是 STEP 的轮廓和棱线 |
|---|---|
| <img src="images/module-gpt-image-render.jpg" width="440" alt="gpt-image-2.5 生成的集成模块图片：影棚产品照风格，侧面带两个快插接头的黑色歧管上，装着不锈钢板式换热器和带筋的铝制电子阀，后面是更高的铝制水泵，带一个出水口。这是图像模型根据 3D 截图重画的示意图，不是几何。"> | <img src="images/module-engineering-render-step-lines.jpg" width="440" alt="按 STEP 网格渲染的集成模块工程渲染图，浅色影棚背景，青色的 STEP 轮廓和棱线落在零件上。"> |

**怎么看这几张图。** 上面一行是同一个零件的两种形态：左边是 GPT-6.3 写的网页，形状和它给出的工程量都是模型自己的；右边是用 GPT-6.3 写的 CadQuery 脚本建出的精确实体，由 OpenCascade 计量。下面一行，gpt-image-2.5 把 3D 视图的截图变成照片一样的图片，但零件是模型重画的，细节可能和 STEP 不一样；工程渲染图直接画 STEP 自己的网格，所以青色的 STEP 轮廓正好落在零件上。

**视频。** 两段英文讲解，2026 年 11 月用 GPT-6 Astra（`2026-09-03`）录制，那时还没有自检，也还不是现在这批示例。操作流程和按钮是一样的；视频里的零件和耗时不是本页的数据。两段都是工坊的录屏，经过剪辑，配了旁白和字幕。

*已保存的示例。* 先讲架构，再打开保存好的网页和预生成的 STEP 实体，全程不调用模型：电子膨胀阀的 three.js 网页和它的代码、剖切开的实体、叠上 STEP 轮廓的 gpt-image 效果图与工程渲染图、四通阀的减铜方案对比，以及从图纸重建 3D。架构图是剪进录屏之间的。

https://github.com/user-attachments/assets/66148365-f3aa-44a7-a129-cef898e68cb3

*实时生成。* 向部署在 Azure 虚拟机上的工坊实时发出一个请求：电池水冷板的一个改型。模型流式写出 three.js 网页，**生成 STEP** 让它写 CadQuery 脚本、由 OpenCascade 建出实体，**生成渲染图** 调用 gpt-image-2.5。所有等待都按真实时间播放，没有剪掉。这是演示，不是测量。

https://github.com/user-attachments/assets/7ee81aaa-a5f8-46e3-aae7-0410739226ed

### 结果 2：更多场景

另外八个场景。左边是 GPT-6.3 为场景卡片写的网页，按原样显示：场景、数据面板和按钮都是模型自己写的；右边是用 GPT-6.3 写的脚本建出的 STEP 实体，显示在工坊的视口里。部署好之后，全部 20 个场景都能在工坊里打开。

| 场景 | 轨 A：GPT-6.3 写的网页（已保存的示例） | 轨 B：由 GPT-6.3 写的脚本建出的 STEP 实体 |
|---|---|---|
| 电池水冷板 | <img src="images/gallery-coldplate-gpt6-zh.jpg" width="360" alt="电池水冷板：GPT-6.3 为这张场景卡片写的 three.js 网页，按原样显示（已保存的示例）"> | <img src="images/gallery-coldplate-brep-zh.jpg" width="360" alt="电池水冷板：由 GPT-6.3 写的脚本建出的 STEP 实体，显示在工坊的 3D 视口里"> |
| 电子膨胀阀阀体 | <img src="images/gallery-exv-gpt6-zh.jpg" width="360" alt="电子膨胀阀阀体：GPT-6.3 为这张场景卡片写的 three.js 网页，按原样显示（已保存的示例）"> | <img src="images/gallery-exv-brep-zh.jpg" width="360" alt="电子膨胀阀阀体：由 GPT-6.3 写的脚本建出的 STEP 实体，显示在工坊的 3D 视口里"> |
| 微通道换热器 | <img src="images/gallery-mchx-gpt6-zh.jpg" width="360" alt="微通道换热器：GPT-6.3 为这张场景卡片写的 three.js 网页，按原样显示（已保存的示例）"> | <img src="images/gallery-mchx-brep-zh.jpg" width="360" alt="微通道换热器：由 GPT-6.3 写的脚本建出的 STEP 实体，显示在工坊的 3D 视口里"> |
| AIDC CDU 液冷分配单元 | <img src="images/gallery-cdu-gpt6-zh.jpg" width="360" alt="AIDC CDU 液冷分配单元：GPT-6.3 为这张场景卡片写的 three.js 网页，按原样显示（已保存的示例）"> | <img src="images/gallery-cdu-brep-zh.jpg" width="360" alt="AIDC CDU 液冷分配单元：由 GPT-6.3 写的脚本建出的 STEP 实体，显示在工坊的 3D 视口里"> |
| 整车热管理系统回路 | <img src="images/gallery-vehicle_tms-gpt6-zh.jpg" width="360" alt="整车热管理系统回路：GPT-6.3 为这张场景卡片写的 three.js 网页，按原样显示（已保存的示例）"> | <img src="images/gallery-vehicle_tms-brep-zh.jpg" width="360" alt="整车热管理系统回路：由 GPT-6.3 写的脚本建出的 STEP 实体，显示在工坊的 3D 视口里"> |
| 笔记本双风扇散热模组 | <img src="images/gallery-nb_thermal-gpt6-zh.jpg" width="360" alt="笔记本双风扇散热模组：GPT-6.3 为这张场景卡片写的 three.js 网页，按原样显示（已保存的示例）"> | <img src="images/gallery-nb_thermal-brep-zh.jpg" width="360" alt="笔记本双风扇散热模组：由 GPT-6.3 写的脚本建出的 STEP 实体，显示在工坊的 3D 视口里"> |
| 山地自行车 | <img src="images/gallery-mountain_bike-gpt6-zh.jpg" width="360" alt="山地自行车：GPT-6.3 为这张场景卡片写的 three.js 网页，按原样显示（已保存的示例）"> | <img src="images/gallery-mountain_bike-brep-zh.jpg" width="360" alt="山地自行车：由 GPT-6.3 写的脚本建出的 STEP 实体，显示在工坊的 3D 视口里"> |
| 八角摩卡壶 | <img src="images/gallery-moka_pot-gpt6-zh.jpg" width="360" alt="八角摩卡壶：GPT-6.3 为这张场景卡片写的 three.js 网页，按原样显示（已保存的示例）"> | <img src="images/gallery-moka_pot-brep-zh.jpg" width="360" alt="八角摩卡壶：由 GPT-6.3 写的脚本建出的 STEP 实体，显示在工坊的 3D 视口里"> |

### 结果 3：实体可以怎么看

视口通过和 STEP 一起导出的网格显示 B-rep 实体，所以查看器的工具作用在真实的零件几何上，而不是轨 A 的 three.js 场景上。

| 剖切：法向为 Y 的平面，四视图 | 独显选中：只显示实体的一个部件 |
|---|---|
| <img src="images/feature-section-zh.jpg" width="440" alt="电池水冷板实体的四视图，剖切选 Y：一个水平面切开水冷板，顶视图和透视图能看进板内来回六程的蛇形流道，前视图和右视图里是侧面看过去的薄板。大纲列出 12 个部件，包括铣了流道槽的底板、钎焊盖板和进、出口快插头。"> | <img src="images/feature-isolate-zh.jpg" width="440" alt="电池水冷板实体在透视图里执行独显选中之后：只显示带橙色轮廓的底板，能看到蛇形流道槽和六个孔；大纲里只有这块底板仍然勾选。"> |

**剖切** 选 Y 时，一个水平面切开电池水冷板，顶视图和透视图能看进板内的蛇形流道。**独显选中** 时，只剩在大纲里选中的部件，这里是开了流道槽的底板，板上的流道槽一目了然。

### 结果 4：自动化 Azure 部署、外部验证与离线检查

2026 年 12 月 26 日，`infra/up.ps1` 在 `eastus2` 用 6 min 3 s 建好 AI 资源和模型部署、托管身份、网络和一台 Ubuntu 24.04 虚拟机（`Standard_D4as_v6`），再用 12 min 21 s 装好 [`studio/`](studio/)。安装时间大多花在 OpenCascade 建 20 个实体上：中文部件名 461 s，英文部件名 205 s（`THERMAL_INSTALL=PASS ... solids_zh=20 solids_en=20 no_edge_break=none`）。随后 `infra/verify.ps1 -Full` 通过公网 HTTPS 地址做的 10 项检查全部通过，用时 1 min 41 s，其中包括一次实时 **生成 STEP**（74.8 s）和一张概念图（9.7 s）。命令和完整输出见[操作步骤](#操作步骤)。

各层测试分别查什么（`tests/` 下 15 项仓库离线测试、104 个 Python 单元测试、43 个 Node 前端测试、20 个 OpenCascade 构建、23 步浏览器检查、工程渲染图和在线部署检查）见 [docs/TESTING_CN.md](docs/TESTING_CN.md)，第三方许可和图片来源见 [NOTICE.md](NOTICE.md)。

### 结果 5：渲染风格与装机场景

**生成渲染图** 把一张 WebGL 截图按旁边选的 **风格** 画成图片。下面四张都是电子膨胀阀，用 gpt-image-2.5 通过工坊自己的渲染链路（`pregen_render_styles.py`）生成。其中三张用的是同一张截图；剖切示意用的是已经剖开的实体的截图，所以剖面里的部件来自实体本身，只是和其他部分一样由图像模型重画。

| 工作室产品图 | 展会灯光 |
|---|---|
| <img src="images/render-style-exv-studio.jpg" width="440" alt="gpt-image-2.5 画的电子膨胀阀工作室产品图：黄铜阀体上面是带插座的黑色电机壳，侧面是铜进口管，底部是铜出口管，浅灰色背景。"> | <img src="images/render-style-exv-exhibition.jpg" width="440" alt="同一个阀放在深色展台上，聚光灯加蓝色轮廓光。"> |

| 剖切示意 | 装车 / 装机场景 |
|---|---|
| <img src="images/render-style-exv-section.jpg" width="440" alt="白底剖切示意：阀沿长度方向剖开。电机壳里能看到转子轴和两侧的铜绕组；下面阀针对着节流孔，制冷剂通道涂成蓝色；铜管从侧面和底部接出。"> | <img src="images/render-style-exv-installed.jpg" width="440" alt="装机场景：阀竖直装在打开的空调室外机里，左边是黑色压缩机，右边是翅片换热器。侧面的铜管接向换热器，底部的铜管接向黄铜截止阀，电机的线束接到控制板。"> |

固定写死的场景文字不可能知道每种零件装在哪里，所以装机场景这张图先做了一次联网检索。检索返回下面这段场景（原文是英文，这里是中文译文），写进了图像提示词：「在分体式空调的室外机里，电子膨胀阀竖直立在压缩机旁边，黑色步进电机朝上。钎焊的制冷剂铜管把侧面进口接到冷凝器，把朝下的出口接到液管截止阀。一束线缆通到变频控制板。周围有包了保温层的吸气管、翅片换热器和镀锌钢板底盘。」检索用时 9.5 s，引用了 6 份空调设备的维修和安装手册，工坊把它们列在提示词下面。场景仍然由图像模型绘制，只说明零件装在哪里，不对应某一款具体产品。工坊运行期间会记住这张卡片的场景。

### 结果 6：作为 Microsoft Foundry 托管代理运行

2026 年 12 月 26 日，`infra/up-hosted.ps1` 把工坊作为托管代理部署在 `swedencentral`，Web 前端在 `northeurope`：那天 Container Apps 在 Sweden Central 建不了新环境，脚本把前端放到了清单里的下一个区域。通过 Web 前端的公网地址：

- `infra/verify.ps1 -Full` 的 10 项检查全部通过，用时 4 min 19 s，其中包括代理发起的一次模型调用（3.2 s）、一次实时 **生成 STEP**（218.9 s，写了三版，第二、三版是工坊自己发起的修改；代理里的 OpenCascade 14.5 s）和一张概念图（10.5 s）。
- 无头 Edge 里的七步浏览器走查全部通过，用时 205.0 s：登录、已保存的示例、用推理强度 `low` 实时生成水冷板（含自检 83.2 s）、**生成 STEP**（含自检 70.9 s）、**生成渲染图**（16.2 s）、中文界面的已保存示例、退出；退出后 API 拒绝了这个会话。

<img src="images/hosted-live-step-en.jpg" width="900" alt="托管代理版 Web 前端提供的工坊页面，2026 年 12 月 26 日浏览器走查里点过实时调用 GPT-6.3 和生成 STEP 之后。来源栏写着“Current model: this live GPT-6.3 response”，模型 gpt-6.3-astra-2026-12-11、推理强度 low、生成用时 71.6 s；徽标写着“B-rep solid (matches STEP)”；对话栏写着主视口里的 B-rep 实体有 7 个部件、46,836 个三角形、与 STEP 一致；视口里是带两个接头的铝制水冷板。">

图里是：那次走查的第 4 步，由无头 Edge 截取的页面，没有任何修饰；只裁掉了顶栏，因为顶栏写着测试订阅里 Foundry 资源的名称。走查用的是英文界面。水冷板由代理里的 GPT-6.3 写出，视口里的实体由代理里的 OpenCascade 建出。计数器写着 11 个预置场景，因为页面显示的是热管理组，占 20 张卡片中的 11 张。

当天傍晚在虚拟机版上做同样的七步，用了 210.2 s。两边的时间大多是模型在写代码，每次都不一样，所以这两个总时间不能用来比较两种运行方式。托管代理版本身给一次请求增加的时间在 2026 年 12 月 13 日单独测过：中位数 0.33 s（见 [studio/hosted/README.md](studio/hosted/README.md)，英文）。还没有运行过：用 `infra/down.ps1` 删除托管代理版的部署。

### 结果 7：自检

模型一次写完一个零件，有时会明显做错：少一个主要部件、某个零件悬在本体旁边、实体无效。没有检查的话，得由工程师发现，再提一次修改。所以工坊对每次实时生成的结果自己先查，在同一次任务里改好；怎么查见[一次请求怎么走](#一次请求怎么走)的第 1、2 条。

**改好前后是什么样。** `infra/verify.ps1 -Full` 里的实时 **生成 STEP** 要的是「铝制电池水冷板，320 x 180 x 12 mm，六条 S 形流道，两个接头」（原文是英文）。2026 年 12 月 26 日第一次检查虚拟机版时（推理强度 `low`），GPT-6.3 的第一版只有一条来回折返六次的流道，脚本运行也没有报错。自检指出：「流道底板上是一条连续的蛇形流道，六程五弯，而不是要求的六条 S 形流道。」（原文是英文）GPT-6.3 在同一次任务里重写了脚本，最后交付的 STEP 在进、出液集流槽之间有六条各自独立的 S 形流道。

| 第一版：只有一条流道，没有交付 | 改好后：六条 S 形流道 |
|---|---|
| <img src="images/selfcheck-before.jpg" width="440" alt="第一版的流道底板，斜上方视角：一条宽槽在板上来回折返六次。"> | <img src="images/selfcheck-after.jpg" width="440" alt="交付版的流道底板，同一视角：六条窄的 S 形槽并排，每条三程，两端都通到集流槽。"> |

两张图都是工坊视口里去掉盖板的底板，用虚拟机为这次任务保留的两版脚本建出。两版加上自检共用 146.5 s；当天第二次检查时，同样的请求不需要修改，用了 72.0 s。

**图上看不出来的错。** 整车热管理系统，推理强度 `xhigh`，2026 年 12 月 25 日，只点了一次 **生成 STEP**：

| 点击后的时间 | 工坊显示的内容 |
|---|---|
| 0 s | 第 1/3 次：GPT-6.3 编写 CadQuery 脚本 |
| 574 s | 执行 1,533 行的脚本，OpenCascade 导出 STEP |
| 591 s | 开始自检实体 |
| 612 s | 发现问题，交回模型：「部件『冷媒管路』的实体无效（自相交或没有封闭），请重做这个部件。」 |
| 894 s | 第 2/3 次：执行改好的脚本（1,659 行）；GPT-6.3 只重建了管路，其余 11 个部件不变 |
| 949 s | 完成：12 个部件，全部实体有效；「自检发现问题后已自动改好（改了 1 次），再次检查通过。」 |

这里第一版脚本运行时同样没有报错，所以没有自检的话，工程师拿到的 STEP 里就有一个坏的实体。

**它判断得准不准。** 2026 年 12 月 26 日在虚拟机版上用 `gpt-6.3-astra` 测了 160 例：把当时已保存的 20 个示例原样给它看，再给它看在画面或实测数据里放进一处错的副本：

| 给自检看的内容 | 用例数 | 报出问题 |
|---|---|---|
| 3D 网页：已保存的网页原样 | 20 | 0 |
| 3D 网页：画的不是要求的产品 | 20 | 20 |
| 3D 网页：画面上下颠倒 | 20 | 14 |
| STEP 实体：已保存的实体原样 | 20 | 1 |
| STEP 实体：不是要求的产品 | 20 | 19 |
| STEP 实体：一个主要部件离其他部件 47.8 mm | 20 | 18 |
| STEP 实体：少了体积最大的部件 | 20 | 14 |
| STEP 实体：尺寸放大到 1.6 倍 | 20 | 13 |

怎么看：不是要求的产品几乎都能拦住（40 例里 39 例），正常结果很少被误拦（40 例里 1 例，是 GPU 液冷冷板：模型加了安装耳，宽度 114 mm，而需求写的是 90 mm）。画面颠倒、少一个部件和尺寸不对，大约每三例会漏一例（60 例里漏 19 例）：平板类零件颠倒后看起来差不多；需求里没点名的部件，少了它不会报；需求没写整体尺寸时，也就看不出尺寸不对。所以「自检通过」的意思是没有发现明显的错，不等于零件是对的，用之前还是要自己看一眼。检查一页网页用 4 到 8 s，检查一个实体的实测数据用时中位数 4.5 s。

**它一开始漏掉的。** 已保存的笔记本风扇是照一张图纸做的，后来发现它和图纸左右相反：第三个安装耳装到了另一边。每个实体都有效，部件不缺，尺寸也对，所以自检没有可报的。从 2026 年 12 月 26 日起，写脚本的请求里带上图纸和场景代码，并写明三个坐标轴（以前只写了竖直方向）；服务器再拿实体和网页模型表面的点比对，正着比一次，镜像过来再比一次。做反的那个风扇，镜像过来反而更贴近网页模型（相差自身尺寸的 2.2%，正着放是 5.3%）；重做的这个是正着放更贴近（2.4%，镜像是 4.3%）。当天 20 个已保存的实体重做了 9 个。有了场景代码，脚本用的也是网页里的参数：笔记本散热模组的翅片面积两边都是 478.8 cm²，旧脚本是 378.7 cm²。左右对称的零件没法这样比；两个模型的细节差别很大时，它分不出来，也就不会报。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试，第 1 步：15 项测试 | 你的电脑，只用 Python 标准库；实测环境是 Windows 11 上的 Python 3.12 | 1.5 s | 不产生 Azure 费用 |
| 用 `infra/up.ps1` 部署，第 2 步 | 你的电脑 → Azure `eastus2`：一台 `Standard_D4as_v6` 虚拟机，系统是 Ubuntu 24.04 | 约 18 min：Azure 资源 6 min 3 s，安装 12 min 21 s | 不消耗模型 token；虚拟机从创建起每小时 0.182 美元，另加磁盘和公网 IP |
| 用 `infra/verify.ps1 -Full` 检查，第 3 步 | 你的电脑 → 工坊的 HTTPS 地址 | 1 min 41 s；STEP 改过一版的那次是 3 min 6 s | 实时 **生成 STEP** 的 token 0.19 美元（输入 4,779，输出 3,325），另加一张概念图 |
| 实时生成一页 3D 模型，第 4 步 | Azure 上的 `gpt-6.3-astra`，不同的场景卡片 | `low` 46 到 119 s，中位数 70 s（48 页）；`medium` 93 到 122 s，中位数 108 s（6 页）；`high` 179 到 211 s，中位数 198 s（6 页）；`xhigh` 243 到 416 s，中位数 363 s（20 页） | `low` 时一块水冷板 0.17 美元（输入 2,854，输出 3,268）；`xhigh` 时 20 页已保存的网页平均 0.76 美元 |
| 实时 **生成 STEP**，第 4 步 | Azure 上的 `gpt-6.3-astra`，然后是服务器上的 OpenCascade | `low` 44 到 262 s，中位数 103 s（48 个实体）；`xhigh` 中位数 573 s（20 个实体）：其中 19 个 210 到 1,694 s，另一个 2,172 s，因为第一次调用没有收到回答，又重发了一次 | `low` 时一块水冷板 0.19 美元；`xhigh` 时 20 个已保存的实体平均 1.09 美元 |
| 一次自检 | 同一个部署，推理强度 `low`，看两遍 | 一页网页 4 到 8 s | 0.01 到 0.03 美元 |
| 用 `infra/down.ps1` 删除，第 5 步 | 你的电脑 → Azure | 4 min 23 s（2026 年 11 月 14 日，第 2 步的部署） | — |
| 用 `infra/up-hosted.ps1` 部署，第 2b 步 | 你的电脑 → Azure `swedencentral`，Web 前端在 `northeurope` | 第一次约 41 min：Azure 资源 11 min 5 s，其中 6 min 23 s 花在拒绝了 Web 前端的那个区域；三个镜像 22 min 24 s；代理 3 min 36 s；Web 前端和检查 3 min 49 s | 不消耗模型 token；镜像仓库、Web 前端和每个代理会话从创建起计费，每小时目录价见 [studio/hosted/README.md](studio/hosted/README.md) |
| 检查托管代理版，第 3 步 | 你的电脑 → Web 前端 → 代理 | 4 min 19 s | **生成 STEP** 的 token 0.29 美元，另加一张概念图 |

数据来源：部署和检查的耗时取自脚本在 2026 年 12 月 26 日写下的回执和报告。那天第一次运行 `infra/up.ps1` 建好了 Azure 资源，但停在最后一个实体上，因为脚本比对英文和中文两次构建时，要求比 OpenCascade 自身的重复精度还严；本版已放宽到合理范围，并清空程序目录重新完整安装了一遍。第一次运行 `infra/up-hosted.ps1` 在第 3 步被中断，由后一次运行接着做完。所以两个总耗时都是各步第一次通过的耗时相加，不是某一次运行的读数。`low` 时网页和 STEP 的耗时各 48 次，来自 2026 年 12 月 24 日的一次模型对比；`medium` 和 `high` 来自 2026 年 12 月 26 日的虚拟机版；`xhigh` 取自已保存示例的 `latency_s` 字段。网页的耗时都不含自检。`xhigh` 的 STEP 耗时里，26 日做的 9 个含自检和修改，另外 11 个不含。实际使用时加上自检的 4 到 8 s，需要修改时再加上改一版的时间。

价格在 2026 年 12 月 26 日读自 Azure Retail Prices API。`gpt-6.3-astra` 在 Data Zone Standard 下每 100 万个输入 token 8.80 美元、输出 token 44 美元，两套部署用的都是它；Global Standard 下是 8 美元和 40 美元，已保存示例的平均费用按它计算；推理 token 按输出计费。图像 token、存储、网络和空闲时间都没有计入。

**为什么推理强度只到 `xhigh`。** Responses API 还接受 `max`。2026 年 12 月 26 日用两档各做了同样的 5 页网页和 5 个实体：`max` 的网页要 916 到 1,413 s，`xhigh` 是 312 到 540 s，画面看不出更好；5 个实体里有 2 个跑了 58 min 后服务端超时，没有做成。

## 操作步骤

按顺序执行下面各步，先在本地离线检查仓库，再把工坊部署到你的订阅、通过 HTTPS 验证，并在用完后删除全部资源。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取代码、运行离线测试、登录 Azure | `git clone ...`、`python -m unittest discover -s tests -v`、`az login` | — |
| 2 | 你的电脑 → Azure | 创建全部资源，把工坊装到一台新虚拟机上 | `./infra/up.ps1 -ResourceGroup <名称> -Location <区域>` | 18 min |
| 2b | 你的电脑 → Azure | 或者不做第 2 步：把工坊作为 Foundry 托管代理运行，前面是 Container Apps 上的 Web 前端 | `./infra/up-hosted.ps1 -ResourceGroup <名称> -Location <区域>` | 41 min |
| 3 | 你的电脑 | 通过 HTTPS 地址检查部署结果 | `./infra/verify.ps1 -ResourceGroup <名称> -Full` | 2 到 4 min |
| 4 | 浏览器 | 登录，打开已保存的示例，做一次实时调用 | `https://thermal-<hash>.<区域>.cloudapp.azure.com/`；第 2b 步：`https://thermal-studio-web.<后缀>.<区域>.azurecontainerapps.io/` | — |
| 5 | 你的电脑 | 删除全部资源 | `./infra/down.ps1 -ResourceGroup <名称>` | 4 min |
| 6 | 你的电脑（可选） | 在本机运行工坊，调用已部署的模型，用于开发 | `python -m uvicorn app:app --env-file .env` | — |

用时随区域和虚拟机规格变化；第 2 步的大部分时间是虚拟机在建 20 个示例的 STEP 实体（加 `-SkipReferenceSolids` 可跳过）。第 2b 步的大部分时间是在数据镜像里做同样的构建。重跑时只重建输入变了的镜像：`studio/static/`、`studio/cache/`、已保存的脚本或参考脚本、`scenarios.py`、`cad_runner.py` 或 `pregen_cad.py` 变了就重建数据镜像，其他改动只重建代码镜像（2026 年 12 月 26 日构建用时 64 s）。

**前提条件。**

- 一个能创建资源组、能分配角色的 Azure 订阅：所有者（Owner），或参与者（Contributor）加基于角色的访问控制管理员（Role Based Access Control Administrator）。模板要给虚拟机的身份在模型资源上分配一个角色。
- 该区域的配额：`gpt-6.3-astra` 每分钟 100K token（Global Standard 或 Data Zone Standard，`up.ps1` 选有空余配额的那种），`gpt-image-2.5-sunburst` 2 个单位（或者用 `-ImageModel` 换一个图像模型，或加 `-SkipImageModel`，这样轨 C、轨 D 不可用），以及虚拟机要用的 4 个 vCPU。`up.ps1` 在创建任何资源之前先检查这三项。
- **装车 / 装机场景** 用 GPT-6.3 部署上的 `web_search` 工具：不需要配额，但 Web IQ 可能产生额外费用；管理员可以在订阅级别关掉这个工具，关掉后渲染改用卡片自带的场景。
- Azure CLI（已用 2.91.0 测试；Bicep 第一次用时自动安装）、PowerShell 7.3 及以上（已用 7.7.0 测试），以及 OpenSSH 客户端里的 `ssh-keygen`，用来生成虚拟机的密钥对。已在 Windows 11 上测试；脚本里没有只能在 Windows 上用的命令，但没有在 macOS 和 Linux 上测试过。
- 本机不需要别的：虚拟机自己从本仓库下载工坊，所有构建都在虚拟机上完成。
- 改做第 2b 步时：区域要提供 Foundry 托管代理（`up-hosted.ps1` 会按它的清单检查，不在清单里就停下），`gpt-6.3-astra` 配额（默认每分钟 100K token），本机有 Python 3.10 及以上：`infra/deploy_agent.py` 用 `azure-ai-projects` 创建代理版本，这个包装在脚本自己建的虚拟环境里。不需要 Docker：镜像在 Azure Container Registry 里构建。所需角色和第 2 步相同。

### 1. 获取代码、运行离线测试并登录

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Thermal-3D-Modeling-Studio
cd Agents/Thermal-3D-Modeling-Studio
python -m unittest discover -s tests -v
az login
az account set --subscription <subscription-id>   # 替换为你要部署到的订阅名称或 ID
```

离线测试预期输出（仅依赖 Python 标准库，无需登录 Azure）：

```text
test_bicep_template_enforces_entra_only_models_and_security (test_offline.InfraAndConfigTests...) ... ok
...
Ran 15 tests in 1.5s

OK
```

执行 `az login` 后预期：`az account show -o table` 显示的是你要部署到的订阅。

### 2. 部署

```powershell
./infra/up.ps1 -ResourceGroup rg-thermal-studio -Location eastus2
```

你会看到类似下面的输出，这里带了参数 `-ImageModel gpt-image-2.5-flare -ImageCapacity 1 -Gpt6Capacity 300`（区域、名称、时间和提交号以你的部署为准；省略了订阅那一行；`up.ps1` 打印的是本机时间，来自虚拟机的缩进行是 UTC 时间）。“kept” 表示 Azure 资源已经建好，重跑时就会这样写。你第一次运行时，第 1 步会列出空余配额和选中的虚拟机规格，第 2 步写着 `created in eastus2`，第 3 步约 4 分钟。

```text
[17:37:57] 1/5 preflight: Azure CLI, sign-in, model quota
   models offered in eastus2: gpt-6.3-astra 2026-12-11, gpt-image-2.5-flare 2026-09-08
   gpt-6.3-astra already deployed (DataZoneStandard, 300K tokens/min): kept
   VM thermal-vm already exists (Standard_D4as_v6): kept
[17:38:20] 2/5 resource group rg-thermal-studio
   exists in eastus2: kept; the resources go to eastus2
[17:38:24] 3/5 Azure resources (infra/main.bicep): AI resource and models, identity and role, network, VM
   thermal-vm at thermal-<hash>.eastus2.cloudapp.azure.com; models on https://thermal-ai-<hash>.openai.azure.com: gpt-6.3-astra (DataZoneStandard), gpt-image-2.5-flare
[17:43:06] 4/5 install on the VM through Run Command (infra/vm-install.sh): the longest step, silent until it ends
   [09:43:13] install log: /var/log/thermal-install.log
   [09:43:13] 1/7 waiting for the first-boot package jobs
   [09:43:14] 2/7 fetching Agents/Thermal-3D-Modeling-Studio/studio from https://github.com/david-xinyuwei/david-share.git at <branch>
   [09:43:16]    commit <commit>
   [09:43:16] 3/7 host setup: packages, Python venv with pinned packages, nginx, certificate for thermal-<hash>.eastus2.cloudapp.azure.com
   [09:43:52]    Python 3.12.3, cadquery 2.8.0
   [09:43:52] 4/7 settings: /opt/thermal-3d-studio/.env
   [09:43:52] 5/7 code, three.js and the systemd service
   [09:43:56] 6/7 building the STEP solids of the 20 saved examples with OpenCascade (no model call)
   [09:51:37]    Chinese part names: done in 461 s
   [09:55:02]    English part names: done in 205 s
   [09:55:02] 7/7 restart and health checks
   [09:55:04] THERMAL_INSTALL=PASS commit=<commit> solids_zh=20 solids_en=20 no_edge_break=none https_from_vm=200 seconds=711
[17:55:26] 5/5 HTTPS check from this machine: https://thermal-<hash>.eastus2.cloudapp.azure.com/healthz
   {"ok":true,"deployment":"gpt-6.3-astra","uptime_s":23}

Thermal 3D Modeling Studio is running
  Open      https://thermal-<hash>.eastus2.cloudapp.azure.com/
  Sign in   user studio; password in ~/.thermal-3d-studio/rg-thermal-studio/portal-password.txt
  Check     ./infra/verify.ps1 -ResourceGroup rg-thermal-studio
  Remove    ./infra/down.ps1 -ResourceGroup rg-thermal-studio
  The VM bills while it runs; the model deployments bill per token.
receipt: ~/.thermal-3d-studio/rg-thermal-studio/up-20261226-173757.json (PASS)
```

它会在这一个资源组里创建：

| 资源 | 名称 | 用途 |
|---|---|---|
| Azure AI 资源及两个模型部署 | `thermal-ai-<hash>`：`gpt-6.3-astra`（版本 2026-12-11）、`gpt-image-2.5-sunburst`（2026-09-08） | 模型；只允许 Microsoft Entra 登录，本地密钥已禁用 |
| 用户分配的托管身份及其角色 | `thermal-vm-identity`，在 AI 资源上具有 **Cognitive Services OpenAI User** 角色 | 让虚拟机不用密钥就能调用模型 |
| 网络 | `thermal-vnet`、`thermal-nsg`（入站只放行 443 和 80）、`thermal-ip`，DNS 名称为 `thermal-<hash>.<区域>.cloudapp.azure.com` | 任何地方都能用 HTTPS 访问；80 端口用于申请 Let's Encrypt 证书和跳转到 HTTPS |
| 虚拟机 | `thermal-vm`：Ubuntu 24.04、4 个 vCPU、64 GB 磁盘、受信任启动 | 运行 nginx 和工坊；规格取该区域对你开放的第一个：`Standard_D4as_v5`、`Standard_D4s_v5`、`Standard_D4ads_v5`、`Standard_D4ds_v5`、`Standard_D4as_v6`、`Standard_D4ads_v6`、`Standard_D4s_v6`、`Standard_D4as_v4`、`Standard_D4s_v4` |

虚拟机上，Run Command 以 root 身份执行 [`infra/vm-install.sh`](infra/vm-install.sh)。它从本仓库下载 `-RepoRef`（默认 `master`）对应的 `studio/`，执行 `studio/deploy/bootstrap_vm.sh`（安装系统包、创建非特权用户 `studio`、按锁定版本建 Python 环境、配置 nginx、申请 Let's Encrypt 证书）和 `studio/deploy/remote_install.sh`（部署代码、three.js 和 systemd 服务），用部署输出写好 `/opt/thermal-3d-studio/.env`，再建出中英文两套 20 个示例的 STEP 实体，整个过程不调用模型。如果 OpenCascade 在给某个实体锐边倒钝时崩溃，安装脚本会不倒钝重建它，并在输出的 `no_edge_break=` 后面写出它的名字；2026 年 12 月 26 日的安装没有遇到。完整日志留在虚拟机的 `/var/log/thermal-install.log`。

`up.ps1` 把状态放在仓库之外的 `~/.thermal-3d-studio/<资源组>/`：`outputs.json`（访问地址和资源名称）、`portal-password.txt`（自动生成的登录密码）、虚拟机的 SSH 密钥对，以及每次运行的回执。对同一个资源组再跑一次，会把虚拟机更新到当前的 `-RepoRef`，密码和已建好的实体保持不变。某一步失败时，脚本停下并说明原因；按提示改好后，重跑同一条命令即可。

| 参数 | 默认值 | 用途 |
|---|---|---|
| `-GptModel`、`-GptModelVersion` | `gpt-6.3-astra`、`2026-12-11` | 部署同系列的另一个模型；`gpt-6-astra`（`2026-09-03`）和 `gpt-6.2-astra`（`2026-11-17`）用同样的设置也能运行 |
| `-Gpt6Capacity` | `100` | 模型的容量，单位为每分钟千 token；100 大约够每分钟发起一次实时生成 |
| `-ImageModel`、`-ImageCapacity` | `gpt-image-2.5-sunburst`、`2` | 默认图像模型没有空余配额时换一个，例如 `gpt-image-2.5-flare` |
| `-SkipImageModel` | 关 | 不部署图像模型；轨 C、轨 D 随之隐藏 |
| `-VmSize` | 上表列表里该区域开放的第一个规格 | 自己指定虚拟机规格 |
| `-PortalPassword` | 自动生成 | 自己设登录密码：`-PortalPassword (Read-Host -AsSecureString)` |
| `-AllowSshFrom` | 不开放 | 只对一个地址开放 SSH（22 端口），例如 `203.0.113.7/32` |
| `-GrantDeployerAccess` | 关 | 同时给你自己的账号模型访问权限，第 6 步要用 |
| `-RepoUrl`、`-RepoRef` | 本仓库，`master` | 安装你自己的 fork 或分支 |
| `-SkipReferenceSolids` | 关 | 不建 20 个示例的 STEP 实体 |

### 2b. 或者：部署成 Microsoft Foundry 托管代理

```powershell
./infra/up-hosted.ps1 -ResourceGroup rg-thermal-hosted -Location swedencentral
```

你会看到类似下面的输出，这里带了参数 `-ImageModel gpt-image-2.5-flare -ImageCapacity 1`（名称、哈希和时间在你的部署里会不同；省略了订阅那一行和构建日志里的 Dockerfile 行）。这个例子里资源组和模型已经建好（写着 “kept”），镜像、代理和 Web 前端正在新建。重跑时，输入没变的镜像不再构建，输出里写着 `already in the registry: not built again`。

```text
[12:20:50] 1/6 preflight: Azure CLI, sign-in, region, model quota, Python
   models offered in swedencentral: gpt-6.3-astra 2026-12-11, gpt-image-2.5-flare 2026-09-08
   gpt-6.3-astra already deployed (DataZoneStandard, 100K tokens/min): kept
   Python: python
[12:21:48] 2/6 resource group rg-thermal-hosted
   exists in swedencentral: kept; the resources go to swedencentral
[12:21:57] 3/6 Azure resources (infra/hosted.bicep, first pass): Foundry resource, project and models, registry, identity, environment, roles
   thermal-ai-<hash>: gpt-6.3-astra (DataZoneStandard), gpt-image-2.5-flare; project https://thermal-ai-<hash>.services.ai.azure.com/api/projects/studio; registry thermalacr<hash>.azurecr.io; web front region northeurope
[12:23:50] 4/6 images, built in the registry: dependencies, data (three.js and the saved solids are built here: the longest part the first time), code
   building thermal3d-base:b-4cba0a11e849 from 4 files, 0.0 MB (log: ~/.thermal-3d-studio/rg-thermal-hosted/build-thermal3d-base-b-4cba0a11e849.log)
   IMPORT_OK cadquery 2.8.0
   building thermal3d-data:d-02cb82e0738c from 180 files, 5.5 MB (log: ~/.thermal-3d-studio/rg-thermal-hosted/build-thermal3d-data-d-02cb82e0738c.log)
   saved solids, Chinese part names: 20 in 495 s
   saved solids, English part names: 20 in 406 s
   BUILD_DATA=PASS three_js_files=15 solids_zh=20 solids_en=20
   building thermal3d-studio:c-412debef1321 from 63 files, 0.8 MB (log: ~/.thermal-3d-studio/rg-thermal-hosted/build-thermal3d-studio-c-412debef1321.log)
   IMPORT_OK studio 22 routes
[12:46:13] 5/6 hosted agent thermal-3d-studio (infra/deploy_agent.py)
   version 1 active
[12:49:49] 6/6 web front (infra/hosted.bicep, second pass) and a check through its public address
   thermal-studio-web at https://thermal-studio-web.<suffix>.northeurope.azurecontainerapps.io (northeurope)
   healthz: {"ok":true,"deployment":"gpt-6.3-astra","uptime_s":8}
   model call through the agent: {"ok":true,"deployment":"gpt-6.3-astra","endpoint_host":"thermal-ai-<hash>.openai.azure.com","actual_model":"gpt-6.3-astra-2026-12-11","latency_s":4.7}

Thermal 3D Modeling Studio is running as a Microsoft Foundry hosted agent
  Open      https://thermal-studio-web.<suffix>.northeurope.azurecontainerapps.io/
  Sign in   user studio; password in ~/.thermal-3d-studio/rg-thermal-hosted/portal-password.txt
  Check     ./infra/verify.ps1 -ResourceGroup rg-thermal-hosted
  Remove    ./infra/down.ps1 -ResourceGroup rg-thermal-hosted
  The web front bills while it runs; each visitor's agent session bills while its compute runs (it stops after
  30 minutes without a request); the models bill per token.
receipt: ~/.thermal-3d-studio/rg-thermal-hosted/up-hosted-20261226-122050.json (PASS)
```

它在同一个资源组里创建：

| 资源 | 名称 | 用途 |
|---|---|---|
| Microsoft Foundry 资源、项目和两个模型部署 | `thermal-ai-<hash>`，项目 `studio`：`gpt-6.3-astra`（版本 2026-12-11）、`gpt-image-2.5-sunburst`（2026-09-08） | 模型，以及代理所属的项目；只接受 Microsoft Entra 登录，本地密钥已禁用 |
| 容器镜像仓库 | `thermalacr<hash>`，Basic，关闭管理员账户 | 存放三个镜像；代理和 Web 前端用各自的身份拉取 |
| 托管代理 | 项目 `studio` 里的 `thermal-3d-studio`：4 个 vCPU、8 GiB，Invocations 和 Responses 两种协议 | 运行 `studio/app.py` 和 OpenCascade；只有镜像或设置变了才创建新版本 |
| Container Apps 环境和应用 | `thermal-env-<区域>`、`thermal-studio-web`：1 个 vCPU、2 GiB，一个副本，只用 HTTPS | Web 前端 |
| 用户分配的托管身份 | `thermal-front-id` | Web 前端的身份 |
| 角色分配 | 镜像仓库上的 **AcrPull**（Web 前端、项目和 Foundry 资源）；项目上的 **Foundry Agent Consumer**（Web 前端）；Foundry 资源上的 **Cognitive Services OpenAI User**（代理）；Foundry 资源上的 **Foundry User**（你） | 每一部分只做自己的事，不用密钥 |

镜像由 `az acr build` 从脚本准备的三个构建上下文构建：`thermal3d-base`（Python 3.12、OpenCascade 需要的系统库、固定版本的包）、`thermal3d-data`（three.js，每个文件都按固定的 SHA-256 校验；40 份已保存的 3D 网页；20 个示例的中英文 STEP 实体，在镜像里建出）和 `thermal3d-studio`（代码）。每个标签是构建上下文的哈希，所以重跑只重建变了的部分。完整的构建日志写在状态目录里。

`up-hosted.ps1` 和 `up.ps1` 一样把状态放在 `~/.thermal-3d-studio/<资源组>/`：`outputs.json`、`portal-password.txt`、`session-secret.txt`、构建日志、`deploy_agent.py` 用的虚拟环境，以及每次运行的回执。用同一个资源组再跑一次，就把当前代码部署上去，密码保留。Container Apps 有时在某个区域建不了新环境（`ManagedEnvironmentCapacityHeavyUsageError`；2026 年 12 月 13 日、14 日和 26 日的 Sweden Central 就是这样）。脚本这时把 Web 前端放到清单里的下一个区域（`northeurope`、`westeurope`、`francecentral`、`uksouth`、`eastus2`、`eastasia`），并在以后的运行里沿用。前端只转发请求，所以换区域只多出网络时间，不多出算力。

| 参数 | 默认值 | 用途 |
|---|---|---|
| `-Location` | `swedencentral` | Foundry 资源、代理和镜像仓库所在的区域 |
| `-FrontLocation` | `-Location`，再按上面的清单 | 自己指定 Web 前端的区域 |
| `-GptModel`、`-GptModelVersion`、`-GptCapacity` | `gpt-6.3-astra`、`2026-12-11`、`100` | 模型部署及其容量（千 token/分钟） |
| `-ImageModel`、`-ImageCapacity` | `gpt-image-2.5-sunburst`、`2` | 默认图像模型没有空余配额时换一个 |
| `-SkipImageModel` | 关 | 不部署图像模型；渲染图和概念图不可用 |
| `-AgentCpu` | `4` | 代理的 vCPU 数（`1`、`2`、`4` 或 `8`）；内存是它的两倍（GiB） |
| `-PortalPassword` | 自动生成 | 自己指定登录密码：`-PortalPassword (Read-Host -AsSecureString)` |

### 3. 检查部署结果

```powershell
./infra/verify.ps1 -ResourceGroup rg-thermal-studio          # 只让模型回一个 64 token 以内的短答，没有其他模型输出
./infra/verify.ps1 -ResourceGroup rg-thermal-studio -Full    # 另外实时生成一次 STEP、生成一张概念图
```

加上 `-Full`，你会看到类似下面的输出（耗时、文件大小和 token 数每次都不同）：

```text
PASS  healthz over HTTPS                 {"deployment":"gpt-6.3-astra","uptime_s":24}
PASS  HTTP redirects to HTTPS            {"status":308,"location":"https://thermal-<hash>.eastus2.cloudapp.azure.com/"}
PASS  wrong password is rejected         {"status":401}
PASS  sign in                            {"user":"studio","role":"visitor"}
PASS  20 scenarios                       {"scenarios":20}
PASS  pre-generated STEP solids (zh)     {"solids":20}
PASS  pre-generated STEP solids (en)     {"solids":20}
PASS  model round trip (managed identity) {"deployment":"gpt-6.3-astra","actual_model":"gpt-6.3-astra-2026-12-11","latency_s":3.7}
PASS  Generate STEP live (model + OCCT)  {"attempts":1,"latency_s":74.8,"occt_s":14.0,"solids":4,"faces":391,"mass_kg":"1.571","step_bytes":1903785,"reasoning_effort":"low","prompt_tokens":4779,"completion_tokens":3325,"reasoning_tokens":74,"saved":"~/.thermal-3d-studio/rg-thermal-studio/verify-live.step"}
PASS  concept image (gpt-image)          {"png_bytes":1261771,"latency_s":9.7,"model":"gpt-image-2.5-flare","saved":"~/.thermal-3d-studio/rg-thermal-studio/verify-concept.png"}

10 of 10 checks passed; report: ~/.thermal-3d-studio/rg-thermal-studio/verify-20261226-175527.json
```

所有检查都走公网 HTTPS 地址：健康检查、HTTP 跳转到 HTTPS、错误密码被拒绝、登录、20 个场景、每个场景中英文两套预生成实体、通过虚拟机托管身份调用一次模型；加 `-Full` 时再实时 **生成 STEP**（并下载 STEP 文件）和生成一张 gpt-image 概念图。STEP 那一行的 `"attempts":2` 表示第一版改过一次，原因是报错或自检发现了问题（见[结果 7](#结果-7自检)）。报告 `verify-<时间>.json` 写在状态目录里；全部通过时退出码为 0。做了第 2b 步时，同一条命令检查的是 Web 前端的地址：模型调用在代理里用代理的身份完成，**生成 STEP** 在代理里跑 OpenCascade，Container Apps 对 HTTP 请求返回 301（虚拟机上是 308）。

### 4. 使用

1. 打开 `outputs.json` 里的地址，用户名 `studio`，密码在 `portal-password.txt` 里。
2. 点一张场景卡片。徽标先显示 **预生成示例**，实体出现后变成 **预生成 B-rep 实体（与 STEP 一致）**；来源栏写着「当前模型：预生成示例（本次未调用 GPT-6.3）」：已保存的 3D 网页和它的 STEP 实体直接打开，不调用模型。
3. 点 **实时调用 GPT-6.3**。回答返回后，来源栏换成本次实时请求的 ID。要等多久取决于页面上选的推理强度：`low`（默认，来自 `.env.example`）、`medium`、`high` 或 `xhigh`，这是 gpt-6.3-astra 接受的取值，它不支持 `none`。如果部署拒绝所选取值，工坊改发部署接受的下一档，来源栏显示实际使用的取值。一页的耗时：`low` 1 到 2 分钟，`medium` 约 2 分钟，`high` 3 到 4 分钟，`xhigh` 4 到 9 分钟。随后进度行显示「自检：正在检查画面，有问题会自动修改」，对话里写明结果，例如「自检通过：画面里没有发现明显问题。」
4. 点 **生成 STEP**。「CAD 实体」页显示尝试次数、每一版的自检、OCCT 耗时和 B-rep 数据，可以下载 STEP、STL 和 CadQuery 脚本。
5. 在 **渲染图** 标签页选好 **风格**，点 **生成渲染图**。选 **装车 / 装机场景** 时，进度行先显示「联网检索这类零件的真实应用场景（Responses API · web_search）…」，再显示找到的场景和来源；点 **查看提示词**，会在发给 gpt-image-2.5 的提示词下面再看到它们。

虚拟机开着就计费。`az vm deallocate -g <资源组> -n thermal-vm` 停止计算资源的计费，`az vm start` 再启动，地址不变，工坊自动启动。模型部署按 token 计费，工坊空闲时模型侧不产生费用。做了第 2b 步就没有虚拟机：Web 前端运行期间计费，每位访客的代理会话在算力运行期间计费；会话最后一次请求 30 分钟后算力停止，下一次请求时再启动。

### 5. 删除

```powershell
./infra/down.ps1 -ResourceGroup rg-thermal-studio
```

它先让你输入资源组名称确认（加 `-Yes` 跳过），然后删除资源组，清除处于软删除状态的 AI 资源，使它的名称和配额重新可用，检查确实没有残留，最后删掉状态目录里的密码、会话密钥和密钥对。它也按同样方式删除第 2b 步的部署；这一删除还没有实际运行过。输出示例取自 2026 年 11 月 14 日删除第 2 步部署的那次运行（加了 `-Yes`）：

```text
deleting resource group rg-thermal-studio (several minutes)
[15:30:38] resource group deleted: rg-thermal-studio
[15:31:26] AI resource purged: thermal-ai-<hash> (eastus2)
[15:31:40] nothing left: group rg-thermal-studio gone, no soft-deleted AI resource of it
receipt: ~/.thermal-3d-studio/rg-thermal-studio/down-20261114-152717.json (PASS)
```

### 6. 可选：在本机运行工坊

用于开发，调用第 2 步部署的模型。先用 `-GrantDeployerAccess` 跑一次 `up.ps1`：它给你自己的账号在 AI 资源上分配 **Cognitive Services OpenAI User** 角色。

需要 Python 3.11 或 3.12，虚拟环境约占 1.4 GB 磁盘。CadQuery 的内核包 `cadquery-ocp` 7.9.3.1.1 提供 Windows x64、macOS（Intel 和 Apple 芯片）、Linux（x64 和 Arm64）的 wheel；Windows on Arm 上请用 x64 版 Python，它以仿真方式运行。已在 Windows 11 Arm 版上用 x64 Python 3.11.9 测试；虚拟机上用的是 Ubuntu 24.04 自带的 Python 3.12。

```powershell
cd studio
py -3.11 -m venv .venv                      # Linux/macOS：python3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1                # Linux/macOS：source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt -c deploy/constraints.txt
python ../tools/vendor_three.py             # three.js r160，按锁定的哈希校验
python pregen_cad.py                        # 20 个示例的 STEP 实体，不调用模型
python pregen_cad.py --lang en              # 同一批实体，英文部件名
$o = Get-Content ~/.thermal-3d-studio/rg-thermal-studio/outputs.json | ConvertFrom-Json
(Get-Content .env.example) -replace '^AOAI_ENDPOINT=.*', "AOAI_ENDPOINT=$($o.aiEndpoint)" `
  -replace '^AOAI_IMAGE_DEPLOYMENT=.*', "AOAI_IMAGE_DEPLOYMENT=$($o.imageDeployment)" | Set-Content .env
# 编辑 .env：PORTAL_PASSWORD 和 PORTAL_SESSION_SECRET
python -m uvicorn app:app --host 127.0.0.1 --port 3005 --env-file .env
```

预期：pip 最后输出 `Successfully installed ... cadquery-2.8.0 ... fastapi-0.141.1 ...`；three.js 输出 `three.js 0.160.0: 15/15 files verified in ...`；两次构建每个场景各输出一行 `[<id>] OK`，并以 `done. failed: none` 结束；最后输出 `Uvicorn running on http://127.0.0.1:3005`。如果内核在给某个实体锐边倒钝时崩溃，在构建英文部件名之前，先关掉锐边倒钝单独建它（`CAD_EDGE_FINISH=0 python pregen_cad.py <id>`）。打开 `http://127.0.0.1:3005`，用法同第 4 步。不设 `AZURE_CLIENT_ID` 时，后端从你的 `az login` 取 Entra 令牌。`.env` 不进 Git，浏览器也拿不到它。测试和每个测试查什么，见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

### 某一步停下来时

| 你看到 | 怎么做 |
|---|---|
| `Not signed in to Azure: run az login (and az account set --subscription <id>) first.`（`infra/up.ps1`） | 先执行 `az login`，用 `az account set --subscription <subscription-id>` 选中目标订阅，再重跑 `infra/up.ps1`。 |
| `Model <name> version <ver> is not offered in <region>.`（`infra/up.ps1`） | 换一个提供该模型版本的 `-Location`；图像模型也可以改用 `-ImageModel` / `-ImageModelVersion` 或加 `-SkipImageModel`（关闭轨 C、轨 D）。 |
| `No free gpt-6.3-astra quota for 100 K tokens/min in <region>` 或 `No free gpt-image-2.5-sunburst quota in <region>`（`infra/up.ps1`） | 调低 `-Gpt6Capacity`、换 `-Location` 或申请配额；图像模型可以调低 `-ImageCapacity`、用 `-ImageModel` 换一个（例如 `gpt-image-2.5-flare`）或加 `-SkipImageModel`。 |
| `None of these VM sizes is offered to this subscription in <region>`（`infra/up.ps1`） | 运行 `az vm list-skus -l <region> -o table`，挑一个当前订阅可用的 4 vCPU x64 规格并通过 `-VmSize` 传入，或换 `-Location`。 |
| `ssh-keygen not found: install the OpenSSH client or pass -SshPublicKeyPath`（`infra/up.ps1`） | 安装 OpenSSH 客户端让 `ssh-keygen` 可用，或用 `-SshPublicKeyPath` 指定已有的公钥文件。 |
| `The password needs 12-128 characters from A-Z a-z 0-9 . _ ~ @ % + = , -`（`infra/up.ps1`） | 传入长度 12–128 且只含上述字符的 `-PortalPassword`，或不传该参数由 `up.ps1` 自动生成。 |
| `the install on the VM did not finish` 或 `THERMAL_INSTALL=FAIL`（`infra/up.ps1`、`infra/vm-install.sh`） | 查看虚拟机上的 `/var/log/thermal-install.log`（必要时用 `-AllowSshFrom <your-ip>/32` 开放 SSH），修完失败步骤后重跑同一条 `up.ps1` 命令，已有密码和已建实体都会保留。 |
| `failed in the edge-break pass: <id>`（`infra/vm-install.sh`） | 不用处理：OpenCascade 在给这个实体锐边倒钝时崩溃，安装脚本会保持锐边重建它。第 6 步在本机构建时，先执行 `CAD_EDGE_FINISH=0 python pregen_cad.py <id>`，再运行 `pregen_cad.py --lang en`。 |
| `No .../outputs.json: run infra/up.ps1 -ResourceGroup <name> first.`（`infra/verify.ps1`） | 先在本机运行 `infra/up.ps1`，或用 `-StateDir` 指向保存着 `outputs.json` 和 `portal-password.txt` 的状态目录。 |
| `Hosted agents are not offered in <region>. Pick -Location from: ...`（`infra/up-hosted.ps1`） | 从提示里的清单选一个 `-Location`。 |
| `Python 3.10 or later not found (python3, python or py -3)`（`infra/up-hosted.ps1`） | 安装 Python 3.10 或更高版本，再运行同一条命令。 |
| `az acr build <image> failed (exit 1); full log: <file>`（`infra/up-hosted.ps1`） | 打开日志：最后几行写着失败的 Dockerfile 步骤。再运行同一条命令，已建好的镜像会保留。 |
| 清单里每个区域都报 `ManagedEnvironmentCapacityHeavyUsageError`（`infra/up-hosted.ps1`） | 用 `-FrontLocation <区域>` 指定一个此刻 Container Apps 能建环境的区域，或者稍后再跑。 |
| `the agent's model call did not succeed within 10 minutes`（`infra/up-hosted.ps1`） | 角色分配有时生效更慢：再运行同一条命令。仍然失败就检查代理的身份是否在 Foundry 资源上有 **Cognitive Services OpenAI User**。 |
| `still present: group=..., soft-deleted AI resources=...`（`infra/down.ps1`） | 重跑 `./infra/down.ps1 -ResourceGroup <name>`，或用 `az cognitiveservices account purge` 清除软删除的 AI 资源以释放名称和配额。 |
