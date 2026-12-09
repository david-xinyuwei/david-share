# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明本仓库每一项检查能证明什么、离线测试如何核对已保存的证据，以及离线测试未覆盖的范围。

## 四项检查

| 检查 | 命令 | 前提 | 能证明 | 不能证明 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 只需 Python 3（标准库） | 根目录冒烟日志与 AIPC 章节证据文件齐全；全部 17 个 Python 文件通过 `ast.parse` 语法检查；`.json` 文件均为合法 JSON 或合法 Git LFS 指针；README 引用的核心数字与原始日志和摘要一致；MXC 单变量 UI 矩阵的 7 列在 9 个 Win32 探针上完全一致 | MXC 或 Hyperlight 能在你本机的 Windows 版本上实际运行 |
| MXC Windows 冒烟测试 | `node test_mxc_comprehensive.mjs`（在 `mxc-windows-smoke/` 下） | Windows 11 24H2+、Node.js >= 18、`@microsoft/mxc-sdk`，`hyperlight` 另需 Hyper-V / WHP | 你本机上的 `wxc-exec.exe --probe`、`processcontainer` echo（`0.4.0-alpha`）以及实验性 `hyperlight` micro-VM 运行 Python + `numpy` / `pandas` | BaseContainer velocity key 行为或生产隔离能力 |
| 独立 Hyperlight Sandbox SDK 检查 | `python test_hyperlight_sandbox.py` | 启用 WHP 的 Windows（建议物理机；2026 年 6 月 8 日嵌套虚拟化运行失败）及 `hyperlight-sandbox[wasm,python_guest]` | `hyperlight-sandbox` Wasm backend 的导入、`Sandbox(backend="wasm")` 创建、打印、数学计算、工具回调、快照恢复和默认断网 | MXC `hyperlight-unikraft` 路径的行为 |
| AIPC 双路径实测 | `powershell -File mxc\scripts\Invoke-MXCDemo.ps1`（Path B）或 `python portal/sandbox_api.py`（Path A），位于 `AIPC-Hybrid-Agent-Framework-Evaluation/` | Windows 11、`@microsoft/mxc-sdk@0.7.0`（Path B），或 `requirements.txt` 与 Azure OpenAI / Ollama（Path A） | 你本机 OS tier 上的 ProcessContainer 网络、文件系统与 Win32 能力执行效果，或 MAF + Hyperlight CodeAct 宿主工具链路 | 普通 Windows 11 上 Windows Insider BaseContainer tier 的行为 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

这 20 项测试只使用 Python 标准库，不发起网络请求，也不调用 Azure 或 Hypervisor。2026 年 12 月 9 日在一台 Windows 虚拟机上用 Python 3.13.17 实测：3 次都通过全部 20 项测试，每次用时 0.18 到 0.19 秒（含 Python 启动；unittest 报告 0.064 到 0.069 秒）。

| 测试类 | 测试数 | 断言内容 |
|---|---|---|
| `TestArtifactInventory` | 4 | 根目录日志（`hyperlight-pip-install.log`、`hyperlight-sandbox-direct-test.log`、`hyperlight-wasm-install.log`）与 `test_hyperlight_sandbox.py` 存在且可正常解码；`mxc-windows-smoke/` 包含 40 份 `.log`、7 份 `.json`、5 个脚本（连同根目录共 43 份日志和 6 个脚本）；冒烟目录与 AIPC 章节下全部 38 份 `.json` 为合法 JSON 或合法 Git LFS 指针；`AIPC-Hybrid-Agent-Framework-Evaluation/` 保留中英文 README、13 份策略文件、35 份证据文件、C 探针、PowerShell 脚本和 16 个 Python 文件 |
| `TestPythonAstSyntax` | 3 | `test_hyperlight_sandbox.py` 通过 `ast.parse`、导入 `Sandbox` 并定义 `TEST 1` 至 `TEST 6`；`AIPC-Hybrid-Agent-Framework-Evaluation/` 下全部 16 个 Python 文件通过 `ast.parse`；`portal/sandbox_api.py` 定义了 4 个宿主工具（`read_csv`、`list_host_files`、`host_system_info`、`capture_screenshot`）及 API 处理函数 |
| `TestSmokeEvidenceParity` | 5 | `retest-02-processcontainer-echo.log` 记录了 `0.4.0-alpha`、`AppContainerSID`、`29ms` 与退出码 `0`；`retest-03`、`retest-official-mxc-python-sample-04` 与 `retest-python-node-summary` 记录了 `E_NOTIMPL`（velocity keys `61389575`、`61155944`）、缺少 `bfscfg.exe` 以及 Python / Node.js 退出码（`-1073741515`、`-1073741502`、`0x80070005`）；`hyperlight-setup.log`、`retest-04-hyperlight.log` 与 `retest-05-comprehensive.log` 记录了 `656 MiB`、`221ms`（`restore=0.0ms`、`call=105.9ms`）、`Python 3.12.0 on Unikraft` 与 `{'x': 10, 'y': 30}`；`hyperlight-sandbox-direct-test.log` 记录了 `63.6 ms` 创建耗时和 5 次 `Surrogate process creation failed`；`docs/RESULTS.md` 与 `docs/RESULTS_CN.md` 保留核心冒烟数字 |
| `TestAipcChapterEvidenceParity` | 5 | `fy27_hyperlight_unikraft_stateful_demo_20260629.log` 记录了 build `26200`、commit `ced2b301`、`62ms` 初始化、4 轮耗时（`36ms` 含 `152ms` restore、`3ms`、`182ms`、`11ms`）和 `x=42, z=84, df_sum=252`；`mxc_sdk_0_7_probe_raw.txt` 可解析为 JSON，含 `tier="appcontainer-dacl"` 与 10 项 `canBlock*` 标志；4 份 `fs_policy_*.log` 匹配预期放行/拒绝输出；`task_rbac_policy_probe_summary.txt` 与 `capability_catalog_summary.md` 匹配宿主 7/9 通过、文本锁死 `-1073741502` 以及 `gdi-minimal` / `broad-ui` 均 4/9 通过；`singlevar_capability_matrix.md` 包含 9 个探针 × 7 列完全一致的单变量结果（4 项通过、5 项失败） |
| `TestReadmeAndProbeParity` | 3 | 根目录双语 README 与四份 `docs/` 文档均存在；`win32_capability_probe.c` 调用了全部 9 个 `probe_*` 探针函数；`README.md` 引用的关键数字（`29`、`221`、`105.9`、`656`、`63.6`、`62`、`152`、`182`、`252`、`1073741502`、`26200`）同时存在于 `README.md` 和已保存证据中 |

## 离线测试未覆盖的范围

- 未在离线测试中实际执行 `wxc-exec.exe`、Hyper-V / Windows Hypervisor Platform micro-VM、`hyperlight-sandbox` 或编译后的 `NativeWin32CapabilityProbe.exe`。
- 未对 `AIPC-Hybrid-Agent-Framework-Evaluation/scenarios/` 与 `portal/` 发起真实 LLM、Ollama 或 Azure OpenAI 调用。
- `AIPC-Hybrid-Agent-Framework-Evaluation/README.md` 中引用的网络策略原始日志（`03_network_block.log`、`04_network_allow.log`）未检入 `AIPC-Hybrid-Agent-Framework-Evaluation/mxc/evidence/`，因此离线测试无法直接校验这两份日志。
- 在未执行 Git LFS smudge 的检出目录中，`mxc-windows-smoke/` 与 `AIPC-Hybrid-Agent-Framework-Evaluation/mxc/` 下的 `.json` 文件是 Git LFS 指针；此时离线测试校验指针格式，而不是展开后的 JSON 字段。
