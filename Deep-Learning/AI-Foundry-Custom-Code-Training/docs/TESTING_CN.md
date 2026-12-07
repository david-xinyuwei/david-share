# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) / [English README](../README.md)

本页说明仓库内全部自动化检查的覆盖范围、本地运行命令、每项测试证明什么，以及哪些环节需要真实 Azure 订阅环境。

## 四项检查

| 检查项 | 命令 | 前置依赖 | 能证明什么 | 不能证明什么 |
|---|---|---|---|---|
| 离线 `unittest` 套件 | `python -m unittest discover -s tests -v` | 仅需 Python 标准库 | job contract 校验、SKU 映射、fail-closed 配置与 override 拒绝路径、隔离上传快照、两项源码 patch 转换，以及 `evidence/` 文件与中英文 README 数字一致 | Azure API 是否接受请求、GPU 可用性或模型收敛 |
| 完整 `pytest` 套件 | `python -m pytest tests -q` | `requirements-dev.txt`（无需 Azure 凭据或 GPU） | 上述 8 项 `unittest`，外加 90 项契约、JSONL、快照隔离、部分上传恢复、凭据、CLI 与 patch 拒绝路径测试（基于内存 SDK fake） | 线上 Foundry 认证、ACR 镜像构建或集群容量 |
| 源码编译与确定性仓库门禁 | `python -m compileall -q scripts tools patches tests docker/verify_stack.py` 与 `python scripts/validate_repo.py` | 仅需 Python | 全部 Python 文件可编译、23 个必需文件与 13 张截图完整、双语 README 结构一致、14 步指标行与 `evidence/training-metrics.jsonl` 精确一致、quota 算术与 12 个上游哈希匹配证据链，且 Dockerfile 固定了实测基础镜像 digest | 线上云端行为或多节点扩展性 |
| 合并 Dockerfile 静态检查（CI） | `docker buildx build --check --file docker/Dockerfile .` | Docker Buildx | Dockerfile 语法与构建规则通过静态校验 | GPU 运行期（`torch.cuda.is_available()` 只能在真实 GPU 节点验证） |

## 标准库离线测试（`tests/test_offline.py`）

```bash
python -m unittest discover -s tests -v
```

这 8 项测试不依赖任何第三方包、Azure 凭据或网络连接。

| 测试类 | 用例数 | 断言内容 |
|---|---|---|
| `JobContractTests` | 3 | `configs/foundry-job.example.json` 在 placeholder 模式下通过、在实跑模式下被拒绝；`configs/foundry-job.schema.json` 的 SKU 枚举与 `SKU_TO_INSTANCE_TYPE`、`SKU_TO_GPUS_PER_NODE` 一致；`build_contract` 生成正确的 NC96ads Ray 契约；拒绝 `:latest` 镜像与 Hydra `+` 前缀 |
| `PreflightAndSnapshotTests` | 2 | `build_preflight_report` 在 12 文件样本布局上返回 `PREFLIGHT_PASS` 且 `sideEffects` 为空；`create_upload_snapshot` 将上传目录与源目录修改隔离并捕获快照篡改；`validate_jsonl` 拒绝缺少 `user` 轮次的样本 |
| `PatchTransformTests` | 1 | `add_fsdp2_set_guard` 与 `make_temperature_div_out_of_place` 幂等、输出合法 Python，并拒绝非独立语句形式的 `.div_(temperature)` |
| `EvidenceParityTests` | 2 | `evidence/sdk-demo-runs.jsonl`、`evidence/compute-quota.jsonl`、`evidence/training-metrics.jsonl`、`evidence/validation-baseline.json`、`evidence/input-manifest.jsonl` 与 `evidence/image-build.json` 中的全部汇总数值（`1399.53` s、`3.34%`、`1575.99` s、`2.27%`、`26.7`–`27.8` GB、`6.08%`–`6.37%`、`0.05565`–`0.05726`、`270`/`62` 条记录）与 `README.md`、`README-CN.md` 一致 |

## 完整 `pytest` 套件（`tests/`）

```bash
python -m pytest tests -q
```

| 测试文件 | 覆盖内容 |
|---|---|
| `tests/test_job_contract.py` | Foundry project endpoint 正则与 JSON Schema 一致性、ARM ID 格式、SKU 与 GPU 数校验、镜像 digest 校验、Hydra `+` 拒绝路径及 override 完整性 |
| `tests/test_preflight.py` | JSONL 结构校验、空行与缺 user 消息拒绝、12 文件清单漂移检测、符号链接/联接点拒绝（系统不支持目录符号链接时自动跳过）及快照篡改检测 |
| `tests/test_submit_job.py` | 使用内存 SDK fake 覆盖 `validate` 与 `submit`、隔离快照上传、RPC 前 evidence 落盘、部分 dataset 上传恢复、提交超时不确定状态恢复、`--tenant-id` fail-closed 约束及清理告警保留 |
| `tests/test_transforms.py` | 两项 `verl` 补丁的锚点唯一性、缩进保留、幂等性、语法编译及非独立语句拒绝 |
| `tests/test_offline.py` | 上述标准库 `unittest` 套件（由 `pytest` 自动收集执行） |

## 离线测试未覆盖的范围

- 拉取受访问控制的上游样本仓库 `microsoft-foundry/custom-code-training`（commit `018d095f508280efce9e79c4b19fc941d7361b30`，需要已授权的 GitHub 身份）。
- 在 Azure Container Registry 中以单次任务构建合并后的 `docker/Dockerfile`（`evidence/image-build.json` 记录了 4 个分别执行并通过的兼容层，合并后的单文件尚未作为一次 ACR 任务重跑）。
- 目标区域的实时 Azure Machine Learning quota 余量、后台 GPU 容量、`AIProjectClient` 认证、Ray 集群拉起及真实 GPU 执行。
