# 测试

[English](TESTING.md) · 返回 [README](../README_CN.md) · [工坊怎么工作](HOW_IT_WORKS_CN.md)

测试分七层，从最便宜到最贵。第一层只需要 Python 标准库；前四层不需要 Azure 账号；浏览器检查和工程渲染图需要 Microsoft Edge；只有部署和在线检查会创建 Azure 资源或调用模型，要花钱。

## 每一层测什么

| 层 | 命令（未注明的都在 `studio/` 下执行） | 需要 | 检查内容 | 不检查 |
|---|---|---|---|---|
| 仓库离线测试，15 个 | `python -m unittest discover -s tests -v`（在项目根目录执行） | 仅 Python 标准库 | `studio/`、`tools/` 和 `tests/` 下全部 Python 文件的语法（`ast.parse`）；40 个已保存的脚本和 32 个参考脚本通过 `cad_runner.validate_code` 静态白名单，危险构造会被拒绝；英文脚本无中文残留；3 组共 20 个场景，以及由 `gpt-6.3-astra` 写的 40 份已保存网页；`infra/main.bicep`、`infra/*.ps1`、`.env.example`、锁定版本 `constraints.txt` 与 `tools/vendor_three.py`（15 个 SHA-256 哈希）；测试数一致（104 个 Python、43 个 Node）及双语 `docs/` 回链 | FastAPI 运行时、真实 OpenCascade 执行、浏览器渲染或 Azure 接口 |
| Python 单元与契约测试，104 个 | `python -m unittest discover -s tests -p "test_*.py"` | 虚拟环境；`pregen_cad.py` 建好的 20 个示例实体 | 输出契约与解析、SSE 事件与心跳、登录与会话、输入上限、服务器托管连接（浏览器拿不到密钥）、CAD 白名单、把报错和自检发现的问题回传重做的循环、每一版都有问题时交付问题最少的一版、自检做不成时已完成的实体照样交付、区分内核崩溃和脚本错误、取消时终止 OpenCascade 子进程、已保存的结果与实时结果同一格式返回、方案书 `.docx`、部署拒绝所选推理强度时改发接受的取值、回答用完输出 token 时降低推理强度重试、回答被服务中途掐断时在同一次任务里重新请求、和网页左右相反的实体退回重做、各渲染风格、**装车 / 装机场景** 之前的联网检索，以及每条实时接口都会转给托管代理 | 真实的模型回答（模拟）和真实的 OpenCascade 执行（模拟）；例外是每个已保存的脚本都必须通过和模型输出相同的白名单，并且有最新的构建结果 |
| Node 前端测试，43 个 | `node --test tests/test_connection.cjs tests/test_viewer_bridge.cjs` | Node.js 18 及以上；`tools/vendor_three.py` 下载的 three.js | 服务器托管模式下的连接对话框、按真实 WebGL 绘制调用判断「渲染就绪」、随它发出的模型表面取样点、失败上报、PNG 与 GLB 导出规则、四视图布局与取景、动画帧拿到的时间戳不会早于它实际执行的时刻 | 真实的 WebGL 像素（画布是模拟的） |
| 真实 OpenCascade 构建，20 个实体 | `python pregen_cad.py`，再 `python pregen_cad.py --lang en` | 虚拟环境 | GPT-6.3 为每个示例写的脚本都经 `cad_runner.run_script` 执行并写出 STEP、STL、GLB 和 `parts.json`；英文脚本建出同样的部件、面数和尺寸，体积和面积相差不超过 0.01%，只换部件名 | 实时请求里的脚本（只在实时调用时执行） |
| 浏览器检查，23 步 | 工坊运行在 `127.0.0.1:8015` 时执行 `python tests/check_workspace_browser.py --headless --output <dir>`（见下） | Edge；项目根目录的 `requirements-dev.txt` | 服务端返回的文件与源码一致；打开场景时带出预生成的 STEP 实体；环境光遮蔽确实压暗零件；着色、剖切、隔离和两种导出可用；英文界面；390 px 窄屏；以前的模型写的、没有用工坊材质库的网页也能套上同样的外观，按当前提示词写的网页能通过同一个 bridge 渲染；没有任何请求到达模型接口 | GPU 渲染（这里用软件 WebGL）；实时模型结果 |
| 工程渲染图，20 张 | `python pregen_engineering.py <ids> --out <dir> --no-install` | Edge；项目根目录的 `requirements-dev.txt`；`pregen_cad.py` 建好的实体 | 每个 STEP 网格都能渲染、没有对不上材质的部件，并计算同一相机下画面与 STEP 轮廓的重合度（IoU） | gpt-image 效果图（那需要 Azure） |
| 端到端部署 | 在仓库根目录执行 `./infra/up.ps1`、`./infra/verify.ps1 -Full`、`./infra/down.ps1`（README 第 2、3、5 步） | 有配额的 Azure 订阅（见 README [操作步骤](../README_CN.md#操作步骤)）、Azure CLI、PowerShell 7.3 | 按 `infra/main.bicep` 在新资源组里创建全部资源；虚拟机从仓库安装工坊，用 Let's Encrypt 证书提供 HTTPS；再通过这个地址检查：健康检查、HTTP 跳转、错误密码被拒绝、登录、20 个场景、每个场景中英文两套预生成实体、用虚拟机托管身份调用一次模型、实时 **生成 STEP** 并下载 STEP 文件、生成一张 gpt-image 概念图；删除后既没有资源组，也没有软删除状态的 AI 资源 | 虚拟机上的浏览器界面（同样的页面由浏览器检查在本机覆盖）、实时生成 three.js 网页、**生成渲染图** 和方案书；费用 |
| 托管代理版端到端部署 | 在仓库根目录执行 `./infra/up-hosted.ps1`、`./infra/verify.ps1 -Full`、`./infra/down.ps1`（README 第 2b、3、5 步） | 同上，另需提供 Foundry 托管代理的区域和 Python 3.10 及以上 | 按 `infra/hosted.bicep` 在新资源组里创建全部资源；在它的镜像仓库里构建三个镜像（20 个示例的实体在数据镜像里建出）；代理版本运行起来；Web 前端通过 HTTPS 应答，经代理调通一次模型；再通过 Web 前端的地址做上一行的全部检查，模型调用和 **生成 STEP** 在代理里运行 | 经 Web 前端的浏览器界面（由七步浏览器走查检查，见 README [结果 6](../README_CN.md#结果-6作为-microsoft-foundry-托管代理运行)）、Responses 协议；负载；费用 |
| 在线检查，手动 | 界面上的 **实时调用 GPT-6.3**、按各种 **风格** **生成渲染图**（**装车 / 装机场景** 还会联网检索）、**生成方案书** | 一套部署（README 第 2 步） | 真实模型路径端到端走通，包括网页的自检 | 没有自动化；每点一次都消耗 token。**生成 STEP** 及其自检和概念图由 `verify.ps1 -Full` 覆盖 |

2026 年 12 月 26 日两套部署用的版本：CadQuery `2.8.0`（`cadquery-ocp` `7.9.3.1.1`）、Azure CLI `2.91.0`、Windows 11 上的 PowerShell `7.7.0`。

自检判断得准不准是在一套部署上单独测的，不在这些测试里：见 README [结果 7](../README_CN.md#结果-7自检)。

### 仓库离线测试

在项目根目录（`Agents/Thermal-3D-Modeling-Studio`）执行，只依赖 Python 标准库：

```powershell
python -m unittest discover -s tests -v
```

预期：输出 `Ran 15 tests in ...s` 和 `OK`。

| 测试类 | 用例数 | 断言内容 |
|---|---|---|
| `PythonSyntaxAndAllowListTests` | 4 | `studio/`、`tools/` 和 `tests/` 下全部 `.py` 文件通过 `ast.parse`；中英文各 16 个参考脚本通过 `cad_runner.validate_code`；拒绝危险导入和调用（`os`、`open`、`exec`、`exporters`、`__class__`）且 `extract_code` 正确提取哨兵块和代码围栏；`cad_examples_en/*.py` 无中文残留且其 JSON 表可解析 |
| `ScenarioAndCacheParityTests` | 4 | `studio/scenarios.py` 定义 3 组（`thermal`、`notebook`、`general`）共 20 个唯一场景；`studio/cache/` 含 40 份合法的 `gpt-6.3-astra` 网页（每场景中英文各一），页面上写的也是这个模型；`cad_saved/` 与 `cad_saved_en/` 里每个场景都有脚本和记录，脚本都通过白名单；参考脚本都属于已有场景，`coldplate.py` 为 `320 × 180 × 12` mm、6 道流道，`module.py` 含 20 层板式换热器板片，冷板测试夹具含 4 个部件 |
| `InfraAndConfigTests` | 4 | `infra/main.bicep` 强制 `disableLocalAuth: true`、`gpt-6.3-astra` `2026-12-11`、`gpt-image-2.5-sunburst` `2026-09-08`、Cognitive Services OpenAI User 角色、Trusted Launch 以及 443/80 端口；`infra/hosted.bicep` 关闭本地密钥和镜像仓库的管理员账户、Web 前端只用 HTTPS，并分配 AcrPull、Foundry Agent Consumer、Cognitive Services OpenAI User 角色；`infra/` 脚本（含 `up-hosted.ps1`、`deploy_agent.py`，以及锁定 `azure-ai-projects`、`azure-identity` 版本的 `requirements-deploy.txt`）与默认参数（`Gpt6Capacity = 100`、`ImageCapacity = 2`）完整；`.env.example` 与 `constraints.txt` 与文档锁定版本一致；`tools/vendor_three.py` 锁定 three.js `0.160.0` 的 15 个文件并与 `studio/deploy/vendor_three.sh` 一致 |
| `StudioTestsAndDocsParityTests` | 3 | `studio/tests/test_*.py` 含 104 个单元测试方法（37 + 58 + 9），`studio/tests/*.cjs` 含 43 个 Node 测试（17 + 26）；每份 `docs/*.md` 均有 `_CN.md` 对应页并链回 README；`README.md` 与 `README_CN.md` 载有已核实的全部计数 |

### 浏览器检查

```powershell
python -m pip install -r ../requirements-dev.txt
$env:PORTAL_USERNAME = 'preview'; $env:PORTAL_PASSWORD = 'local-ui-test-only'
$env:AOAI_ENDPOINT = 'https://example.invalid'; $env:AOAI_REASONING_EFFORT = 'low'
Start-Process python -ArgumentList '-m','uvicorn','app:app','--host','127.0.0.1','--port','8015'
python tests/check_workspace_browser.py --headless --output $env:TEMP\studio-browser-check
```

预期：23 行 `PASS <步骤>`，最后输出 `{"status": "PASS", "checks": 23, ...}`。只要有请求到达 `/api/generate`、`/api/cad`、`/api/render`、`/api/concept` 或 `/api/proposal`，检查就失败（它自己发出的 `/api/cad` 请求在浏览器内用 `tests/fixtures/` 的文件应答）。检查完记得停掉服务。

### 工程渲染图

```powershell
python pregen_engineering.py (Get-ChildItem cad_saved/*.py).BaseName --out $env:TEMP\studio-engineering --no-install
```

预期：每个场景一行 JSON，带 `"ok": true` 和 `iou_pct`。再打开 `<id>_engineering_cad.png`：青色的 STEP 轮廓应该正好落在零件上。`iou_pct` 比较的是这条轮廓和脚本从画面里抠出的零件范围；浅色零件放在浅色背景上，或者自行车这样的镂空零件，都抠不准，数值会偏低（水冷板是 17.6，山地车是 52.8），但零件位置是对的。没有 GPU 的电脑画一张要几分钟，做这项检查用 `--spp 48` 就够。去掉 `--no-install` 时，图片还会写进 `render_cache/<id>/`，工坊的「渲染图」页会直接用上。
