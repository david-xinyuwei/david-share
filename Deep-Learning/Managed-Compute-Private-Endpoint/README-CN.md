# Microsoft Foundry Managed Compute：Private Endpoint 实测验证

[![Foundry](https://img.shields.io/badge/Microsoft%20Foundry-Managed%20Compute-0067b8)](#目的)
[![Private Link](https://img.shields.io/badge/Azure-Private%20Link-0078d4)](#操作步骤)
[![Measured](https://img.shields.io/badge/connectivity-public%20403%20%7C%20private%20200-2ea44f)](#实现效果)
[![Offline tests](https://img.shields.io/badge/offline%20tests-94%20unittest-0078d4)](docs/TESTING_CN.md)
[![CI](https://github.com/david-xinyuwei/david-share/actions/workflows/managed-compute-private-endpoint-ci.yml/badge.svg)](https://github.com/david-xinyuwei/david-share/actions/workflows/managed-compute-private-endpoint-ci.yml)

作者：魏新宇 · [English](README.md)

## 目的

用 Microsoft Foundry Managed Compute 托管的开源模型，能不能做到网络隔离——不暴露在公网、只允许客户自己网络里的业务系统调用，并且生产环境可以正常使用？微软提供的控制手段是所属 Foundry 资源的 public network access（公网访问）开关加 Private Endpoint（私有端点）。本仓库实测客户端到 `GlobalManagedCompute` 推理端点的入站路径，并同时说明托管边界：模型容器本身跑在微软托管的算力上，不在客户 VNet 里。整个实测期间，客户资源组里只有 Foundry 资源、VNet、Private Endpoint 及其网卡、3 个私有 DNS 区域和一次性的 Azure Container Instances（Azure 容器实例，ACI）探测容器（[资源清单](evidence/perf/resource-inventory.json)），因此 Pod 的位置在 Private Endpoint 的微软一侧，从客户网络里观察不到；推理容器只负责应答请求，不会主动向外发起连接。

本仓库测试并回答 5 个问题：

1. 关闭公网访问前，VNet 外公网客户端与 VNet 内私网客户端能否均以 HTTP `200` 调用 `GlobalManagedCompute` 模型部署（`qwen--qwen3-32b`，1× `H100_80GB`）？
2. 在所属 Foundry 资源上将 `publicNetworkAccess` 设为 `Disabled` 后，VNet 外已认证请求是否返回 HTTP `403`（`Public access is disabled`），同时 VNet 内具有私有 IP 的 ACI 请求是否保持 HTTP `200`？
3. 将 `publicNetworkAccess` 恢复为保存的原值后，VNet 外客户端是否重新返回 HTTP `200`？测试后保留了哪些临时资源与计费边界？
4. 在 `1` 到 `64` 路并发下，经由 Private Endpoint 发送流式 Chat Completions 请求会不会比走公网更慢？
5. 实测期间与结束后，客户资源组内实际存在哪些资源？Managed Compute 模型容器运行在哪里？

查看实测数字请看[实现效果](#实现效果)，查看拓扑与生产接入建议请看[架构、职责边界与生产接入](#架构职责边界与生产接入)，查看本地验证与云上复现请看[操作步骤](#操作步骤)；完整 ACI 操作与手工恢复见 [`docs/reproduction_CN.md`](docs/reproduction_CN.md)，94 项离线测试说明见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)，Level 5 金标准对齐见 [`docs/exemplar-alignment_CN.md`](docs/exemplar-alignment_CN.md)。

![Microsoft Foundry 部署对话框：部署类型 Global Managed Compute，Deployment template 下拉列出 GPU SKU 模板](images/product-ui/deploy-dialog-managed-compute.png)

图示内容：`2026-09-04` 截取的 Microsoft Foundry 模型目录 Deploy 对话框原图（仅在 `Deployment template` 外加了红框）。部署类型为 `Global Managed Compute`，`Deployment template` 下拉框固定模型容器的 GPU SKU（`NVIDIA A100`、`H100`、`2xA100`、`2xH100`、`AMD MI300X`、`2xMI300X`）。`2026-08-31` 实测部署自身的身份（`qwen--qwen3-32b`、`H100_80GB`、`Succeeded`）记录在[管理面回读](evidence/raw/control-plane.json)；[图片证据记录](evidence/ui-evidence.json)保存图片 SHA-256 与声明边界。

开始之前要知道 5 点：

- **实测日期、硬件与运行环境：**连通性差分测试于 `2026-08-31` 运行（`managed-compute-private-link-dedicated-20260831`），流式负载测试于 `2026-09-04` 运行（`mcpe-perf-20260904`），均在 Azure 公有云（`japaneast`）针对同一 `GlobalManagedCompute` 模型部署（`qwen--qwen3-32b`，1× `H100_80GB`）。运行脚本要求 Python 3.11+，只使用 Python 标准库；线上复现还需 Azure CLI 及 API key 或 Entra 凭据。
- **截至 `2026-09-04` 官方指南仍标为 classic-only：**公开的 Managed Compute 部署指南仅适用于 classic 体验。本仓库记录的 `GlobalManagedCompute` 行为来自 `2026-08-31` 与 `2026-09-04` 两次实测，不是从旧版 managed online endpoint 外推得出。
- **认证实测范围：**测试资源启用了 `disableLocalAuth=true`，因此只实测了 Entra 令牌这一条；脚本同时支持 API key（`api-key` 请求头），已通过单元测试。
- **实测后加固边界：**`scripts/set_public_network_access.py` 的 ETag `If-Match` 前置条件与 `scripts/submit_private_aci_probe.py` 的容器内源码 SHA-256 在 `2026-08-31` 实测（`762b6978`）之后加入，目前只有单元测试、没有实测（`LIVE_STATUS=NOT_RUN`）。
- **计费与清理边界：**`2026-08-31` 实测后临时资源仍然保留（`cleanupStatus=AWAITING_USER`，继续产生费用）；`2026-09-04` 压测采集完成后立即删除了 Managed Compute 部署。

## 实现效果

按工作的先后顺序，5 个结果：

1. [公网基线与私网预检均返回 HTTP 200](#结果-1公网基线与私网预检均返回-http-200)：`qwen--qwen3-32b`（`GlobalManagedCompute`，1× `H100_80GB`）在公网 DNS 与 RFC `1918` 私有 DNS 下均返回 HTTP `200`（共 `17` token）。
2. [关闭公网访问后外网返回 HTTP 403，私网保持 HTTP 200](#结果-2关闭公网访问后外网返回-http-403私网保持-http-200)：VNet 外请求返回 HTTP `403`（`Public access is disabled`），VNet 内具有私有 IP 的 ACI 返回 HTTP `200`（共 `17` token，退出码 `0`）。
3. [恢复原值后外网回到 HTTP 200，并记录保留资源](#结果-3恢复原值后外网回到-http-200并记录保留资源)：外网推理重新返回 HTTP `200`，保留 `1` 个已批准 Private Endpoint，两个 ACI 容器组均以退出码 `0` 结束。
4. [并发 1 至 64 路流式压测中，Private Endpoint 不慢于公网路径](#结果-4并发-1-至-64-路流式压测中private-endpoint-不慢于公网路径)：每条路径 `256` 次请求（`0` 失败），私网 TTFT p50 为 `0.21`–`0.39` 秒对比公网 `0.53`–`0.78` 秒，并发 `64` 路聚合输出达 `2003` 对比 `1608` tok/s。
5. [客户资源组仅包含 Foundry、VNet、Private Endpoint、Private DNS 与一次性 ACI 执行端](#结果-5客户资源组仅包含-foundryvnetprivate-endpointprivate-dns-与一次性-aci-执行端)：客户资源组内为 `1` 个 Foundry 资源、`1` 个 VNet、`1` 个 Private Endpoint 及网卡、`3` 个私有 DNS 区域，包含 `0` 台客户侧模型推理 VM 或 AKS 节点。

数据来源：结果 1 至 3 来自 `2026-08-31` 独立环境五阶段连通性差分测试（`managed-compute-private-link-dedicated-20260831`），记录在 [`evidence/connectivity-run.json`](evidence/connectivity-run.json)、[`evidence/raw/`](evidence/raw/)、[自动生成的调用记录](evidence/cli-transcript.txt)、[`evidence/run-contract.json`](evidence/run-contract.json) 与 [`evidence/provenance.json`](evidence/provenance.json)。结果 4 来自 `2026-09-04` 在 `japaneast` 同一部署上执行的流式负载测试（`mcpe-perf-20260904`），记录在 [`evidence/perf/load-public.json`](evidence/perf/load-public.json)、[`evidence/perf/load-private.json`](evidence/perf/load-private.json)、[`evidence/perf/private-submit.json`](evidence/perf/private-submit.json)、[`evidence/perf/deployment-before-delete.json`](evidence/perf/deployment-before-delete.json) 与 [`evidence/perf/deployment-after-delete.json`](evidence/perf/deployment-after-delete.json)。结果 5 来自 `2026-09-04` 的资源清单 [`evidence/perf/resource-inventory.json`](evidence/perf/resource-inventory.json)。完整 ACI 复现与手工恢复见 [`docs/reproduction_CN.md`](docs/reproduction_CN.md)，离线测试详情见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)，Level 5 金标准对照见 [`docs/exemplar-alignment_CN.md`](docs/exemplar-alignment_CN.md)。

### 结果 1：公网基线与私网预检均返回 HTTP 200

五阶段验收按顺序执行：先证明私网路径可用再关闭公网，防止 DNS 或路由配错导致操作人员失联：

| 阶段 | 客户端位置 | 公网访问 | 必须看到的结果 |
|---:|---|---|---|
| 1 | 关联 VNet 外 | 开启 | Chat Completions 请求返回 `200` |
| 2 | 关联 VNet 内 | 开启 | DNS 解析到私有地址，并返回 `200` |
| 3 | 关联 VNet 外 | 关闭 | 返回 `403 Public access is disabled` |
| 4 | 关联 VNet 内 | 关闭 | DNS 仍解析到私有地址，并返回 `200` |
| 5 | 关联 VNet 外 | 恢复原值 | 若原值为 `Enabled`，请求重新返回 `200` |

`2026-08-31` 的第 1、2 阶段确认 `GlobalManagedCompute` 部署（`qwen--qwen3-32b`、`H100_80GB`、`Succeeded`）对 `POST /openai/v1/chat/completions` 返回 HTTP `200`、`object=chat.completion`、`1` 个 choice、共 `17` token（`13` 输入 + `4` 输出），分别于 `05:52:07Z` 从 VNet 外与 `05:53:43Z` 从关联 VNet 内具有私有 IP 的 ACI（RFC `1918` 私有 DNS，退出码 `0`）测得。

| 能力 | 实测观测 | 证据 |
|---|---|---|
| 实测对象确为 Global Managed Compute | 管理面回读记录了 `qwen--qwen3-32b`、`GlobalManagedCompute`、`Succeeded` 和 `H100_80GB` | [管理面回读](evidence/raw/control-plane.json) |
| 公网访问设置作用于发往 Managed Compute 模型部署的请求 | VNet 外的已认证请求返回 `403 Public access is disabled`；这只证明请求在 Foundry 资源边界被拒绝，不能定位路由内部的拒绝点 | [运行证据](evidence/connectivity-run.json) |
| Private Endpoint 承载真实推理请求 | 同一份探针源码在具有私有 IP 的 ACI 中执行；关闭公网前后，DNS 都解析到 RFC 1918 私有地址，Chat Completions 都返回 `200`。Private Endpoint 的使用仅凭私网 DNS 解析结果推断，尚未与其网卡地址逐项比对 | [自动生成的调用记录](evidence/cli-transcript.txt) |
| 测试后网络状态已恢复 | 恢复公网后，推理调用重新返回 `200`；两个 ACI 探针均以退出码 `0` 结束 | [测试后状态](evidence/raw/post-test-state.json) |
| 资源和计费边界 | 未获得清理授权，因此临时资源仍然保留；Managed Compute 保留期间继续产生费用 | [测试后状态](evidence/raw/post-test-state.json) |

证据只覆盖所属 Foundry 资源的 `*.services.ai.azure.com` 路由，因此看不出 Managed Compute 是否还暴露其他入站主机名。`403` 只证明在资源边界被拦截，不能定位 Managed Compute 路由内部的具体拦截点。

### 结果 2：关闭公网访问后外网返回 HTTP 403，私网保持 HTTP 200

`2026-08-31` 实测期间固定 Foundry 资源、模型部署、推理端点、凭据与请求内容（`prompt="Reply with exactly OK."`、`max_tokens=4`、`temperature=0`），只改变客户端网络位置与所属 Foundry 资源的公网访问开关。由于测试资源关闭了 key 访问（`disableLocalAuth=true`），实测使用的是 Entra 令牌；Foundry 资源同时支持 `api-key` 请求头传 API key 或 `Authorization: Bearer` 传 Entra 令牌，脚本两种都支持，公网访问开关是资源级网络控制，与客户端凭据类型无关，只是本仓库只实测了 Entra 这一条。

运行 ID：`managed-compute-private-link-dedicated-20260831` · 日期：`2026-08-31` · 范围：单次入站连通性差分测试。

| 场景 | DNS | 已认证调用结果 | 状态 | 证据 |
|---|---|---:|---|---|
| VNet 外客户端，公网开放 | 公网地址 | `200`：真实的 Chat Completions 响应 | PASS | [`public-baseline.json`](evidence/raw/public-baseline.json) |
| 关联 VNet 内具有私有 IP 的 ACI，公网开放 | 私有地址 | `200`：关闭公网前的安全探测 | PASS | [`private-preflight.json`](evidence/raw/private-preflight.json) |
| VNet 外客户端，公网关闭 | 公网地址 | `403`：公网访问已关闭 | PASS | [`public-blocked.json`](evidence/raw/public-blocked.json) |
| 关联 VNet 内具有私有 IP 的 ACI，公网关闭 | 私有地址 | `200`：真实的 Chat Completions 响应 | PASS | [`private-success.json`](evidence/raw/private-success.json) |
| VNet 外客户端，公网恢复 | 公网地址 | `200`：同一推理端点已响应；未保留生成内容 | PASS | [`public-restored.json`](evidence/raw/public-restored.json) |

[自动生成的调用记录](evidence/cli-transcript.txt)摘录（第 3、4 阶段）：

```text
[3/5] OUTSIDE_VNET_PNA_DISABLED
OBSERVED_AT_UTC=2026-08-31T06:06:03.530809+00:00
DNS_CLASS=public
HTTP_STATUS=403
ERROR_CATEGORY=public-access-disabled
NETWORK_POLICY_BLOCKED=true
RESULT=PASS

[4/5] INSIDE_LINKED_VNET_PNA_DISABLED
OBSERVED_AT_UTC=2026-08-31T06:07:39.938843+00:00
DNS_CLASS=private
HTTP_STATUS=200
RESPONSE_OBJECT=chat.completion
RESPONSE_MODEL=qwen--qwen3-32b
TOKENS=prompt:13 completion:4 total:17
RUNNER_EXIT_CODE=0
RESULT=PASS
```

私网探测使用 Azure Container Instances（Azure 容器实例，ACI），在关联 VNet 的独立工作负载子网中分配私有 IP，向 DNS 解析出的私有地址发送 HTTPS 请求，**不是 Azure Bastion**。两个 ACI 探针运行同一份 `probe_endpoint.py` 源码哈希（`d2d99524…`），退出码均为 `0`。公开证据省略生成内容与解析 IP，Request ID 只保留 SHA-256 摘要；探针时间戳只证明执行顺序，不代表延迟分布。

### 结果 3：恢复原值后外网回到 HTTP 200，并记录保留资源

`2026-08-31` `06:12:14Z`，将 `publicNetworkAccess` 恢复为测试前保存的 `Enabled` 后，VNet 外客户端重新返回 HTTP `200`（`qwen--qwen3-32b`，共 `17` token，[`public-restored.json`](evidence/raw/public-restored.json)）。`06:19:54Z` 的管理面回读（[`post-test-state.json`](evidence/raw/post-test-state.json)）确认：

- `parentProvisioningState=Succeeded`、`parentPublicNetworkAccess=Enabled`、`approvedAccountPrivateEndpointConnectionCount=1`。
- `managedComputeProvisioningState=Succeeded`、`managedComputeSku=GlobalManagedCompute`、`managedComputeCapacity=1`、`acceleratorType=H100_80GB`。
- 两个 ACI 容器组均为 `Terminated`，退出码为 `0`。
- `temporaryResourcesRetained=true`、`cleanupStatus=AWAITING_USER`、`billingContinues=true`：未获得清理授权前临时资源仍然保留，Managed Compute 保留期间继续产生费用。

### 结果 4：并发 1 至 64 路流式压测中，Private Endpoint 不慢于公网路径

运行 ID：`mcpe-perf-20260904` · 日期：`2026-09-04` · 同一部署（`GlobalManagedCompute`，1× `H100_80GB`，`Qwen3-32B`），同一固定提示词（`332` 个 prompt token），`max_tokens=256`，`stream=true`，`temperature=0`，同一个 Entra 令牌。唯一变量是客户端位置：公网路径从 VNet 外的工作站发起，私网路径从关联 VNet 内具有私有 IP 的 ACI 发起。两边运行同一份 `load_test_endpoint.py` 字节（SHA-256 `479d03d4…`）。每条路径 `256` 个请求，`0` 失败。

| 并发 | TTFT p50 公网 → 私网（秒） | TTFT p95 公网 → 私网（秒） | 端到端 p50 公网 → 私网（秒） | 聚合输出 tok/s 公网 → 私网 |
|---:|---|---|---|---|
| 1 | 0.53 → 0.39 | 0.70 → 0.41 | 6.80 → 6.66 | 37 → 39 |
| 4 | 0.55 → 0.21 | 0.88 → 0.43 | 6.90 → 6.56 | 140 → 153 |
| 8 | 0.59 → 0.24 | 0.65 → 0.28 | 7.01 → 6.63 | 276 → 304 |
| 16 | 0.66 → 0.23 | 0.83 → 0.55 | 7.06 → 6.64 | 530 → 578 |
| 32 | 0.70 → 0.24 | 1.04 → 0.30 | 7.36 → 6.89 | 957 → 1126 |
| 64 | 0.78 → 0.26 | 1.06 → 0.36 | 7.86 → 7.43 | 1608 → 2003 |

`2026-09-04` 这组压测能说明什么，不能说明什么：

- 走 Private Endpoint **没有变慢**。TTFT p50 从 `0.53`–`0.78` 秒降到 `0.21`–`0.39` 秒，p95 在每一档都更收敛；合理解释是 ACI 与部署同处 `japaneast`，而工作站从境外跨公网访问，这是同区域客户端对比远端客户端的效应，不是 Private Link 自身加速。
- 单请求解码速度两条路径一致（并发 `1` 时约 `41` tok/s，并发 `64` 时约 `36` tok/s）：该指标由模型决定，与网络无关。
- 聚合吞吐到 `64` 路并发仍接近线性增长（1 张 `H100` 约 `2003` tok/s），`429` 与 `5xx` 均为 `0`；饱和点高于 `64`，本次未测到。
- 单次运行、单一提示词形态、单一凭据，这些数字只代表 1 次测量而非分布。逐请求记录见 [`load-public.json`](evidence/perf/load-public.json)、[`load-private.json`](evidence/perf/load-private.json) 与私网提交记录 [`private-submit.json`](evidence/perf/private-submit.json)（原始 ACI 容器日志未入库，`load-private.json` 保存重组后的完整逐请求记录）。数据采集完毕后立即删除了部署（[删除前](evidence/perf/deployment-before-delete.json) / [删除后](evidence/perf/deployment-after-delete.json) 回读）。

### 结果 5：客户资源组仅包含 Foundry、VNet、Private Endpoint、Private DNS 与一次性 ACI 执行端

`2026-09-04T02:30Z` 资源清单（[`evidence/perf/resource-inventory.json`](evidence/perf/resource-inventory.json)）记录了 `1` 个 Foundry 资源、`1` 个项目、`1` 个 VNet、`1` 个 Private Endpoint、`1` 块网卡（Private Endpoint 网卡）、`3` 个 Private DNS Zone 与 `3` 条 VNet 链接，运行期间另含 `1` 个 `managedComputeDeployments` 资源与一次性 ACI 容器组（`2026-08-31` 探测 `2` 个、`2026-09-04` 压测 `2` 个）。客户 VNet 中存在 `0` 台自管 VM、AKS 节点或模型容器网卡，说明 Managed Compute 模型容器跑在微软托管的算力上。

### 证据与溯源

| 资产 | 作用 |
|---|---|
| [`evidence/connectivity-run.json`](evidence/connectivity-run.json) | 脱敏控制面与公网/私网数据面观测 |
| [自动生成的调用记录](evidence/cli-transcript.txt) | 由已认证 Python `200`/`200`/`403`/`200`/`200` 观测生成的直读证据 |
| [`evidence/raw/`](evidence/raw/) | 生成连通性结果所用的脱敏源观测；场景文件只保留探针或 ACI 提交脚本实际输出的字段 |
| [`evidence/run-contract.json`](evidence/run-contract.json) | 冻结的问题、验收条件和唯一改变变量 |
| [`evidence/provenance.json`](evidence/provenance.json) | 公开与私有证据边界、时间口径、执行方式和资源保留状态 |
| [`evidence/ui-evidence.json`](evidence/ui-evidence.json) | 图片 SHA-256、脱敏项和声明边界 |
| [`evidence/translator-back-translation.json`](evidence/translator-back-translation.json) | `2026-09-04` Azure AI Translator 中文到英文实测回译、基线快照 SHA-256（[`evidence/translator-source/`](evidence/translator-source/)）、计费字符数与数字漂移结果 |
| [`evidence/source-lock.json`](evidence/source-lock.json) | 官方 URL 和固定文档 commit |
| [`evidence/rule-results.json`](evidence/rule-results.json) | 自动生成的 Level 5 逐规则结果 |

`evidence/raw/` 保存最早一层可公开的脱敏观测，不是 Azure 原始日志的逐字节副本。SHA-256 和仓库校验器可以发现仓库内的证据漂移，但不能独立验证未公开的私有原始证据。标记为 `derived-post-run` 的指纹是在运行结束后派生，并非探针输出。[证据来源记录](evidence/provenance.json)说明如何取回 `762b6978` 提交中实际执行的探针字节。

| 证据类别 | 资产 | 可支持的结论 |
|---|---|---|
| `LOCAL_MEASUREMENT` | `evidence/raw/*.json`、产品界面截图 | 五阶段实测行为和实测对象 |
| `DERIVED` | `connectivity-run.json`、自动生成的调用记录、规则结果 | 仓库内部一致性、证据血缘和直接阅读；不能独立认证私有原始证据 |
| `SOURCE_FACT` | `source-lock.json` | 固定版本官方文档中的 Private Endpoint、DNS 和 Foundry 配置行为 |

质量状态：`ESSENCE_STATUS=PASS`；`2026-08-31` 的记录运行满足 `REPRO_STATUS=PASS`。实测后新增的 ETag 保护和容器内源码 SHA-256 仍为 `LIVE_STATUS=NOT_RUN`，只能声明已有单元测试，不能声明已经过线上实测。

中文稿由人工按中文工程写作逻辑起草并独立审校。`2026-09-04` 曾针对重构前的基线版本（逐字节保存在 [`evidence/translator-source/`](evidence/translator-source/)）调用在线 Azure AI Translator 完成中译英回译检查（`2` 次 HTTP `200`、Request ID 仅留 SHA-256、`177` 个段落、语义数字漂移为 `0`）。重构后的当前 `README.md` 与 `README-CN.md` 未重新调用在线 Translator，而是由 `scripts/azure_translator_backtranslate.py --check` 同时校验 `2026-09-04` 基线回执与当前中英文 README 之间数字漂移为 `0`。

### 官方资料

- [配置 Microsoft Foundry 网络隔离](https://learn.microsoft.com/azure/foundry/how-to/configure-private-link)
- [Azure Private Endpoint DNS 集成场景](https://learn.microsoft.com/azure/private-link/private-endpoint-dns-integration)
- [Azure DNS Private Resolver 概览](https://learn.microsoft.com/azure/dns/dns-private-resolver-overview)
- [Azure Hub-spoke 网络拓扑](https://learn.microsoft.com/azure/architecture/networking/architecture/hub-spoke)
- [Azure OpenAI REST API 参考：认证](https://learn.microsoft.com/azure/foundry/openai/reference#authentication)
- [在 Foundry Tools 中关闭本地认证](https://learn.microsoft.com/azure/ai-services/disable-local-auth)
- [Azure AI Translator Translate 方法](https://learn.microsoft.com/azure/ai-services/translator/text-translation/reference/v3/translate)
- [Azure AI Translator 认证](https://learn.microsoft.com/azure/ai-services/translator/text-translation/reference/authentication)
- [Microsoft Foundry Models 概览](https://learn.microsoft.com/azure/foundry/concepts/foundry-models-overview)
- [使用 Azure CLI 创建 Private Endpoint](https://learn.microsoft.com/azure/private-link/create-private-endpoint-cli)

截至 `2026-09-04`，公开的 Managed Compute 部署指南仍标为 classic-only。本仓库未把旧版 `managed online endpoint` 的行为外推到 `GlobalManagedCompute`；核心结论来自 `2026-08-31` 的五阶段实测。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（第 1 步） | 本地工作站，Python 3.13 | 94 个测试不到 7 秒 | 不产生 Azure 费用 |
| Private Endpoint 和 3 个 Private DNS Zone（第 3 步） | Azure 客户资源组，从控制端部署 | 未记录 | 不计价：价目表里没有 Private Endpoint 和 Private DNS 的价格 |
| Managed Compute 模型部署（`qwen--qwen3-32b`），从创建到删除 | 微软托管的 `GlobalManagedCompute`，1 × `H100_80GB`；VM 规格未记录 | 92.6 到 93.0 小时：`2026-08-31T05:31:24Z` 创建，`2026-09-04T02:07Z` 仍为 `Succeeded`，`2026-09-04T02:30Z` 的资源清单里已经没有 | 不计价：记录里只有 GPU（`H100_80GB`），没有 VM 规格 |
| 五阶段连通性验证（第 4 到 8 步），`2026-08-31` | 测试 VNet 外的客户端（第 1、3、5 阶段）和关联 VNet 内具有私有 IP 的 ACI（第 2、4 阶段） | 从第 1 阶段探针（`05:52:07Z`）到第 5 阶段探针（`06:12:14Z`）共 20 分 7 秒 | 不计价：价目表里没有 ACI，VNet 外客户端是哪台机器也没有记录 |
| 流式负载测试，公网路径，`2026-09-04` | VNet 外的工作站 | 从第一个请求（`02:00:07Z`）到最后一档结束（`02:02:50Z`）共 2 分 43 秒，其中 6 个并发档位用了 137.8 秒 | 工作站不产生 Azure 费用 |
| 流式负载测试，私网路径，`2026-09-04` | 关联 VNet 内具有私有 IP 的 ACI（`mcr.microsoft.com/azure-cli:2.77.0`） | 从第一个请求（`02:03:33Z`）到最后一档结束（`02:06:03Z`）共 2 分 30 秒，其中 6 个并发档位用了 124.6 秒 | 不计价：价目表里没有 ACI |

数据来源：部署这一行来自 [`evidence/perf/deployment-before-delete.json`](evidence/perf/deployment-before-delete.json) 的 `createdAt`、`readAtUtc` 和 `provisioningState`，以及删除后读取的 [`evidence/perf/resource-inventory.json`](evidence/perf/resource-inventory.json) 的 `capturedAtUtc`；从发出部署请求到 `Succeeded` 用了多久没有记录。五阶段这一行来自 [`evidence/raw/`](evidence/raw/) 里的 `observedAtUtc`，[自动生成的调用记录](evidence/cli-transcript.txt)里也列出了这些时间。两行负载测试来自 [`evidence/perf/load-public.json`](evidence/perf/load-public.json) 和 [`evidence/perf/load-private.json`](evidence/perf/load-private.json) 里第一个请求的 `startedAtUtc`、`capturedAtUtc` 和每个档位的 `wallSeconds`；每行相差的 25 秒，与 [`load_test_endpoint.py`](scripts/load_test_endpoint.py) 默认在档位之间停顿 5 次、每次 5 秒（`--cooldown-seconds`）相符；ACI 启动和日志收集的时间不在其中。离线测试这一行来自本地运行一次 `python -m unittest discover -s tests`，输出为 `Ran 94 tests in 6.472s`。Managed Compute 部署保留期间持续计费（[测试后状态](evidence/raw/post-test-state.json)），所以部署这一行就是计费时长。表里没有一行计价：这里用的价目表（Azure Retail Prices API，Linux 按需付费，`2026-12-08` 读取）只有 GPU VM 规格；记录里没有这个部署的 VM 规格；Private Endpoint、Private DNS、ACI、存储和网络费用也不在价目表里。这两次实测的 Azure 账单没有核对。

## 架构、职责边界与生产接入

### 平台与客户各负责什么

| Microsoft Foundry 与 Azure 提供 | 客户负责并验收 |
|---|---|
| `GlobalManagedCompute` 模型部署及其所属 Foundry 资源 | 独立的非生产 Foundry 资源；其下所有项目都必须是可处置的测试资产 |
| 所属资源的公网访问设置 | Foundry 资源的 Contributor 权限；修改前保存原值，修改后回读确认 |
| 连接组为 `account` 的 Private Endpoint | Private Endpoint 专用子网、Network Contributor 权限，以及 `Approved`、`Succeeded` 的连接状态 |
| Private DNS Zone 集成 | 所需的私有 DNS 区域、VNet 链接或 DNS 转发，并确认客户端解析到私有地址 |
| 数据面认证：API key（`api-key` 请求头）或 Entra 令牌（`Authorization: Bearer`） | 五个阶段始终使用同一个凭据；如果资源设置了 `disableLocalAuth=true`，就只能用 Entra |
| Azure Container Instances（Azure 容器实例，ACI），如果用它执行探测 | 已委派的工作负载子网、通过 ARM `secureValue` 传入凭据、保存证据，并指定清理负责人 |

**收益：**关闭公网后，模型 URL 和部署本身都不用改。**代价：**每个客户端都要能路由到 VNet，而且 DNS 必须把模型 URL 解析成 Private Endpoint 的私有地址。网络控制是所属 Foundry 资源的事，不在单个 Managed Compute 模型部署上。

### 流量路径

```mermaid
flowchart LR
    OUT[Client outside VNet] -->|Public DNS| PUB[Foundry public endpoint]
    PUB -->|publicNetworkAccess=Disabled| DENY[403 blocked]
    IN[Private-IP ACI, not Bastion] -->|Private DNS + HTTPS| PE[Private Endpoint]
    PE --> ACCOUNT[Foundry account boundary]
    ACCOUNT --> ROUTE[GlobalManagedCompute route]
    ROUTE --> OK[200 inference response]

    style DENY fill:#fde7e9,stroke:#a4262c
    style OK fill:#dff6dd,stroke:#107c10
```

*原创说明图，依据 `2026-08-31` 差分实测和 [Microsoft Foundry 网络隔离文档](https://learn.microsoft.com/azure/foundry/how-to/configure-private-link)。图中只表示客户端入站路径；证据只能把 `403` 定位到 Foundry 资源边界。*

### 实测拓扑

```mermaid
flowchart LR
    subgraph VNET[Customer VNet]
        direction TB
        subgraph RUNNER[Workload subnet, delegated to ACI]
            ACI[ACI container group<br/>azure-cli image, python3<br/>probe / load-test script<br/>private IP only]
        end
        subgraph PESUB[Private Endpoint subnet]
            NIC[Private Endpoint NIC<br/>private IP]
        end
        DNS[3 linked Private DNS zones<br/>privatelink.cognitiveservices.azure.com<br/>privatelink.openai.azure.com<br/>privatelink.services.ai.azure.com]
    end
    subgraph MS[Microsoft-hosted, not visible to customer]
        ACCT[Foundry account<br/>publicNetworkAccess=Disabled]
        MC[Managed Compute deployment<br/>OpenAI-compatible Chat Completions API]
    end
    ACI -->|1 resolve account FQDN| DNS
    DNS -->|2 returns Private Endpoint IP| ACI
    ACI -->|3 HTTPS 443| NIC
    NIC -->|4 Private Link| ACCT
    ACCT -->|5 routes to deployment| MC
```

ACI 容器组是客户端，不是模型。它运行 `mcr.microsoft.com/azure-cli:2.77.0` 镜像（自带 `python3`），通过 base64 参数接收探测或负载测试脚本源码，对实际执行的字节计算 SHA-256，请求结束即退出（`restartPolicy: Never`）。它只有一个私有 IP，所在子网委派给 `Microsoft.ContainerInstance/containerGroups`；Private Endpoint 放在另一个未委派的子网。两者之间靠 DNS 连接：已链接的 3 个区域把资源域名解析成 Private Endpoint 地址，请求始终不出 VNet。模型容器只接收请求并在同一连接上流式返回 token，不会主动向外发起连接。

### 验证原理

| 层次 | 实际实现 | 通过条件 | 证据边界 |
|---|---|---|---|
| DNS | [`resolve_addresses`](scripts/probe_endpoint.py) 解析端点，[`classify_addresses`](scripts/probe_endpoint.py) 把全部地址分为公网、私网或混合 | VNet 内客户端输出 `dnsClass=private` | `2026-08-31` 已保留证据未把解析地址与 Private Endpoint 网卡地址逐项对账 |
| 数据面 | [`run_probe`](scripts/probe_endpoint.py) 用 API key 或 Entra 令牌发送 1 次 Chat Completions 请求 | `200` 必须包含 `object=chat.completion` 且至少有 1 个 choice；`403` 必须属于公网已关闭错误 | 网络策略 `403` 不能用 RBAC `403` 代替 |
| 管理面 | [`change_public_network_access`](scripts/set_public_network_access.py) 保存原值、修改、回读并恢复所属资源的公网访问设置 | 回读值等于目标值，资源状态为 `Succeeded` | ETag 保护在 `2026-08-31` 实测后加入，目前只有单元测试、没有实测 |

### 客户如何访问 Private Endpoint

关键不在于客户端是 VM 还是容器，而在于两个条件是否同时满足：路由能到 Private Endpoint 所在的 VNet；DNS 能把同一个模型 URL 解析成 Private Endpoint 的私有地址。

| 客户端位置 | 网络路径 | DNS 要求 |
|---|---|---|
| 同一或对等 VNet 内的 VM、ACI、Kubernetes 工作负载 | VNet 内路由或 VNet peering | 把同一组 Foundry Private DNS Zone 链接到每个客户端 VNet，或者统一走企业 DNS 解析器 |
| 本地数据中心应用 | ExpressRoute 或站点到站点 VPN | 把 Foundry 服务域名条件转发到 Azure DNS Private Resolver 的入站端点，或 Azure 内的 DNS 转发器 |
| 开发人员电脑 | 点到站点 VPN，或通过 Azure Bastion 登录 VNet 内的 VM | 使用 VPN/解析器提供的 DNS；Bastion 只是开发时的一种方式，不是必需组件 |

依据：[Azure Private Endpoint DNS 集成场景](https://learn.microsoft.com/azure/private-link/private-endpoint-dns-integration) 和 [Azure DNS Private Resolver](https://learn.microsoft.com/azure/dns/dns-private-resolver-overview)。本仓库里的 ACI 只是一次性的验证执行端，不代表生产客户端形态。

### 生产环境建议配置

下面建议根据官方文档和 `2026-08-31` 差分实测得出，这套拓扑本身没有在实测中跑过。

| 层次 | 建议配置 | 原因 |
|---|---|---|
| Foundry 资源 | 保持 `publicNetworkAccess=Disabled`；不要把「选定网络」的 IP 白名单当作生产访问路径 | 实测中的 `403` 就是这个设置产生的；IP 白名单等于重新开了一条公网路径 |
| Private Endpoint 位置 | 采用 hub-spoke 拓扑，在 hub VNet（或共享服务 spoke）里为每个 Foundry 资源建 1 个 Private Endpoint | 所有对等的 spoke 都能访问到；除非隔离策略要求，不必每个应用单独建 |
| 应用 VNet | 通过 VNet peering 接到 hub；生产客户端就是已经在 spoke 里的工作负载（AKS、启用 VNet 集成的 App Service、Functions、VM） | peering 提供路由，客户端类型不重要 |
| Azure 内部 DNS | 把 3 个 Foundry Private DNS Zone（`privatelink.cognitiveservices.azure.com`、`privatelink.openai.azure.com`、`privatelink.services.ai.azure.com`）链接到 hub；spoke 统一指向中央 DNS（Azure DNS Private Resolver 入站端点或自建 DNS 转发器），或者把同一组区域也链接到每个 spoke | 每个客户端都必须把模型 URL 解析成 Private Endpoint 地址 |
| 本地数据中心 | 通过 ExpressRoute 私有对等或站点到站点 VPN 接入 hub；把这 3 个区域条件转发到 Private Resolver 入站端点 | 本地 DNS 服务器看不到 Azure Private DNS Zone |
| 开发与运维人员 | 点到站点 VPN 接入 hub，或通过 Azure Bastion 登录跳板 VM | Bastion 给人用，不承载应用流量 |
| 凭据 | API key 放在 Azure Key Vault 并定期轮换，或者用托管身份加推理角色；按团队的密钥管理策略选 | 推理端点两种都支持，网络隔离效果与选哪种无关 |
| 变更控制 | 每次改网络或 DNS 之前和之后，都从 spoke 跑一次 [`probe_endpoint.py`](scripts/probe_endpoint.py) | 先做第 2 阶段再做第 3 阶段，才不会把自己锁在外面 |

Azure Container Instances 和 Azure Bastion 在本仓库里只是验证工具和运维入口，都不是生产数据路径。参考：[Hub-spoke 网络拓扑](https://learn.microsoft.com/azure/architecture/networking/architecture/hub-spoke)、[Private Endpoint DNS 集成](https://learn.microsoft.com/azure/private-link/private-endpoint-dns-integration)、[Azure DNS Private Resolver](https://learn.microsoft.com/azure/dns/dns-private-resolver-overview)、[Azure OpenAI 认证方式](https://learn.microsoft.com/azure/foundry/openai/reference#authentication)、[关闭本地认证](https://learn.microsoft.com/azure/ai-services/disable-local-auth)。

### 常见误解

| 误解 | 代码和证据说明什么 |
|---|---|
| “Private Endpoint 会复制出一个私有模型。” | 模型部署和 URL 都不变；所属 Foundry 资源只是改变了哪条网络路径可以到达模型。 |
| “DNS 返回私有地址，说明 Managed Compute 的 Pod 在客户 VNet。” | 探针只证明客户端解析到私有地址并收到有效响应，说明不了 Pod 放在哪里。 |
| “只有 ACI 才能访问私网模型。” | ACI 只是实测时的执行端。任何有私网路由、私网 DNS 和有效凭据（API key 或 Entra 身份）的客户端都能调用。 |

### 可执行资产

| 路径 | 契约 |
|---|---|
| [`infra/main.bicep`](infra/main.bicep) | 把现有 Private Endpoint 子网连接到 `account` 组；可以创建并链接 3 个 Foundry Private DNS Zone，也可以使用客户已有的完整区域 ID 对象 |
| [`scripts/probe_endpoint.py`](scripts/probe_endpoint.py) | 用 API key 或 Entra 令牌发送同一请求，检查 DNS 类型和 HTTP 状态，不输出凭据 |
| [`scripts/submit_private_aci_probe.py`](scripts/submit_private_aci_probe.py) | 在具有私有 IP 的 ACI 中运行同一份探针源码；容器对实际执行的字节计算 SHA-256；API key 或 Entra 令牌只通过 ARM `secureValue` 传入；不更新同名资源 |
| [`scripts/set_public_network_access.py`](scripts/set_public_network_access.py) | 关闭公网前，必须存在已批准的 Private Endpoint 和同次私网 `200` 证据；ETag 前置条件用于拒绝并发变更（`2026-08-31` 实测后新增，已有单元测试、没有实测） |
| [`scripts/load_test_endpoint.py`](scripts/load_test_endpoint.py) | 固定并发档位的流式负载测试：TTFT、端到端、单请求与聚合输出 tok/s；不保存生成内容，结果按短行标记输出以适应 ACI 日志保留限制 |
| [`scripts/submit_private_aci_load_test.py`](scripts/submit_private_aci_load_test.py) | 在具有私有 IP 的 ACI 中运行同一份负载测试字节；`--collect-log` 把保存的容器日志还原为结果 JSON |
| [`scripts/azure_translator_backtranslate.py`](scripts/azure_translator_backtranslate.py) | 调用 Azure AI Translator 执行中文到英文回译；key 只从进程环境读取，`--check` 无需凭据即可校验已提交证据及当前 README 数字一致性 |
| [`tests/`](tests/) | 94 个离线测试覆盖命令入口、响应语义、零 PATCH 拒绝路径、原值恢复、证据变异和 Level 5 规则变异（[`docs/TESTING_CN.md`](docs/TESTING_CN.md)） |
| [`evidence/`](evidence/) | 保存脱敏运行合同、实测结果、官方来源锁、图片证据账本、Translator 基线快照和 Level 5 规则结果 |

## 操作步骤

先在本地跑完离线校验，再在独立的非生产 Foundry 资源上使用 **Bash** 执行 Private Endpoint 部署与五阶段连通性验证：

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---:|---|---|---|---|
| 1 | 本地工作站 | 拉取子目录并运行全部 94 个离线测试与仓库门禁 | `python -m unittest discover -s tests -v` | 未记录 |
| 2 | 控制端（Bash + Azure CLI） | 锁定目标 Azure 订阅 | `az account set --subscription "<subscription-id>"` | 未记录 |
| 3 | 控制端（Bash + Azure CLI） | 预览并部署 Private Endpoint 与 3 个 Private DNS Zone | `az deployment group create --template-file infra/main.bicep ...` | 未记录 |
| 4 | 关联 VNet 内 | 关闭公网前证明私网 DNS 与 HTTP `200` 可用 | `python scripts/probe_endpoint.py --expect-dns private --expect-http 200 ...` | 未记录 |
| 5 | 控制端 | 保存原值并关闭所属资源的 `publicNetworkAccess` | `python scripts/set_public_network_access.py --state Disabled ...` | 未记录 |
| 6 | 关联 VNet 外 | 证明已认证公网调用返回 HTTP `403` | `python scripts/probe_endpoint.py --expect-dns public --expect-http 403 ...` | 未记录 |
| 7 | 关联 VNet 内 | 证明私网调用仍返回 HTTP `200` | `python scripts/probe_endpoint.py --expect-dns private --expect-http 200 ...` | 未记录 |
| 8 | 控制端与 VNet 外 | 恢复保存的原值并复测公网 HTTP `200` | `python scripts/set_public_network_access.py --restore-state-from pna-before.json` | 未记录 |

**前置条件。**

- **软件：**控制端具备 Python 3.11+（运行脚本只使用 Python 标准库）、Bash 与 Azure CLI；每个探测执行端都需取得本仓库。
- **Azure 环境：**Azure 公有云中独立的非生产 Foundry 资源（其下所有项目均为可处置测试资产），已存在 `GlobalManagedCompute` 模型部署与包含 Private Endpoint 专用子网的 VNet（若使用 ACI 还需独立的工作负载子网并委派给 `Microsoft.ContainerInstance/containerGroups`）。
- **权限与凭据：**所属 Foundry 资源的 Contributor、目标 VNet 与子网的 Network Contributor，以及创建 DNS 区域时的 Private DNS Zone Contributor（或等价权限）；五个阶段保持使用同一凭据（`AZURE_AI_API_KEY` 或 `AZURE_ACCESS_TOKEN` / Azure CLI Entra 令牌）。

| 变量或参数 | 作用 |
|---|---|
| `AZURE_AI_API_KEY` | 可选的 Foundry 资源 API key（`api-key` 请求头）；设置时优先使用 |
| `AZURE_ACCESS_TOKEN` | 可选的 `https://cognitiveservices.azure.com/` Entra 令牌；未设置时自动调用 Azure CLI 获取 |
| `FOUNDRY_ACCOUNT_ID` | 独立非生产 Foundry 资源的完整 ARM 资源 ID |
| `PE_SUBNET_ID` | 现有 Private Endpoint 专用子网的完整 ARM 资源 ID（模板据此派生 VNet ID 与区域） |
| `EXISTING_DNS_ZONE_IDS` | 企业中央 DNS 模式下的完整 JSON 对象（含 `cognitiveservices`、`openai`、`servicesAi`） |

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
git -C david-share sparse-checkout set Deep-Learning/Managed-Compute-Private-Endpoint
cd david-share/Deep-Learning/Managed-Compute-Private-Endpoint
```

以下 6 项离线校验不需要 Azure 凭据、GPU 或线上推理端点（各测试类的断言说明见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）：

```bash
python -m compileall -q scripts tests
python -m unittest discover -s tests -v
python scripts/build_evidence.py --check
python scripts/azure_translator_backtranslate.py --check
python scripts/validate_repo.py --public-content-only
python scripts/validate_repo.py
```

预期结尾输出：

```text
Ran 94 tests in ...

OK
CONNECTIVITY_EVIDENCE_SYNC=PASS
CLI_EVIDENCE_SYNC=PASS
AZURE_TRANSLATOR_BACK_TRANSLATION=PASS
PUBLIC_CONTENT_AUDIT=PASS
REPO_VALIDATION=PASS
```

### 2. 锁定订阅并部署 Private Endpoint

先锁定 Azure 账号（以下命令不修改 Azure 资源）：

```bash
az account set --subscription "<subscription-id>"
az account show --query "{subscription:id,tenant:tenantId,user:user.name}" --output json
```

设置所属 Foundry 资源和现有 Private Endpoint 子网的资源 ID。Bicep 模板从子网 ID 派生 VNet，避免 Private Endpoint 与 DNS 链接误指向不同 VNet。先运行 what-if 预览：

```bash
FOUNDRY_ACCOUNT_ID="/subscriptions/<subscription-id>/resourceGroups/<resource-group>/providers/Microsoft.CognitiveServices/accounts/<foundry-account>"
PE_SUBNET_ID="/subscriptions/<subscription-id>/resourceGroups/<network-resource-group>/providers/Microsoft.Network/virtualNetworks/<vnet>/subnets/<private-endpoint-subnet>"
VNET_ID="${PE_SUBNET_ID%/subnets/*}"
CURRENT_SUBSCRIPTION_ID="$(az account show --query id --output tsv)"
PE_SUBSCRIPTION_ID="${PE_SUBNET_ID#/subscriptions/}"
PE_SUBSCRIPTION_ID="${PE_SUBSCRIPTION_ID%%/*}"
PRIVATE_ENDPOINT_LOCATION="$(az network vnet show --ids "$VNET_ID" --query location --output tsv)"
test "$PE_SUBSCRIPTION_ID" = "$CURRENT_SUBSCRIPTION_ID" || { echo "Private Endpoint and VNet must use the same subscription." >&2; exit 1; }
test -n "$PRIVATE_ENDPOINT_LOCATION" || { echo "Unable to read the VNet region." >&2; exit 1; }

az deployment group what-if \
  --resource-group "<resource-group>" \
  --template-file infra/main.bicep \
  --parameters \
      foundryAccountResourceId="$FOUNDRY_ACCOUNT_ID" \
      privateEndpointSubnetResourceId="$PE_SUBNET_ID" \
      privateEndpointLocation="$PRIVATE_ENDPOINT_LOCATION"
```

确认 what-if 结果后，部署 Private Endpoint 和 3 个受支持的 Foundry Private DNS Zone。默认模式由本次部署管理这 3 个 DNS 区域及其 VNet 链接：

```bash
az deployment group create \
  --resource-group "<resource-group>" \
  --template-file infra/main.bicep \
  --parameters \
      foundryAccountResourceId="$FOUNDRY_ACCOUNT_ID" \
      privateEndpointSubnetResourceId="$PE_SUBNET_ID" \
      privateEndpointLocation="$PRIVATE_ENDPOINT_LOCATION"
```

如果企业统一管理 DNS，请向 `existingPrivateDnsZoneResourceIds` 传入包含 `cognitiveservices`、`openai` 与 `servicesAi` 的完整对象。此模式不会创建 Private DNS Zone 或 VNet 链接；DNS 负责人需提前配置区域链接或自定义 DNS 转发，并以私网探针作为验收。详见[中央 DNS 模式](docs/reproduction_CN.md#central-dns-mode)。

### 3. 执行五阶段连通性验证

先从 VNet 内证明私网 DNS 与推理可用，再关闭公网（关闭公网前的 `200` 既是防止失联的安全门，也是五阶段实测的第 2 阶段）：

```bash
python scripts/probe_endpoint.py \
  --endpoint "https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions" \
  --deployment "<managed-compute-deployment>" \
  --expect-dns private \
  --expect-http 200 \
  --prompt "Reply with exactly OK." \
  --max-tokens 4 \
  --output private-probe.json
```

`private-probe.json` 预期关键字段：

```text
"dnsClass": "private"
"httpStatus": 200
"object": "chat.completion"
"passed": true
```

私网探针通过后，关闭公网并保存精确原值：

```bash
python scripts/set_public_network_access.py \
  --subscription-id "<subscription-id>" \
  --resource-group "<resource-group>" \
  --account-name "<foundry-account>" \
  --state Disabled \
  --confirm-dedicated-test-account \
  --private-probe-evidence private-probe.json \
  --save-prior-state pna-before.json
```

`pna-before.json` 是恢复记录，只保存在受控操作端，不要提交或手工编辑。当前脚本只在 Azure 回读确认 `Disabled` 后才将记录标为 `applied`，保存关闭前后的资源 ETag，两次 PATCH 均带 `If-Match`，记录不完整或 ETag 已变化时会拒绝恢复。`2026-08-31` 实测执行的是较早的 `762b6978` 版本，无 ETag 前置条件；当前 ETag 保护只有单元测试、没有实测。如果恢复记录停留在 `prepared` 或资源 ETag 已被其他操作改动，请按[手工恢复](docs/reproduction_CN.md#manual-restore)处理。恢复记录只用于防止误操作，最终授权由 Azure RBAC 决定。

从关联 VNet 外证明已认证公网请求被网络策略明确拦截：

```bash
python scripts/probe_endpoint.py \
  --endpoint "https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions" \
  --deployment "<managed-compute-deployment>" \
  --expect-dns public \
  --expect-http 403 \
  --prompt "Reply with exactly OK." \
  --max-tokens 4 \
  --output public-blocked-probe.json
```

公网关闭后，再从关联 VNet 内的探测执行端发出同一请求：

```bash
python scripts/probe_endpoint.py \
  --endpoint "https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions" \
  --deployment "<managed-compute-deployment>" \
  --expect-dns private \
  --expect-http 200 \
  --prompt "Reply with exactly OK." \
  --max-tokens 4 \
  --output private-after-disable-probe.json
```

恢复测试前保存的原值；不要把目标值硬编码为 `Enabled`：

```bash
python scripts/set_public_network_access.py \
  --subscription-id "<subscription-id>" \
  --resource-group "<resource-group>" \
  --account-name "<foundry-account>" \
  --restore-state-from pna-before.json
```

如果 `pna-before.json` 记录的是 `priorState: Enabled`，用同一请求验证公网已恢复：

```bash
python scripts/probe_endpoint.py \
  --endpoint "https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions" \
  --deployment "<managed-compute-deployment>" \
  --expect-dns public \
  --expect-http 200 \
  --prompt "Reply with exactly OK." \
  --max-tokens 4 \
  --output public-restored-probe.json
```

完成条件：所属 Foundry 资源回到保存的原始公网访问状态；原值为 `Enabled` 时最后一次公网探针返回有效的 Chat Completions `200`，原值为 `Disabled` 时私网继续返回 `200` 且公网继续返回 `403`。完整 ACI 提交、日志轮询与清理顺序见 [`docs/reproduction_CN.md`](docs/reproduction_CN.md)。

### 4. 兼容性说明

- `2026-08-31` 与 `2026-09-04` 实测环境为 Azure 公有云、Python 3.11+、1 个 `GlobalManagedCompute` 模型部署，以及 `*.services.ai.azure.com/openai/v1/chat/completions` 路由。
- Private Endpoint 必须与 VNet 位于同一订阅和区域，连接状态必须为 `Approved`。
- 默认 Bicep 路径管理 3 个 Foundry Private DNS Zone；中央 DNS 模式要求工作负载网络已能解析这些区域。
- 可选 ACI 执行端需要单独的工作负载子网，并委派给 `Microsoft.ContainerInstance/containerGroups`。
- 截至 `2026-09-04`，公开的 Managed Compute 部署指南仍仅适用于 classic 体验；本仓库记录的 `GlobalManagedCompute` 行为来自 `2026-08-31` 实测，不是从 classic 文档外推得出。

### 某一步停下来时

| 看到报错 | 处理方式 |
|---|---|
| `Private Endpoint and VNet must use the same subscription.` | 用 `az account set` 切到 VNet 所在订阅，或改用当前订阅内的 Private Endpoint 子网。 |
| `Unable to read the VNet region.` | 核对 `PE_SUBNET_ID` 及当前账号对目标 VNet 的读取权限后再重新运行 `what-if`。 |
| `Endpoint hostname is not an allowed Azure AI service domain` 或 `Endpoint path must target /openai/v1/chat/completions` | 传入标准的 `https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions`（端口 `443`），不要带查询参数、片段或 userinfo。 |
| `Refusing to disable public access: confirm a dedicated non-production Foundry account with --confirm-dedicated-test-account` | 确认目标 Foundry 资源下没有生产项目，再附加 `--confirm-dedicated-test-account`。 |
| `Refusing to disable public access: no usable Approved account-group private endpoint exists` | 完成 `infra/main.bicep` 部署，并确认 Private Endpoint 连接状态为 `Approved` 且 `Succeeded`。 |
| `Private probe evidence does not match this account and a private HTTP 200` 或 `Private probe evidence is stale` | 在 `900` 秒内从关联 VNet 内重跑 `probe_endpoint.py`，确认 DNS 解析到同一资源的 RFC `1918` 私有 IP。 |
| `Refusing to update an existing container group; use a unique name` | 更换新的唯一 `--container-group-name`；启动脚本带 `If-None-Match: *`，不会覆盖已有 ACI。 |
| `ACI probe did not terminate within 300 seconds` | 查看 `az container show` 与 `az container logs`，排查委派子网的 DNS 解析或 TCP `443` 出站拦截。 |
| `Saved PNA state does not prove a completed disable operation` 或 `Refusing restore because the Foundry account changed after PNA was disabled` | 不要手改 `pna-before.json`；先回读资源状态并按[手工恢复](docs/reproduction_CN.md#manual-restore)执行。 |
| `HTTP 403` 且 `errorCategory=service-error`（`networkPolicyBlocked=false`），或 `CONNECTIVITY_EVIDENCE_STALE` / `evidence/rule-results.json is stale` | 遇到 `403` 时排查 Entra RBAC 或 API key 认证（`disableLocalAuth=true` 会拒绝 API key）；修改脚本后若提示证据过期，运行 `python scripts/build_evidence.py --write` 与 `python scripts/validate_repo.py --write-rule-results`。 |
