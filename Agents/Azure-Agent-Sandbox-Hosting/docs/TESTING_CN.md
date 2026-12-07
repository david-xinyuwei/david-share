# 测试说明

[English](TESTING.md) · 返回 [README](../README_CN.md)

本页说明 5 项离线检查分别证明什么、`tests/` 里 215 个测试各自断言什么、哪些检查需要在线 Azure 资源，以及哪些内容尚未测试。

## 五项离线检查

[CI 工作流](../../../.github/workflows/agent-sandbox-hosting-ci.yml)在 Ubuntu 和 Windows 上用 Python 3.12 运行全部 5 条命令，不依赖任何 Azure 凭据：

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 重建测量指标 | `python tools/build_measurements.py --check` | Python 3.10+ | `evidence/runs/` 下每份记录与 `evidence/runs/INDEX.json` 的 SHA-256 一致，算术与时间线约束成立，`evidence/measurements.json` 与全新重建结果一致（206 项指标） | 当前在线 Azure 时延与 2026-09-22 至 2026-10-18 实测相同 |
| 重新渲染四页文档 | `python tools/render_docs.py --check` | Python 3.10+ | `README.md`、`README_CN.md`、`VALIDATION.md` 和 `VALIDATION_CN.md` 中的每张生成表与行内 `<!--v:...-->` 数值都与重新渲染结果一致 | 手工正文的完整性 |
| 校验架构图与图标 | `python tools/build_diagrams.py --check` | Python 3.10+ | 两套架构 SVG/PNG 图（4 张图）及全部 8 个 Microsoft Azure 图标与 `images/SOURCES.json` 的哈希和尺寸一致 | 每种屏幕上的视觉可读性 |
| 校验四页文档规则 | `python tools/validate_docs.py` | Python 3.10+ 与 `bash` | 13 项文档规则全部通过：章节标题、五路径表格、canonical 声明与实测顺序、实测小节结构、相对链接、双语图片与数字一致、步骤命令安全、`bash -n` 语法及私有内容防护 | 云端部署命令在全新订阅中一定成功 |
| 离线测试套件 | `python -m pytest -q` | Python 3.10+ 与 `requirements-dev.txt` | `tests/` 中全部 215 个测试通过，含逐项破坏守卫测试与在线工具的离线 mock 失败路径测试 | 在线 Azure API 行为或订阅配额 |

在 `Agents/Azure-Agent-Sandbox-Hosting` 目录运行全部 5 项检查：

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python tools/build_measurements.py --check
python tools/render_docs.py --check
python tools/build_diagrams.py --check
python tools/validate_docs.py
python -m pytest -q
```

在 Windows 上用 `.venv\Scripts\activate` 代替 `. .venv/bin/activate`，并确保 `PATH` 中 Git Bash（`bash`）位于 WSL bash 之前，避免 `bash -n` 因换行符报错。

## 离线 pytest 测试套件

`python -m pytest -q` 运行 215 个测试，不调用 Azure、不依赖 Azure SDK，也不访问网络：

| 测试文件 | 用例数 | 断言内容 |
|---|---|---|
| [`tests/test_evidence.py`](../tests/test_evidence.py) | 43 | `evidence/measurements.json` 与全新重建一致；路径 A 中位数与原始记录一致且复合中位数不等于各列中位数相加；路径 D 缓存/新节点区分、节点容量上限（每节点 5 个、合计 12 个）、拒绝码和跨会话恢复边界成立；偶数样本不输出中位数；篡改运行文件、未入索引文件、非法耗时（`NaN`、`inf`、负数、布尔、字符串）、C 恢复时间线倒序、D 配对 pod 耗时异常、丢失暗号以及 E 大页容量漂移都会触发 `BuildError` |
| [`tests/test_guards.py`](../tests/test_guards.py) | 58 | 逐项制造单点破坏，验证 `tools/validate_docs.py` 每个守卫都会失败：删除或新增 README 标题、隔离表漏路径、重新引入已撤回的同容器或预览描述、删除 `ResponsesHostServer`、上游字母映射或可选规格漂移、表格出现在输入之前、缺少边界小节、漏掉或打乱实测顺序、单语言改数字或交换单元格数字、断链、超宽图（`> 900` px）、步骤命令中出现字面订阅 ID、在部署步骤里混入测量脚本、出现 `set -e` / `exit`、bash 语法错、缺少虚拟环境激活、`az group delete` 去确认或合块，以及私有内容泄露 |
| [`tests/test_pages.py`](../tests/test_pages.py) | 29 | 四份文档与全新渲染一致且渲染幂等；实测按 A–E 及日期升序排列；13 项 `validate_docs.py` 规则全部通过；架构图与 `images/SOURCES.json` 尺寸一致；关键指标存在且每个 `<!--v:...-->` 键都在 `measurements.json` 中；对比表换行折行前后列数、行数、标识符与数字完全无损；未知生成块或行内键会触发 `RenderError` |
| [`tests/test_tools.py`](../tests/test_tools.py) | 85 | `tools/` 下全部 14 个脚本在无 Azure SDK 时能输出 `--help` 并以 0 退出；架构图渲染失败时保留旧 PNG；`check_isolation.py` 用保存的 pod/node 样例判定隔离并在内核读取被拒、为空或超时时 fail closed；`aca_sandbox.py` 与 `measure_aca.py` 校验缺配置退出 2、拒绝空回答、等待 8080 端口、校验恢复后状态并区分 `full` 与 `novolume`；`measure_responses.py` 与实测提示词一致、按阶段刷新令牌、任意阶段或 pod 读写删除失败均退出 1 并写错误报告；`measure_e2b.py`、`e2b_agent.py`、`measure_code_interpreter.py`、`measure_sessions.py` 与 `measure_c.py` 在离线 fake 下验证状态增长、资源清理、拒绝处理与退出码 |

## 在线测量与隔离检查工具

需要调用 Azure、Kubernetes 或 E2B VM 的命令列在 [`VALIDATION_CN.md`](../VALIDATION_CN.md#测试与离线校验)：

- `tools/aca_sandbox.py`、`tools/measure_aca.py`（路径 A）
- `tools/measure_responses.py`、`tools/measure_sessions.py`（路径 B 与 D）
- `tools/measure_c.py`、不带 `--pods-json` 的 `tools/check_isolation.py`（路径 C 与 D）
- `tools/measure_e2b.py`、`tools/e2b_agent.py`、`tools/measure_code_interpreter.py`（路径 E）

这些脚本会创建、停止、挂起或删除云资源，运行前必须取得资源所有者明确授权。

## 没有测试的内容

- 仓库整理完成后，在全新 Azure 订阅中把[操作步骤](../README_CN.md#操作步骤)的参数化命令端到端重跑一遍（历史原始运行产生了当前记录；`--help` 与离线逻辑已覆盖）。
- East US 2 以外的 Azure 区域，以及使用 Azure Cloud Shell 作为操作终端。
- 删除沙箱或会话后，五条路径上数据能否继续保留。
- 路径 A 和 B 的宿主机或 pod 故障注入（两个服务均无注入接口）、B 回收空闲会话的精确时刻（只在等待结束后读了一次状态），以及路径 E 整台 VM 或系统盘丢失。
- 由 Foundry 治理的 agent 按任务调用 ACA 沙箱、D 在有空闲容量时的并发时延、E2B Bring Your Own Cloud / private cloud，以及 E2B 官方 Azure Terraform 模块用新盘替换实例。
