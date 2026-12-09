# Windows 11 上的 Hyperlight 与 MXC：原生沙箱冒烟实测与 AIPC 双路径评估

[![技术栈](https://img.shields.io/badge/%E6%8A%80%E6%9C%AF%E6%A0%88-MXC%20%2B%20Hyperlight%20%2B%20MAF-0078D4)](#目的)
[![环境](https://img.shields.io/badge/Windows%2011-build%2026200%20%C2%B7%20WHP-0078D4)](#实现效果)
[![实测日期](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B%E6%97%A5%E6%9C%9F-2026--06--08%20%E8%87%B3%202026--07--06-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-20%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

在 Windows 上让 AI Agent 调用工具或执行生成代码，需要可靠隔离，同时尽量不强制每台终端依赖 WSL 或 Docker。本目录汇总了围绕 Microsoft Build 2026 [BRK262](https://build.microsoft.com/en-US/sessions/BRK262) 的两组 Windows 实测：2026 年 6 月 8 日完成的 [Microsoft Execution Containers (MXC)](https://github.com/microsoft/mxc)、[Hyperlight](https://github.com/hyperlight-dev/hyperlight) 与 [Hyperlight Sandbox](https://github.com/hyperlight-dev/hyperlight-sandbox) 冒烟测试，以及 2026 年 12 月 7 日并入本目录的 [`AIPC-Hybrid-Agent-Framework-Evaluation/`](AIPC-Hybrid-Agent-Framework-Evaluation/README-CN.md) 章节（原目录文件与 2026 年 6 月 20 日至 7 月 6 日的实测日期均原样保留）。两组工作共同回答五个问题：

1. 在 Windows 11 build 26200 上，MXC `processcontainer` 能否不依赖 WSL 或 Docker 运行 Windows 命令，能否直接运行宿主 Python 或 Node.js？
2. MXC `hyperlight` backend 能否不依赖 WSL 或 Docker，在 Windows 硬件隔离 micro-VM 里运行 Python、`numpy` 与 `pandas`？
3. 独立的 `hyperlight-sandbox` Python SDK（`wasm` backend）能否在同一台嵌套虚拟化 Windows 11 虚拟机上执行代码？
4. 在并入的 AIPC 评估章节中，Path A（Microsoft Agent Framework 配合 Hyperlight CodeAct）与 LangChain、LangGraph 相比表现如何，`hyperlight-unikraft` 能否跨轮保留 Python 状态？
5. 在并入的 AIPC 评估章节中，MXC `0.7.0` 的 ProcessContainer 策略在普通 Windows 11（`appcontainer-dacl` 回退层）上哪些字段真正生效？

答案见[实现效果](#实现效果)。Build 2026 BRK262 完整幻灯片梳理、威胁模型、Hyperlight 家族表与跨平台矩阵见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)；AIPC 双路径评估代码、策略文件与日志见 [`AIPC-Hybrid-Agent-Framework-Evaluation/README-CN.md`](AIPC-Hybrid-Agent-Framework-Evaluation/README-CN.md)；离线校验说明见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。要在 Windows 上复现，按[操作步骤](#操作步骤)执行。

<img src="images/brk262-mxc-architecture.png" width="900" alt="Microsoft Build 2026 BRK262 第 31 页，Microsoft Execution Containers（MXC）。左侧：MXC 是策略驱动的执行层，让开发者声明安全需求、与 IT 和系统策略对应，再翻译成操作系统原语。右侧：agent Copilot CLI 把 SandboxPolicy 交给 SDK（Lifecycle、Discovery / Observability），SDK 把经过 schema 校验的 ContainerConfig（JSON）交给 mxc-exec，mxc-exec 按隔离类型分派到 Process、Container 或 VM 后端，后端通过 Principals、Resources、Devices、IPC 和 UI 这些操作系统原语执行隔离。">

图里画的是 Microsoft Build 2026 [BRK262](https://build.microsoft.com/en-US/sessions/BRK262) 第 31 页的 MXC 官方架构图。agent（图中是 Copilot CLI）用跨平台的 SandboxPolicy 声明意图；MXC SDK 把它转成经过 schema 校验的 ContainerConfig（JSON）；原生程序 `mxc-exec` 按隔离类型把它分派给 Process、Container 或 VM 后端；后端通过操作系统 API 调用，在 Principals、Resources、Devices、IPC 和 UI 这些原语上执行隔离边界。下面的结果 1 和结果 2 测的是两个 MXC 后端：`processcontainer` 和 `hyperlight`。

开始之前要知道四点：全部数据反映 2026 年 6 月 8 日至 7 月 6 日在 Windows 11 build 26200 上的软件状态；MXC 属于早期预览且不构成生产安全边界，[`CreateProcessInSandbox`](https://learn.microsoft.com/en-us/windows/win32/secauthz/createprocessinsandbox) 与 MXC `hyperlight` backend 均为实验性功能（仅限 x86_64、无 guest 网络），Hyperlight 仍处于 1.0 之前；根目录冒烟测试为 Azure `Standard_D8s_v5` 嵌套虚拟化环境下的 N=1 实测；`AIPC-Hybrid-Agent-Framework-Evaluation/` 保留原结构与原证据日志，在未执行 Git LFS smudge 的检出目录中 `.json` 配置与策略文件为 LFS 指针，运行前需拉取实体文件。

## 实现效果

按工作的先后顺序，五个结果：

1. [MXC processcontainer 29 ms 跑通 echo](#结果-1mxc-processcontainer-29-ms-跑通-echo)：在 schema `0.4.0-alpha` 下，`cmd.exe` echo 不依赖 WSL 或 Docker 用时 29 ms（退出码 0）；`0.6.0-alpha` BaseContainer 返回 `E_NOTIMPL`（缺少 velocity keys 61389575 与 61155944），宿主 Python（-1073741515）与 Node.js（-1073741502）在 `0.4.0-alpha` 下运行失败。
2. [MXC hyperlight 221 ms 运行 Python 与 numpy](#结果-2mxc-hyperlight-221-ms-运行-python-与-numpy)：`wxc-exec.exe --experimental` 在 656 MiB Unikraft micro-VM 快照上运行 CPython `3.12.0` 用时 221 ms（`call=105.9ms`，退出码 0），并用 `numpy` 与 `pandas` 算出 `{'x': 10, 'y': 30}`。
3. [Hyperlight Sandbox Python SDK 63.6 ms 创建成功但在嵌套虚拟化下执行失败](#结果-3hyperlight-sandbox-python-sdk-636-ms-创建成功但在嵌套虚拟化下执行失败)：`hyperlight-sandbox` `0.4.0` 在 63.6 ms 内创建 `Sandbox(backend="wasm")`，但随后的 5 项执行测试全部报 `Surrogate process creation failed`。
4. [AIPC Path A 以 MAF 配合 Hyperlight CodeAct 与 4 轮有状态 Unikraft](#结果-4aipc-path-a-以-maf-配合-hyperlight-codeact-与-4-轮有状态-unikraft)：Path A 用 7 个脚本对比 3 个框架并注册 4 个窄权限宿主工具，`hyperlight-unikraft` 原型跨 4 轮保留了变量与 `pandas` DataFrame（初始化 62 ms，第 1 轮 36 ms 含 152 ms restore，第 2 轮 3 ms，第 3 轮 182 ms，第 4 轮 11 ms，`df_sum=252`）。
5. [AIPC Path B 在 appcontainer-dacl 上仅执行 ui.disable 与 readwritePaths](#结果-5aipc-path-b-在-appcontainer-dacl-上仅执行-uidisable-与-readwritepaths)：在 MXC `0.7.0`（`appcontainer-dacl`，probe 报告 10 项 `canBlock*` 标志）下，`ui.disable=true` 直接阻断进程（-1073741502），`readwritePaths` 只允许写入声明目录，7 组单变量 UI 策略在 9 个 Win32 探针上结果完全相同（4 项通过、5 项失败）。

数据来源：结果 1 至 3 来自 2026 年 6 月 8 日在 Azure `Standard_D8s_v5`（8 vCPU、32 GB RAM，开启 Hyper-V / WHP）Windows 11 build 26200 上完成的冒烟测试，原始记录见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)、[`hyperlight-sandbox-direct-test.log`](hyperlight-sandbox-direct-test.log) 以及 [`mxc-windows-smoke/`](mxc-windows-smoke/) 中的 40 份日志（连同根目录共 43 份日志和 6 个脚本）。结果 4 与 5 来自 2026 年 6 月 20 日至 7 月 6 日在 [`AIPC-Hybrid-Agent-Framework-Evaluation/README-CN.md`](AIPC-Hybrid-Agent-Framework-Evaluation/README-CN.md) 中记录的实验，证据文件见 [`AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/fy27_hyperlight_unikraft_stateful_demo_20260629.log`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/fy27_hyperlight_unikraft_stateful_demo_20260629.log)、[`mxc_sdk_0_7_probe_raw.txt`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/mxc_sdk_0_7_probe_raw.txt)、[`task_rbac_policy_probe_summary.txt`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/task_rbac_policy_probe_summary.txt)、[`capability_catalog_summary.md`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/capability_catalog_summary.md) 与 [`singlevar_capability_matrix.md`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/singlevar_capability_matrix.md)。

### 结果 1：MXC processcontainer 29 ms 跑通 echo

2026 年 6 月 8 日，`wxc-exec.exe` 在 schema `0.4.0-alpha` 下通过 AppContainer、Win32k 缓解与 UI Job Object 启动 `cmd.exe`（`mxc-windows-smoke/retest-02-processcontainer-echo.log`）：

```text
AppContainerSID: S-1-15-2-765016552-963608011-301857611-2469397557-874068371-312889715-2281680143
No BFS paths to configure.
Win32k mitigation applied to child process
Process created successfully (PID: 24044)
UI Job Object assigned to child process
MXC_PROCESSCONTAINER_ECHO_ONLY_OK
Runner completed in 29ms
Exit code: 0 (0x00000000)
```

同一台 build 26200 主机上的边界：schema `0.6.0-alpha`（`retest-03-processcontainer-basecontainer.log`）与官方 Python 样例（`retest-official-mxc-python-sample.log`）因 `Experimental_CreateProcessInSandbox` 返回 `E_NOTIMPL` 失败（velocity keys `61389575` 与 `61155944` 未启用）。`0.4.0-alpha` 配置路径策略时（`retest-official-mxc-python-sample-04.log`）因缺少 `bfscfg.exe` 失败；不配路径策略时（`retest-python-node-summary.log`、`retest-05-comprehensive.log`），宿主 Python 3.12.6 返回 `-1073741515`（`0xC0000135`），Node.js v20.18.0 相对路径返回 `-1073741502`（`0xC0000142`）、绝对路径返回 `-1`（`0x80070005`）。

### 结果 2：MXC hyperlight 221 ms 运行 Python 与 numpy

2026 年 6 月 8 日，`wxc-exec.exe --setup-hyperlight` 不依赖 Docker 或 Podman，直接通过 OCI registry API 拉取 Unikraft `v0.9.0` 内核与 initrd，并生成 656 MiB 稀疏快照（`mxc-windows-smoke/hyperlight-setup.log`）。运行 `hyperlight_hello.json`（`retest-04-hyperlight.log`）与 `numpy`/`pandas` 综合测试（`retest-05-comprehensive.log`）均在 Hyper-V / WHP micro-VM 内通过：

```text
MXC_HYPERLIGHT_OK
hyperlight: run ok (restore=0.0ms call=105.9ms exit=0)
Runner completed in 221ms
Exit code: 0 (0x00000000)
---
MXC_HYPERLIGHT_COMPREHENSIVE_OK Python 3.12.0 on Unikraft
{'x': 10, 'y': 30}
```

边界：必须在 x86_64 主机开启 Hyper-V / WHP 并传 `--experimental`，不支持 guest 网络；`@microsoft/mxc-sdk` 的 `createConfigFromPolicy` 尚不接受 `hyperlight`（`sdk-probe.log`），当前可用入口是 `wxc-exec.exe --experimental`。

### 结果 3：Hyperlight Sandbox Python SDK 63.6 ms 创建成功但在嵌套虚拟化下执行失败

2026 年 6 月 8 日，`test_hyperlight_sandbox.py` 在 Python 3.12.6 上测试了 `hyperlight-sandbox` `0.4.0`（走 `hyperlight-wasm` 路径，独立于 MXC 的 `hyperlight-unikraft` 路径，见 `hyperlight-pip-install.log`、`hyperlight-wasm-install.log`、`hyperlight-sandbox-direct-test.log`）：

```text
=== TEST 1: Import & Create Sandbox ===
Import OK
Sandbox created in 63.6 ms
=== TEST 2: Simple print ===
FAIL: Failed to create sandbox: failed to load Wasm runtime: Internal Hyperlight VM error: Create VM error: VM operation error: Failed to create vm: Surrogate process creation failed: Failed to get SurrogateProcessManager
```

TEST 1 在 63.6 ms 内完成，其余 5 项执行测试（TEST 2 打印、TEST 3 数学计算、TEST 4 工具回调、TEST 5 快照恢复、TEST 6 默认断网）在嵌套虚拟化下均触发同样的 surrogate 进程创建失败。根目录冒烟测试未在物理机 Windows 上重复验证。

### 结果 4：AIPC Path A 以 MAF 配合 Hyperlight CodeAct 与 4 轮有状态 Unikraft

并入的 [`AIPC-Hybrid-Agent-Framework-Evaluation/`](AIPC-Hybrid-Agent-Framework-Evaluation/README-CN.md) 章节用 `scenarios/` 与 `portal/` 下的 7 个脚本对比了 LangChain、LangGraph 与 Microsoft Agent Framework 3 个框架，并在 [`portal/sandbox_api.py`](AIPC-Hybrid-Agent-Framework-Evaluation/portal/sandbox_api.py) 中通过 `HyperlightCodeActProvider` 注册了 4 个窄权限宿主工具（`read_csv`、`list_host_files`、`host_system_info`、`capture_screenshot`）。截至 2026 年 6 月 20 日源码扫描，MAF 尚未直接调用 MXC（`MXC_MATCH_COUNT=0`）。

2026 年 6 月 29 日，在开启 WHP 的 Windows build 26200（`winvm2`）上复现 [`hyperlight-dev/hyperlight-unikraft`](https://github.com/hyperlight-dev/hyperlight-unikraft/blob/proto/stateful-demo/host/src/bin/stateful_demo.rs) 的 `proto/stateful-demo` 分支（commit `ced2b301`），确认不重置快照时 Python 状态可跨 4 轮保留（`fy27_hyperlight_unikraft_stateful_demo_20260629.log`）：

| 轮次 | 操作 | 实测耗时 | 输出 |
|---|---|---|---|
| 初始化 | 创建 `pyhl::Runtime` | 62 ms | 运行时创建完成 |
| 第 1 轮 | 定义 `x = 42`、`y = 'hello from turn 1'` | 36 ms（含 152 ms restore） | `x = 42, y = 'hello from turn 1'` |
| 第 2 轮 | 计算 `z = x * 2` 并读取 `y` | 3 ms | `z = x * 2 = 84`，`y` 保留 |
| 第 3 轮 | 导入 `pandas`，构建 DataFrame `[x, z, x+z]` | 182 ms | 数值 `42`、`84`、`126` |
| 第 4 轮 | 对 DataFrame 的 `val` 列求和 | 11 ms | `x=42, z=84, df_sum=252` |

边界：有状态执行目前仅在原型分支验证通过，尚未合入 MXC 主干。

### 结果 5：AIPC Path B 在 appcontainer-dacl 上仅执行 ui.disable 与 readwritePaths

2026 年 7 月 5 日与 6 日，`@microsoft/mxc-sdk@0.7.0`（`wxc-exec.exe --probe`）报告 `tier: "appcontainer-dacl"`、`needsDaclAugmentation: true`、`bfscfgPresent: false`、`bfsCompiledIn: false` 以及 10 项 `canBlock*` UI 能力标志（`mxc_sdk_0_7_probe_raw.txt`）。原生验证使用了 [`win32_capability_probe.c`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/examples/win32_capability_probe.c)（9 个 Win32 API 探针）和文件系统写入策略：

| 策略测试 | 配置项 | 退出码或结果 | 证据 |
|---|---|---|---|
| 文本任务锁死 | `ui.disable=true`（`Task-Text-Lockdown`） | 退出码 `-1073741502`，进程被阻断 | [`task_rbac_policy_probe_summary.txt`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/task_rbac_policy_probe_summary.txt) |
| 绘图 UI 放行 | `ui.disable=false`（`drawing-ui`、`gdi-minimal`、`broad-ui`） | 三者退出码均为 `0`；`gdi-minimal` 与 `broad-ui` 9 项探针通过 4 项（宿主基线通过 7 项）；`drawing-ui` 没有记录到探针结果（通过 0、失败 0） | [`capability_catalog_summary.md`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/capability_catalog_summary.md)、[`task_rbac_policy_probe_summary.txt`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/task_rbac_policy_probe_summary.txt) |
| 单变量 UI 矩阵 | 7 组运行：全锁基线加 6 个单项 UI 开关 | 7 组结果完全一致（4 项通过、5 项失败） | [`singlevar_capability_matrix.md`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/singlevar_capability_matrix.md) |
| 文件系统范围 | `readwritePaths` 对比基线 / `readonlyPaths` / 其他目录 | 仅声明目录输出 `MXC_FS_WRITE_ALLOWED`，其余报 `Access is denied` 或 DACL 错误 | [`fs_policy_02_readwrite_allowed.log`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/fs_policy_02_readwrite_allowed.log) |

边界：在普通 Windows 11（`appcontainer-dacl`）上，细分 UI 开关（`ui.clipboard`、`ui.injection`、`isolation`、`desktopSystemControl`、`systemSettings`、`ime`）目前只停留在 schema 声明层，尚未在运行时逐项生效。网络策略结果（`curl` 阻断返回 `mxc_http:000`、退出码 6，放行返回 `mxc_http:200`、退出码 0）记录在 [`AIPC-Hybrid-Agent-Framework-Evaluation/README-CN.md`](AIPC-Hybrid-Agent-Framework-Evaluation/README-CN.md) 中，但这两份原始日志（`03_network_block.log`、`04_network_allow.log`）未检入 `mxc/evidence/`；`pip` 安装则在更早的 BFS 文件系统阶段失败（`pip_policy_probe_summary.txt`）。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 安装 MXC SDK，2026 年 6 月 8 日（`npm install @microsoft/mxc-sdk`） | Azure `Standard_D8s_v5` 虚拟机（8 vCPU、32 GB 内存），Windows 11 build 26200，嵌套虚拟化 | 第一次安装 3 s，复测 1 s | 未计算：所用价目表里没有 `Standard_D8s_v5` |
| 生成 Hyperlight 快照，2026 年 6 月 8 日（`wxc-exec.exe --setup-hyperlight`，快照 656 MiB） | 同一台 `Standard_D8s_v5` 虚拟机 | 未记录 | 未计算：所用价目表里没有 `Standard_D8s_v5` |
| MXC 冒烟运行，2026 年 6 月 8 日（`processcontainer` echo、`hyperlight` hello、`node test_mxc_comprehensive.mjs` 的 7 项检查；结果 1 和 2） | 同一台 `Standard_D8s_v5` 虚拟机 | echo 用时 29 ms，hyperlight hello 用时 221 ms，7 项检查共 1.23 s | 未计算：所用价目表里没有 `Standard_D8s_v5` |
| Hyperlight Sandbox SDK 检查，2026 年 6 月 8 日（`pip install`、`python test_hyperlight_sandbox.py`；结果 3） | 同一台 `Standard_D8s_v5` 虚拟机 | 创建沙箱 63.6 ms；安装和整个脚本的耗时未记录 | 未计算：所用价目表里没有 `Standard_D8s_v5` |
| 有状态 `hyperlight-unikraft` 演示，2026 年 6 月 29 日（`stateful-demo.exe`；结果 4） | `winvm2`，Windows build 26200，开启 WHP；机器规格未记录 | 创建运行时 62 ms，4 轮依次为 36、3、182、11 ms | 未计算：机器规格未记录 |
| MXC `0.7.0` 策略探测，2026 年 7 月 5 日与 6 日（`wxc-exec.exe`、`NativeWin32CapabilityProbe.exe`；结果 5） | `appcontainer-dacl` 层上的 Windows 11；没有记录是哪台机器 | 未记录；摘要文件只记了开始时间 | 未计算：没有记录是哪台机器 |
| Path A 框架脚本与门户（`scenarios/` 与 `portal/` 下的 7 个脚本；结果 4） | AIPC VM（Windows 11、NPU）、East Asia 区域的 Linux D4s_v5 门户虚拟机、经 APIM 调用的 Azure OpenAI gpt-5.4 | 未记录 | 未计算：所用价目表里没有 D4s_v5，token 用量也没有记录 |
| 离线测试（第 1 步，`python -m unittest discover -s tests`） | 本机；在 Windows 上用 Python 3.13.17 实测 | 1 秒以内（20 项测试） | 不产生 Azure 费用 |

数据来源：安装耗时取自 npm 在 [`mxc-npm-install.log`](mxc-windows-smoke/mxc-npm-install.log)（“added 4 packages in 3s”）和 [`retest-npm-install.log`](mxc-windows-smoke/retest-npm-install.log)（“in 1s”）里打印的行；29 ms 和 221 ms 是 [`retest-02-processcontainer-echo.log`](mxc-windows-smoke/retest-02-processcontainer-echo.log) 与 [`retest-04-hyperlight.log`](mxc-windows-smoke/retest-04-hyperlight.log) 里 runner 打印的耗时；1.23 s 是 [`retest-05-comprehensive.log`](mxc-windows-smoke/retest-05-comprehensive.log) 第一个和最后一个时间戳之差（UTC 11:13:44.943 至 11:13:46.173）；63.6 ms 是 [`hyperlight-sandbox-direct-test.log`](hyperlight-sandbox-direct-test.log) 里 TEST 1 的输出；各轮耗时取自 [`fy27_hyperlight_unikraft_stateful_demo_20260629.log`](AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/fy27_hyperlight_unikraft_stateful_demo_20260629.log) 的输出；离线测试在 2026 年 12 月 8 日计时（20 项测试用时 0.381 s，算上 Python 启动共 0.54 s）。[`hyperlight-setup.log`](mxc-windows-smoke/hyperlight-setup.log)、[`hyperlight-pip-install.log`](hyperlight-pip-install.log) 和 [`hyperlight-wasm-install.log`](hyperlight-wasm-install.log) 都没有打印耗时。机器信息取自 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md#running-on-azure) 和 AIPC 章节的 [Running on Azure](AIPC-Hybrid-Agent-Framework-Evaluation/README-CN.md#running-on-azure) 表。价格来自 Azure Retail Prices API（Linux、即用即付，2026 年 12 月 8 日读取）；这份价目表只有 GPU 虚拟机规格，没有 `Standard_D8s_v5` 和 D4s_v5，根目录的测试也没有记录区域，本目录没有记录任何价格，所以这里不给费用。这些数字不含存储、网络、两次运行之间的空闲时间和每台虚拟机开机的时长，也不含 Path A 的 Azure OpenAI token；这些都没有记录。

## 隔离级别与路径选择

按以下对照在已验证的后端和两条 AIPC 实现路径之间选型（完整跨平台矩阵与 Build 2026 幻灯片见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)；Path A 与 Path B 详细对比见 [`AIPC-Hybrid-Agent-Framework-Evaluation/README-CN.md`](AIPC-Hybrid-Agent-Framework-Evaluation/README-CN.md)）：

| 路径或后端 | 隔离层 | 实测启动耗时 | 适用场景 |
|---|---|---|---|
| MXC `processcontainer`（Path B 默认） | AppContainer + Job Object（Ring 0） | 29 ms（`0.4.0-alpha` echo） | 需要 `ui.disable`、网络或 `readwritePaths` 策略约束的 Windows 原生命令 |
| MXC `hyperlight`（`hyperlight-unikraft`） | Hyper-V micro-VM（Ring -1） | 221 ms（656 MiB 快照） | 不装 WSL 或 Docker，硬件隔离运行 CPython 与 `numpy`/`pandas` |
| Hyperlight core（直接 Rust） | Hyper-V micro-VM（Ring -1） | 1 至 2 ms（[上游报告](https://opensource.microsoft.com/blog/2024/11/07/introducing-hyperlight-virtual-machine-based-security-for-functions-at-scale/)） | 极低开销的 `no_std` Rust 或 C guest |
| MAF + Hyperlight CodeAct（Path A） | 代码进 micro-VM + 4 个窄权限宿主工具 | 62 ms 有状态 Unikraft 初始化 | 需要 HITL、工作流 checkpoint 与云端本地路由的多步 Agent 循环 |

## 操作步骤

按以下步骤先离线核对已保存证据，再按需在自己的 Windows 主机上复现冒烟测试或 AIPC 演示。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 获取代码并运行 20 项离线测试 | `git sparse-checkout`、`python -m unittest discover -s tests` | 1 秒以内 |
| 2 | Windows 11 x64 主机或虚拟机 | 安装 `@microsoft/mxc-sdk` 并运行 `processcontainer` 与 `hyperlight` 冒烟测试 | `npm install @microsoft/mxc-sdk`、`wxc-exec.exe`、`node test_mxc_comprehensive.mjs` | `npm install` 1 至 3 秒；其余未记录 |
| 3 | Windows 11 x64（WHP） | 运行独立的 `hyperlight-sandbox` Python SDK 检查 | `pip install "hyperlight-sandbox[wasm,python_guest]"`、`python test_hyperlight_sandbox.py` | 未记录 |
| 4 | Windows 11 x64 | 运行并入的 AIPC Path A 门户与沙箱，或 Path B MXC 0.7 策略测试 | `python portal/sandbox_api.py` 或 `powershell -File mxc\scripts\Invoke-MXCDemo.ps1` | 未记录 |

前提条件：

- **离线检查（第 1 步）。** 仅需 Python 3 标准库；2026 年 12 月 9 日已在 Windows 上使用 Python 3.13.17 验证通过（[`docs/TESTING_CN.md`](docs/TESTING_CN.md#离线测试)），无需 Azure 订阅、网络或 Hyper-V。
- **MXC Windows 冒烟测试（第 2 步）。** Windows 11 24H2+ x64（实测 build 26200）、Node.js >= 18（实测 v20.18.0），运行 `hyperlight` backend 另需开启 Hyper-V / Windows Hypervisor Platform。若工作树中的 `.json` 文件是 Git LFS 指针，运行 `wxc-exec.exe` 前先执行 `git lfs pull`。
- **Hyperlight Sandbox Python SDK（第 3 步）。** 开启 WHP 的 Windows x64（建议物理机，2026 年 6 月 8 日嵌套虚拟化运行失败）及 Python 3.12+。
- **AIPC 章节（第 4 步）。** Path A 需要安装 `AIPC-Hybrid-Agent-Framework-Evaluation/requirements.txt`、配置 Azure OpenAI（`AOAI_ENDPOINT`、`AOAI_KEY`）或本地 Ollama，并为 `portal/sandbox_api.py` 开启 WHP。Path B 需要 Windows 11、PowerShell 与 `@microsoft/mxc-sdk@0.7.0`。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Hyperlight-MXC-Sandbox-Landscape
cd Agents/Hyperlight-MXC-Sandbox-Landscape

python -m unittest discover -s tests
```

离线测试不依赖网络和虚拟化，结尾输出：

```text
Ran 20 tests in <n>s

OK
```

### 2. 运行 MXC processcontainer 与 hyperlight 冒烟测试

进入 `mxc-windows-smoke/` 目录（确保 Git LFS 已拉取真实 `.json` 配置文件）：

```powershell
cd mxc-windows-smoke
npm init -y
npm install @microsoft/mxc-sdk
.\node_modules\@microsoft\mxc-sdk\bin\x64\wxc-exec.exe processcontainer_hello_0_4_echo_only.json
.\node_modules\@microsoft\mxc-sdk\bin\x64\wxc-exec.exe --setup-hyperlight
.\node_modules\@microsoft\mxc-sdk\bin\x64\wxc-exec.exe --experimental hyperlight_hello.json
node test_mxc_comprehensive.mjs
```

预期关键输出行（取自 `retest-02-processcontainer-echo.log`、`retest-04-hyperlight.log` 与 `retest-05-comprehensive.log`）：

```text
MXC_PROCESSCONTAINER_ECHO_ONLY_OK
MXC_HYPERLIGHT_OK
MXC_HYPERLIGHT_COMPREHENSIVE_OK Python 3.12.0 on Unikraft
{'x': 10, 'y': 30}
```

### 3. 运行独立的 Hyperlight Sandbox Python SDK 检查

```powershell
pip install "hyperlight-sandbox[wasm,python_guest]"
python test_hyperlight_sandbox.py
```

预期开头输出（取自 `hyperlight-sandbox-direct-test.log`；TEST 2 至 TEST 6 需要主机支持 WHP surrogate 进程创建）：

```text
=== TEST 1: Import & Create Sandbox ===
Import OK
Sandbox created in 63.6 ms
```

### 4. 运行 AIPC 双路径评估

在 `AIPC-Hybrid-Agent-Framework-Evaluation/` 目录下按 Path A 或 Path B 运行（完整说明与证据索引见 [`AIPC-Hybrid-Agent-Framework-Evaluation/README-CN.md`](AIPC-Hybrid-Agent-Framework-Evaluation/README-CN.md)）：

```powershell
cd AIPC-Hybrid-Agent-Framework-Evaluation

# Path A: MAF comparison portal and Hyperlight sandbox API
pip install -r requirements.txt
python portal/server.py
python portal/sandbox_api.py

# Path B: MXC 0.7 probe and policy demo harness
npm install @microsoft/mxc-sdk@0.7.0
.\node_modules\.bin\wxc-exec.exe --probe
powershell -File mxc\scripts\Invoke-MXCDemo.ps1
```

### 某一步停下来时

| 你看到的提示 | 怎么处理 |
|---|---|
| `Experimental_CreateProcessInSandbox returned E_NOTIMPL. The following velocity keys are not enabled: 61389575, 61155944.` | 普通 Windows 11 请改用 schema `0.4.0-alpha`（`processcontainer_hello_0_4_echo_only.json`），或在 Windows Insider 上开启对应 BaseContainer velocity keys |
| `Filesystem policy error: bfscfg.exe` 缺失（当前 Windows build 不支持 BFS） | 使用 `0.4.0-alpha` 时移除路径策略，或改用 `@microsoft/mxc-sdk@0.7.0` 在 `appcontainer-dacl` 层通过 `readwritePaths` 做简单目录写入 |
| `processcontainer` 运行 Python 或 Node.js 返回 `exit code: 3221225781`（`-1073741515`）或 `3221225794`（`-1073741502`） | 在 build 26200 上改用 MXC `hyperlight` backend（`--experimental`）运行 Python；`0.4.0-alpha` AppContainer 会阻断宿主运行时 DLL 访问 |
| `Error: Containment type 'hyperlight' is not yet supported.` | 直接调用 `wxc-exec.exe --experimental`，不要通过 `@microsoft/mxc-sdk` 的 `createConfigFromPolicy` 构造 `hyperlight` 配置 |
| `Surrogate process creation failed: Failed to get SurrogateProcessManager` | 换到开启 WHP 的物理机 Windows 上运行 `test_hyperlight_sandbox.py`，或改走 MXC 的 `hyperlight-unikraft` 路径 |
| `error: BaseContainer is unavailable; DACL fallback requires write-DAC permission` | 先创建 `readwritePaths` 中声明的目标目录，并确保当前用户对该目录具备 write-DAC 权限 |
| `AppContainer processes may be unable to read metadata of the system-drive root` | 按 `mxc_sdk_0_7_probe_raw.txt` 提示，以管理员身份运行 `wxc-host-prep prepare-system-drive` |
| `config_error: AOAI_KEY not set` | 复制 `AIPC-Hybrid-Agent-Framework-Evaluation/.env.example` 为 `.env`，填入 `AOAI_ENDPOINT` 与 `AOAI_KEY` 后再调用 `/api/codeact/run` |
| `wxc-exec.exe` 解析以 `version https://git-lfs.github.com/spec/v1` 开头的 `.json` 配置失败 | 执行 `git lfs pull` 拉取 Git LFS 中的实体 `.json` 策略与配置文件 |

