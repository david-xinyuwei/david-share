# 热管理 3D 建模工坊：Azure OpenAI GPT-6 Astra 写建模代码，OpenCascade 出 STEP

[![Model](https://img.shields.io/badge/model-GPT--6%20Astra%202026--09--03-0078D4)](#目的)
[![Deploy](https://img.shields.io/badge/deploy-Bicep%20%2B%20one%20script-0078D4)](#操作步骤)
[![CAD kernel](https://img.shields.io/badge/CAD-CadQuery%202.8%20%C2%B7%20OpenCascade-0078D4)](#本页用到的术语)
[![Scenarios](https://img.shields.io/badge/scenarios-15%20%C2%B7%20English%20%2B%20Chinese-0078D4)](#实现效果)
[![Offline tests](https://img.shields.io/badge/offline%20tests-14%20repo%20%2B%2088%20Python%20%2B%2039%20Node-0078D4)](docs/TESTING_CN.md)

作者：Xinyu Wei · [English](README.md)

## 目的

热管理研发工程师开一个新零件，手里往往只有一句话或一张二维图纸：「320 × 180 × 12 mm 的铝制水冷板，6 道 S 形流道」、一个电子膨胀阀阀体、一个带泵和阀的集成模块。打开 SolidWorks 之前，团队想先把这个想法转起来看看，估一下质量和换热面积，对比两个版本，再拿去评审。文生图、文生网格模型给出的是一张图或一个网格，没有尺寸、没有质量，也没有 STEP 文件。

这个工坊换了个做法：让 Microsoft Foundry 上的 **GPT-6 Astra** 写代码，而不是画图。**轨 A** 里它写一整页 three.js 代码，浏览器渲染成可交互的概念模型；**轨 B** 里它写一段 CadQuery 脚本，由 **OpenCascade** 内核建成 STEP 实体，体积和质量按精确几何算出。图像模型只用来出展示图（轨 C、轨 D）。

工坊由本仓库替你部署。一个脚本 `infra/up.ps1` 创建 Azure 资源（模型部署、托管身份及其角色、网络和一台 Ubuntu 虚拟机），把工坊装到虚拟机上并通过 HTTPS 对外服务；`infra/verify.ps1` 从外部检查部署结果，`infra/down.ps1` 删除全部资源（见[操作步骤](#操作步骤)）。第二个脚本 `infra/up-hosted.ps1` 不用虚拟机部署同一套工坊：作为 Microsoft Foundry 托管代理（hosted agent）运行，前面放一个 Azure Container Apps 上的 Web 前端（见[第 2b 步](#2b-或者部署成-microsoft-foundry-托管代理)）；同样用 `verify.ps1` 检查、`down.ps1` 删除。

本仓库回答六个问题：

1. **GPT-6 Astra** 能不能写出可交互的 three.js 概念模型，并由 **OpenCascade**（通过 CadQuery）把同一个零件建成精确 STEP 实体和对齐的渲染图？
2. 工坊能不能开箱覆盖多种工程零件，而且不必先调用实时模型就能打开查看？
3. 工程师能不能在浏览器里直接剖切并隔离查看 B-rep 实体的内部流道和单个部件？
4. 能不能用单个脚本把整套工坊部署到 Azure、通过 HTTPS 验证全链路，并彻底清理？
5. 渲染图能不能把零件画在它真实的安装位置——由联网检索找到，而不是人工写死的场景？
6. 同一套工坊能不能不用虚拟机、作为 Microsoft Foundry 托管代理运行，并通过同样的检查？

六个问题的答案在[实现效果](#实现效果)。要在自己的订阅里部署、检查和删除这套工坊，按[操作步骤](#操作步骤)做。每层测试查什么见 [docs/TESTING_CN.md](docs/TESTING_CN.md)，第三方许可和图片来源见 [NOTICE.md](NOTICE.md)。

| 交付内容 | 位置 | 用途 |
|---|---|---|
| 自动化部署 | `infra/`：`main.bicep`、`up.ps1`、`verify.ps1`、`down.ps1`、`vm-install.sh` | 创建全部 Azure 资源和虚拟机，安装工坊并通过 HTTPS 对外服务，从外部检查，最后删除 |
| 托管代理版 | `infra/`：`hosted.bicep`、`up-hosted.ps1`、`deploy_agent.py`；`studio/hosted/` | 不用虚拟机，把同一套工坊作为 Microsoft Foundry 托管代理运行，前面是 Azure Container Apps 上的 Web 前端；两部分的分工和实测见 [studio/hosted/README.md](studio/hosted/README.md)（英文） |
| 工坊应用 | `studio/`：FastAPI 后端 + 浏览器前端 | 应用本体；15 张场景卡片分两组（热管理部件、笔记本制造），中英文界面 |
| 提示词与输出契约 | `studio/scenarios.py`、`studio/app.py` 里的 `CAD_PROMPT` | 看清 GPT-6 收到的规则：three.js 网页分四个标记区块输出，CadQuery 脚本要定义 `PARTS` / `MATERIALS` |
| CAD 执行器 | `studio/cad_runner.py` | 安全执行模型写的 CadQuery：白名单检查、单独进程、导出 STEP / STL / GLB、自动锐边倒钝 |
| 15 个 CadQuery 参考脚本 | `studio/cad_examples/`、`studio/cad_examples_en/` | 不调用模型就能建出 15 个 STEP 实体；`coldplate.py` 同时是 GPT-6 提示词里的示例 |
| 30 份已记录的 GPT-6 回答 | `studio/cache/` | 不调用 Azure 也能秒开每个场景 |
| 虚拟机安装脚本 | `studio/deploy/` | `infra/vm-install.sh` 在虚拟机上调用的主机初始化和安装脚本，以及 nginx 和 systemd 配置；`deploy.ps1` 通过 SSH 把本地工作副本推到已有的虚拟机 |
| 测试 | `tests/test_offline.py`、`studio/tests/` | 离线检查你的副本；每层测试查什么，见 [docs/TESTING_CN.md](docs/TESTING_CN.md) |

开始之前要知道五点（含这个工坊不是什么）：

- 端到端部署和验证记录于 2026 年 11 月 14 日在 `eastus2` 完成，测试版本为 `gpt-6-astra`（`2026-09-03`）、`gpt-image-2.5-sunburst`（`2026-09-08`）、CadQuery `2.8.0`（`cadquery-ocp` `7.9.3.1.1`）、Azure CLI `2.92.0` 和 Windows 11 上的 PowerShell `7.7.0`（记录在[提交 `ebc1f61e` 中的 `docs/TESTING_CN.md`](https://github.com/david-xinyuwei/david-share/blob/ebc1f61e674ff61f618209369902da7c37691b15/Agents/Thermal-3D-Modeling-Studio/docs/TESTING_CN.md#部署记录)；`infra/*.ps1` 未在 macOS 和 Linux 上测试）；[`studio/cache/`](studio/cache/) 中的 30 份已记录 GPT-6 回答采集于 2026 年 9 月 9–12 日。`studio/` 里的工坊代码于 2026 年 12 月 13 日更新（渲染风格、**装车 / 装机场景** 前的联网检索、可选的 MAI 渲染图标签页）；`infra/` 和安装流程没有变，所以没有重做上面的部署：更新后的代码用离线测试检查过，并在一套运行 gpt-6.2-astra 的已有部署上端到端跑通。托管代理版于 2026 年 12 月 14 日用 `infra/up-hosted.ps1` 在 `swedencentral` 端到端部署，Web 前端在 `northeurope`，模型为 `gpt-6.2-astra`（`2026-11-17`）（见[结果 6](#结果-6作为-microsoft-foundry-托管代理运行)）。
- 轨 A 模型旁边的工程量是 GPT-6 自己估的。轨 B 的体积、质量、包络和表面积是精确计算的，但算的是 GPT-6（或参考脚本）按描述重建的实体：没有公差和图纸的概念件，不是经过校核的设计。
- gpt-image 出的图是示意图，模型可能改动比例和细节。轨 C 里和 STEP 对得上的是工程渲染图。
- **装车 / 装机场景** 把零件放到联网检索找到的真实安装位置，但场景仍然是图像模型画的：周围环境只说明零件装在哪里，不对应某一款具体产品。页面会在提示词下面列出检索来源。
- 一次实时调用要等几分钟并按 token 计费。虚拟机运行期间按小时计费；托管代理版里，Web 前端运行期间计费，每位访客的代理会话在算力运行期间计费。浏览 15 个已记录的示例不调用任何模型。

| 职责 | Microsoft Foundry | 本仓库 | 你 |
|---|---|---|---|
| 模型 | 运行 GPT-6 Astra、gpt-image-2.5、Responses API 的联网检索工具，以及可选的 MAI-Image-2.6 和 MAI-Image-2.7 | 提示词和输出契约；`infra/main.bicep` 或 `infra/hosted.bicep` 创建模型部署 | 配额；支付 token 费用 |
| 运行工坊 | 运行托管代理的容器，每个登录的浏览器一个沙箱（托管代理版） | 应用、CAD 执行器，以及创建虚拟机并安装工坊、或构建镜像并创建托管代理和 Web 前端的部署脚本 | 一个能创建资源、能分配角色的 Azure 订阅；虚拟机、或 Web 前端和代理会话运行期间的费用 |
| 工程决策 | — | 生成实体的精确 B-rep 数据 | 设计评审、公差、发布 |

<img src="images/architecture-zh.png" width="900" alt="系统架构：四条轨经过浏览器、Azure 虚拟机和 Microsoft Foundry。轨 A：浏览器运行 GPT-6 写的 three.js 网页，后端组装提示词并流式转发 GPT-6 Astra 的回答。轨 B：CAD 执行器检查并执行 GPT-6 写的 CadQuery 脚本，由 OpenCascade 导出 STEP。轨 C：gpt-image-2.5 重画截图，工程渲染器直接渲染 STEP 网格、不调模型。轨 D：gpt-image-2.5 或 MAI-Image-2.6 出概念图。模型调用使用虚拟机的托管身份。">

图里画的是：四条轨各经过哪些组件、哪些代码是我们写的、各调用哪个模型；图中的虚拟机和 Foundry 一侧都由 `infra/up.ps1` 创建。这是原创解释图。图上没画：**装车 / 装机场景** 出图前要先做的那次联网检索（见下面第 3 条）。

### 一次请求怎么走

1. **轨 A：3D 模型。** 浏览器把对话发到 `/api/generate`。后端加上系统提示词（输出契约 + 该场景的建模规范），通过 SSE 把 GPT-6 Astra 的回答流式转给浏览器。GPT-6 按四个标记区块输出：`<<<SUMMARY>>>` 摘要、`<<<HTML>>>` 里一整页 three.js 代码、`<<<METRICS>>>` 里 JSON 格式的工程量，以及 3 条后续建议。HTML 区块一结束，浏览器就在沙箱 iframe 里开始渲染，工程量接着往下流。对话里保留最近 3 轮模型回答，所以说「流道改成 8 道」就是在上一版上改。
2. **轨 B：CAD 实体。** 点 **生成 STEP**，同一个零件（你的需求、GPT-6 的摘要、three.js 网页里的 `const P = {...}` 参数块）发到 `/api/cad`。GPT-6 写一段 CadQuery 脚本。`cad_runner.py` 先解析，白名单之外的一律拒绝（只允许 `cadquery`、`math` 等少数标准模块，不允许 `open`、`exec` 和导出函数），再放进一个不带服务器 Azure 配置的单独 Python 进程执行，用 R0.3–1.2 mm 圆角给锐边倒钝，导出 `model.step`（带部件名的装配体）、`model.stl`、`model.glb` 和 `parts.json`。体积、质量、包络和表面积由 OpenCascade 按精确几何计算。脚本报错时，错误信息回传给 GPT-6 改写，最多 3 次。
3. **轨 C：渲染图。** **生成渲染图** 把当前 3D 视图的 WebGL 截图交给 gpt-image-2.5（`images.edit`），按旁边选的 **风格** 重画：**工作室产品图**、**展会灯光**、**爆炸图海报**、**剖切示意** 或 **装车 / 装机场景**。画的不是实物零件的卡片（APS 智能排程）上，需要实物的几种风格会变灰。选 **装车 / 装机场景** 时，后端先让 GPT-6 部署通过 Responses API 的 `web_search` 工具查这类零件实际装在哪里，把返回的一小段场景写进图像提示词，页面同时显示这段场景和来源。每张卡片可以限定检索范围（`studio/scenarios.py` 里的 `web_search`）；检索失败时改用卡片自带的场景。设置了 `MAI_RENDER_MODEL` 时，**MAI 渲染图** 标签页把同一张截图交给 MAI-Image-2.7。工程渲染图则用 three.js 直接画 STEP 的网格，和 STEP 轮廓线用的是同一个相机，所以两者重合，全程不经过图像模型。
4. **轨 D：概念图。** 还没有 3D 的时候，一句话先变成一张概念图（gpt-image-2.5，或可以先上网检索再画的 MAI-Image-2.6）；点 **用这张图建 3D** 就把它作为参考图附到轨 A 的请求里。
5. **方案书。** **生成方案书** 用 python-docx 把需求、截图、工程量和 STEP 信息排成 Word 文档，再调用一次 GPT-6 写方案要点、风险和下一步。
6. **登录与密钥。** 访客登录工坊后，所有模型调用都走服务器自己的连接。虚拟机上，后端用托管身份换取 Microsoft Entra 令牌；托管代理里用代理自己的身份；本机用 `az login`。浏览器拿不到任何密钥或令牌。

### 两种运行方式：虚拟机或 Microsoft Foundry 托管代理

两种方式运行同一份 `studio/` 代码，页面也一样；区别在于后端跑在哪里、浏览器怎么访问到它。

| 运行方式 | 虚拟机：`infra/up.ps1`（第 2 步） | Microsoft Foundry 托管代理：`infra/up-hosted.ps1`（第 2b 步） |
|---|---|---|
| `studio/app.py` 跑在哪里 | Ubuntu 24.04 虚拟机上的 systemd 服务，前面是 nginx | Microsoft Foundry Agent Service 以托管代理方式运行的容器里：每个登录的浏览器一个沙箱（4 个 vCPU、8 GiB） |
| 浏览器打开的是 | 虚拟机的 HTTPS 地址 | Azure Container Apps 上的 Web 前端：它提供页面、登录和预生成示例，把每个实时请求转给代理 |
| 调用模型的身份 | 虚拟机的托管身份 | 代理自己的身份；Web 前端的身份只能调用代理 |
| 实时运行写出的文件（STEP、渲染图） | 虚拟机磁盘 | 会话自己的存储 |
| 代码怎么到位 | 虚拟机从本仓库下载 `studio/`，自己建 15 个参考实体 | 在你的 Azure Container Registry 里构建的三个镜像：依赖、数据（three.js 和 15 个参考实体）、代码 |
| 没人用时什么在计费 | 虚拟机 | Web 前端的一个副本；代理会话在最后一次请求 30 分钟后停止算力 |

```mermaid
flowchart LR
    B["浏览器"] -->|"HTTPS，登录 Cookie"| F["Web 前端<br/>Azure Container Apps<br/>studio/hosted/front_main.py"]
    F -->|"POST invocations，Entra 令牌<br/>角色 Foundry Agent Consumer<br/>每个登录的浏览器一个会话"| A["托管代理 thermal-3d-studio<br/>Microsoft Foundry Agent Service<br/>studio/hosted/agent_main.py 运行 studio/app.py"]
    A -->|"代理身份的 Entra 令牌<br/>角色 Cognitive Services OpenAI User"| M["模型部署<br/>gpt-6.2-astra、gpt-image-2.5-sunburst"]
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
| 推理强度（reasoning effort） | GPT-6 回答前思考多久：gpt-6-astra 接受 `low`、`medium`、`high`、`xhigh`。`.env.example` 把服务器默认值设为 `low`；发送按钮旁的下拉框可以按次修改 |
| SSE（服务器推送事件） | 后端把 token、进度和心跳持续推给浏览器的通道 |
| Bicep | Azure 用来声明资源的语言；`infra/main.bicep` 列出工坊需要的全部资源 |
| 托管身份（managed identity） | Azure 分配给虚拟机的身份。工坊用它换取 Microsoft Entra 令牌来调用模型，所以任何地方都不存密钥 |
| Run Command | 通过 Azure 控制面在虚拟机里执行脚本；`up.ps1` 用它安装工坊，不需要 SSH 连接 |
| 托管代理（hosted agent） | Microsoft Foundry Agent Service 替你运行的容器镜像；每个会话有自己的沙箱和存储，调用方带 Microsoft Entra 令牌通过 Foundry 项目的端点访问它 |
| Invocations 协议 | 托管代理处理普通 HTTP 请求的协议：调用方把请求体 POST 到代理的 `invocations` 端点，代理的回答原样返回，包括流式输出 |
| Azure Container Apps | Azure 的无服务器容器服务；托管代理版的 Web 前端跑在这里 |

## 实现效果

六个结果：

1. [四条轨产出与两段讲解录屏](#结果-1四条轨产出与两段讲解录屏)：两段英文讲解录屏（预生成示例和一次实时请求），以及热管理集成模块的四条轨对比（OCCT 实体含 20 层板式换热器板片）。
2. [更多场景](#结果-2更多场景)：覆盖 2 个行业组的 15 个场景，附带 30 份已记录的 GPT-6 回答和中英文各 15 个 CadQuery 参考脚本。
3. [实体可以怎么看](#结果-3实体可以怎么看)：剖切平面与独显选中直接作用在 320 × 180 × 12 mm 电池水冷板 STEP 导出的 GLB 网格上。
4. [自动化 Azure 部署、外部验证与离线检查](#结果-4自动化-azure-部署外部验证与离线检查)：`infra/up.ps1` 约 14 min 部署后，`infra/verify.ps1 -Full` 全部 10 项 HTTPS 检查通过（10 / 10），虚拟机建出中英文各 15 个 STEP 实体，另有 14 项仓库离线测试、88 个 Python 单元测试和 39 个 Node 前端测试。
5. [渲染风格与装机场景](#结果-5渲染风格与装机场景)：电子膨胀阀同一张 3D 截图按 5 种渲染风格中的 4 种出图；装机场景先联网检索这类阀实际装在哪里，引用了 6 份资料。
6. [作为 Microsoft Foundry 托管代理运行](#结果-6作为-microsoft-foundry-托管代理运行)：由 `infra/up-hosted.ps1` 部署，不用虚拟机；通过 Container Apps 上的 Web 前端，`infra/verify.ps1 -Full` 全部 10 项检查通过，七步浏览器走查 7 步全部通过，用时 178.4 s。

数据来源：[`studio/cache/`](studio/cache/) 中的 30 份已记录 GPT-6 回答采集于 2026 年 9 月 9–12 日；中英文各 15 个参考 CadQuery 脚本在 [`studio/cad_examples/`](studio/cad_examples/) 和 [`studio/cad_examples_en/`](studio/cad_examples_en/)；未经修饰的截图、渲染图和架构图在 [`images/`](images/)（来源与第三方许可见 [`NOTICE.md`](NOTICE.md)）；部署、验证和清理数据来自 2026 年 11 月 14 日在 `eastus2` 对 [`infra/`](infra/) 的端到端运行；three.js r160 的 SHA-256 锁定清单在 [`tools/vendor_three.py`](tools/vendor_three.py)；[结果 5](#结果-5渲染风格与装机场景) 的渲染风格图来自同一张 3D 截图，由 gpt-image-2.5 在 2026 年 11 月 10 日和 12 月 12–13 日生成，引用的场景和检索耗时来自 2026 年 12 月 13 日的联网检索；[结果 6](#结果-6作为-microsoft-foundry-托管代理运行) 来自 2026 年 12 月 14 日 `infra/up-hosted.ps1`、`infra/verify.ps1 -Full` 和浏览器走查的运行；全部测试层——`tests/` 下的仓库离线测试和 [`studio/tests/`](studio/tests/) 下的应用测试——说明见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：四条轨产出与两段讲解录屏

**视频。** 两段英文讲解。两段都是工坊的录屏，经过剪辑，配了旁白和字幕。

*预生成示例。* 先讲架构，再打开保存好的 GPT-6 网页和预生成的 STEP 实体，全程不调用模型：电子膨胀阀的 three.js 网页和 GPT-6 写的代码、剖切开的 OCCT 实体、叠上 STEP 轮廓的 gpt-image 效果图与工程渲染图、四通阀的减铜方案对比，以及从图纸重建 3D。视频讲的是热管理组的卡片；架构图是剪进录屏之间的。

https://github.com/user-attachments/assets/66148365-f3aa-44a7-a129-cef898e68cb3

*实时生成。* 向部署在 Azure 虚拟机上的工坊实时发出一个请求：电池水冷板的一个改型。GPT-6 Astra 流式写出 three.js 网页，**生成 STEP** 让它写 CadQuery 脚本、由 OpenCascade 建出实体，**生成渲染图** 调用 gpt-image-2.5。所有等待都按真实时间播放，没有剪掉。这是演示，不是测量。

https://github.com/user-attachments/assets/7ee81aaa-a5f8-46e3-aae7-0410739226ed

下面是 15 个场景之一「热管理集成模块」在工坊里的样子。截图和工程渲染图拍自预生成示例，没有调用模型；gpt-image 效果图是通过工坊页面调用一次生成的。所有图片都没有修过。

| 轨 A：GPT-6 写的 three.js 网页（已记录的回答） | 轨 B：同一个零件的 OCCT 实体，四视图 |
|---|---|
| <img src="images/track-a-concept-zh.jpg" width="440" alt="中文界面里的热管理集成模块，打开的是已记录的 GPT-6 回答。来源栏写着「当前模型：预生成示例（本次未调用 GPT-6）」；主视口显示 GPT-6 写的 three.js 概念模型，右侧大纲列出它的部件。"> | <img src="images/track-b-brep-quad-zh.jpg" width="440" alt="同一场景的 OCCT B-rep 实体，四视图显示顶视、透视、前视和右视。徽标说明这是与 STEP 一致的预生成 B-rep 实体，大纲列出歧管本体、五通电子阀、电子水泵、板式换热器外壳、20 层换热板片和两个快插接头。"> |

| 轨 C：gpt-image-2.5 重画的 3D 截图（示意） | 轨 C：STEP 网格的工程渲染图，青色线是 STEP 的轮廓和棱线 |
|---|---|
| <img src="images/module-gpt-image-render.jpg" width="440" alt="gpt-image-2.5 生成的集成模块图片：影棚产品照风格，黑色带筋的歧管上装着铝制阀和水泵、不锈钢板式换热器和快插接头。这是图像模型根据 3D 截图重画的示意图，不是几何。"> | <img src="images/module-engineering-render-step-lines.jpg" width="440" alt="按 STEP 网格渲染的集成模块工程渲染图，浅色影棚背景，青色的 STEP 轮廓和棱线落在零件上。"> |

**怎么看这几张图。** 上面一行是同一个零件的两种形态：左边是 GPT-6 写的网页，形状和它给出的工程量都是模型自己的；右边是参考脚本建出的精确实体，由 OCCT 计量。下面一行，gpt-image-2.5 把 3D 视图的截图变成照片一样的图片，但零件是模型重画的，细节可能和 STEP 不一样；工程渲染图直接画 STEP 自己的网格，所以青色的 STEP 轮廓正好落在零件上。

### 结果 2：更多场景

另外六个场景。左边是 GPT-6 为场景卡片写的网页，按原样显示：场景、数据面板和按钮都是模型自己写的；右边是参考脚本建出的 OCCT 实体，显示在工坊的视口里。部署好之后，全部 15 个场景都能在工坊里打开。

| 场景 | 轨 A：GPT-6 写的网页（已记录的回答） | 轨 B：参考脚本建出的 OCCT 实体 |
|---|---|---|
| 电池水冷板 | <img src="images/gallery-coldplate-gpt6-zh.jpg" width="360" alt="电池水冷板：GPT-6 为这张场景卡片写的 three.js 网页，按原样显示（已记录的回答）"> | <img src="images/gallery-coldplate-brep-zh.jpg" width="360" alt="电池水冷板：参考脚本建出的 OCCT B-rep 实体，显示在工坊的 3D 视口里"> |
| 电子膨胀阀阀体 | <img src="images/gallery-exv-gpt6-zh.jpg" width="360" alt="电子膨胀阀阀体：GPT-6 为这张场景卡片写的 three.js 网页，按原样显示（已记录的回答）"> | <img src="images/gallery-exv-brep-zh.jpg" width="360" alt="电子膨胀阀阀体：参考脚本建出的 OCCT B-rep 实体，显示在工坊的 3D 视口里"> |
| 微通道换热器 | <img src="images/gallery-mchx-gpt6-zh.jpg" width="360" alt="微通道换热器：GPT-6 为这张场景卡片写的 three.js 网页，按原样显示（已记录的回答）"> | <img src="images/gallery-mchx-brep-zh.jpg" width="360" alt="微通道换热器：参考脚本建出的 OCCT B-rep 实体，显示在工坊的 3D 视口里"> |
| AIDC CDU 液冷分配单元 | <img src="images/gallery-cdu-gpt6-zh.jpg" width="360" alt="AIDC CDU 液冷分配单元：GPT-6 为这张场景卡片写的 three.js 网页，按原样显示（已记录的回答）"> | <img src="images/gallery-cdu-brep-zh.jpg" width="360" alt="AIDC CDU 液冷分配单元：参考脚本建出的 OCCT B-rep 实体，显示在工坊的 3D 视口里"> |
| 整车热管理系统回路 | <img src="images/gallery-vehicle_tms-gpt6-zh.jpg" width="360" alt="整车热管理系统回路：GPT-6 为这张场景卡片写的 three.js 网页，按原样显示（已记录的回答）"> | <img src="images/gallery-vehicle_tms-brep-zh.jpg" width="360" alt="整车热管理系统回路：参考脚本建出的 OCCT B-rep 实体，显示在工坊的 3D 视口里"> |
| 笔记本双风扇散热模组 | <img src="images/gallery-nb_thermal-gpt6-zh.jpg" width="360" alt="笔记本双风扇散热模组：GPT-6 为这张场景卡片写的 three.js 网页，按原样显示（已记录的回答）"> | <img src="images/gallery-nb_thermal-brep-zh.jpg" width="360" alt="笔记本双风扇散热模组：参考脚本建出的 OCCT B-rep 实体，显示在工坊的 3D 视口里"> |

### 结果 3：实体可以怎么看

视口通过和 STEP 一起导出的网格显示 B-rep 实体，所以查看器的工具作用在真实的零件几何上，而不是 GPT-6 写的场景上。

| 剖切：法向为 Y 的平面，四视图 | 独显选中：只显示实体的一个部件 |
|---|---|
| <img src="images/feature-section-zh.jpg" width="440" alt="电池水冷板 B-rep 的四视图，剖切选 Y：一个水平面切开水冷板，顶视图和透视图能看进板内的蛇形流道，前视图和右视图里是侧面看过去的薄板。大纲列出流道基板、上盖板、进口接头和出口接头。"> | <img src="images/feature-isolate-zh.jpg" width="440" alt="电池水冷板 B-rep 在透视图里执行独显选中之后：只显示带橙色轮廓的流道基板，能看到蛇形流道槽和安装耳；大纲里只有流道基板仍然勾选。"> |

**剖切** 选 Y 时，一个水平面切开电池水冷板，顶视图和透视图能看进板内的蛇形流道。**独显选中** 时，只剩在大纲里选中的部件，这里是流道基板，基板上的流道槽一目了然。

### 结果 4：自动化 Azure 部署、外部验证与离线检查

2026 年 11 月 14 日在 `eastus2` 的端到端运行中，`infra/up.ps1` 在约 14 min 内建完 AI 资源、托管身份、网络和 Ubuntu 24.04 虚拟机并安装 [`studio/`](studio/)（`THERMAL_INSTALL=PASS`，虚拟机侧 604 s：15 个中文实体 425 s、15 个英文实体 73 s，Linux OpenCascade 7.9.3 下 `no_edge_break=nb_thermal`）。随后 `infra/verify.ps1 -Full` 在约 2 min 内通过全部 10 项公网 HTTPS 检查（含实时 **生成 STEP** 与一张 `gpt-image-2.5-sunburst` 概念图；[提交 `ebc1f61e` 中的 `verify.json`](https://github.com/david-xinyuwei/david-share/blob/ebc1f61e674ff61f618209369902da7c37691b15/Agents/Thermal-3D-Modeling-Studio/evidence/deploy-20261114/verify.json) 记录为 2.1 min），`infra/down.ps1` 在约 4 min 内删完资源组并清除软删除 AI 资源。完整命令日志与参数见[操作步骤](#操作步骤)；七层测试分别查什么（`tests/` 下 14 项仓库离线测试、88 个 Python 单元测试、39 个 Node 前端测试、15 个 OCCT 构建、23 步浏览器检查、15 张工程渲染图及在线部署检查）见 [docs/TESTING_CN.md](docs/TESTING_CN.md)，第三方许可和图片来源见 [NOTICE.md](NOTICE.md)。

### 结果 5：渲染风格与装机场景

**生成渲染图** 把一张 WebGL 截图按旁边选的 **风格** 画成图片。下面四张来自电子膨胀阀的同一张 3D 截图，都是用 gpt-image-2.5 通过工坊自己的渲染链路（`pregen_render_styles.py`）生成的；这个阀没有预生成爆炸图。

| 工作室产品图 | 展会灯光 |
|---|---|
| <img src="images/render-style-exv-studio.jpg" width="440" alt="gpt-image-2.5 画的电子膨胀阀工作室产品图：顶部是带插头的黑色电机壳，黄铜阀体，侧面是铜进口管，底部是铜出口管，浅灰色背景。"> | <img src="images/render-style-exv-exhibition.jpg" width="440" alt="同一个阀放在深色展台上，蓝色舞台光。"> |

| 剖切示意 | 装车 / 装机场景 |
|---|---|
| <img src="images/render-style-exv-section.jpg" width="440" alt="白底剖切示意：阀体纵向剖开，露出阀针和阀座，制冷剂通道涂成蓝色，两根铜管也剖开。"> | <img src="images/render-style-exv-installed.jpg" width="440" alt="装机场景：阀竖直装在打开的空调室内机机柜里，左边是带铜 U 形弯头的翅片蒸发器，右边包保温棉的铜管接入侧面接口，底部出口接分液器分出多根细铜管，控制板的线束接到电机壳。"> |

固定写死的场景文字不可能知道每种零件装在哪里，所以装机场景这张图先做了一次联网检索。检索返回下面这段场景（原文是英文，这里是中文译文），写进了图像提示词：「在分体式空调室内机的检修面板后面，黄铜膨胀阀竖直立在带翅片的蒸发器盘管旁边，下方是冷凝水盘。铜液管接入侧面接口。底部出口接分液器，分液器的细铜管分别连到盘管各回路。一束线缆把阀顶部的黑色步进电机壳连到室内机的控制板。」检索引用了 6 份空调设备的维修手册和产品资料，工坊把它们列在提示词下面。场景仍然由图像模型绘制，只说明零件装在哪里，不对应某一款具体产品。2026 年 12 月 13 日实测，用 gpt-6-astra 或 gpt-6.2-astra 时，每张卡片第一次检索用了 6 到 49 s；工坊运行期间会记住这张卡片的检索结果。

### 结果 6：作为 Microsoft Foundry 托管代理运行

2026 年 12 月 14 日，`infra/up-hosted.ps1` 把本仓库的工坊作为托管代理部署在 `swedencentral`，Web 前端在 `northeurope`：那天 Container Apps 在 Sweden Central 建不了新环境，脚本把前端放到了清单里的下一个区域。`studio/` 里的代码是 2026 年 12 月 14 日的版本，也就是本仓库里的版本。通过 Web 前端的公网地址：

- `infra/verify.ps1 -Full` 全部 10 项检查通过，用时 80 s，其中包括代理发起的一次 GPT-6 调用（1.9 s）、一次实时 **生成 STEP**（36.4 s；代理里的 OpenCascade 10.5 s；4 个实体，STEP 文件 1,132,275 字节）和一张 gpt-image 概念图（14.3 s）。
- 无头 Edge 里的七步浏览器走查 7 步全部通过，用时 178.4 s：登录、预生成示例、用 GPT-6.2 实时生成水冷板（48.0 s）、**生成 STEP**（41.2 s；OpenCascade 11.7 s）、**生成渲染图**（20.6 s）、中文界面的预生成示例、退出；退出后 API 拒绝了这个会话。

<img src="images/hosted-live-step-en.jpg" width="900" alt="托管代理版 Web 前端提供的工坊页面，2026 年 12 月 14 日浏览器走查里点过实时调用 GPT-6.2 和生成 STEP 之后。来源栏写着“Current model: this live GPT-6.2 response”，模型 gpt-6.2-astra-2026-11-17、推理强度 low、生成用时 42.9 s；徽标写着“B-rep solid (matches STEP)”；对话栏写着主视口里的 B-rep 实体有 6 个部件、59,234 个三角形、与 STEP 一致；视口里是带两个接头的铝制水冷板。">

图里是：那次走查的第 4 步，由无头 Edge 截取的页面，没有任何修饰；只裁掉了顶栏，因为顶栏写着测试订阅里 Foundry 资源的名称。走查用的是英文界面。水冷板由代理里的 GPT-6.2 写出，视口里的 B-rep 实体由代理里的 OpenCascade 建出。计数器写着 11 个预置场景，因为页面显示的是热管理组，占 15 张卡片中的 11 张。

走查的耗时主要是模型的：同样的七步在 2026 年 12 月 11 日的虚拟机版上用 gpt-6-astra 花了 170.9 s，所以这两次运行不能用来比较两种运行方式。托管代理版本身给一次请求增加的时间在 2026 年 12 月 13 日单独测过：前端转给代理的请求比前端自己应答的请求中位数多 0.33 s（见 [studio/hosted/README.md](studio/hosted/README.md)，英文）。还没有运行过：用 `infra/down.ps1` 删除托管代理版的部署。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试，第 1 步：14 项测试 | 你的电脑，只用 Python 标准库；实测环境是 Windows 11 上的 Python 3.13 | 不到 1 秒（2026 年 12 月 8 日运行） | 不产生 Azure 费用 |
| 用 `infra/up.ps1` 部署，第 2 步 | 你的电脑 → Azure `eastus2`：工坊装在一台 `Standard_D4as_v6` 虚拟机上，系统是 Ubuntu 24.04 | 14 min，从 15:08:49 到最后一步开始的 15:22:50；其中 604 s 是虚拟机上的安装，15 个中文和 15 个英文参考实体分别用了 425 s 和 73 s | 未计算：没有记录 `Standard_D4as_v6` 的目录价；模型部署只按 token 计费 |
| 用 `infra/verify.ps1 -Full` 检查，第 3 步 | 你的电脑 → 工坊的 HTTPS 地址；一次 GPT-6 调用、一次实时 **生成 STEP**、一张 gpt-image 图 | 约 2 min（[结果 4](#结果-4自动化-azure-部署外部验证与离线检查)）；输出里 GPT-6 往返用了 2.1 s，概念图用了 13.6 s | 未计算：虚拟机同第 2 步，另有这几次调用的 token（没有记录） |
| GPT-6 为场景写 three.js 网页（轨 A，同第 4 步）：`studio/cache/` 里的 30 份回答，记录于 2026 年 9 月 9–12 日 | Microsoft Foundry 上的 `gpt-6-astra`（2026-09-03） | 每份 76.1 到 356.2 s，中位数 149.8 s | 未计算：30 份回答共用 108,412 个输入 token 和 159,193 个输出 token；仓库没有记录 token 单价 |
| 用 `infra/down.ps1` 删除，第 5 步 | 你的电脑 → Azure | 4 min 23 s，从 15:27:17 到 15:31:40；15:30:38 资源组已删除 | 未计算：虚拟机一直计费到资源组删除 |
| 用 `infra/up-hosted.ps1` 部署，第 2b 步 | 你的电脑 → Azure `swedencentral`，Web 前端在 `northeurope` | 第一次约 35 min，由 2026 年 12 月 14 日各步第一次通过的耗时相加得出：Azure 资源 324.9 s；镜像构建 171.5 s（依赖）、699.3 s（数据，其中 15 个中文和 15 个英文参考实体分别用了 490 s 和 153 s）和 51.3 s（代码）；代理 463 s（其中 278 s 是把 `azure-ai-projects` 装进虚拟环境，111.9 s 是等版本变为 active）；Web 前端和检查 148.5 s。什么都不用重建的重跑用了 7.6 min | 未计算：镜像仓库、Web 前端和每个代理会话从创建起计费；每小时目录价见 [studio/hosted/README.md](studio/hosted/README.md) |
| 用 `infra/verify.ps1 -Full` 检查托管代理版，第 3 步 | 你的电脑 → Web 前端的 HTTPS 地址 → 代理 | 80 s；GPT-6 调用 1.9 s、实时 **生成 STEP** 36.4 s、概念图 14.3 s | 未计算：**生成 STEP** 用了 4,583 个输入 token 和 1,731 个输出 token；没有记录 token 单价 |
| 托管代理版的浏览器走查，同第 4 步 | 无头 Edge → Web 前端 → 代理 → `gpt-6.2-astra` 和 `gpt-image-2.5-sunburst` | 七步共 178.4 s；实时生成水冷板 48.0 s、**生成 STEP** 41.2 s、**生成渲染图** 20.6 s | 未计算：实时生成网页用了 2,862 个输入 token 和 2,668 个输出 token，**生成 STEP** 用了 4,915 个和 1,818 个；没有记录 token 单价 |

数据来源：第 2、3、5 步的耗时取自 2026 年 11 月 14 日在 `eastus2` 那次运行中 `infra/up.ps1`、`infra/verify.ps1 -Full` 和 `infra/down.ps1` 的输出，见[第 2 步](#2-部署)、[第 3 步](#3-检查部署结果)和[第 5 步](#5-删除)；每个脚本都用开始时间给回执或报告命名（`up-20261114-150849`、`verify-20261114-152251`、`down-20261114-152717`）。第 3 步的输出不带时刻，所以总耗时用的是[结果 4](#结果-4自动化-azure-部署外部验证与离线检查)里的数字。轨 A 回答的耗时和 token 数取自 [`studio/cache/`](studio/cache/) 里 30 个文件的 `latency_s` 和 `usage` 字段；离线测试的耗时是 2026 年 12 月 8 日运行第 1 步测得的。价格：从 Azure Retail Prices API 读取的目录价（Linux，按需付费，2026 年 12 月 8 日读取）里没有 `Standard_D4as_v6`，仓库也没有记录虚拟机或 token 的价格，所以费用一栏没有金额。虚拟机从创建（15:11:44 之后）开始计费，到资源组删除（15:30:38）为止，2026 年 11 月 14 日那次最长 19 min。这些数字不含存储、网络、公网 IP 地址、空闲时间，也不含第 4 步实时调用的 token。托管代理版的三行取自 2026 年 12 月 14 日 `infra/up-hosted.ps1` 和 `infra/verify.ps1` 写下的回执与报告（`up-hosted-20261214-133614`、`verify-20261214-134403`，以及在它之前的三次运行）和镜像仓库的构建记录。前几次运行停在了本版脚本已修复的问题上，所以第一次部署的总耗时是各步第一次通过的耗时相加，不是某一次运行的读数。

## 操作步骤

按顺序执行下面各步，先在本地离线检查仓库，再把工坊部署到你的订阅、通过 HTTPS 验证，并在用完后删除全部资源。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 你的电脑 | 获取代码、运行离线测试、登录 Azure | `git clone ...`、`python -m unittest discover -s tests -v`、`az login` | — |
| 2 | 你的电脑 → Azure | 创建全部资源，把工坊装到一台新虚拟机上 | `./infra/up.ps1 -ResourceGroup <名称> -Location <区域>` | 14 min |
| 2b | 你的电脑 → Azure | 或者不做第 2 步：把工坊作为 Foundry 托管代理运行，前面是 Container Apps 上的 Web 前端 | `./infra/up-hosted.ps1 -ResourceGroup <名称> -Location <区域>` | 35 min |
| 3 | 你的电脑 | 通过 HTTPS 地址检查部署结果 | `./infra/verify.ps1 -ResourceGroup <名称> -Full` | 2 min |
| 4 | 浏览器 | 登录，打开已记录的示例，做一次实时调用 | `https://thermal-<hash>.<区域>.cloudapp.azure.com/`；第 2b 步：`https://thermal-studio-web.<后缀>.<区域>.azurecontainerapps.io/` | — |
| 5 | 你的电脑 | 删除全部资源 | `./infra/down.ps1 -ResourceGroup <名称>` | 4 min |
| 6 | 你的电脑（可选） | 在本机运行工坊，调用已部署的模型，用于开发 | `python -m uvicorn app:app --env-file .env` | — |

用时随区域和虚拟机规格变化；第 2 步的大部分时间是虚拟机在建 15 个参考 STEP 实体（加 `-SkipReferenceSolids` 可跳过）。第 2b 步的大部分时间是在数据镜像里做同样的构建。重跑时只重建输入变了的镜像：`studio/static/`、`studio/cache/`、参考脚本、`scenarios.py`、`cad_runner.py` 或 `pregen_cad.py` 变了就重建数据镜像，其他改动只重建代码镜像（2026 年 12 月 14 日构建用时 51.3 s）。

**前提条件。**

- 一个能创建资源组、能分配角色的 Azure 订阅：所有者（Owner），或参与者（Contributor）加基于角色的访问控制管理员（Role Based Access Control Administrator）。模板要给虚拟机的身份在模型资源上分配一个角色。
- 该区域的配额：`gpt-6-astra` 每分钟 100K token（Global Standard 或 Data Zone Standard，`up.ps1` 选有空余配额的那种），`gpt-image-2.5-sunburst` 2 个单位（或者加 `-SkipImageModel`，这样轨 C、轨 D 不可用），以及虚拟机要用的 4 个 vCPU。`up.ps1` 在创建任何资源之前先检查这三项。
- **装车 / 装机场景** 用 GPT-6 部署上的 `web_search` 工具：不需要配额，但 Web IQ 可能产生额外费用；管理员可以在订阅级别关掉这个工具，关掉后渲染改用卡片自带的场景。检索已用 gpt-6-astra 和 gpt-6.2-astra 测试过。
- Azure CLI（已用 2.92.0 测试；Bicep 第一次用时自动安装）、PowerShell 7.3 及以上（已用 7.7.0 测试），以及 OpenSSH 客户端里的 `ssh-keygen`，用来生成虚拟机的密钥对。已在 Windows 11 上测试（版本记录在[提交 `ebc1f61e` 中的 `docs/TESTING_CN.md`](https://github.com/david-xinyuwei/david-share/blob/ebc1f61e674ff61f618209369902da7c37691b15/Agents/Thermal-3D-Modeling-Studio/docs/TESTING_CN.md#部署记录)）；脚本里没有只能在 Windows 上用的命令，但没有在 macOS 和 Linux 上测试过。
- 本机不需要别的：虚拟机自己从本仓库下载工坊，所有构建都在虚拟机上完成。
- 改做第 2b 步时：区域要提供 Foundry 托管代理（`up-hosted.ps1` 会按它的清单检查，不在清单里就停下），`gpt-6.2-astra` 配额（默认每分钟 100K token），本机有 Python 3.10 及以上：`infra/deploy_agent.py` 用 `azure-ai-projects` 创建代理版本，这个包装在脚本自己建的虚拟环境里。不需要 Docker：镜像在 Azure Container Registry 里构建。所需角色和第 2 步相同。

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
Ran 14 tests in 0.437s

OK
```

执行 `az login` 后预期：`az account show -o table` 显示的是你要部署到的订阅。

### 2. 部署

```powershell
./infra/up.ps1 -ResourceGroup rg-thermal-studio -Location eastus2
```

输出示例（区域、配额、虚拟机规格、名称、时间和提交号以你的部署为准；省略了订阅那一行；`up.ps1` 打印的是本机时间，来自虚拟机的缩进行是 UTC 时间）：

```text
[15:08:49] 1/5 preflight: Azure CLI, sign-in, model quota
   models offered in eastus2: gpt-6-astra 2026-09-03, gpt-image-2.5-sunburst 2026-09-08
   gpt-6-astra GlobalStandard in eastus2: 0 K tokens/min free, 100 needed
   gpt-6-astra DataZoneStandard in eastus2: 333 K tokens/min free, 100 needed
   gpt-image-2.5-sunburst GlobalStandard in eastus2: 2 free, 2 needed
   VM sizes offered to this subscription in eastus2 (about a minute)
   VM size Standard_D4as_v6, disk controller NVMe
[15:11:33] 2/5 resource group rg-thermal-studio
   created in eastus2
[15:11:44] 3/5 Azure resources (infra/main.bicep): AI resource and models, identity and role, network, VM
   thermal-vm at thermal-<hash>.eastus2.cloudapp.azure.com; models on https://thermal-ai-<hash>.openai.azure.com: gpt-6-astra (DataZoneStandard), gpt-image-2.5-sunburst
[15:12:31] 4/5 install on the VM through Run Command (infra/vm-install.sh): the longest step, silent until it ends
   [07:12:43] install log: /var/log/thermal-install.log
   [07:12:43] 1/7 waiting for the first-boot package jobs
   [07:12:44] 2/7 fetching Agents/Thermal-3D-Modeling-Studio/studio from https://github.com/david-xinyuwei/david-share.git at master
   [07:12:45]    commit <commit>
   [07:12:45] 3/7 host setup: packages, Python venv with pinned packages, nginx, certificate for thermal-<hash>.eastus2.cloudapp.azure.com
   [07:14:23]    Python 3.12.3, cadquery 2.8.0
   [07:14:23] 4/7 settings: /opt/thermal-3d-studio/.env
   [07:14:23] 5/7 code, three.js and the systemd service
   [07:14:27] 6/7 building the 15 reference STEP solids with OpenCascade (no model call)
   [07:21:25]    failed in the edge-break pass: nb_thermal; building them again without the edge break
   [07:21:32]    Chinese part names: done in 425 s
   [07:22:45]    English part names: done in 73 s
   [07:22:45] 7/7 restart and health checks
   [07:22:47] THERMAL_INSTALL=PASS commit=<commit> solids_zh=15 solids_en=15 no_edge_break=nb_thermal https_from_vm=200 seconds=604
[15:22:50] 5/5 HTTPS check from this machine: https://thermal-<hash>.eastus2.cloudapp.azure.com/healthz
   {"ok":true,"deployment":"gpt-6-astra","uptime_s":3}

Thermal 3D Modeling Studio is running
  Open      https://thermal-<hash>.eastus2.cloudapp.azure.com/
  Sign in   user studio; password in ~/.thermal-3d-studio/rg-thermal-studio/portal-password.txt
  Check     ./infra/verify.ps1 -ResourceGroup rg-thermal-studio
  Remove    ./infra/down.ps1 -ResourceGroup rg-thermal-studio
  The VM bills while it runs; the model deployments bill per token.
receipt: ~/.thermal-3d-studio/rg-thermal-studio/up-20261114-150849.json (PASS)
```

它会在这一个资源组里创建：

| 资源 | 名称 | 用途 |
|---|---|---|
| Azure AI 资源及两个模型部署 | `thermal-ai-<hash>`：`gpt-6-astra`（版本 2026-09-03）、`gpt-image-2.5-sunburst`（2026-09-08） | 模型；只允许 Microsoft Entra 登录，本地密钥已禁用 |
| 用户分配的托管身份及其角色 | `thermal-vm-identity`，在 AI 资源上具有 **Cognitive Services OpenAI User** 角色 | 让虚拟机不用密钥就能调用模型 |
| 网络 | `thermal-vnet`、`thermal-nsg`（入站只放行 443 和 80）、`thermal-ip`，DNS 名称为 `thermal-<hash>.<区域>.cloudapp.azure.com` | 任何地方都能用 HTTPS 访问；80 端口用于申请 Let's Encrypt 证书和跳转到 HTTPS |
| 虚拟机 | `thermal-vm`：Ubuntu 24.04、4 个 vCPU、64 GB 磁盘、受信任启动 | 运行 nginx 和工坊；规格取该区域对你开放的第一个：`Standard_D4as_v5`、`Standard_D4s_v5`、`Standard_D4ads_v5`、`Standard_D4ds_v5`、`Standard_D4as_v6`、`Standard_D4ads_v6`、`Standard_D4s_v6`、`Standard_D4as_v4`、`Standard_D4s_v4` |

虚拟机上，Run Command 以 root 身份执行 [`infra/vm-install.sh`](infra/vm-install.sh)。它从本仓库下载 `-RepoRef`（默认 `master`）对应的 `studio/`，执行 `studio/deploy/bootstrap_vm.sh`（安装系统包、创建非特权用户 `studio`、按锁定版本建 Python 环境、配置 nginx、申请 Let's Encrypt 证书）和 `studio/deploy/remote_install.sh`（部署代码、three.js 和 systemd 服务），用部署输出写好 `/opt/thermal-3d-studio/.env`，再建出中英文两套 15 个参考 STEP 实体，整个过程不调用模型。Linux 上的 OpenCascade 7.9.3 在给笔记本双风扇散热模组锐边倒钝时会崩溃，每次都在同一位置发生段错误；安装脚本随即不倒钝重建这个实体，它的棱边保持锐利，并在输出里报告 `no_edge_break=nb_thermal`。完整日志留在虚拟机的 `/var/log/thermal-install.log`。

`up.ps1` 把状态放在仓库之外的 `~/.thermal-3d-studio/<资源组>/`：`outputs.json`（访问地址和资源名称）、`portal-password.txt`（自动生成的登录密码）、虚拟机的 SSH 密钥对，以及每次运行的回执。对同一个资源组再跑一次，会把虚拟机更新到当前的 `-RepoRef`，密码和已建好的实体保持不变。某一步失败时，脚本停下并说明原因；按提示改好后，重跑同一条命令即可。

| 参数 | 默认值 | 用途 |
|---|---|---|
| `-Gpt6Capacity` | `100` | gpt-6-astra 的容量，单位为每分钟千 token |
| `-SkipImageModel` | 关 | 不部署图像模型；轨 C、轨 D 随之隐藏 |
| `-VmSize` | 上表列表里该区域开放的第一个规格 | 自己指定虚拟机规格 |
| `-PortalPassword` | 自动生成 | 自己设登录密码：`-PortalPassword (Read-Host -AsSecureString)` |
| `-AllowSshFrom` | 不开放 | 只对一个地址开放 SSH（22 端口），例如 `203.0.113.7/32` |
| `-GrantDeployerAccess` | 关 | 同时给你自己的账号模型访问权限，第 6 步要用 |
| `-RepoUrl`、`-RepoRef` | 本仓库，`master` | 安装你自己的 fork 或分支 |
| `-SkipReferenceSolids` | 关 | 不建 15 个参考实体 |

### 2b. 或者：部署成 Microsoft Foundry 托管代理

```powershell
./infra/up-hosted.ps1 -ResourceGroup rg-thermal-hosted-1214 -Location swedencentral
```

下面是 2026 年 12 月 14 日一次重跑的输出（名称、哈希和时间在你的部署里会不同；省略了订阅那一行）。第一次运行时，第 4 步会构建三个镜像（`building thermal3d-data:... reference solids, Chinese part names: 15 in 490 s ... BUILD_DATA=PASS`），第 5 步会创建代理版本；两步的耗时都在[耗时表](#耗时与费用)里。

```text
[13:36:14] 1/6 preflight: Azure CLI, sign-in, region, model quota, Python
   models offered in swedencentral: gpt-6.2-astra 2026-11-17, gpt-image-2.5-sunburst 2026-09-08
   gpt-6.2-astra already deployed (GlobalStandard, 100K tokens/min): kept
   Python: python
[13:37:28] 2/6 resource group rg-thermal-hosted-1214
   exists in swedencentral: kept; the resources go to swedencentral
[13:37:36] 3/6 Azure resources (infra/hosted.bicep, first pass): Foundry resource, project and models, registry, identity, environment, roles
   thermal-ai-<hash>: gpt-6.2-astra (GlobalStandard), gpt-image-2.5-sunburst; project https://thermal-ai-<hash>.services.ai.azure.com/api/projects/studio; registry thermalacr<hash>.azurecr.io; web front region northeurope
[13:39:28] 4/6 images, built in the registry: dependencies, data (three.js and the reference solids are built here: up to 20 minutes the first time), code
   thermal3d-base:b-05f741816598 already in the registry: not built again
   thermal3d-data:d-80f95ff87c59 already in the registry: not built again
   thermal3d-studio:c-3c4f6ac7992a already in the registry: not built again
[13:40:47] 5/6 hosted agent thermal-3d-studio (infra/deploy_agent.py)
   13:41:20 version 1 already runs thermalacr<hash>.azurecr.io/thermal3d-studio:c-3c4f6ac7992a: kept
   version 1 active (unchanged)
[13:41:20] 6/6 web front (infra/hosted.bicep, second pass) and a check through its public address
   thermal-studio-web at https://thermal-studio-web.<suffix>.northeurope.azurecontainerapps.io (northeurope)
   healthz: {"ok":true,"deployment":"gpt-6.2-astra","uptime_s":4}
   model call through the agent: {"ok":true,"deployment":"gpt-6.2-astra","endpoint_host":"thermal-ai-<hash>.openai.azure.com","actual_model":"gpt-6.2-astra-2026-11-17","latency_s":3.2}

Thermal 3D Modeling Studio is running as a Microsoft Foundry hosted agent
  Open      https://thermal-studio-web.<suffix>.northeurope.azurecontainerapps.io/
  Sign in   user studio; password in ~/.thermal-3d-studio/rg-thermal-hosted-1214/portal-password.txt
  Check     ./infra/verify.ps1 -ResourceGroup rg-thermal-hosted-1214
  Remove    ./infra/down.ps1 -ResourceGroup rg-thermal-hosted-1214
  The web front bills while it runs; each visitor's agent session bills while its compute runs (it stops after
  30 minutes without a request); the models bill per token.
receipt: ~/.thermal-3d-studio/rg-thermal-hosted-1214/up-hosted-20261214-133614.json (PASS)
```

它在同一个资源组里创建：

| 资源 | 名称 | 用途 |
|---|---|---|
| Microsoft Foundry 资源、项目和两个模型部署 | `thermal-ai-<hash>`，项目 `studio`：`gpt-6.2-astra`（版本 2026-11-17）、`gpt-image-2.5-sunburst`（2026-09-08） | 模型，以及代理所属的项目；只接受 Microsoft Entra 登录，本地密钥已禁用 |
| 容器镜像仓库 | `thermalacr<hash>`，Basic，关闭管理员账户 | 存放三个镜像；代理和 Web 前端用各自的身份拉取 |
| 托管代理 | 项目 `studio` 里的 `thermal-3d-studio`：4 个 vCPU、8 GiB，Invocations 和 Responses 两种协议 | 运行 `studio/app.py` 和 OpenCascade；只有镜像或设置变了才创建新版本 |
| Container Apps 环境和应用 | `thermal-env-<区域>`、`thermal-studio-web`：1 个 vCPU、2 GiB，一个副本，只用 HTTPS | Web 前端 |
| 用户分配的托管身份 | `thermal-front-id` | Web 前端的身份 |
| 角色分配 | 镜像仓库上的 **AcrPull**（Web 前端、项目和 Foundry 资源）；项目上的 **Foundry Agent Consumer**（Web 前端）；Foundry 资源上的 **Cognitive Services OpenAI User**（代理）；Foundry 资源上的 **Foundry User**（你） | 每一部分只做自己的事，不用密钥 |

镜像由 `az acr build` 从脚本准备的三个构建上下文构建：`thermal3d-base`（Python 3.12、OpenCascade 需要的系统库、固定版本的包）、`thermal3d-data`（three.js，每个文件都按固定的 SHA-256 校验；30 份已记录的 GPT-6 回答；中英文各 15 个参考实体，在镜像里建出）和 `thermal3d-studio`（代码）。每个标签是构建上下文的哈希，所以重跑只重建变了的部分。完整的构建日志写在状态目录里。

`up-hosted.ps1` 和 `up.ps1` 一样把状态放在 `~/.thermal-3d-studio/<资源组>/`：`outputs.json`、`portal-password.txt`、`session-secret.txt`、构建日志、`deploy_agent.py` 用的虚拟环境，以及每次运行的回执。用同一个资源组再跑一次，就把当前代码部署上去，密码保留。Container Apps 有时在某个区域建不了新环境（`ManagedEnvironmentCapacityHeavyUsageError`；2026 年 12 月 13 日和 14 日的 Sweden Central 就是这样）。脚本这时把 Web 前端放到清单里的下一个区域（`northeurope`、`westeurope`、`francecentral`、`uksouth`、`eastus2`、`eastasia`），并在以后的运行里沿用。前端只转发请求，所以换区域只多出网络时间，不多出算力。

| 参数 | 默认值 | 用途 |
|---|---|---|
| `-Location` | `swedencentral` | Foundry 资源、代理和镜像仓库所在的区域 |
| `-FrontLocation` | `-Location`，再按上面的清单 | 自己指定 Web 前端的区域 |
| `-GptModel`、`-GptModelVersion`、`-GptCapacity` | `gpt-6.2-astra`、`2026-11-17`、`100` | GPT-6 部署及其容量（千 token/分钟） |
| `-SkipImageModel` | 关 | 不部署图像模型；渲染图和概念图不可用 |
| `-AgentCpu` | `4` | 代理的 vCPU 数（`1`、`2`、`4` 或 `8`）；内存是它的两倍（GiB） |
| `-PortalPassword` | 自动生成 | 自己指定登录密码：`-PortalPassword (Read-Host -AsSecureString)` |

### 3. 检查部署结果

```powershell
./infra/verify.ps1 -ResourceGroup rg-thermal-studio          # 只让 GPT-6 回一个 64 token 以内的短答，没有其他模型输出
./infra/verify.ps1 -ResourceGroup rg-thermal-studio -Full    # 另外实时生成一次 STEP、生成一张概念图
```

`-Full` 的输出示例（耗时、文件大小和 token 数每次都不同）：

```text
PASS  healthz over HTTPS                 {"deployment":"gpt-6-astra","uptime_s":4}
PASS  HTTP redirects to HTTPS            {"status":308,"location":"https://thermal-<hash>.eastus2.cloudapp.azure.com/"}
PASS  wrong password is rejected         {"status":401}
PASS  sign in                            {"user":"studio","role":"visitor"}
PASS  15 scenarios                       {"scenarios":15}
PASS  pre-generated STEP solids (zh)     {"solids":15}
PASS  pre-generated STEP solids (en)     {"solids":15}
PASS  GPT-6 round trip (managed identity) {"deployment":"gpt-6-astra","actual_model":"gpt-6-astra-2026-09-03","latency_s":2.1}
PASS  Generate STEP live (GPT-6 + OCCT)  {"attempts":<n>,"latency_s":<s>,"occt_s":<s>,"solids":<n>,"faces":<n>,"mass_kg":"<kg>","step_bytes":<bytes>,"reasoning_effort":"low","prompt_tokens":<n>,"completion_tokens":<n>,"reasoning_tokens":<n>,"saved":"~/.thermal-3d-studio/rg-thermal-studio/verify-live.step"}
PASS  concept image (gpt-image)          {"png_bytes":1408063,"latency_s":13.6,"model":"gpt-image-2.5-sunburst","saved":"~/.thermal-3d-studio/rg-thermal-studio/verify-concept.png"}

10 of 10 checks passed; report: ~/.thermal-3d-studio/rg-thermal-studio/verify-20261114-152251.json
```

所有检查都走公网 HTTPS 地址：健康检查、HTTP 跳转到 HTTPS、错误密码被拒绝、登录、15 个场景、每个场景中英文两套预生成实体、通过虚拟机托管身份调用一次 GPT-6；加 `-Full` 时再实时 **生成 STEP**（并下载 STEP 文件）和生成一张 gpt-image 概念图。报告 `verify-<时间>.json` 写在状态目录里；全部通过时退出码为 0。做了第 2b 步时，同一条命令检查的是 Web 前端的地址：GPT-6 调用在代理里用代理的身份完成，**生成 STEP** 在代理里跑 OpenCascade，Container Apps 对 HTTP 请求返回 301（虚拟机上是 308）。

### 4. 使用

1. 打开 `outputs.json` 里的地址，用户名 `studio`，密码在 `portal-password.txt` 里。
2. 点一张场景卡片。徽标先显示 **预生成示例**，参考实体出现后变成 **预生成 B-rep 实体（与 STEP 一致）**；来源栏写着「当前模型：预生成示例（本次未调用 GPT-6）」：已记录的 GPT-6 回答和参考 STEP 实体直接打开，不调用模型。
3. 点 **实时调用 GPT-6**。回答返回后，来源栏换成本次实时请求的 ID。要等多久取决于页面上选的推理强度：`low`（默认，来自 `.env.example`）、`medium`、`high` 或 `xhigh`，这是 gpt-6-astra 接受的取值，它不支持 `none`。如果部署拒绝所选取值，工坊改发部署接受的下一档，来源栏显示实际使用的取值。实时生成一页要几分钟。
4. 点 **生成 STEP**。「CAD 实体」页显示尝试次数、OCCT 耗时和 B-rep 数据，可以下载 STEP、STL 和 CadQuery 脚本。
5. 在 **渲染图** 标签页选好 **风格**，点 **生成渲染图**。选 **装车 / 装机场景** 时，进度行先显示「联网检索这类零件的真实应用场景（Responses API · web_search）…」，再显示找到的场景和来源；点 **查看提示词**，会在发给 gpt-image-2.5 的提示词下面再看到它们。

虚拟机开着就计费。`az vm deallocate -g <资源组> -n thermal-vm` 停止计算资源的计费，`az vm start` 再启动，地址不变，工坊自动启动。模型部署按 token 计费，工坊空闲时模型侧不产生费用。做了第 2b 步就没有虚拟机：Web 前端运行期间计费，每位访客的代理会话在算力运行期间计费；会话最后一次请求 30 分钟后算力停止，下一次请求时再启动。

### 5. 删除

```powershell
./infra/down.ps1 -ResourceGroup rg-thermal-studio
```

它先让你输入资源组名称确认（加 `-Yes` 跳过），然后删除资源组，清除处于软删除状态的 AI 资源，使它的名称和配额重新可用，检查确实没有残留，最后删掉状态目录里的密码、会话密钥和密钥对。它也按同样方式删除第 2b 步的部署；这一删除还没有实际运行过（2026 年 12 月 14 日）。输出示例（加了 `-Yes`）：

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
python pregen_cad.py                        # 15 个参考实体，不调用模型
python pregen_cad.py --lang en              # 同一批实体，英文部件名
$o = Get-Content ~/.thermal-3d-studio/rg-thermal-studio/outputs.json | ConvertFrom-Json
(Get-Content .env.example) -replace '^AOAI_ENDPOINT=.*', "AOAI_ENDPOINT=$($o.aiEndpoint)" `
  -replace '^AOAI_IMAGE_DEPLOYMENT=.*', "AOAI_IMAGE_DEPLOYMENT=$($o.imageDeployment)" | Set-Content .env
# 编辑 .env：PORTAL_PASSWORD 和 PORTAL_SESSION_SECRET
python -m uvicorn app:app --host 127.0.0.1 --port 3005 --env-file .env
```

预期：pip 最后输出 `Successfully installed ... cadquery-2.8.0 ... fastapi-0.141.1 ...`；three.js 输出 `three.js 0.160.0: 15/15 files verified in ...`；两次构建每个场景各输出一行 `[<id>] OK`，并以 `done. failed: none` 结束；最后输出 `Uvicorn running on http://127.0.0.1:3005`。在 Linux 上，第一次构建会遇到第 2 步说的 `nb_thermal` 崩溃；在构建英文部件名之前，先关掉锐边倒钝单独建它（`CAD_EDGE_FINISH=0 python pregen_cad.py nb_thermal`）。打开 `http://127.0.0.1:3005`，用法同第 4 步。不设 `AZURE_CLIENT_ID` 时，后端从你的 `az login` 取 Entra 令牌。`.env` 不进 Git，浏览器也拿不到它。测试和每个测试查什么，见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

### 某一步停下来时

| 你看到 | 怎么做 |
|---|---|
| `Not signed in to Azure: run az login (and az account set --subscription <id>) first.`（`infra/up.ps1`） | 先执行 `az login`，用 `az account set --subscription <subscription-id>` 选中目标订阅，再重跑 `infra/up.ps1`。 |
| `Model <name> version <ver> is not offered in <region>.`（`infra/up.ps1`） | 换一个提供该模型版本的 `-Location`；图像模型也可以改用 `-ImageModel` / `-ImageModelVersion` 或加 `-SkipImageModel`（关闭轨 C、轨 D）。 |
| `No free gpt-6-astra quota for 100 K tokens/min in <region>` 或 `No free gpt-image-2.5-sunburst quota in <region>`（`infra/up.ps1`） | 调低 `-Gpt6Capacity`、换 `-Location` 或申请配额；图像模型可加 `-SkipImageModel` 或调低 `-ImageCapacity`。 |
| `None of these VM sizes is offered to this subscription in <region>`（`infra/up.ps1`） | 运行 `az vm list-skus -l <region> -o table`，挑一个当前订阅可用的 4 vCPU x64 规格并通过 `-VmSize` 传入，或换 `-Location`。 |
| `ssh-keygen not found: install the OpenSSH client or pass -SshPublicKeyPath`（`infra/up.ps1`） | 安装 OpenSSH 客户端让 `ssh-keygen` 可用，或用 `-SshPublicKeyPath` 指定已有的公钥文件。 |
| `The password needs 12-128 characters from A-Z a-z 0-9 . _ ~ @ % + = , -`（`infra/up.ps1`） | 传入长度 12–128 且只含上述字符的 `-PortalPassword`，或不传该参数由 `up.ps1` 自动生成。 |
| `the install on the VM did not finish` 或 `THERMAL_INSTALL=FAIL`（`infra/up.ps1`、`infra/vm-install.sh`） | 查看虚拟机上的 `/var/log/thermal-install.log`（必要时用 `-AllowSshFrom <your-ip>/32` 开放 SSH），修完失败步骤后重跑同一条 `up.ps1` 命令，已有密码和已建实体都会保留。 |
| `failed in the edge-break pass: nb_thermal`（`infra/vm-install.sh`） | Linux 上 OpenCascade 7.9.3 的已知崩溃；`vm-install.sh` 会自动以 `CAD_EDGE_FINISH=0` 重建 `nb_thermal`。第 6 步本机 Linux 构建时，先执行 `CAD_EDGE_FINISH=0 python pregen_cad.py nb_thermal`，再运行 `pregen_cad.py --lang en`。 |
| `No .../outputs.json: run infra/up.ps1 -ResourceGroup <name> first.`（`infra/verify.ps1`） | 先在本机运行 `infra/up.ps1`，或用 `-StateDir` 指向保存着 `outputs.json` 和 `portal-password.txt` 的状态目录。 |
| `Hosted agents are not offered in <region>. Pick -Location from: ...`（`infra/up-hosted.ps1`） | 从提示里的清单选一个 `-Location`。 |
| `Python 3.10 or later not found (python3, python or py -3)`（`infra/up-hosted.ps1`） | 安装 Python 3.10 或更高版本，再运行同一条命令。 |
| `az acr build <image> failed (exit 1); full log: <file>`（`infra/up-hosted.ps1`） | 打开日志：最后几行写着失败的 Dockerfile 步骤。再运行同一条命令，已建好的镜像会保留。 |
| 清单里每个区域都报 `ManagedEnvironmentCapacityHeavyUsageError`（`infra/up-hosted.ps1`） | 用 `-FrontLocation <区域>` 指定一个此刻 Container Apps 能建环境的区域，或者稍后再跑。 |
| `the agent's model call did not succeed within 10 minutes`（`infra/up-hosted.ps1`） | 角色分配有时生效更慢：再运行同一条命令。仍然失败就检查代理的身份是否在 Foundry 资源上有 **Cognitive Services OpenAI User**。 |
| `still present: group=..., soft-deleted AI resources=...`（`infra/down.ps1`） | 重跑 `./infra/down.ps1 -ResourceGroup <name>`，或用 `az cognitiveservices account purge` 清除软删除的 AI 资源以释放名称和配额。 |
