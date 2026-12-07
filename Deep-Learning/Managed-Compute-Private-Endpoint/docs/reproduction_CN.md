# 完整复现流程

[English](reproduction.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

## 范围

本流程用于验证 Microsoft Foundry `GlobalManagedCompute` 推理端点的入站访问隔离。本流程不验证 Pod 部署位置、出站 VNet 注入、内容留存策略或生产就绪度。

## 前置条件

- 控制端已安装 Bash 与 Azure CLI，并登录到目标订阅。
- 公网与控制端具备 Python 3.11 或更高版本，以及本仓库副本。
- 具备所属 Foundry 资源的 Contributor 权限，以及目标虚拟网络的 Network Contributor 权限。
- 在 Azure 公有云中已存在一个 `GlobalManagedCompute` 模型部署。
- 使用独立的非生产 Foundry 资源。在共享资源下新建项目不够隔离，因为公网访问开关和 Private Endpoint 均作用于 Foundry 资源级。
- 已存在客户自管 VNet、专用于 Private Endpoint 的子网，以及独立的工作负载子网。下文的 ACI 路径要求工作负载子网委派给 `Microsoft.ContainerInstance/containerGroups`。
- 私网探测执行端通过关联 VNet 解析 DNS，能够通过 TCP 443 访问 Foundry 端点，并出示与公网探测执行端相同的凭据：资源的 API key（`AZURE_AI_API_KEY`）或通过进程环境传入的 Entra 令牌（`AZURE_ACCESS_TOKEN` 或 Azure CLI）。
- 应用或网络负责人负责临时探测执行端的创建与清理；Foundry 资源负责人审批并恢复公网访问变更。

2026-08-31 的实测路径使用工作负载子网中**具有私有 IP 的 Azure Container Instances（ACI）**，没有使用 Azure Bastion。控制端获取已授权的 Entra 数据面令牌（测试资源开启了 `disableLocalAuth=true`，因此无法使用 API key），通过容器环境变量 `secureValue` 提交到 ARM，并将 `scripts/probe_endpoint.py` 的原始字节嵌入 `restartPolicy=Never` 容器中运行。随后 ACI 将 Foundry 主机名解析为私有地址并通过 HTTPS 发送请求；由于已公开保留的证据未将解析出的 IP 与 Private Endpoint 网卡地址逐项比对，因此 Private Endpoint 通道依据私网 DNS 类别推断。`secureValue` 不会被 ACI 读取接口返回，也不会被探针打印。启动脚本会拒绝任何已存在的容器组名称，并在创建 PUT 请求中携带 `If-None-Match: *`，不会更新既有 ACI。当前启动脚本由容器内部对解码后的探针字节计算 SHA-256；2026-08-31 实测执行的是 `762b6978` 版本启动脚本，当时由启动脚本在提交时计算摘要并传入容器。

## 1. 部署 Private Endpoint

```bash
az account set --subscription "<subscription-id>"
az account show --query "{subscription:id,tenant:tenantId,user:user.name}" --output json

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
  --parameters foundryAccountResourceId="$FOUNDRY_ACCOUNT_ID" privateEndpointSubnetResourceId="$PE_SUBNET_ID" privateEndpointLocation="$PRIVATE_ENDPOINT_LOCATION"

az deployment group create \
  --resource-group "<resource-group>" \
  --template-file infra/main.bicep \
  --parameters foundryAccountResourceId="$FOUNDRY_ACCOUNT_ID" privateEndpointSubnetResourceId="$PE_SUBNET_ID" privateEndpointLocation="$PRIVATE_ENDPOINT_LOCATION"
```

完成条件：Private Endpoint 连接状态为 `Approved`，三个 Private DNS Zone 中均已生成 Foundry 资源的 A 记录。

<a id="central-dns-mode"></a>
### 中央 DNS 模式

默认部署会创建三个受支持的 Private DNS Zone 并链接到该 VNet。如果企业 DNS 团队已经统一管理这些区域，请在 what-if 与 create 命令中传入完整的对象参数：

```bash
EXISTING_DNS_ZONE_IDS='{"cognitiveservices":"/subscriptions/<dns-subscription-id>/resourceGroups/<dns-resource-group>/providers/Microsoft.Network/privateDnsZones/privatelink.cognitiveservices.azure.com","openai":"/subscriptions/<dns-subscription-id>/resourceGroups/<dns-resource-group>/providers/Microsoft.Network/privateDnsZones/privatelink.openai.azure.com","servicesAi":"/subscriptions/<dns-subscription-id>/resourceGroups/<dns-resource-group>/providers/Microsoft.Network/privateDnsZones/privatelink.services.ai.azure.com"}'

az deployment group what-if \
  --resource-group "<resource-group>" \
  --template-file infra/main.bicep \
  --parameters foundryAccountResourceId="$FOUNDRY_ACCOUNT_ID" privateEndpointSubnetResourceId="$PE_SUBNET_ID" privateEndpointLocation="$PRIVATE_ENDPOINT_LOCATION" existingPrivateDnsZoneResourceIds="$EXISTING_DNS_ZONE_IDS"
```

在中央 DNS 模式下，模板只创建 Private Endpoint 与 DNS Zone Group，不创建也不修改 VNet 链接。DNS 负责人需通过已有链接或自定义 DNS 转发确保工作负载子网能够解析这三个区域。完成条件仍为从该子网获得私网 DNS 解析结果与 Chat Completions `200`。

## 2. 验证公网基线与私网路径

先从 VNet 外部验证：公网访问开启时，已认证端点可正常调用：

```bash
python scripts/probe_endpoint.py \
  --endpoint "https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions" \
  --deployment "<managed-compute-deployment>" \
  --expect-dns public \
  --expect-http 200 \
  --prompt "Reply with exactly OK." \
  --max-tokens 4 \
  --output public-baseline-probe.json
```

随后在控制端创建具有私有 IP 的 ACI 执行私网预检。启动脚本嵌入原始探针源码，且不向容器透传 ARM 管理面令牌。每次探测使用唯一的 ACI 名称：

```bash
RUN_ID="managed-compute-private-link-$(date -u +%Y%m%dT%H%M%SZ)"
WORKLOAD_SUBNET_ID="/subscriptions/<subscription-id>/resourceGroups/<network-resource-group>/providers/Microsoft.Network/virtualNetworks/<vnet>/subnets/<workload-subnet>"
PRIVATE_BEFORE_ACI="aci-mcpe-before-<unique-suffix>"

python scripts/submit_private_aci_probe.py \
  --subscription-id "<subscription-id>" \
  --resource-group "<resource-group>" \
  --container-group-name "$PRIVATE_BEFORE_ACI" \
  --location "<vnet-region>" \
  --subnet-id "$WORKLOAD_SUBNET_ID" \
  --endpoint "https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions" \
  --deployment "<managed-compute-deployment>" \
  --run-id "$RUN_ID" \
  --output private-before-submit.json

wait_for_aci_probe() {
  local name="$1" state exit_code
  for _ in $(seq 1 60); do
    IFS=$'\t' read -r state exit_code <<< "$(az container show \
      --resource-group "<resource-group>" \
      --name "$name" \
      --query '[containers[0].instanceView.currentState.state,containers[0].instanceView.currentState.exitCode]' \
      --output tsv)"
    if [ "$state" = "Terminated" ]; then
      test "$exit_code" = "0"
      return
    fi
    sleep 5
  done
  echo "ACI probe did not terminate within 300 seconds" >&2
  return 1
}

wait_for_aci_probe "$PRIVATE_BEFORE_ACI"

az container show \
  --resource-group "<resource-group>" \
  --name "$PRIVATE_BEFORE_ACI" \
  --query '{provisioningState:provisioningState,containerState:containers[0].instanceView.currentState.state,exitCode:containers[0].instanceView.currentState.exitCode}' \
  --output json

az container logs \
  --resource-group "<resource-group>" \
  --name "$PRIVATE_BEFORE_ACI" \
  --container-name probe > private-before-disable-probe.json
```

提交返回结果（`201`、`Pending` 或 `Creating`）只表示 ARM 已接受该容器组。完成条件：容器进入 `Terminated` 且退出码为 `0`，日志 JSON 中 `dnsClass=private`、`httpStatus=200`、`object=chat.completion`、`choiceCount>0` 且 `passed=true`。

## 3. 通过保护门禁关闭公网访问

除非已挂载处于 `Approved` 状态的 Private Endpoint，且刚跑完的私网探针返回有效的 Chat Completions 响应，否则脚本会拒绝关闭公网访问。脚本在发起 PATCH 前会保存准确的初始公网访问状态。当前脚本在关闭前后分别记录资源 ETag，关闭与恢复均携带 `If-Match`，因此并发修改或 ABA 变更会被拒绝而不会被覆盖。2026-08-31 的实测执行的是较早的 `762b6978` 版本，没有采集 ETag 也没有前置条件；因此 ARM 对 `Microsoft.CognitiveServices/accounts` 的 `If-Match` 校验在本仓库中仅通过单元测试验证，没有实测。

```bash
python scripts/set_public_network_access.py \
  --subscription-id "<subscription-id>" \
  --resource-group "<resource-group>" \
  --account-name "<foundry-account>" \
  --state Disabled \
  --confirm-dedicated-test-account \
  --private-probe-evidence private-before-disable-probe.json \
  --save-prior-state pna-before.json
```

完成条件：`actualState` 为 `Disabled`。

`pna-before.json` 只保存在受控操作端，不要提交到仓库或手工编辑。脚本只在 Azure 回读确认 `Disabled` 后才将其状态从 `prepared` 推进为 `applied`，拒绝并发的公网访问漂移，并以 Azure RBAC 作为最终授权边界。

## 4. 验证公网与私网差分结果

在 VNet 外部执行公网探针：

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

公网访问关闭后，创建第二个具有私有 IP 的 ACI，通过同一个工作负载子网执行同一份探针源码，不复用已完成预检的容器：

```bash
PRIVATE_AFTER_ACI="aci-mcpe-after-<unique-suffix>"

python scripts/submit_private_aci_probe.py \
  --subscription-id "<subscription-id>" \
  --resource-group "<resource-group>" \
  --container-group-name "$PRIVATE_AFTER_ACI" \
  --location "<vnet-region>" \
  --subnet-id "$WORKLOAD_SUBNET_ID" \
  --endpoint "https://<foundry-account>.services.ai.azure.com/openai/v1/chat/completions" \
  --deployment "<managed-compute-deployment>" \
  --run-id "$RUN_ID" \
  --output private-after-submit.json

wait_for_aci_probe "$PRIVATE_AFTER_ACI"

az container show \
  --resource-group "<resource-group>" \
  --name "$PRIVATE_AFTER_ACI" \
  --query '{provisioningState:provisioningState,containerState:containers[0].instanceView.currentState.state,exitCode:containers[0].instanceView.currentState.exitCode}' \
  --output json

az container logs \
  --resource-group "<resource-group>" \
  --name "$PRIVATE_AFTER_ACI" \
  --container-name probe > private-after-disable-probe.json
```

不要更改推理端点、模型部署、身份、提示词或 token 上限。

完成条件：VNet 外部请求返回 `403`，VNet 内部请求返回 `200`。

## 5. 临时测试结束后恢复准确原值

```bash
python scripts/set_public_network_access.py \
  --subscription-id "<subscription-id>" \
  --resource-group "<resource-group>" \
  --account-name "<foundry-account>" \
  --restore-state-from pna-before.json
```

如果保存的 `priorState` 为 `Enabled`，执行最后一次公网探针：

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

如果保存的原始状态本身为 `Disabled`，则改为确认私网路径仍返回 `200` 且公网路径仍被拦截。两个 ACI 探针均使用 `restartPolicy=Never`，但已结束的容器组资源在删除前仍会保留。只有在保存脱敏证据并获得资源负责人明确授权后，才删除临时计算与网络资源。临时实验环境的删除应遵循依赖顺序：工作负载探测执行端、Managed Compute 部署、Private Endpoint、Private DNS VNet 链接、Private DNS Zone，以及仅用于实验的 VNet 与 Foundry 资源。不要删除客户自有的 VNet。本仓库刻意不自动删除资源，Managed Compute 部署保留期间会继续产生费用。

<a id="manual-restore"></a>
### 手工恢复

在两种情况下，恢复脚本会按设计主动拒绝执行：进程在 PATCH 与回写恢复记录之间中断导致记录停留在 `prepared`，或者关闭公网后其他操作改变了资源的 ETag。两种情况都会使资源停留在 `Disabled` 且无自动化退出路径。此时应先读取资源状态，确认当前状态以及 `privateEndpointConnections` 仍存在 `Approved` 连接，再将公网访问改回 `pna-before.json` 中 `priorState` 记录的值：

```bash
ACCOUNT_URL="https://management.azure.com$FOUNDRY_ACCOUNT_ID?api-version=$(az provider show --namespace Microsoft.CognitiveServices --query "resourceTypes[?resourceType=='accounts'].apiVersions[] | [?!contains(@, 'preview')] | sort(@) | [-1]" --output tsv)"
az rest --method get --url "$ACCOUNT_URL" --query "{state:properties.publicNetworkAccess,provisioning:properties.provisioningState,approvedPe:length(properties.privateEndpointConnections[?properties.privateLinkServiceConnectionState.status=='Approved'])}" --output json
az rest --method patch --url "$ACCOUNT_URL" --headers "Content-Type=application/json" --body '{"properties":{"publicNetworkAccess":"<priorState from pna-before.json>"}}'
az rest --method get --url "$ACCOUNT_URL" --query "properties.publicNetworkAccess" --output tsv
```

完成条件：最终回读结果等于记录的 `priorState`。该路径不带 ETag 前置条件，请仅在回读确认没有其他操作人同时修改该资源后使用。
