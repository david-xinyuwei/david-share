# Azure AI Foundry Agent Service：BYO VNET 部署与验证

[![Azure](https://img.shields.io/badge/Azure-Foundry_Agent_Service-0078D4?logo=microsoftazure)](https://learn.microsoft.com/en-us/azure/foundry/agents/)
[![BYO VNET](https://img.shields.io/badge/Network-BYO_VNET_(GA)-107c10)](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/virtual-networks)
[![Template](https://img.shields.io/badge/IaC-Bicep_%2B_Terraform-ff8c00)](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](README.md) | **中文**

---

本文用 BYO VNET（Bring Your Own Virtual Network，自带虚拟网络）部署 Azure AI Foundry Agent Service 来实现网络隔离，并完成了端到端验证。内容包括部署脚本、验证工具、子网地址类别的测试结果、整理出的部署陷阱，以及对 Account / Project / Prompt Agent / Hosted Agent 各层网络隔离范围的深入分析。

### 在 Azure 上运行

| 资源 | 用途 | SKU |
|----------|---------|-----|
| Microsoft Foundry Account | Agent 编排 + CapabilityHost | S0 (AIServices) |
| Azure Cosmos DB | Thread / 会话存储 | GlobalDocumentDB |
| Azure AI Search | 向量存储 | Standard |
| Azure Storage | 文件存储 | StorageV2 (ZRS/GRS) |
| Virtual Network | BYO VNET，包含 2 个子网 | — |
| Private Endpoints × 4 | Foundry + Cosmos + Search + Storage | — |
| Private DNS Zones × 6 | 把 DNS 解析到私有 IP | — |

## 关键发现

### 子网地址类别验证（在 Korea Central 穷举测试）

RFC 1918 定义的三类私有地址全部做了测试：

| 地址类别 | 子网范围 | 结果 | CapabilityHost | 错误信息 |
|:-----:|-------------|:------:|:--------------:|---------------|
| **A** | `10.0.0.0/24` | ❌ **被拒绝** | ❌ 失败 | `"Provided subnet must be of the proper address space. Please provide a subnet which has address space in the range of 172 or 192."` |
| **B** | `172.16.0.0/24` | ✅ **成功** | ✅ 成功 | — |
| **C** | `192.168.0.0/24` | ✅ **成功** | ✅ 成功 | — |

### 端到端验证（Sweden Central）

| 测试项 | 结果 |
|------|:------:|
| BYO VNET 部署（C 类） | ✅ 16 个子部署全部 Succeeded |
| 在 VNet 内部把 DNS 解析为私有 IP | ✅ `192.168.1.8` |
| 经 Private Link 调用 API 创建 Agent | ✅ Agent 创建成功 |

> **结论**：在所有支持的区域，BYO VNET Agent Service 都可以使用 B 类（`172.16.x.x`）和 C 类（`192.168.x.x`）地址。A 类（`10.x.x.x`）只在 **18 个特定区域**可用（见下文 [A 类地址区域白名单](#a-类地址区域白名单)）。如果企业网络要求在不支持的区域使用 A 类地址，可以考虑单独创建一个 `172.16.x.x` VNet，再与现有的 `10.x.x.x` hub 做 peering。

### A 类地址区域白名单

A 类地址（`10.x.x.x`）**并非所有区域都支持**，只在下面 18 个区域可用。其他所有区域（包括 Korea Central、East Asia、Southeast Asia、North Europe、Central US、West Europe）都必须使用 B 类或 C 类地址。

| # | 区域 | # | 区域 |
|:-:|--------|:-:|--------|
| 1 | Australia East | 10 | South Africa North |
| 2 | Brazil South | 11 | South Central US |
| 3 | Canada East | 12 | South India |
| 4 | East US | 13 | Spain Central |
| 5 | East US 2 | 14 | Sweden Central |
| 6 | France Central | 15 | UAE North |
| 7 | Germany West Central | 16 | UK South |
| 8 | Italy North | 17 | West US |
| 9 | Japan East | 18 | West US 3 |

来源：[官方模板 Limitations #3](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup)，commit af94c90（2026-06-03）

> **企业变通方案**：对于不在白名单中的区域（例如 Korea Central），为 Agent Service 单独创建一个 `172.16.x.x` VNet，再通过 **VNet Peer** 与现有的 `10.x.x.x` hub/landing zone 连通。

---

## 架构

```mermaid
flowchart TB
    subgraph VNet["Your VNet (192.168.0.0/16)"]
        subgraph AgentSubnet["agent-subnet (192.168.0.0/24)"]
            CA["Agent Client<br/>Microsoft.App/environments<br/>delegation"]
        end
        subgraph PESubnet["pe-subnet (192.168.1.0/24)"]
            PE1["PE: AI Account"]
            PE2["PE: Cosmos DB"]
            PE3["PE: AI Search"]
            PE4["PE: Storage"]
            JB["Jumpbox VM<br/>(verification)"]
        end
    end

    subgraph AzurePaaS["Azure PaaS (All Private)"]
        AI["AI Foundry Account<br/>+ CapabilityHost<br/>+ Project"]
        COSMOS["Cosmos DB<br/>(Thread Storage)"]
        SEARCH["AI Search<br/>(Vector Store)"]
        STOR["Storage Account<br/>(File Storage)"]
        GPT["GPT-4o Model"]
    end

    subgraph DNS["Private DNS Zones (x6)"]
        D1["privatelink.cognitiveservices"]
        D2["privatelink.openai"]
        D3["privatelink.services.ai"]
        D4["privatelink.documents"]
        D5["privatelink.search.windows"]
        D6["privatelink.blob"]
    end

    CA -->|"Private Link"| AI
    PE1 -->|"Private Endpoint"| AI
    PE2 -->|"Private Endpoint"| COSMOS
    PE3 -->|"Private Endpoint"| SEARCH
    PE4 -->|"Private Endpoint"| STOR
    AI --> GPT
    JB -->|"DNS resolves to<br/>Private IP"| PE1

    DNS -.->|"192.168.1.x"| PESubnet

    style VNet fill:#e8f4fd,stroke:#0078d4
    style AzurePaaS fill:#fff3e0,stroke:#ff8c00
    style DNS fill:#f3e5f5,stroke:#9c27b0
```

---

## 快速开始

### 前提条件

```bash
# 1. Login to Azure
az login

# 2. Register required resource providers (one-time)
./scripts/deploy.sh --register-providers

# 3. Clone the official template
git clone https://github.com/microsoft-foundry/foundry-samples.git
```

### 部署

```bash
# Deploy to Sweden Central (Class C subnet, Standard SKU)
./scripts/deploy.sh \
  --region swedencentral \
  --name myagent \
  --resource-group rg-agent-sweden \
  --template-dir foundry-samples/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup

# Deploy to Korea Central (Class C subnet, GlobalStandard SKU)
./scripts/deploy.sh \
  --region koreacentral \
  --name kragent \
  --resource-group rg-agent-korea \
  --model gpt-4o-mini \
  --sku GlobalStandard \
  --template-dir foundry-samples/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup
```

### 验证（在 VNet 内部执行）

```bash
# Deploy jumpbox VM + run end-to-end verification
./scripts/verify.sh \
  --resource-group rg-agent-sweden \
  --vnet-name agent-vnet \
  --account-name <your-account-name>
```

### 清理

```bash
./scripts/cleanup.sh \
  --resource-group rg-agent-sweden \
  --account-name <your-account-name> \
  --region swedencentral
```

> ⚠️ **费用提醒**：AI Search Standard SKU 每天约 $8。测试结束后请及时删除资源。

### 已验证的演练结果

下面是几次独立部署演练的实际输出：

**演练 1 —— Sweden Central，C 类（借助 jumpbox 做端到端验证）**：
```
<your-resource>.cognitiveservices.azure.com -> 192.168.1.8 [PRIVATE]
<your-resource>.openai.azure.com -> 192.168.1.9 [PRIVATE]
Token: OK
Create Agent: HTTP 200
ID: asst_URPw1iZyFgpFGAcECD2ahQVM
ALL TESTS PASSED
```

**演练 2 —— Korea Central，C 类（部署验证）**：
```
All 16 sub-deployments Succeeded (including CapabilityHost)
VNet: 192.168.0.0/24 (agent-subnet) + 192.168.1.0/24 (pe-subnet)
Private Endpoints: 4/4 Succeeded
Private DNS Zones: 6/6 Configured
```

**演练 3 —— Korea Central，A 类（证伪测试）**：
```
CapabilityHost: FAILED
Error: "Provided subnet must be of the proper address space.
        Please provide a subnet which has address space in the range of 172 or 192."
VNet: 10.0.0.0/24 — created successfully
AI Account — FAILED at CapabilityHost creation
```

**演练 4 —— Korea Central，B 类（穷举验证）**：
```
All 16 sub-deployments Succeeded (including CapabilityHost)
VNet: 172.16.0.0/24 (agent-subnet) + 172.16.1.0/24 (pe-subnet)
main: Succeeded
```

**测试中发现并修复的 bug**：
| Bug | 根因 | 修复方法 |
|-----|-----------|-----|
| `deploy.sh` 的配额检查匹配到过多模型 | 字符串模糊匹配 | 改为精确匹配 `name == f'OpenAI.{sku}.{model}'` |
| `verify.sh` 创建 Agent 时返回 401 PermissionDenied | `Cognitive Services Contributor` 缺少 `assistants/write` data action | 在 Account 范围分配 `Cognitive Services OpenAI Contributor` 角色 |

---

## 常见部署场景与故障排查

| 场景 | 模板 | 典型结果 | 根因与修复方法 |
|----------|---------|:--------------:|-----------------|
| **社区 / 第三方 Bicep 模板** | 非官方 | 创建 Agent 失败：缺少权限 | RBAC 角色没有自动分配。改用[官方模板](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup)，并确保拥有 `Owner` 或 `RBAC Administrator` 角色 |
| **官方 BYO VNET** | `15-private-network-standard-agent-setup` | ✅ 成功 | 生产环境推荐的方案 |
| **官方 Managed VNET（Preview）** | `18-managed-virtual-network-preview` | ❌ 创建 Project connection 时返回 `InternalServerError` | Preview 阶段的产品 bug：即使已经注册了 feature flag，到 AI Search/Cosmos DB 的 connection 仍会失败 |

---

## 常见部署陷阱

| # | 陷阱 | 现象 | 解决方法 |
|:-:|---------|---------|-----|
| 1 | **配额耗尽** | 模型部署静默失败 | 先检查配额：`az cognitiveservices usage list --location <region>` |
| 2 | **Resource Provider 未注册** | 创建 CapHost 失败 | 运行 `./scripts/deploy.sh --register-providers` |
| 3 | **残留的 CapabilityHost** | 重新部署时提示“Invalid vnet resource ID” | 必须**删除并 purge** 对应的 Cognitive Services 账户 |
| 4 | **存储账户命名** | 提示“not a valid storage account name” | `--name` 要短（≤10 个字符）、全部小写、不含连字符 |
| 5 | **子网已被占用** | 部署受阻 | 每个 Foundry 资源都要独占一个 agent 子网。先 purge 之前的账户 |

---

## 区域与子网地址类别支持

根据[官方模板](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup)：

| 子网地址类别 | IP 范围 | GA 区域 |
|:------------:|----------|-----------|
| **A** | `10.0.0.0/8` | **仅 18 个区域**（白名单，见上文 [A 类地址区域白名单](#a-类地址区域白名单)）。Korea Central、East Asia、Southeast Asia、North Europe、Central US、West Europe 以及其他所有未列出的区域都不支持。 |
| **B** | `172.16.0.0/12` | **所有 Agent Service 区域** |
| **C** | `192.168.0.0/16` | **所有 Agent Service 区域** |

来源：[官方模板 Limitations #3](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup)（2026-06-03）

> 如果企业在不支持 A 类地址的区域使用 `10.x.x.x`：为 Agent Service 单独创建一个 `172.16.x.x` VNet，再与现有的 `10.x.x.x` hub VNet 做 peering。

---

## 控制平面速率限制

并发压测发现，Assistants API 存在一个**文档中没有写明的控制平面速率限制**：

| 操作 | 并发度 | 结果 |
|-----------|:-----------:|--------|
| CREATE Agent | 10/25/50/100 | ✅ 全部成功（100 并发时 0 次拒绝） |
| **LIST Agents** | **100 个线程 × 200 次调用** | **❌ 72/200 被拒绝（429）** |

**LIST 操作的速率上限约为 128 RPM，超限时返回 `Retry-After: 59s`**（窗口为 1 分钟）。CREATE 操作在最高 100 个并发请求下都没有触发限流。

**影响**：频繁轮询 LIST API 的应用（例如有 100+ 并发用户的 Portal UI）会遇到 429 错误。

**缓解措施**：
1. 在自定义客户端中降低轮询频率
2. 把用户分散到多个 Project
3. 实现带 jitter 的指数退避

---

## 网络隔离下的工具支持

根据 [MS Learn](https://learn.microsoft.com/en-us/azure/foundry/how-to/configure-private-link)（2026-06-05 更新，原文日期为 2026-05-26）：

| 工具 | VNET 支持 | 流量路径 |
|------|:------------:|-------------|
| MCP Tool (Private) | ✅ | 经 VNet 子网 |
| Azure AI Search | ✅ | 经 private endpoint |
| Code Interpreter | ⚠️ 部分支持 | 走 Microsoft 骨干网。不带文件时可以正常使用。不支持文件上传/下载；变通办法是用 SDK 创建一个包含所需文件的 container，再传入 `container_id` |
| Function Calling | ✅ | 走 Microsoft 骨干网 |
| Bing Grounding | ✅ | 公共端点 |
| Websearch | ✅ | 公共端点 |
| SharePoint Grounding | ✅ | 公共端点 |
| Foundry IQ (Preview) | ✅ | 通过 MCP |
| OpenAPI tool | ✅ | 经 VNet 子网 |
| Azure Functions | ✅ | 经 VNet 子网 |
| Agent-to-Agent (A2A) | ✅ | 经 VNet 子网 |
| File Search | ❌ | 开发中 |
| Browser Automation | ❌ | 开发中 |
| Computer Use | ❌ | 开发中 |
| Image Generation | ❌ | 开发中 |
| Logic Apps | ❌ | 开发中 |
| Fabric Data Agent | ❌ | Fabric 资源必须开启 public network access |
| Workflow Agents | ⚠️ 部分支持 | 只支持入站；不支持出站 VNET injection |

> **模板 19**：如果工具部署在 VNET 后面（MCP、OpenAPI、Azure Functions、A2A），请改用[模板 19 — private-network-agent-tools](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/19-private-network-agent-tools)，而不是模板 15。

---

## 网络隔离范围

Foundry 的网络隔离分为**三个不同的层级**。做架构设计时，必须清楚每一层控制什么：

| 层级 | 控制什么 | 关键事实 |
|-------|-----------------|----------|
| **Foundry Account** | VNET injection（子网委派） | `agent-subnet` 通过 CapabilityHost 在 **Account** 级别委派给 `Microsoft.App/environments`。配置完成后，这个 Account 下的每个 Project 和每个 Agent 都继承同一个 VNET。“网络注入的作用范围是 account，而不是 project。”—— [官方模板文档](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup) |
| **Foundry Project** | 数据隔离 | “一个 project 中的 agent 无法访问另一个 project 的资源。目前，project 是 Foundry 中共享和隔离的单位。”每个 Project 都有自己的 Cosmos DB container（`<projectId>-thread-message-store` 等）和 Storage container。—— [官方模板文档，Core Components](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup) |
| **单个 Agent** | 无（没有按 agent 划分的隔离） | 同一个 Project 内的所有 agent 共享同一套文件存储、thread 存储和搜索索引。不存在按 agent 划分的网络边界或数据边界。 |

### VNET 下的 Prompt Agent 与 Hosted Agent

两种 agent 都支持 VNET。网络注入绑定在 Account 上，而不是绑定在 agent 类型上，所以对两种 agent 的作用完全相同。

> “出站流量的网络注入同样适用于你创建的两类 agent：prompt agent 和 hosted agent。”
> —— [MS Learn — Outbound network isolation](https://learn.microsoft.com/en-us/azure/foundry/how-to/configure-private-link#deep-dive-into-network-injection-for-agent-service-and-evaluations)（2026-05-26）

| | Prompt Agent | Hosted Agent |
|--|:------------:|:------------:|
| **VNET 支持** | ✅ | ✅ |
| **VNET 从哪里来** | 继承 Account 的 CapabilityHost | 继承 Account 的 CapabilityHost |
| **有没有自己的容器运行时？** | 没有（无状态 API 调用） | 有（`Microsoft.App/environments` 中的自定义容器） |
| **额外的 VNET 限制** | 无 | ① 必须在**创建 Account 时**配置 VNET，之后无法再加。② ACR 必须**开启 public network access**（暂不支持私有 ACR）。 |
| **读取 Skills 的方式** | Toolbox MCP（`resources/read`） | 容器内的本地文件（`skills/*/SKILL.md`） |

来源：[MS Learn — Limitations](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/virtual-networks#limitations)

### 为什么 VNET injection 是 Account 级别的

CapabilityHost 资源把 `agent-subnet` 委派给 `Microsoft.App/environments`。每个 Foundry Account 只做一次这样的委派，这个 Account 下的所有 Project 共享同一个已委派的子网。你无法给不同的 Project 或不同的 Agent 分配不同的子网。

**对多区域 / 多租户架构的影响**：要在工作负载**之间**实现网络隔离（例如国内与海外），应该在不同的 VNet 中使用**不同的 Foundry Account**，而不是在同一个 Account 下拆分 Project。

### 哪些共享，哪些隔离

| 资源 | 跨 Project 共享？ | 同一 Project 内的 Agent 之间共享？ |
|----------|:----------------------:|:------------------------------------:|
| VNet / 子网 | ✅ 共享（Account 级别） | ✅ 共享 |
| 模型部署 | ✅ 共享（Account 级别） | ✅ 共享 |
| Cosmos DB（threads） | ❌ 每个 Project 独立的 container | ✅ 在 Project 内共享 |
| Storage（文件） | ❌ 每个 Project 独立的 container | ✅ 在 Project 内共享 |
| AI Search（向量） | ❌ 每个 Project 独立 | ✅ 在 Project 内共享 |
| Managed Identity | ❌ 每个 Project 独立 | ✅ 在 Project 内共享 |

来源：[官方模板文档 — Core Components, Limitations #6](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup)

---

## 模板选型指南

官方 [foundry-samples](https://github.com/microsoft-foundry/foundry-samples) 仓库提供了多个基础设施模板，请按场景选择：

| 模板 | Agent 类型 | 网络 | 身份 | 适用场景 |
|:--------:|-----------|---------|----------|----------|
| **15**（本仓库） | Standard（BYO 资源） | BYO VNet + Private Endpoints | System Assigned MI | 端到端网络隔离，具备完整的 agent 能力 |
| **19** | Standard（BYO 资源） | BYO VNet + Private Endpoints | System Assigned MI | 与 15 相同，**另外支持 VNet 后面的工具**（MCP、OpenAPI、Functions、A2A） |
| **17** | Standard（BYO 资源） | BYO VNet + Private Endpoints | User Assigned MI | 与 15 相同，但使用用户管理的身份 |
| **16** | Standard（BYO 资源） | BYO VNet + Private Endpoints | System Assigned MI | 与 15 相同，另外集成私有 APIM（preview） |
| **18** | Standard（BYO 资源） | Managed VNet（由 Microsoft 管理） | System Assigned MI | 无需自己管理 VNet 即可实现网络隔离（preview） |
| **15a** | 仅用于评估 | BYO VNet + Private Endpoints | System Assigned MI | 最小化部署：没有 Cosmos DB、AI Search 和 CapabilityHost |
| **11** | Basic（平台托管） | BYO VNet injection | System Assigned MI | 带 VNet 隔离的 Basic agent，不需要 BYO 资源 |
| **41** | Standard（BYO 资源） | 公网（无 VNet） | System Assigned MI | 不做网络隔离的 Standard agent |
| **40** | Basic（平台托管） | 公网（无 VNet） | System Assigned MI | 最简单的部署：没有 BYO 资源，也没有私有网络 |

来源：[官方模板 README](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup)（2026-06-03）

---

## Managed VNET 与 BYO VNET 对比

| | BYO VNET | Managed VNET |
|--|:--------:|:------------:|
| **状态** | **GA** | Public Preview |
| **建议** | ✅ **可用于生产** | ❌ 不建议用于生产 |
| **控制权** | 完全控制（VNet 归你所有） | 由 Microsoft 管理（你看不到） |
| **VNet Peering** | ✅ 支持 | ❌ 无法实现 |
| **防火墙** | 自带 | 托管 |

> **注意**：我们在 Sweden Central 和 France Central 两个区域测试 Managed VNET，创建 Project connection 时都报 `InternalServerError`。这看起来是 Preview 阶段的产品问题，而不是配置错误。

---

## Terraform 支持

官方提供了 Terraform 模板：

| 模板 | 类型 | 链接 |
|----------|------|------|
| 15b | BYO VNET Standard Agent | [Terraform](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-terraform/15b-private-network-standard-agent-setup-byovnet) |
| 18 | Managed VNET（Preview） | [Terraform](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-terraform/18-managed-virtual-network-preview) |

---

## 参考资料

- [官方 BYO VNET 模板（Bicep）— 模板 15](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup)
- [VNET 后面的工具模板（Bicep）— 模板 19](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/19-private-network-agent-tools)
- [为 Foundry Agent Service 设置私有网络](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/virtual-networks)
- [为 Microsoft Foundry 配置网络隔离](https://learn.microsoft.com/en-us/azure/foundry/how-to/configure-private-link)
- [配置托管虚拟网络](https://learn.microsoft.com/en-us/azure/foundry/how-to/managed-virtual-network)
- [Agent Service 的限制、配额和区域支持](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions)
- [Foundry RBAC 文档](https://learn.microsoft.com/en-us/azure/foundry/concepts/rbac-foundry)
- [Private endpoint 文档](https://learn.microsoft.com/en-us/azure/private-link/)

## 并入本目录的早期内容

2026 年 12 月 7 日之前，下面这些目录是独立的项目。它们各自保留原来的 README 和文件；其中的日期、版本和结果以原工作为准。

- [AI-Agent-Private-Endpoint/](AI-Agent-Private-Endpoint/)：用 private endpoint 逐步加固 Foundry 项目的网络
