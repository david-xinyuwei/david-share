# 工坊怎么工作：一句话怎样变成 STEP 实体

[English](HOW_IT_WORKS.md) · 返回 [README](../README_CN.md) · [测试](TESTING_CN.md)

本页说明工坊要解决什么问题、一次请求经过哪些步骤、谁负责什么、仓库里有什么，以及页面用到的术语。实测结果和部署命令在 README 的[实现效果](../README_CN.md#实现效果)和[操作步骤](../README_CN.md#操作步骤)。

## 要解决的问题

热管理研发工程师开一个新零件，手里往往只有一句话或一张二维图纸：「320 × 180 × 12 mm 的铝制水冷板，6 道 S 形流道」、一个电子膨胀阀阀体、一个带泵和阀的集成模块。打开 SolidWorks 之前，团队想先把这个想法转起来看看，估一下质量和换热面积，对比两个版本，再拿去评审。文生图、文生网格模型给出的是一张图或一个网格，没有尺寸、没有质量，也没有 STEP 文件。

工坊让 **GPT-6.3 Astra** 写代码，几何由浏览器和 CAD 内核按代码算出来；图像模型只用来出展示图。

## 一次请求怎么走

1. **轨 A：3D 模型。** 浏览器把对话发到 `/api/generate`。后端加上系统提示词（输出契约 + 该场景的建模规范），通过 SSE 把 GPT-6.3 Astra 的回答流式转给浏览器。GPT-6.3 按四个标记区块输出：`<<<SUMMARY>>>` 摘要、`<<<HTML>>>` 里一整页 three.js 代码、`<<<METRICS>>>` 里 JSON 格式的工程量，以及 3 条后续建议。HTML 区块一结束，浏览器就在沙箱 iframe 里开始渲染，工程量接着往下流。对话里保留最近 3 轮模型回答，所以说「流道改成 8 道」就是在上一版上改。回答中途被服务掐断时，后端会在同一次请求里自动重新要一次，网页上会写明。

   **自检：** 画面出来后，网页把截图发到 `/api/selfcheck`，由同一个模型用推理强度 `low` 独立看两遍，两遍都说有问题才算数；这时网页隔 4 秒再拍一张重新检查，避免因为截得太早而白改一版。仍有问题，就把问题作为下一条消息发回 GPT-6.3，最多改 2 次，最后留在屏幕上的是问题最少的一版。
2. **轨 B：CAD 实体。** 点 **生成 STEP**，同一个零件发到 `/api/cad`：你的需求和图纸、GPT-6.3 的摘要、three.js 网页的场景代码，以及从网页模型表面取的一批点。GPT-6.3 按这个场景的坐标轴写一段 CadQuery 脚本，单个零件分 2–12 个命名部件，整套系统分 12–30 个。`cad_runner.py` 先解析，白名单之外的一律拒绝（只允许 `cadquery`、`math` 等少数标准模块，不允许 `open`、`exec` 和导出函数），再放进一个不带服务器 Azure 配置的单独 Python 进程执行，用 R0.3–1.2 mm 圆角给锐边倒钝，导出 `model.step`（带部件名的装配体）、`model.stl`、`model.glb` 和 `parts.json`。体积、质量、包络和表面积由 OpenCascade 按精确几何计算。脚本报错时，错误信息回传给 GPT-6.3 改写。

   **自检：** 脚本跑通后，服务器先拿实体和网页上取的点比对，如果左右镜像过来才对得上，就交回 GPT-6.3 重做；内核再测每个实体是否有效、是否封闭，以及哪些部件没有碰到任何其他部件；模型拿这些实测数据、部件清单和外形尺寸对照你的需求，同样看两遍。实体无效或两遍都确认有问题，就像报错一样交回 GPT-6.3 改。报错、自检发现的问题和被掐断的回答，合计最多 3 次。
3. **轨 C：渲染图。** **生成渲染图** 把当前 3D 视图的 WebGL 截图交给 gpt-image-2.5（`images.edit`），按旁边选的 **风格** 重画：**工作室产品图**、**展会灯光**、**爆炸图海报**、**剖切示意** 或 **装车 / 装机场景**。选 **剖切示意** 时，截图拍的是已经剖开的实体。画的不是实物零件的卡片（APS 智能排程）上，需要实物的几种风格会变灰。选 **装车 / 装机场景** 时，后端先让 GPT-6.3 部署通过 Responses API 的 `web_search` 工具查这类零件实际装在哪里，把返回的一小段场景写进图像提示词，页面同时显示这段场景和来源。

   每张卡片可以限定检索范围（`studio/scenarios.py` 里的 `web_search`）；检索失败时改用卡片自带的场景。设置了 `MAI_RENDER_MODEL` 时，**MAI 渲染图** 标签页把同一张截图交给 MAI-Image-2.7。工程渲染图则用 three.js 直接画 STEP 的网格，和 STEP 轮廓线用的是同一个相机，所以两者重合，全程不经过图像模型。
4. **轨 D：概念图。** 还没有 3D 的时候，一句话先变成一张概念图（gpt-image-2.5，或可以先上网检索再画的 MAI-Image-2.6）；点 **用这张图建 3D** 就把它作为参考图附到轨 A 的请求里。
5. **方案书。** **生成方案书** 用 python-docx 把需求、截图、工程量和 STEP 信息排成 Word 文档，再调用一次 GPT-6.3 写方案要点、风险和下一步。
6. **登录与密钥。** 访客登录工坊后，所有模型调用都走服务器自己的连接。虚拟机上，后端用托管身份换取 Microsoft Entra 令牌；托管代理里用代理自己的身份；本机用 `az login`。浏览器拿不到任何密钥或令牌。

在服务器的 `.env` 里设 `SELF_CHECK=0`，两处自检都会关掉。

## 谁负责什么

| 职责 | Microsoft Foundry | 本仓库 | 你 |
|---|---|---|---|
| 模型 | 运行 GPT-6.3 Astra（通过 Responses API 调用，包括它的联网检索工具）、gpt-image-2.5，以及可选的 MAI-Image-2.6 和 MAI-Image-2.7 | 提示词、输出契约和自检规则；`infra/main.bicep` 或 `infra/hosted.bicep` 创建模型部署 | 配额；支付 token 费用 |
| 运行工坊 | 运行托管代理的容器，每个登录的浏览器一个沙箱（托管代理版） | 应用、CAD 执行器，以及创建虚拟机并安装工坊、或构建镜像并创建托管代理和 Web 前端的部署脚本 | 一个能创建资源、能分配角色的 Azure 订阅；虚拟机、或 Web 前端和代理会话运行期间的费用 |
| 工程决策 | — | 生成实体的精确 B-rep 数据；拦住明显做错结果的自检 | 设计评审、公差、发布 |

## 仓库里有什么

| 交付内容 | 位置 | 用途 |
|---|---|---|
| 自动化部署 | `infra/`：`main.bicep`、`up.ps1`、`verify.ps1`、`down.ps1`、`vm-install.sh` | 创建全部 Azure 资源和虚拟机，安装工坊并通过 HTTPS 对外服务，从外部检查，最后删除 |
| 托管代理版 | `infra/`：`hosted.bicep`、`up-hosted.ps1`、`deploy_agent.py`；`studio/hosted/` | 不用虚拟机，把同一套工坊作为 Microsoft Foundry 托管代理运行，前面是 Azure Container Apps 上的 Web 前端；两部分的分工和实测见 [studio/hosted/README.md](../studio/hosted/README.md)（英文） |
| 工坊应用 | `studio/`：FastAPI 后端 + 浏览器前端 | 应用本体；20 张场景卡片分三组（热管理部件、笔记本 · 消费电子制造、通用产品），中英文界面 |
| 提示词、输出契约与自检规则 | `studio/scenarios.py`；`studio/app.py` 里的 `CAD_PROMPT`、`CHECK_RULES`、`SOLID_RULES` | 看清 GPT-6.3 收到的规则：three.js 网页分四个标记区块输出，CadQuery 脚本要定义 `PARTS` / `MATERIALS`，以及自检时什么算错 |
| CAD 执行器 | `studio/cad_runner.py` | 安全执行模型写的 CadQuery：白名单检查、单独进程、导出 STEP / STL / GLB、自动锐边倒钝，并为自检测量实体 |
| 40 份已保存的 3D 网页 | `studio/cache/` | 不调用 Azure 也能秒开每个场景：GPT-6.3 用中文写的 20 页，以及只把文字译成英文的同样 20 页 |
| 20 个已保存的 CadQuery 脚本，中英文各一份 | `studio/cad_saved/`、`studio/cad_saved_en/` | 不调用模型就能建出全部示例的 STEP 实体；脚本是 GPT-6.3 写的原文，每个中文脚本旁边的 `.json` 记录了推理强度、尝试次数、耗时和 token |
| 16 个参考脚本（15 个手写），中英文各一份 | `studio/cad_examples/`、`studio/cad_examples_en/` | 改用参考实体，不用已保存的（`pregen_cad.py --reference`）；`coldplate.py` 同时是模型提示词里的示例；`nb_drawing2d.py` 是 GPT-6.2 以前写的，不是手写 |
| 虚拟机安装脚本 | `studio/deploy/` | `infra/vm-install.sh` 在虚拟机上调用的主机初始化和安装脚本，以及 nginx 和 systemd 配置；`deploy.ps1` 通过 SSH 把本地工作副本推到已有的虚拟机 |
| 测试 | `tests/test_offline.py`、`studio/tests/` | 离线检查你的副本；每层测试查什么，见 [TESTING_CN.md](TESTING_CN.md) |

## 术语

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
