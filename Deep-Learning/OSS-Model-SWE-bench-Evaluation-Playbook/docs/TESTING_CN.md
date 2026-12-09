# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页说明本仓库每一项检查能证明什么、如何在本地运行离线检查、每个 `unittest` 测试类的断言范围，以及离线测试未覆盖的边界。

## 检查清单

| 检查项 | 命令 | 依赖条件 | 能证明什么 | 不能证明什么 |
|---|---|---|---|---|
| Python 语法检查 | `python3 -m py_compile scripts/*.py tests/*.py` | Python `3.12` | 所有 Python 脚本和测试模块均可正常编译 | 运行期行为或端点兼容性 |
| Shell 语法检查 | `bash -n scripts/setup_environment.sh scripts/run_generation.sh scripts/run_official_harness.sh scripts/run_scored_canary.sh` | `bash` | 4 个 Shell 包装脚本均无语法错误 | Docker 或上游 `mini-swe-agent` 实际运行 |
| 仓库校验 | `python3 scripts/validate_repo.py .` | Python `3.12` | 必需文件齐全、双语 README 对等（H2 数量、代码块、URL、数字、行内代码、图片）、本地链接有效、无禁止的路径/秘密/UUID、PNG 尺寸为 `1280x720`、固定 `mini-swe-agent==2.4.6` 与 `Pillow==12.3.0`、固定 SWE-bench 提交 `f7bbbb2ccdf479001d6467c9e34af59e44a840f9`、端点模式与对比标记齐全、运行时代码未耦合硬件或客户 | 线上端点连通性或 SWE-bench 分数 |
| 离线单元测试 | `python3 -m unittest discover -s tests -v` | Linux `x86_64`、Python `3.12`、`PyYAML`、`Pillow`、`bash`、DejaVu Sans 字体 | 冻结争议集、对比合同校验、清单分片、predictions 校验、生效配置审计、报告合并、资产哈希、预检 HTTP 处理、Shell 包装行为、架构图字节级复现，以及 README 与封存 YAML 的证据一致性 | 真实 Azure Foundry 或 GPU VM 调用、真实 Docker 判分或模型准确率 |
| 依赖安全审计（CI，只报告） | `pip-audit -r requirements-lock.txt --progress-spinner off` | `pip-audit==2.10.1` 与网络访问（在 GitHub Actions 中运行，设置 `continue-on-error: true`） | CI 日志列出 `requirements-lock.txt` 中锁定依赖的已知漏洞公告；锁文件记录的是实测时的环境，所以发现公告时作业不失败 | 锁定依赖没有已知漏洞，或未锁定版本的运行期兼容性 |

## 本地运行方式

在 Linux `x86_64` 主机（或 WSL Ubuntu 且 `scripts/*.sh` 为 LF 换行）中运行两个 `Makefile` 目标：

```bash
make validate
make test
```

`make validate` 通过后输出：

```text
REPO_VALIDATION=PASS h2=4 code_blocks=21 image=1280x720
```

`make test` 会执行 `python3 -m unittest discover -s tests -v`，通过后输出：

```text
Ran 58 tests in <n>s

OK
```

## 离线测试类明细

`tests/` 中的 `58` 个测试不发起任何外网请求、不调用 Azure、也不启动 Docker 容器（预检 HTTP 测试在进程内启动本地 `127.0.0.1` 模拟服务）。

| 模块 | 测试类 | 测试数 | 断言内容 |
|---|---|---|---|
| `tests/test_frozen_disputes.py` | `FrozenDisputeTests` | `9` | `build_dispute_manifest.py` 冻结双向通过/未通过差异（`REFERENCE_PASS_CANDIDATE_NOT` 与 `CANDIDATE_PASS_REFERENCE_NOT`）并拒绝覆盖；`finalize_frozen_disputes.py` 对每条冻结争议仅替换一次，遇到部分子集、分片重叠、覆盖不全或元数据过期时失败关闭，支持 `0` 争议场景无复测报告收尾，并复现 `6` 题 / `4` 争议离线示例（`50.0%`） |
| `tests/test_parity_contract.py` | `ParityContractTests` | `10` | `compare_run_contracts.py` 正确判定 `MODEL_AND_METHOD_ALIGNED`、`FINETUNING_METHOD_ALIGNED`、`MODEL_SELECTION_METHOD_ALIGNED`、`METHOD_ALIGNED`（存在未验证身份哈希）与 `ADAPTED_RUN`（未加 `--accept-adapted` 时退出码 `3`）；遇到模型 revision、采样参数、分片清单或微调平台漂移时以退出码 `4` 失败关闭；`context_length` 低于 `required_context_tokens` 时以退出码 `1` 报错（`PARITY_CONTRACT_INVALID`） |
| `tests/test_shard_manifest.py` | `ShardManifestTests` | `3` | `shard_instance_manifest.py` 将清单均匀拆分为互不重叠的分片且并集严格一致，结果不受输入行序影响，遇到重复 instance ID 时失败关闭 |
| `tests/test_validation_tools.py` | `ValidationToolTests` | `36` | 校验 `validate_predictions.py`、`audit_effective_configs.py`、`merge_official_reports.py`、`swebench_outcomes.py`、`hash_assets.py`、`provider_compat.py`、`preflight_provider.py`、`run_generation.sh` 与 `run_official_harness.sh`；验证 `swebench_workflow.png`、`swebench_roles.png`、`mimo_swebench_result.png` 与生成器字节一致；校验 `live-azure-gpu-vm-mimo-v25-pro-full500.yaml` 算术闭合（`360 + 112 = 472`，`472 + 27 + 1 = 500`，`72.00%`）；验证所有封存 `examples/live-*.yaml` 的声明边界，并核对 `README.md` 与 `README-CN.md` 的数字、sparse-checkout 命令和四条 Azure 路径 |

## 离线测试未覆盖的范围

- **真实模型端点。** `preflight_provider.py` 仅对本地回环 HTTP 服务测试；CI 不调用真实的 Azure GPU VM（SGLang/vLLM）、AI Foundry OSS Serverless、AI Foundry / Fireworks 或 AI Foundry Managed Compute。
- **真实的 `mini-swe-agent` 与 Docker 判分。** `run_generation.sh` 与 `run_official_harness.sh` 测试使用模拟 `docker` 和 `python` 可执行文件来检验 CLI 参数、环境变量隔离、非空目录保护和秘密不进 `argv`；真实容器运行与官方测试判分需要 Linux Docker 主机（`120GB` 磁盘、`16GB` 内存、`8` 核 CPU）。
- **原生 Windows 执行。** 本指南面向 Linux `x86_64`（与 GitHub Actions `ubuntu-latest` 一致）。在原生 Windows 上运行 `unittest` 时，涉及 POSIX `bash` 路径的 `11` 个 Shell 包装测试与依赖 Linux DejaVu Sans 字体路径（`/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf`）的 `3` 个图复现测试会失败。
