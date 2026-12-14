# 测试

[English](TESTING.md) · 返回 [README](../README_CN.md)

测试分七层，从最便宜到最贵。第一层只需要 Python 标准库；前四层不需要 Azure 账号；浏览器检查和工程渲染图需要 Microsoft Edge；只有部署和在线检查会创建 Azure 资源或调用模型，要花钱。

## 每一层测什么

| 层 | 命令（未注明的都在 `studio/` 下执行） | 需要 | 检查内容 | 不检查 |
|---|---|---|---|---|
| 仓库离线测试，14 个 | `python -m unittest discover -s tests -v`（在项目根目录执行） | 仅 Python 标准库 | `studio/`、`tools/` 和 `tests/` 下全部 Python 文件的语法（`ast.parse`）；中英文各 15 个参考脚本通过 `cad_runner.validate_code` 静态白名单，以及拒绝危险构造；`cad_examples_en/` 无中文残留；2 个行业组的 15 个场景与 30 份已记录 GPT-6 JSON 缓存；`infra/main.bicep`、`infra/*.ps1`、`.env.example`、锁定版本 `constraints.txt` 与 `tools/vendor_three.py`（15 个 SHA-256 哈希）；测试数一致（88 个 Python、39 个 Node）及双语 `docs/` 回链 | FastAPI 运行时、真实 OCCT 执行、浏览器渲染或 Azure 接口 |
| Python 单元与契约测试，88 个 | `python -m unittest discover -s tests -p "test_*.py"` | 虚拟环境；`pregen_cad.py` 建好的 15 个参考实体 | 输出契约与解析、SSE 事件与心跳、登录与会话、输入上限、服务器托管连接（浏览器拿不到密钥）、CAD 白名单、把报错回传重试的循环、取消时终止 OCCT 子进程、预生成结果与实时结果同一格式返回、方案书 `.docx`、部署拒绝所选推理强度时（2026-11-14 的 400）改发接受的下一档、STEP 回答用完输出 token 时降低推理强度重试、各渲染风格及其预生成图、卡片关掉的风格，以及 **装车 / 装机场景** 之前的联网检索（必须调用 `web_search`、卡片限定的检索范围、场景和来源传到页面、检索失败时改用卡片自带的场景） | 真实的模型回答（模拟）和真实的 OCCT 执行（模拟）；例外是每个参考脚本都必须通过和模型输出相同的白名单，并且有最新的构建结果 |
| Node 前端测试，39 个 | `node --test tests/test_connection.cjs tests/test_viewer_bridge.cjs` | Node.js 18 及以上；`tools/vendor_three.py` 下载的 three.js | 服务器托管模式下的连接对话框、按真实 WebGL 绘制调用判断「渲染就绪」、失败上报、PNG 与 GLB 导出规则、四视图布局与取景、动画帧拿到的时间戳不会早于它实际执行的时刻 | 真实的 WebGL 像素（画布是模拟的） |
| 真实 OCCT 构建，15 个实体 | `python pregen_cad.py`，再 `python pregen_cad.py --lang en` | 虚拟环境 | 每个参考脚本都经 `cad_runner.run_script` 执行并写出 STEP、STL、GLB 和 `parts.json`；英文构建与中文构建是同一批实体，只换部件名 | GPT-6 写的 CadQuery 脚本（只在实时调用时执行） |
| 浏览器检查，23 步 | 工坊运行在 `127.0.0.1:8015` 时执行 `python tests/check_workspace_browser.py --headless --output <dir>`（见下） | Edge；`requirements-dev.txt` | 服务端返回的文件与源码一致；打开场景时带出预生成的 STEP 实体；环境光遮蔽确实压暗零件；着色、剖切、隔离和两种导出可用；英文界面；390 px 窄屏；按当前提示词写的场景能通过同一个 bridge 渲染；没有任何请求到达模型接口 | GPU 渲染（这里用软件 WebGL）；实时模型结果 |
| 工程渲染图，15 张 | `python pregen_engineering.py <ids> --out <dir> --no-install` | Edge；`requirements-dev.txt`；`pregen_cad.py` 建好的实体 | 每个 STEP 网格都能渲染、没有对不上材质的部件，并计算同一相机下画面与 STEP 轮廓的重合度（IoU） | gpt-image 效果图（那需要 Azure） |
| 端到端部署 | 在仓库根目录执行 `./infra/up.ps1`、`./infra/verify.ps1 -Full`、`./infra/down.ps1`（README 第 2、3、5 步） | 有配额的 Azure 订阅（见 README [操作步骤](../README_CN.md#操作步骤)）、Azure CLI、PowerShell 7.3 | 按 `infra/main.bicep` 在新资源组里创建全部资源；虚拟机从仓库安装工坊，用 Let's Encrypt 证书提供 HTTPS；再通过这个地址检查：健康检查、HTTP 跳转、错误密码被拒绝、登录、15 个场景、每个场景中英文两套预生成实体、用虚拟机托管身份调用一次 GPT-6、实时 **生成 STEP** 并下载 STEP 文件、生成一张 gpt-image 概念图；删除后既没有资源组，也没有软删除状态的 AI 资源 | 虚拟机上的浏览器界面（同样的页面由浏览器检查在本机覆盖）、实时生成 three.js 网页、**生成渲染图** 和方案书；费用 |
| 托管代理版端到端部署 | 在仓库根目录执行 `./infra/up-hosted.ps1`、`./infra/verify.ps1 -Full`、`./infra/down.ps1`（README 第 2b、3、5 步） | 同上，另需提供 Foundry 托管代理的区域和 Python 3.10 及以上 | 按 `infra/hosted.bicep` 在新资源组里创建全部资源；在它的镜像仓库里构建三个镜像（15 个参考实体在数据镜像里建出）；代理版本运行起来；Web 前端通过 HTTPS 应答，经代理调通一次 GPT-6；再通过 Web 前端的地址做上一行的全部检查，GPT-6 调用和 **生成 STEP** 在代理里运行 | 经 Web 前端的浏览器界面（由七步浏览器走查检查，见 README [结果 6](../README_CN.md#结果-6作为-microsoft-foundry-托管代理运行)）、Responses 协议；负载；费用 |
| 在线检查，手动 | 界面上的 **实时调用 GPT-6**、按各种 **风格** **生成渲染图**（**装车 / 装机场景** 还会联网检索）、**生成方案书** | 一套部署（README 第 2 步） | 真实模型路径端到端走通 | 没有自动化；每点一次都消耗 token。**生成 STEP** 和概念图由 `verify.ps1 -Full` 覆盖 |

### 仓库离线测试

在项目根目录（`Agents/Thermal-3D-Modeling-Studio`）执行，只依赖 Python 标准库：

```powershell
python -m unittest discover -s tests -v
```

预期：输出 `Ran 14 tests in ...s` 和 `OK`。

| 测试类 | 用例数 | 断言内容 |
|---|---|---|
| `PythonSyntaxAndAllowListTests` | 4 | `studio/`、`tools/` 和 `tests/` 下全部 `.py` 文件通过 `ast.parse`；中英文各 15 个参考脚本通过 `cad_runner.validate_code`；拒绝危险导入和调用（`os`、`open`、`exec`、`exporters`、`__class__`）且 `extract_code` 正确提取哨兵块和代码围栏；`cad_examples_en/*.py` 无中文残留且其 JSON 表可解析 |
| `ScenarioAndCacheParityTests` | 3 | `studio/scenarios.py` 定义 2 个行业组（`thermal`、`notebook`）共 15 个唯一场景；`studio/cache/` 含 30 份合法的 `gpt-6-astra` JSON 缓存（每场景中英文各一）；`cad_examples/` 与 `cad_examples_en/` 与这 15 个 ID 一致，`coldplate.py` 为 `320 × 180 × 12` mm、6 道流道，`module.py` 含 20 层板式换热器板片，冷板测试夹具含 4 个部件 |
| `InfraAndConfigTests` | 4 | `infra/main.bicep` 强制 `disableLocalAuth: true`、`gpt-6-astra` `2026-09-03`、`gpt-image-2.5-sunburst` `2026-09-08`、Cognitive Services OpenAI User 角色、Trusted Launch 以及 443/80 端口；`infra/hosted.bicep` 关闭本地密钥和镜像仓库的管理员账户、Web 前端只用 HTTPS，并分配 AcrPull、Foundry Agent Consumer、Cognitive Services OpenAI User 角色；`infra/` 脚本（含 `up-hosted.ps1`、`deploy_agent.py`，以及锁定 `azure-ai-projects`、`azure-identity` 版本的 `requirements-deploy.txt`）与默认参数（`Gpt6Capacity = 100`、`ImageCapacity = 2`）完整；`.env.example` 与 `constraints.txt` 与文档锁定版本一致；`tools/vendor_three.py` 锁定 three.js `0.160.0` 的 15 个文件并与 `studio/deploy/vendor_three.sh` 一致 |
| `StudioTestsAndDocsParityTests` | 3 | `studio/tests/test_*.py` 含 88 个单元测试方法（24 + 55 + 9），`studio/tests/*.cjs` 含 39 个 Node 测试（17 + 22）；每份 `docs/*.md` 均有 `_CN.md` 对应页并链回 README；`README.md` 与 `README_CN.md` 载有已核实的全部计数 |

### 浏览器检查

```powershell
$env:PORTAL_USERNAME = 'preview'; $env:PORTAL_PASSWORD = 'local-ui-test-only'
$env:AOAI_ENDPOINT = 'https://example.invalid'; $env:AOAI_REASONING_EFFORT = 'low'
Start-Process python -ArgumentList '-m','uvicorn','app:app','--host','127.0.0.1','--port','8015'
python tests/check_workspace_browser.py --headless --output $env:TEMP\studio-browser-check
```

预期：23 行 `PASS <步骤>`，最后输出 `{"status": "PASS", "checks": 23, ...}`。只要有请求到达 `/api/generate`、`/api/cad`、`/api/render`、`/api/concept` 或 `/api/proposal`，检查就失败（它自己发出的 `/api/cad` 请求在浏览器内用 `tests/fixtures/` 的文件应答）。检查完记得停掉服务。

### 工程渲染图

```powershell
python pregen_engineering.py aidc aps cdu coldplate drawing2d exv fourway mchx module nb_assembly_line nb_chassis_mold nb_packing nb_thermal thermal_sim vehicle_tms --out $env:TEMP\studio-engineering --no-install
```

预期：每个场景一行 JSON，带 `"ok": true` 和 `iou_pct`。去掉 `--no-install` 时，图片还会写进 `render_cache/<id>/`，工坊的「渲染图」页会直接用上。
