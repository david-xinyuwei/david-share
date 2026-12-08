# 用 DCGM 和 Azure Monitor 统计 Azure GPU 卡时

[![GPU 指标](https://img.shields.io/badge/NVIDIA%20DCGM-3.3.9-76B900)](#目的)
[![实测环境](https://img.shields.io/badge/tested-NC40ads%20H100%20v5-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/offline%20tests-126%20passed-0078D4)](docs/TESTING_CN.md)
[![CI](https://github.com/david-xinyuwei/david-share/actions/workflows/azure-gpu-hours-monitoring-ci.yml/badge.svg)](https://github.com/david-xinyuwei/david-share/actions/workflows/azure-gpu-hours-monitoring-ci.yml)

作者：魏新宇 — Microsoft AI Lead Senior System Engineer · [English](README.md)

## 目的

Azure GPU VM 上付了钱的卡时，有多少真正在算、算的是谁的任务？只用 Azure 自带的 VM 指标回答不了，因为里面没有 GPU：

| 想知道 | 只用 Azure 自带功能（VM 指标、账单） | 用本方案 |
|---|---|---|
| 每张 GPU 卡有没有在算 | 看不到：VM 平台指标只有 CPU、内存、磁盘、网络（[官方指标列表](https://learn.microsoft.com/azure/azure-monitor/reference/supported-metrics/microsoft-compute-virtualmachines-metrics)） | 每张卡每分钟的 GPU Util、SM Active、显存、功耗 |
| 付了钱的卡时有多少在算 | 只能看到 VM 开了多久 | 分配、占用、有效计算卡时，按 VM、小时、天汇总 |
| 算的是谁的任务 | 看不到：没有 GPU 指标，也就没法按人、按作业拆分 | 按 Linux 用户、AML 作业、提交人拆分 |

本仓库在每台 GPU VM 上用 NVIDIA DCGM 采集指标，其余全部交给 Azure Monitor：结果在 Azure 门户的报表里查看，客户平台也可以通过 Log Analytics 查询 API 读取。不需要自建存储、自建服务或自建界面。

本仓库实测并回答以下 5 个问题：

1. 已知负载的每一分钟是否归入预期类别，KQL 查询与独立 Python 重算是否一致？
2. 2 个 Linux 用户共用 1 张 GPU 时，分步脚本能否在新资源组跑通并把共用分钟各记一半？
3. `scripts/configure.sh` 能否用一条命令完成 Azure Monitor 配置、VM 接入与数据验收，并幂等重跑？
4. 3 个 AML 作业以 1 个 Linux 用户运行时，`per_job` 和 `per_submitter` 能否按作业拆分卡时并给出 Entra 提交人？
5. Azure 外的平台能否以应用注册登录查询全部 8 个视图，同时拒绝错误密钥和无权限访问？

直接查看 [实现效果](#实现效果) 中的实测数据、[操作步骤](#操作步骤) 中的部署流程、[VALIDATION_CN.md](VALIDATION_CN.md) 中的实测记录，或 [docs/TESTING_CN.md](docs/TESTING_CN.md) 中的离线校验说明。

<img src="images/architecture-cn.png" width="900" alt="数据链路：GPU VM 上的 DCGM、gpumon 采集器和 Azure Monitor Agent；Azure Monitor 中的数据收集终结点、规则和 Log Analytics 工作区；客户平台经查询 API 读取">

图里画的是从左边的 GPU VM 到右边使用方的数据链路。每台 GPU VM 上，NVIDIA DCGM 每 10 秒读取每张卡的 SM、显存、功耗计数器；`gpumon` 采集器把它们整理成每张卡每分钟一行，带进程属主和 AML 作业 ID，写成本地 JSON；Azure Monitor Agent 经 HTTPS 上传数据行，每分钟发送一次 `Heartbeat`。在 Azure Monitor 里，数据收集终结点接收上传，数据收集规则写入 `GpuMetrics_CL`，Log Analytics 工作区保存 GPU 数据、`Heartbeat`、AML 提交人和作业状态。使用方通过只读查询读取：Azure Workbook 展示卡时表格和趋势，客户平台经 Log Analytics 查询 API 运行 `kql/` 下的 8 个查询，运维人员用 Azure CLI 或 Cloud Shell。VM 上只运行 DCGM 和一个采集器，其余全部是 Azure 托管服务。这是原创的解释图，由 [`tools/draw_diagrams.py`](tools/draw_diagrams.py) 用官方 [Azure 架构图标](https://learn.microsoft.com/azure/architecture/icons/)绘制。

指标口径：

| 指标 | 定义 |
|---|---|
| 分配卡时 | VM 运行分钟数 × 卡数 ÷ 60，来自 Azure Monitor Agent 的 `Heartbeat` |
| 已观测 / 未知卡时 | 收到 GPU 数据的卡·分钟 / 没收到的卡·分钟；未知不算空闲 |
| 占用卡时 | 有计算进程或 GPU Util ≥ 5 % 的卡·分钟 |
| 有效计算卡时 | SM Active 的累计，反映 GPU 实际在算的程度 |

开始之前要知道 4 点：

- 实测硬件与软件版本：在 Spain Central 的 1 台 `Standard_NC40ads_H100_v5`（1 张 NVIDIA H100 NVL）上完成，系统为 Ubuntu 24.04.5、NVIDIA 驱动 615.71.09、DCGM 3.3.9、Azure Monitor Agent 1.45；多卡 VM 和规模集批量接入未在 Azure 上实测。
- 采样精度：进程属主和 `AZUREML_RUN_ID` 在每分钟末尾采集一次，任务在一分钟中途退出时，这一分钟算占用但可能无属主。
- 提交人延迟：AML 提交人来自 Azure 活动日志；`jobs-1` 中提交事件在提交后中位数 363 秒、最长 538 秒才入库，GPU 数据的入库延迟中位数是 83 秒。
- 计费边界：分配卡时来自代理 `Heartbeat` 而非账单，每台 8 卡 VM 每天在 Log Analytics 中约产生 4.7 MB 遥测数据；对账请以 Cost Management 为准。

## 操作步骤

先在本地跑通离线测试，再在 Azure Cloud Shell 中配置 Azure Monitor 并接入 GPU VM：

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本地工作站 | 下载脚本并运行全部 126 个离线测试 | `python -m unittest discover -s tests -v` | 测试不到 45 秒；下载未记录 |
| 2 | Azure Cloud Shell（Bash） | 对目标 GPU VM 做只读预检 | `./scripts/configure.sh -c gpu-hours.env -p` | 约 1 分钟（`configure-2` 单台实测 52 秒） |
| 3 | Azure Cloud Shell（Bash） | 部署 Azure Monitor、接入 VM 并等待 GPU 数据入库 | `./scripts/configure.sh -c gpu-hours.env` | 约 10 分钟（`configure-2` 单台 588 秒，重跑 441 秒） |
| 4 | Azure Cloud Shell（Bash） | 部署 Azure 门户报表 | `./scripts/deploy-workbook.sh -g "$WORKSPACE_RG" -w "$WORKSPACE_NAME"` | 未记录 |
| 5 | Azure Cloud Shell（Bash） | 创建只读查询身份并验证一次查询 | `./scripts/create-query-identity.sh -g "$WORKSPACE_RG" -w "$WORKSPACE_NAME"` | 约 2 分钟（`auth-1` 实测 126 秒，重跑 40 秒，查询约 7 秒） |

**前提。**
- 在 Azure Cloud Shell（Bash）里操作，不需要 SSH 登录任何 VM；
- 执行人对 VM 所在资源组有 Contributor 权限；按 AML 作业统计还需要订阅级诊断设置权限；给平台授权需要 Owner 或 User Access Administrator；
- GPU VM 已装 NVIDIA 驱动和 DCGM（[Azure HPC 镜像](https://learn.microsoft.com/azure/virtual-machines/azure-hpc-vm-images)自带）；单独的 VM 或 Flexible 规模集均可；
- VM 能经 HTTPS 出站访问 Azure Monitor。

**1. 下载脚本并运行离线测试。**

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share && git sparse-checkout set Deep-Learning/Azure-GPU-Hours-Monitoring
cd Deep-Learning/Azure-GPU-Hours-Monitoring && chmod +x scripts/*.sh
```

在动用 Azure 之前，先在本地校验采集器、查询、脚本与实测证据（详见 [docs/TESTING_CN.md](docs/TESTING_CN.md)）：

```bash
pip install -r examples/requirements.txt
python -m unittest discover -s tests -v
```

预期输出末尾：

```text
Ran 126 tests in ...

OK
```

**2. 填写配置文件。** 订阅、资源组、ID 只在这里填一次，后面的命令都从这个文件和它生成的 `gpu-hours.outputs.env` 读取变量：

```bash
cp scripts/gpu-hours.env.example gpu-hours.env
```

| 配置项 | 填什么 |
|---|---|
| `SUBSCRIPTION_ID` | GPU VM 所在订阅；留空则用当前订阅 |
| `WORKSPACE_RG`、`LOCATION`、`WORKSPACE_NAME` | 新建的监控资源组、区域（与 VM 相同）、工作区名；默认 `rg-gpu-hours`、`law-gpu-hours` |
| `RETENTION_DAYS` | 数据保留天数，默认 90 |
| `VM_RG`、`VMSS_NAME`、`VM_NAMES` | VM 所在资源组；Flexible 规模集名（自动列出全部实例），或空格分隔的 VM 名 |
| `AML_WORKSPACE_ID` | AML 工作区资源 ID；填了才有按作业、按提交人的统计 |
| `READER_OBJECT_ID`、`READER_PRINCIPAL_TYPE` | 客户平台查询身份的对象 ID 和类型；可以留空，第 7 步再建 |
| `SKIP_NOT_READY_VMS`、`PARALLEL`、`WAIT_MINUTES` | 是否跳过没准备好的 VM（0/1）；同时接入台数；等待数据的分钟数 |

**3. 预检（只读，不做任何修改）。**

```bash
./scripts/configure.sh -c gpu-hours.env -p
```

每台 VM 输出 `OK gpus: <卡数> dcgm: <版本>`。出现 `NOT_READY` 时会写明缺什么：VM 没开机、缺 `dcgmi`、缺 `nvidia-smi` 或缺 `python3`。

**4. 一键配置。**

```bash
./scripts/configure.sh -c gpu-hours.env
```

按下面四个阶段依次部署，不重启 VM、不影响正在运行的训练，可以重跑。结束时把 `WORKSPACE_GUID`、`WORKSPACE_RESOURCE_ID`、`DCR_ID`、`DCE_ID` 写进 `gpu-hours.outputs.env`。

| 阶段 | 在哪里 | 做什么 | 脚本 |
|---|---|---|---|
| 1 | Azure 订阅 | 部署 Azure Monitor：Log Analytics 工作区、`GpuMetrics_CL` 表、数据收集终结点和规则 | [`scripts/setup-workspace.sh`](scripts/setup-workspace.sh) |
| 2 | 每台 GPU VM（Azure 侧） | 托管身份、Azure Monitor Agent，关联规则和终结点 | [`scripts/onboard-vm.sh`](scripts/onboard-vm.sh) |
| 3 | 每台 GPU VM（VM 内，经 Run Command） | 启动 DCGM（`systemctl enable --now nvidia-dcgm`），安装并启动 `gpumon` 采集服务 | [`vm/gpu_collector.py`](vm/gpu_collector.py) |
| 4 | Log Analytics | 等每台 VM 的数据入库 | [`scripts/configure.sh`](scripts/configure.sh) |

| 退出码 | 含义 | 处理 |
|---|---|---|
| 0 | 每台 VM 都在上报数据 | 继续第 5 步 |
| 1 | 某条命令失败 | 看屏幕最后一步和 `gpu-hours-logs/` 下的日志，修好后重跑 |
| 2 | 部分 VM 接入失败 | 看 `gpu-hours-logs/<时间>/onboard.<vm>.log`，修好后重跑 |
| 3 | 等待超时，有 VM 还没数据 | `./scripts/configure.sh -c gpu-hours.env -v` 只重新等待 |

**5. AML 作业：把作业 ID 传给 GPU 进程（按作业统计才需要）。** 作业在 AML 容器里直接跑 GPU 进程时不用改；启动脚本在宿主机上启动进程时，把 `AZUREML_RUN_ID` 传下去：

```bash
ssh "$HOST" "env AZUREML_RUN_ID=$AZUREML_RUN_ID torchrun ..."   # SSH 到宿主机
mpirun -x AZUREML_RUN_ID ...                                      # 跨主机分发
docker run -e AZUREML_RUN_ID ...                                  # 宿主机上起容器
```

确认某台 VM 上正在运行的 GPU 进程带了作业 ID（只读）：

```bash
cat > check-runid.sh <<'EOF'
for p in $(nvidia-smi --query-compute-apps=pid --format=csv,noheader); do
  echo "pid $p: $(tr '\0' '\n' < /proc/$p/environ | grep '^AZUREML_RUN_ID=' || echo 'no AZUREML_RUN_ID')"
done
EOF
az vm run-command invoke -g "$VM_RG" -n "$VM_NAME" --command-id RunShellScript --scripts @check-runid.sh --query "value[0].message" -o tsv
```

每个 GPU 进程打印一行：`pid <PID>: AZUREML_RUN_ID=<作业 ID>` 表示这个进程的卡时会计入该作业；`pid <PID>: no AZUREML_RUN_ID` 表示不会计入任何作业，下次启动时按上面的方式传入；没有输出表示这台 VM 上现在没有 GPU 进程。

**6. 部署报表。**

```bash
source gpu-hours.outputs.env
./scripts/deploy-workbook.sh -g "$WORKSPACE_RG" -w "$WORKSPACE_NAME"   # 打印报表的门户链接
```

**7. 给客户平台创建只读登录身份。** 平台在 Azure 上运行时，用托管身份即可：把它的 principalId 填进 `READER_OBJECT_ID`，重跑第 4 步。平台在 Azure 之外时，用应用注册：

```bash
./scripts/create-query-identity.sh -g "$WORKSPACE_RG" -w "$WORKSPACE_NAME"
./scripts/query-gpu-hours.sh -c gpu-hours.query.env -q kql/summary.kql -t P1D   # 验证登录和查询
```

`create-query-identity.sh` 只授予工作区上的 Log Analytics Reader，把租户 ID、客户端 ID、密钥和工作区 GUID 写进 `gpu-hours.query.env`。这个文件权限为 600，不进 git，密钥不会打印到屏幕。`query-gpu-hours.sh` 只依赖 `curl` 和 `jq`。成功时退出码为 0，先打印 `signed in as client <客户端 ID> …` 和 `query summary.kql over P1D: HTTP 200`，再打印 JSON 结果（`summary` 只有一行，含 `AllocatedGpuHours`、`BusyGpuHours`、`EffectiveGpuHours` 等字段）；退出码 4 表示登录被拒，5 表示没有查询权限。

**8. 客户平台调用查询 API。** 先用客户端凭据换令牌，再带令牌查询；查询内容是 [`kql/`](kql/) 下某个文件的全文：

```http
POST https://login.microsoftonline.com/<AZURE_TENANT_ID>/oauth2/v2.0/token
grant_type=client_credentials&client_id=<AZURE_CLIENT_ID>&client_secret=<AZURE_CLIENT_SECRET>&scope=https://api.loganalytics.io/.default

POST https://api.loganalytics.azure.com/v1/workspaces/<WORKSPACE_GUID>/query
Authorization: Bearer <access_token>
{"query": "<full text of kql/per_job.kql>", "timespan": "<start>/<end>"}
```

成功时返回 HTTP 200，正文是 `{"tables":[{"columns":[…],"rows":[[…]]}]}`：`columns` 是列名和类型，`rows` 里的每一项对应下表"每行是"那一列说的对象。

Python 可以直接用参考客户端：`python examples/gpu_hours_client.py --credentials gpu-hours.query.env --view per_job --start <开始> --end <结束>`。

| 查询 | 每行是 |
|---|---|
| [`summary`](kql/summary.kql)、[`per_vm`](kql/per_vm.kql) | 全部 VM 合计；每台 VM |
| [`per_hour`](kql/per_hour.kql)、[`per_day`](kql/per_day.kql) | 每小时；每天（北京时间） |
| [`per_user`](kql/per_user.kql) | 每个 Linux 用户 |
| [`per_job`](kql/per_job.kql)、[`per_submitter`](kql/per_submitter.kql) | 每个 AML 作业（含提交人、状态）；每个提交人 |
| [`live`](kql/live.kql) | 每张卡上每个作业的最新一行 |

### 某一步停下来时

| 看到的问题 | 怎么做 |
|---|---|
| 第 4 步报 `AuthorizationFailed` | 补齐资源组 Contributor；没有订阅级诊断设置权限时，先把 `AML_WORKSPACE_ID` 留空 |
| 退出码 3，某台一直没有数据 | 确认 NSG 放行服务标记 `AzureMonitor`；查看代理和采集服务：`az vm run-command invoke -g "$VM_RG" -n "$VM_NAME" --command-id RunShellScript --scripts "systemctl is-active gpumon nvidia-dcgm"` |
| `per_job` 里没有某个作业 | GPU 进程没带 `AZUREML_RUN_ID`，用第 5 步的检查命令确认 |
| `per_job` 的提交人为空 | `jobs-1` 中活动日志在提交后最长 538 秒（约 9 分钟）才入库；查询时段要覆盖作业的提交时刻 |
| 规模集扩容或新增 VM | 重跑第 4 步，已接入的 VM 原地刷新 |

**下线与删除。** 下线一台 VM（保留 Azure Monitor Agent 和 DCGM），或删除整套监控资源（默认只预览，加 `-y` 才删除，不会删资源组）：

```bash
source gpu-hours.outputs.env
./scripts/offboard-vm.sh -g "$VM_RG" -n "$VM_NAME" -d "$DCR_ID" -e "$DCE_ID"
./scripts/remove-workspace.sh -g "$WORKSPACE_RG" -w "$WORKSPACE_NAME" -a "$AML_WORKSPACE_ID"
```

## 实现效果

按实测顺序，5 项结果如下：

1. [结果 1：已知负载归类与 KQL 一致性](#结果-1已知负载归类与-kql-一致性)：满载 8、占用 3、半载 5 分钟，与负载安排一致；KQL 与独立 Python 重算的 13 个值全部相同（`validation-1`，遥测覆盖率 99.39 %）。
2. [结果 2：双用户共用 GPU 与干净副本复跑](#结果-2双用户共用-gpu-与干净副本复跑)：`user-1` 与 `user-2` 各占 0.042 占用卡时，共用的 3 分钟各记一半，15 个比对值全部一致（`replay-1`）。
3. [结果 3：一键配置、幂等重跑与门户报表展示](#结果-3一键配置幂等重跑与门户报表展示)：端到端 588 秒（退出码 0），幂等重跑 441 秒，覆盖率 91.7 %（`configure-2`）；门户报表展示分配 13.28、已观测 13.07 卡时（覆盖率 98.4 %）。
4. [结果 4：按 AML 作业与提交人拆分卡时](#结果-4按-aml-作业与提交人拆分卡时)：1 个 Linux 用户下的 3 个 AML 作业按作业拆分合计 0.150 占用卡时（共用的 3 分钟各记一半），11 个数值与 28 个字段与 Python 重算一致（`jobs-1`）。
5. [结果 5：应用注册登录查询与权限拦截](#结果-5应用注册登录查询与权限拦截)：8 个视图全部返回 HTTP 200，错误密钥返回 HTTP 401（退出码 4），无权限工作区返回 HTTP 403（退出码 5）（`auth-1`）。

数据来源：四次 GPU 实测（`validation-1`、`replay-1`、`configure-2`、`jobs-1`）在 Spain Central 的 1 台 `Standard_NC40ads_H100_v5`（1 张 H100 NVL，DCGM 3.3.9）上完成，登录权限实测（`auth-1`）在 Sweden Central 完成。完整输入、过程、边界和离线复算见 [VALIDATION_CN.md](VALIDATION_CN.md)，脱敏后的实测数据见 [`evidence/`](evidence/)（汇总于 [`evidence/measurements.json`](evidence/measurements.json)），126 项离线检查见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

### 结果 1：已知负载归类与 KQL 一致性

`validation-1` 在 1 张 GPU 上运行了计划为满载 8 分钟、占用 3 分钟、半载 5 分钟的合成负载。采集链路记录到相同的满载 8、占用 3、半载 5 分钟以及 1 分钟启动占用，遥测覆盖率 99.39 %（163 个 `Heartbeat` 分钟、162 行 GPU 数据），13 个 KQL 数值与 Python 独立重算差值为 0.0，详见 [VALIDATION_CN.md](VALIDATION_CN.md)。

### 结果 2：双用户共用 GPU 与干净副本复跑

`replay-1` 从干净副本对着新资源组逐条运行分步脚本，2 个 Linux 用户在同一张 GPU 上重叠运行：`user-1` 与 `user-2` 各记 0.042 占用卡时（共用的 3 分钟各记一半），15 个比对值与 Python 重算全部一致，测试资源组已清理删除。

### 结果 3：一键配置、幂等重跑与门户报表展示

`configure-2` 使用 `./scripts/configure.sh -c gpu-hours.env` 从单个配置文件到新工作区收到 GPU 数据用时 588 秒（退出码 0），幂等重跑用时 441 秒并复用同一组工作区、DCR、DCE 与 Reader 权限，遥测覆盖率 91.7 %（未知时段不记为空闲），清理后测试资源组已删除。

**门户里的报表。** 测试订阅中的实际截图，VM 名和 Linux 账号已替换为 `gpu-vm-1`、`user-N`：

<img src="images/workbook-summary.png" width="900" alt="Azure 门户中的 Workbook：指标说明、时间范围和合计视图，分配 13.28、已观测 13.07、未知 0.22 卡时，覆盖率 98.4%">

<img src="images/workbook-per-hour-day.png" width="900" alt="Azure 门户中的 Workbook：每小时卡时柱状图和按天视图">

<img src="images/workbook-trend-user.png" width="900" alt="Azure 门户中的 Workbook：每分钟 SM Active 曲线和按 Linux 用户视图">

报表顶部可以选时间范围、VM 和占用阈值。除了图中这些，还有采样状态、显存、功耗、最近 15 分钟采样和 60 分钟内没有负载的 GPU。按作业、按提交人两个视图只在开了作业跟踪时显示。

### 结果 4：按 AML 作业与提交人拆分卡时

**按 AML 作业查看消耗和提交人。** 三个 AML 作业以同一个 Linux 用户运行时，`per_job` 的实测返回（作业名、账号已替换）：

<!-- BEGIN GENERATED: jobs-table -->
| 作业 | 提交人 | 占用卡时 | 有效计算卡时 |
|---|---|---:|---:|
| `job-1` | `submitter-1` | 0.067 | 0.047 |
| `job-2` | `submitter-1` | 0.042 | 0.032 |
| `job-3` | `submitter-1` | 0.042 | 0.029 |

三个作业合计 0.150 卡时，等于这个 Linux 用户的占用卡时；两个作业共用的 3 分钟各记一半。
<!-- END GENERATED: jobs-table -->

### 结果 5：应用注册登录查询与权限拦截

`auth-1` 中，`create-query-identity.sh` 创建了仅限工作区 `Log Analytics Reader` 的应用注册（126 秒，幂等重跑 40 秒）。`query-gpu-hours.sh` 和 `examples/gpu_hours_client.py` 对全部 8 个视图返回 HTTP 200，错误密钥以 HTTP 401 拒绝（退出码 4），无权限工作区以 HTTP 403 拒绝（退出码 5）。

**实测验证。** 其中四次在 1 台 `Standard_NC40ads_H100_v5`（1 张 H100 NVL，DCGM 3.3.9）上完成，`auth-1` 在 Sweden Central 完成，没有挂 GPU VM。每次实测的输入、过程、结果、边界，以及怎样离线复算，见 [VALIDATION_CN.md](VALIDATION_CN.md)：

<!-- BEGIN GENERATED: results -->
| 实测 | 场景 | 结果 |
|---|---|---|
| `validation-1` | 已知负载，1 个属主 | 满载 8、占用 3、半载 5 分钟，与负载安排一致；KQL 与独立重算 13 个值相同 |
| `replay-1` | 2 个 Linux 用户共用 1 张卡 | 各 0.042 占用卡时；共用的 3 分钟各记一半 |
| `configure-2` | 一条命令完成配置 | 588 秒，退出码 0；重跑 441 秒；覆盖率 91.7 %；测试资源组已删除 |
| `jobs-1` | 3 个 AML 作业，1 个 Linux 用户 | 按作业拆成 0.067、0.042、0.042 卡时并给出提交人；11 个值与重算相同 |
| `auth-1` | 平台以应用注册登录 | 8 个查询 HTTP 200；错误密钥 HTTP 401；无权限 HTTP 403 |
<!-- END GENERATED: results -->

**边界。**
- 只测过 1 张卡的 VM，客户的 8 卡 VM 和 20 台批量接入没有实测；规模集和并行接入只用替身 `az` 测过。建议先做第 3 步预检。
- 进程属主和作业 ID 每分钟读一次：任务在一分钟中途退出时，这一分钟算占用，但可能不归到任何人或作业。
- AML 提交人来自 Azure 活动日志：`jobs-1` 中提交后中位数 363 秒、最长 538 秒才入库，GPU 数据的入库延迟中位数是 83 秒。
- 分配卡时来自代理心跳，不是账单；对账请用 Cost Management。
- 数据量：一台 8 卡 VM 约 4.7 MB/天，按所在区域 Log Analytics 单价计费。

**仓库内容。** [`scripts/`](scripts/) 配置脚本 · [`vm/`](vm/) 采集器 · [`azure/`](azure/) 数据收集规则和报表模板 · [`kql/`](kql/) 八个查询 · [`examples/`](examples/) 参考客户端 · [`evidence/`](evidence/) 实测数据 · [`images/`](images/) 配图 · [`docs/`](docs/) 测试说明（[`docs/TESTING_CN.md`](docs/TESTING_CN.md)） · [`tests/`](tests/) 和 [`tools/`](tools/) 离线校验（`python -m unittest discover -s tests`，CI 每次提交都运行）。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试，`python -m unittest discover -s tests` | Windows，Python 3.13；不用 Azure 资源 | 126 个测试，不到 45 秒（43.2 秒） | 不产生 Azure 费用 |
| 登录、列出 VM、只读预检，即 `configure.sh` 的前几步（`configure-2`） | Windows 上的 Git Bash，Azure CLI 2.88.0；对象是 Spain Central 的 1 台 `Standard_NC40ads_H100_v5`（1 张 H100 NVL） | 52 秒，含在下一行的 588 秒里 | VM 费用 0.13 美元，含在下一行里 |
| 一条命令完成配置，`configure.sh`（`configure-2`） | 同上 | 588 秒，[各步用时](VALIDATION_CN.md#configure-2一个配置文件一条命令幂等重跑)；幂等重跑 441 秒 | 1.48 美元；重跑 1.11 美元 |
| 部署报表，`deploy-workbook.sh` | 未记录 | 未记录 | 未计算：没有记录用时 |
| 创建只读查询身份并查询一次，`create-query-identity.sh` 和 `query-gpu-hours.sh`（`auth-1`） | Windows 上的 Git Bash，Azure CLI 2.88.0、curl 8.21.0 和 jq；对象是 Sweden Central 的新工作区，没有挂 GPU VM | 126 秒；重跑 40 秒；一次查询 7 秒 | 没有 VM 费用 |
| 已知负载（`validation-1`） | Spain Central 的 1 台 `Standard_NC40ads_H100_v5`（1 张 H100 NVL） | 190 分钟的时间窗里，163 分钟收到 `Heartbeat` | 这 163 分钟的 VM 费用 24.65 美元 |
| 两个用户，逐条运行分步脚本（`replay-1`） | 同一台 VM | 32 分钟的时间窗里，21 分钟收到 `Heartbeat`；[各步用时](VALIDATION_CN.md#replay-1在新资源组里原样执行配置步骤两个属主) | 这 21 分钟的 VM 费用 3.18 美元 |
| 三个 AML 作业（`jobs-1`） | 同一台 VM，附加到同一区域的 AML 工作区 | 25 分钟的时间窗里，25 分钟都收到 `Heartbeat`；[各步用时](VALIDATION_CN.md#jobs-1aml-作业与提交人同一个-linux-用户) | 这 25 分钟的 VM 费用 3.78 美元 |

数据来源：`configure-2` 和 `auth-1` 的各步用时来自 [`evidence/runs.json`](evidence/runs.json)，收到 `Heartbeat` 的分钟数和时间窗长度来自 [`evidence/measurements.json`](evidence/measurements.json)，离线测试的用时是在 Windows 上用 Python 3.13 运行第一行命令实测的。每项费用 = 实测时长 × 每小时 9.074 美元，即 `Standard_NC40ads_H100_v5` 在 Spain Central 的目录价，来自 Azure Retail Prices API（Linux，即用即付），在撰写本节时读取；这台 VM 只有一张卡，收到 `Heartbeat` 的每一分钟就是一分钟 VM 时长。费用不含 OS 磁盘和其他存储、网络、Log Analytics 的入库和保留、AML 工作区，也不含没有任何记录覆盖的 VM 时长，例如代理发出第一条 `Heartbeat` 之前的几分钟和两次实测之间的时间。
