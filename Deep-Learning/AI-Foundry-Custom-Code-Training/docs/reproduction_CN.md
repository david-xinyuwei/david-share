# 复现已验证路径

[English](reproduction.md) · 返回 [中文 README](../README-CN.md) / [English README](../README.md)

工作流刻意将离线计划（`plan`）、SDK 校验门禁（`validate`）和计费作业提交（`submit`）拆开。`plan` 不访问 Azure；`validate` 会上传带版本的 code/data 资产但不创建作业；只有 `submit` 会申请 GPU 执行。

## 1. 获取实测 commit 的生产方示例

此步骤需要已获得 Custom Code Training 预览源码访问权限的 GitHub 身份。本公开仓库不二次分发该示例。如果 GitHub 返回 `404`，表示当前身份尚无访问权限，应立即停止，不要用其他实现替换。

```bash
git init upstream-custom-code-training
cd upstream-custom-code-training
git remote add origin https://github.com/microsoft-foundry/custom-code-training.git
git fetch --depth 1 origin 018d095f508280efce9e79c4b19fc941d7361b30
git checkout --detach FETCH_HEAD
cd ..
```

预期的示例目录为：

```text
upstream-custom-code-training/code-samples/sdk/training/rft-with-verl
```

预检脚本会输出 `upload_folder()` 将从 `code/` 和 `data/` 读取的全部 12 个文件的字节数与 SHA-256。在引用本仓库证据前，先将 12 个哈希与 [`method-and-lineage_CN.md`](method-and-lineage_CN.md) 逐一核对。若授权 checkout 中已无法获取该 commit，应比对哈希并为变更后的负载建立新的证据链。

## 2. 安装固定版本的客户端依赖

```bash
python -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --no-input -r requirements-dev.txt
```

`requirements.txt` 锁定了实测提交所用的预览版 SDK 和 Azure Identity 版本，并配置了公开 Azure SDK 包源。

## 3. 创建 fail-closed 本地配置

```bash
cp configs/foundry-job.example.json configs/foundry-job.local.json
```

替换掉每一个 `<...>` 占位符。该本地文件已被 `.gitignore` 忽略。关键字段说明：

- `computeId` 是 Foundry Compute 的 ARM ID，不是 AML compute 名称。
- `computeClusterSku` 是 Azure VM SKU，脚本会将其映射为对应的 Singularity `instance_type`。
- `uamiId` 是用户分配托管标识的 ARM ID，不是 client ID。
- `environmentImage` 必须固定到明确 tag 或 digest，禁止使用 `:latest`。
- 项目身份需要对镜像仓库具备 `AcrPull` 权限，并能通过 `storageConnectionName` 写入数据。

## 4. 核对 compute 与 quota

Custom Code Training 使用 Azure Machine Learning VM-family quota。在创建或提交集群前，必须同时检查目标 VM family 与区域 dedicated vCPU 总量：

```bash
az extension add --name quota --yes
SUBSCRIPTION_ID="<subscription-id>"
REGION="<region>"
VM_FAMILY="<vm-family-resource-name>"   # e.g. standardNCADSA100v4Family
SCOPE="/subscriptions/${SUBSCRIPTION_ID}/providers/Microsoft.MachineLearningServices/locations/${REGION}"

az quota show --scope "$SCOPE" --resource-name "$VM_FAMILY"
az quota usage show --scope "$SCOPE" --resource-name "$VM_FAMILY"
az quota show --scope "$SCOPE" --resource-name TotalDedicatedCores
az quota usage show --scope "$SCOPE" --resource-name TotalDedicatedCores
```

验收条件：两项剩余 vCPU 均至少达到 `nodeCount × 每个 full node 的 vCPU 数`，且 `computeId` 对应的 compute 状态为 `provisioningState=Succeeded`。配额是必要条件，但不保证后台即时容量。脱敏实测示例与算术过程见 [`../evidence/compute-quota.jsonl`](../evidence/compute-quota.jsonl)。

## 5. 离线预检与作业计划

```bash
python scripts/preflight.py \
  --config configs/foundry-job.local.json \
  --overrides configs/verified-overrides.json \
  --sample-dir upstream-custom-code-training/code-samples/sdk/training/rft-with-verl \
  --write-plan run-output/preflight.json

python scripts/submit_job.py --action plan \
  --config configs/foundry-job.local.json \
  --overrides configs/verified-overrides.json \
  --sample-dir upstream-custom-code-training/code-samples/sdk/training/rft-with-verl
```

验收条件：输出 `PREFLIGHT_PASS`、零占位符、270 条训练与 62 条验证记录、12 个输入哈希与 `evidence/input-manifest.jsonl` 一致，并渲染出完整 `CommandJob` 契约。上述两条命令不导入 Azure SDK，也不修改云端状态。

## 6. 构建兼容性镜像

Docker 构建上下文为本仓库根目录：

```bash
az acr build \
  --registry <your-registry-name> \
  --image verl-rft:cu128-verified \
  --file docker/Dockerfile \
  .
```

Dockerfile 锁定了 [`evidence/image-build.json`](../evidence/image-build.json) 中记录的包版本，执行 transformers/accelerate 兼容探针、应用并读回两项源码补丁，并检查 torch 编译 CUDA 版本为 12.8。最终的 `torch.cuda.is_available()` 门禁必须在真实 Foundry GPU 节点上验证，ACR 构建机没有 GPU。

## 7. 运行 SDK 校验门禁

先在对应 shell 中完成认证。官方 Notebook 使用 `DefaultAzureCredential`；当显式使用隔离 Azure CLI profile 时可指定 `--credential azure-cli`。租户约束采用 fail-closed 策略：`--tenant-id` 仅允许配合 `--credential azure-cli` 使用，避免被默认凭据链静默忽略。

```bash
python scripts/submit_job.py --action validate \
  --config configs/foundry-job.local.json \
  --overrides configs/verified-overrides.json \
  --sample-dir upstream-custom-code-training/code-samples/sdk/training/rft-with-verl \
  --evidence run-output/validate.json
```

该动作会上传带版本的 code/data 资产，随后调用 `client.beta.jobs.validate(job).try_raise()`。它**不会**提交作业，但上传 dataset 属于真实云端副作用。在导入 SDK 前，适配器会将 config、overrides、预期清单和完整 `code/`、`data/` 目录复制到临时隔离运行快照，对快照重新做预检与逐字节盘点，并只把快照目录传给 `upload_folder()`。

evidence 文件在首次云端调用前即创建，并按 `PENDING` → `UPLOADING` → `UPLOADED` 记录每个 dataset 的名称、版本和返回 ID。一旦失败，`recovery.potentiallyCreatedDatasetVersions` 会列出所有需核查的版本。适配器刻意不做自动删除：操作者应先确认是否有其他作业或恢复流程引用该版本，再决定复用或调用 `client.datasets.delete(name, version)`。

执行 `submit` 时，适配器会在调用 `create_or_update()` 之前写入目标作业名和 `SUBMITTING` 状态。如果服务端已接收但客户端超时，失败 evidence 会包含 `recovery.potentiallyCreatedJobs`。重试前必须先用 `scripts/job_status.py` 查询该作业名，否则重试可能创建第二个计费 GPU 作业。

## 8. 提交一次作业

```bash
python scripts/submit_job.py --action submit \
  --config configs/foundry-job.local.json \
  --overrides configs/verified-overrides.json \
  --sample-dir upstream-custom-code-training/code-samples/sdk/training/rft-with-verl \
  --evidence run-output/submission.json
```

成功后输出作业名与 portal 链接。使用非阻塞单次查询监控状态：

```bash
python scripts/job_status.py \
  --config configs/foundry-job.local.json \
  --job-name <job-name>
```

不要把 `client.beta.jobs.stream()` 当作状态探针：它是前台日志流，在作业运行期间会一直阻塞等待。

## 9. 获取控制台日志后提取指标

```bash
python tools/extract_training_evidence.py \
  --log <captured-console-log> \
  --out run-output/metrics

python tools/make_steps_table.py \
  --metrics run-output/metrics/training-metrics.jsonl
```

提取脚本兼容 PowerShell 产出的 UTF-16LE 日志和回车分隔的 tqdm 帧，脱敏 run ID、镜像仓库坐标和 IP，不修改任何数值。请在新的输出目录保存你自己的运行证据，不要覆盖本仓库已提交的实测文件。
