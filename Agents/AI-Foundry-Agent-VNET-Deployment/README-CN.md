# Azure AI Foundry Agent Service：BYO VNET 部署、Private Link 验证与 Private Endpoint 加固

[![网络架构](https://img.shields.io/badge/%E7%BD%91%E7%BB%9C%E6%9E%B6%E6%9E%84-BYO%20VNET%20(GA)%20%2B%20Private%20Endpoint-0078D4)](#目的)
[![模板](https://img.shields.io/badge/%E6%A8%A1%E6%9D%BF-Bicep%20Template%2015%20%2B%20Terraform%2015b-0078D4)](#实现效果)
[![记录日期](https://img.shields.io/badge/%E8%AE%B0%E5%BD%95%E6%97%A5%E6%9C%9F-2026--06--15%EF%BC%88%E9%A6%96%E6%AC%A1%E6%8F%90%E4%BA%A4%EF%BC%89-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-17%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

企业团队在私有网络中部署 Azure AI Foundry Agent Service 时，常遇到 4 类反复出现的问题：非白名单区域创建 `CapabilityHost` 时拒绝 A 类子网、Managed VNET 预览模板创建 Project connection 失败、Assistants API 的 `LIST` 接口存在未公开的速率限制，以及需要防止开发者暴露公网入口或部署未经审批的模型。本目录汇集了已验证的 BYO VNET 部署与验证脚本（[`scripts/deploy.sh`](scripts/deploy.sh)、[`scripts/verify.sh`](scripts/verify.sh)、[`scripts/cleanup.sh`](scripts/cleanup.sh)；完整技术指南见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md)），以及 `2026-12-07` 并入本目录的原独立项目 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/)（保留原有的 README、截图、日期与结果）。两部分共同回答 5 个问题：

1. RFC 1918 的三类私有子网地址（`10.0.0.0/8`、`172.16.0.0/12`、`192.168.0.0/16`）中，哪些类别可以跨区域成功完成 BYO VNET Agent Service 部署与 `CapabilityHost` 创建？
2. 在 BYO VNET 内部，Foundry 端点能否解析到私有 IP 并经 Private Link 创建 Agent？BYO VNET 与 Managed VNET（Preview）实测差异如何？
3. 在 BYO VNET 架构下，控制平面速率限制、Account / Project / Agent 三层隔离边界以及工具支持范围分别是什么？
4. 如何用 Private Endpoint、Azure Bastion 和 NAT Gateway 加固 Foundry 项目，在屏蔽公网访问的同时，让零公网 IP 的 Windows 10 VM 私有访问 Agent 和模型？
5. 如何通过自定义 RBAC 角色与 Azure Policy 限制计算资源创建，并在该私有 Foundry 项目中强制执行模型部署白名单？

答案和实测输出见[实现效果](#实现效果)。完整的 BYO VNET 指南（4 次演练输出、18 个 A 类区域白名单、18 项工具支持矩阵、模板选型表与 Terraform 链接）在 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md)；离线检查范围与已知脚本注意事项在 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)；并入的 Private Endpoint 加固步骤在 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/)。要在本地运行离线测试或在自有 Azure 订阅中复现，请按[操作步骤](#操作步骤)执行。

<img src="AI-Agent-Private-Endpoint/images/1.png" width="900" alt="Agent Service 部署在自有虚拟网络中的架构图：Azure Storage、Azure AI Search、AI Foundry 资源和 Cosmos DB 各通过 Private endpoint subnet 中的一个私有终结点访问；Agent client subnet 位于同一个 Azure VNet；本地网络通过 ExpressRoute 或 VPN 连接进入该 VNet，也可以经 Azure Bastion 和跳板机进入。">

图里画的是结果 1 至结果 3 测试的 BYO VNET 架构，以及结果 4 使用的 Azure Bastion 加跳板机的访问方式。Azure Storage、Azure AI Search、AI Foundry 资源和 Cosmos DB 各自在 Azure VNet 的 Private endpoint subnet 中有一个私有终结点；Agent 运行在同一 VNet 的 Agent client subnet 中；从本地访问 VNet，可以走 ExpressRoute 或 VPN 连接，也可以经 Azure Bastion 登录跳板机。本目录保存的是 Microsoft 架构图的较早版本，出自 Microsoft Learn 文章 [Set up private networking for Foundry Agent Service](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/virtual-networks)；该页面 2026 年 12 月 8 日的版本把服务名写作 Foundry Agent Service，把 Agent 子网标为“Agents, Evaluations subnet”，并增加了一个可选的防火墙。下面的 Mermaid 图按 `scripts/deploy.sh` 的实际部署画出同一架构，带子网地址段和 6 个 Private DNS Zone。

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

图里画的是由官方模板 `15-private-network-standard-agent-setup` 与 [`scripts/deploy.sh`](scripts/deploy.sh) 部署的 BYO VNET 拓扑（作者绘制的架构图）。`agent-subnet`（`192.168.0.0/24`）在 Foundry Account 级委派给 `Microsoft.App/environments`，`pe-subnet`（`192.168.1.0/24`）承载 4 个 Private Endpoint（AI Account、Cosmos DB、AI Search、Storage）和验证用跳板机，6 个 Private DNS Zone 将全部端点解析到 `192.168.1.x` 私有地址。

开始之前要知道 4 点：

- **日期与预览状态。** 原文档未记录演练的具体执行日期，工作日期以本仓库首次提交日期（`2026-06-15`）为准，同时保留指南引用的官方源日期（官方模板 15 commit `af94c90` 为 `2026-06-03`，MS Learn 网络隔离文档原文为 `2026-05-26`、`2026-06-05` 更新）。截至 `2026-06-15`，BYO VNET（`15-private-network-standard-agent-setup`）为 GA，Managed VNET（`18-managed-virtual-network-preview`）、模板 `16` 与 Foundry IQ 为 Preview，[`scripts/verify.sh`](scripts/verify.sh) 调用的 Assistants API 版本为 `2024-07-01-preview`。
- **费用与必须执行 purge。** Azure AI Search `Standard` SKU 每天约 `$8`。仅删除资源组还不够，必须执行 `az cognitiveservices account purge` 清理软删除的 Cognitive Services 账户，否则委派的 `agent-subnet` 会保持锁定，导致后续部署失败。
- **保留未改动的已有脚本问题。** `scripts/` 下的历史脚本与 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) 目录保持原样未改。线上运行 [`scripts/verify.sh`](scripts/verify.sh) 前，请先将第 `77` 行的脱敏占位符 `--role "<resource-id>"` 替换为 `Cognitive Services OpenAI Contributor`（见[某一步停下来时](#某一步停下来时)和 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）；此外，`scripts/deploy.sh` 结束提示中提到的 `./test_agent.sh` 并不存在于本目录。
- **证据范围。** 实测结果来自 `swedencentral`、`koreacentral`、`francecentral`（Managed VNET 测试）与 `australiaeast` 的单环境演练，不代表生产 SLA。

## 实现效果

按工作的先后顺序，5 个结果：

1. [RFC 1918 子网地址类别验证与区域白名单](#结果-1rfc-1918-子网地址类别验证与区域白名单)：在 Korea Central，B 类（`172.16.0.0/24`）和 C 类（`192.168.0.0/24`）全部通过 `16` 个子部署（`4/4` Private Endpoint、`6/6` Private DNS Zone），而 A 类（`10.0.0.0/24`）在创建 `CapabilityHost` 时失败，且仅支持 `18` 个区域。
2. [端到端 Private Link 验证与 Managed VNET（Preview）对比](#结果-2端到端-private-link-验证与-managed-vnetpreview对比)：在 Sweden Central（C 类），`16` 个子部署全部成功，VNet 内 DNS 解析为 `192.168.1.8` 和 `192.168.1.9`，创建 Agent 返回 HTTP `200`；Managed VNET 模板 `18` 在 Sweden Central 和 France Central 均报 `InternalServerError`。
3. [控制平面速率限制、隔离范围与工具边界](#结果-3控制平面速率限制隔离范围与工具边界)：`CREATE Agent` 在 `10/25/50/100` 并发下拒绝 `0` 次，而 `LIST Agents`（`100` 个线程 × `200` 次调用）有 `72/200` 返回 HTTP `429`（约 `128` RPM，`Retry-After: 59s`）；VNET 注入为 Account 级、数据隔离为 Project 级，VNET 后面的工具需改用模板 `19`。
4. [基于 Private Endpoint、Bastion 与 NAT Gateway 的项目加固](#结果-4基于-private-endpointbastion-与-nat-gateway-的项目加固)：在 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/)（`australiaeast`）中，关闭公网访问后笔记本电脑无法访问，而配置 `0` 个公网 IP、放行出站 `80/443` 端口、搭配 Azure Bastion 与 NAT Gateway（`4` 分钟空闲超时）的 Windows `10` VM 可私网访问 Agent 和 `gpt-4.1`，且公网入站 `3389` 端口被拦截。
5. [自定义 RBAC 角色与 Azure Policy 模型白名单](#结果-5自定义-rbac-角色与-azure-policy-模型白名单)：在 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) 中，自定义角色 `AI Developer without Compute`（脚本含 `5` 个变量）允许调用现有 `gpt-4.1` 并禁止新建部署；订阅级 `deny` Azure Policy 强制执行 `["gpt-4.1,2025-04-14", "gpt-4.1-mini,2025-04-14"]`，拦截未列出的 `Phi-4`。

数据来源：结果 1 至结果 3 来自 `2026-06-15` 首次提交的 4 次部署演练、并发压测及官方模板与 MS Learn 核对记录，完整内容见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 以及 [`scripts/deploy.sh`](scripts/deploy.sh)、[`scripts/verify.sh`](scripts/verify.sh) 和 [`scripts/cleanup.sh`](scripts/cleanup.sh)。结果 4 与结果 5 来自 `2026-06-15` 首次提交、`2026-12-07` 并入本目录的 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) 网络加固、RBAC 与 Azure Policy 实践。离线验证规则与边界见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：RFC 1918 子网地址类别验证与区域白名单

在 `koreacentral` 开展的穷举子网地址类别演练（演练 2、3、4，见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#已验证的演练结果)）使用官方 Bicep 模板 `15-private-network-standard-agent-setup` 实测了三类 RFC 1918 私有地址：

| 子网地址类别 | 实测子网范围（`koreacentral`） | 部署结果 | CapabilityHost | 实测报错或结果详情 |
|---|---|---|---|---|
| A 类（`10.0.0.0/8`） | `10.0.0.0/24` | 被拒绝 | 失败 | `"Provided subnet must be of the proper address space. Please provide a subnet which has address space in the range of 172 or 192."` |
| B 类（`172.16.0.0/12`） | `172.16.0.0/24`（`agent-subnet`）+ `172.16.1.0/24`（`pe-subnet`） | 成功 | 成功 | `16` 个子部署全部 Succeeded（`main: Succeeded`） |
| C 类（`192.168.0.0/16`） | `192.168.0.0/24`（`agent-subnet`）+ `192.168.1.0/24`（`pe-subnet`） | 成功 | 成功 | `16` 个子部署全部 Succeeded；`4/4` Private Endpoint；`6/6` Private DNS Zone |

根据[官方模板 Limitations #3](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup)（commit `af94c90`，`2026-06-03`），A 类地址（`10.x.x.x`）仅在 `18` 个区域可用（完整 18 个区域列表见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#a-类地址区域白名单)）；B 类和 C 类地址在所有 Agent Service 区域均可用。企业在非白名单区域（如 Korea Central、East Asia、Southeast Asia、North Europe、Central US、West Europe）使用 `10.x.x.x` 时，可为 Agent Service 单独建立 `172.16.x.x` VNet，再与现有 `10.x.x.x` hub 做 VNet Peering。

### 结果 2：端到端 Private Link 验证与 Managed VNET（Preview）对比

在演练 1（`swedencentral`，C 类地址，跳板机位于 `pe-subnet` 内）中，`16` 个子部署全部成功，VNet 内部验证脚本返回如下真实输出：

```text
<your-resource>.cognitiveservices.azure.com -> 192.168.1.8 [PRIVATE]
<your-resource>.openai.azure.com -> 192.168.1.9 [PRIVATE]
Token: OK
Create Agent: HTTP 200
ID: asst_URPw1iZyFgpFGAcECD2ahQVM
ALL TESTS PASSED
```

在 Sweden Central 与 France Central 演练中，官方 BYO VNET 与 Managed VNET（Preview）的对比如下（[`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#managed-vnet-与-byo-vnet-对比)）：

| 对比维度 | BYO VNET（模板 `15`、Terraform `15b`） | Managed VNET（模板 `18`、Terraform `18`） |
|---|---|---|
| 发布状态（截至 `2026-06-15`） | GA | Public Preview |
| 生产建议 | 推荐用于生产 | 不建议用于生产 |
| VNet 控制权与 Peering | 客户完全控制 VNet；支持 VNet Peering | Microsoft 托管；不支持 VNet Peering |
| 防火墙 | 自带防火墙 | 托管防火墙 |
| 实测演练结果 | `16` 个子部署全部 Succeeded；经 Private Link 创建 Agent 返回 `HTTP 200` | 即使已注册 feature flag，在 Sweden Central 和 France Central 创建 Project connection 时均报 `InternalServerError` |

演练过程还记录并修复了两处脚本问题（见 `docs/GUIDE_CN.md`）：`deploy.sh` 的配额查询改为精确匹配 `OpenAI.<sku>.<model>`；创建 Agent 时遇到的 `401 PermissionDenied` 需要在 `Cognitive Services Contributor` 之外，于 Account 作用域补充 `Cognitive Services OpenAI Contributor` 角色。

### 结果 3：控制平面速率限制、隔离范围与工具边界

Assistants API 并发压测暴露出一条文档未写明的 `LIST` 速率上限，而 `CREATE` 在最高 `100` 并发下未触发限流（[`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#控制平面速率限制)）：

| Assistants API 操作 | 实测并发 / 调用量 | 实测结果 |
|---|---|---|
| `CREATE Agent` | `10/25/50/100` 并发请求 | 全部成功（`100` 并发时 `0` 次拒绝） |
| `LIST Agents` | `100` 个线程 × `200` 次调用 | `72/200` 被拒绝（HTTP `429`），速率上限约 `128` RPM，`Retry-After: 59s`（`1` 分钟窗口） |

Microsoft Foundry 的网络隔离分为 3 个独立层级（[`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#网络隔离范围)）：

| 隔离层级 | 控制对象 | 关键架构边界 |
|---|---|---|
| Foundry Account | VNET 注入（通过 `CapabilityHost` 将 `agent-subnet` 委派给 `Microsoft.App/environments`） | 同一 Account 下所有 Project 与 Agent 共享同一委派子网；不同 VNet 隔离需拆分为不同 Foundry Account |
| Foundry Project | 数据隔离（按 Project 独立的 Cosmos DB 容器 `<projectId>-thread-message-store`、Storage 容器、AI Search、Managed Identity） | 不同 Project 下的 Agent 无法互访彼此的数据资源 |
| 单个 Agent | 无按 Agent 划分的网络或数据边界 | 同一 Project 内的所有 Agent 共享会话存储、文件存储与搜索索引 |

Prompt Agent 与 Hosted Agent 均继承 Account 级 `CapabilityHost` 的 VNET 注入，但截至 `2026-05-26`，Hosted Agent 额外受两条限制约束：必须在创建 Account 时配置 VNET（后续不可追加），且 ACR 必须开启公网访问。VNET 下的工具支持明细（`2026-06-05` 更新，原文日期 `2026-05-26`）与 9 个官方模板选型表（`15`、`19`、`17`、`16`、`18`、`15a`、`11`、`41`、`40`）见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#网络隔离下的工具支持)；若工具位于 VNET 后方（MCP、OpenAPI、Azure Functions、A2A），请改用[模板 19](https://github.com/microsoft-foundry/foundry-samples/tree/main/infrastructure/infrastructure-setup-bicep/19-private-network-agent-tools)。

### 结果 4：基于 Private Endpoint、Bastion 与 NAT Gateway 的项目加固

并入章节 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) 在 `australiaeast`（资源组 `A100VM_group`、VNet `A100VM-vnet`）用三项 Azure 网络组件完成 Foundry 项目加固：

| 加固组件 | `AI-Agent-Private-Endpoint/` 中的配置 | 实测验证结果 |
|---|---|---|
| AI Foundry Private Endpoint | 部署于 `A100VM-vnet/default`；关闭资源公网访问 | 从个人笔记本无法访问 AI Agent 与 Azure OpenAI 模型 |
| Windows `10` 工作负载 VM | 位于同一 `default` 子网；`0` 个公网 IP；NSG 屏蔽全部入站端口，仅放行出站 `80/443` | 从 Internet 测试入站 `Test-NetConnection -Port 3389` 失败，零公网暴露 |
| Azure Bastion | 部署于专用子网 `A100VM-vnet/AzureBastionSubnet` | 管理员经 HTTPS 远程接入 VM，不暴露 RDP/SSH 端口 |
| 子网 NAT Gateway | `natgw-pe` 绑定静态 Standard 公网 IP `natgw-ip`（`--idle-timeout 4` 分钟），关联至 `default` | VM 内 `nslookup ai.azure.com` 与 `Test-NetConnection ai.azure.com -Port 443` 成功；Foundry Agent 与 `gpt-4.1` 均可正常调用 |

<img src="AI-Agent-Private-Endpoint/images/2.png" width="900" alt="Azure Portal 中 AI Foundry 资源 admin-2854-private-endp-resource 的 Networking 配置页，Public network access 已设为 Disabled，阻断包括 Internet 在内的全部公网访问。">

截图来自 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/)：Azure Portal Networking 页面已关闭 Foundry 资源的公网访问。

<img src="AI-Agent-Private-Endpoint/images/11.png" width="900" alt="在 Azure Bastion 会话（外层地址栏为 bastion.azure.com）中的浏览器里打开资源 admin-2854-private-endpoint 的 Azure AI Foundry Agents playground：线程里有提问 How are you doing? 和 Agent 的回复，运行信息为 1s、54t、AI quality 2；左侧菜单的 Playgrounds 用红框标出。">

截图来自 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/)：在笔记本公网访问被阻断的同时，经 Azure Bastion 进入 Windows `10` VM 后可正常使用 Agents playground。

### 结果 5：自定义 RBAC 角色与 Azure Policy 模型白名单

同一章节 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) 在网络加固之上叠加了两项治理控制：

| 治理控制 | 作用域与定义 | 实测验证结果 |
|---|---|---|
| 自定义 RBAC 角色（`AI Developer without Compute`） | 通过 `az role definition create` 与 `az role assignment create` 将 `role.json` 分配给 `user@example.onmicrosoft.com`（脚本含 `5` 个可配置变量） | 该用户可在 Foundry 门户调用已有 `gpt-4.1` 部署，但无法新建模型部署或创建托管计算 |
| Azure Policy（`Allowed AI models`） | 订阅级 `deny` 策略作用于 `Microsoft.CognitiveServices/accounts/deployments`，参数设为 `["gpt-4.1,2025-04-14", "gpt-4.1-mini,2025-04-14"]` | 未在白名单中的 `Phi-4` 部署被拦截（`RequestDisallowedByPolicy`）；白名单内模型部署成功 |

<img src="AI-Agent-Private-Endpoint/images/23.png" width="900" alt="Azure AI Foundry 部署页面截图，显示部署不在白名单中的 Phi-4 时被订阅级 Azure Policy 以 RequestDisallowedByPolicy 拦截。">

截图来自 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/)：部署未列入白名单的 `Phi-4` 被 Azure Policy 拒绝（`RequestDisallowedByPolicy`）。

<img src="AI-Agent-Private-Endpoint/images/24.png" width="900" alt="Azure AI Foundry 部署页面截图，显示符合白名单策略的模型部署成功完成。">

截图来自 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/)：同一策略下白名单模型成功部署。

关于保留未改动的章节示例的说明：原章节的 Policy JSON 检查的是 `Microsoft.CognitiveServices/accounts/deployments/model.name`，但参数示例写为带逗号的 `["gpt-4.1,2025-04-14", "gpt-4.1-mini,2025-04-14"]` 字符串；投入生产前请先在目标订阅中核对字段与参数格式是否一致。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（第 1 步） | 本地机器；只用 Python 标准库 | 不到 2 秒：每次 0.20 到 0.23 秒，2026 年 12 月 8 日共运行 3 次 | 不产生 Azure 费用 |
| 登录、注册 Resource Provider、克隆模板（第 2 步） | 本地机器 | 未记录 | 不产生 Azure 费用，不创建资源 |
| 用模板 `15` 部署 BYO VNET（第 3 步；演练 1 至 4，结果 1 和结果 2） | Azure `swedencentral`（演练 1）和 `koreacentral`（演练 2 至 4）：Foundry 账户、Cosmos DB、Azure AI Search `Standard`、Storage、4 个 Private Endpoint、6 个 Private DNS Zone；不含 VM | 未记录；`deploy.sh` 打印的预估用时约 20-30 分钟 | Azure AI Search `Standard` 部署期间每天约 `$8`；其他资源未记录 |
| 用模板 `18` 尝试 Managed VNET（结果 2） | Azure `swedencentral` 和 `francecentral` | 未记录 | 未记录 |
| 跳板机与 VNet 内检查（第 4 步；演练 1） | Azure `swedencentral`：`pe-subnet` 中的跳板机，`verify.sh` 默认规格 `Standard_B2s`，镜像 `Ubuntu2404` | 未记录；含 120 秒固定等待（`verify.sh` 中两次 `sleep 60`） | 本目录未记录 `Standard_B2s` 的价格 |
| Assistants API 并发压测（结果 3） | 客户端未记录；调用对象是 Foundry 账户 | 未记录 | 未记录 |
| 删除并 purge（第 5 步） | 本地机器 + Azure | 未记录；含 `cleanup.sh` 在 purge 前的 120 秒等待 | 删除和 purge 调用不产生 Azure 费用 |
| Private Endpoint、Bastion、NAT Gateway、自定义 RBAC 角色与 Azure Policy（第 6 步；结果 4 和结果 5） | Azure `australiaeast`：Windows VM `Standard D4as v5`（4 个 vCPU、16 GiB 内存）、Azure Bastion、NAT Gateway、Private Endpoint | 未记录 | 本目录未记录 VM、Bastion 和 NAT Gateway 的价格 |

数据来源：离线测试的耗时是 2026 年 12 月 8 日实测的，在 Windows 上用 Python 3.13 运行 `python -m unittest discover -s tests` 共 3 次，unittest 报告 17 项测试用时 0.033 到 0.057 秒。[`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 和章节 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) 没有记录任何 Azure 阶段的耗时；本目录里的阶段时间只有 [`scripts/deploy.sh`](scripts/deploy.sh) 打印的预估，以及 [`scripts/verify.sh`](scripts/verify.sh) 和 [`scripts/cleanup.sh`](scripts/cleanup.sh) 中的固定等待。跳板机规格是 [`scripts/verify.sh`](scripts/verify.sh) 的默认值；Windows VM 的规格见章节截图 [`images/5.png`](AI-Agent-Private-Endpoint/images/5.png)。本目录记录的唯一价格是 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 中 Azure AI Search `Standard` 每天约 `$8`；本仓库 2026 年 12 月 8 日从 Azure Retail Prices API 读取的目录价（Linux，即用即付）只有 GPU VM 规格，所以表中没有按时长乘 VM 单价算出的费用。未计入：Cosmos DB、Storage、Private Endpoint、Private DNS Zone、Azure Bastion、NAT Gateway 及其公网 IP、网络流量、步骤之间的空闲时间，以及 Azure OpenAI token。

## 操作步骤

先运行本地离线测试，再根据需求在自有 Azure 订阅中执行 BYO VNET 脚本或可选的 Private Endpoint 加固流程。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本地机器 | 稀疏克隆本目录并运行 `17` 项离线测试 | `git clone --filter=blob:none --sparse ...` 与 `python -m unittest discover -s tests` | 不足 2 秒（仅离线测试，[实测](docs/TESTING_CN.md#离线测试)） |
| 2 | 本地机器 | 登录 Azure、注册 `8` 个 Resource Provider 并克隆 `foundry-samples` | `az login`、`./scripts/deploy.sh --register-providers`、`git clone https://github.com/microsoft-foundry/foundry-samples.git` | 未记录 |
| 3 | 本地机器 + Azure | 部署 BYO VNET Agent Service（模板 `15`） | `./scripts/deploy.sh --region swedencentral --name myagent --resource-group rg-agent-sweden --template-dir ...` | 约 20–30 分钟 |
| 4 | 本地机器 + VNet 跳板机 | 创建跳板机并验证私有 DNS 与 Agent API | `./scripts/verify.sh --resource-group rg-agent-sweden --vnet-name agent-vnet --account-name <your-account-name>` | 未记录（含 120 秒固定等待） |
| 5 | 本地机器 + Azure | 删除资源组并 purge Cognitive Services 账户 | `./scripts/cleanup.sh --resource-group rg-agent-sweden --account-name <your-account-name> --region swedencentral` | 未记录（含 120 秒清理前等待） |
| 6 | Azure Portal + 本地机器（可选） | 配置 Private Endpoint、Bastion、NAT Gateway、自定义 RBAC 与 Azure Policy | 按 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) 执行（`az network nat gateway create`、`az role definition create`） | 未记录 |

前提条件：

- **权限角色。** 在目标订阅或资源组上拥有 `Owner`，或同时拥有 `Contributor` 与 `Role Based Access Control Administrator`，以便模板 `15` 和 `verify.sh` 创建 RBAC 角色分配。
- **模型配额。** 目标区域具备可用模型配额（默认 `gpt-4o`、`Standard`，容量 `30` 千 TPM；`koreacentral` 示例使用 `gpt-4o-mini`、`GlobalStandard`）。可用 `az cognitiveservices usage list --location <region>` 检查。
- **区域与子网地址类别。** 在任意 Agent Service 区域均可使用 B 类（`172.16.0.0/24`）或 C 类（`192.168.0.0/24`）；A 类（`10.0.0.0/24`）仅限 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md#a-类地址区域白名单) 中的 `18` 个白名单区域。
- **本地工具。** 离线测试需要 Python `3.11+`；线上部署脚本（`scripts/*.sh`）需要 Bash、Azure CLI（`az`）和 Git。
- **费用提醒。** Azure AI Search `Standard` SKU 每天约 `$8`，部署期间还会产生 VM、NAT Gateway 和 Bastion 费用。测试完成后请及时删除并 purge 资源。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/AI-Foundry-Agent-VNET-Deployment
cd Agents/AI-Foundry-Agent-VNET-Deployment

python -m unittest discover -s tests
```

最后一条命令不需要 Azure 权限，预期输出如下：

```text
Ran 17 tests in <n>s

OK
```

### 2. 登录 Azure、注册提供程序并克隆官方模板

```bash
# 1. 登录 Azure
az login

# 2. 注册必需的 Resource Provider（只需执行一次）
./scripts/deploy.sh --register-providers

# 3. 克隆官方模板仓库
git clone https://github.com/microsoft-foundry/foundry-samples.git
```

`--register-providers` 的预期输出：

```text
=== Registering required resource providers ===
  Registering Microsoft.KeyVault...
  ...
=== All providers registered ===
```

### 3. 部署 BYO VNET Agent Service

```bash
# 部署到 Sweden Central（C 类子网，Standard SKU）
./scripts/deploy.sh \
  --region swedencentral \
  --name myagent \
  --resource-group rg-agent-sweden \
  --template-dir foundry-samples/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup

# 部署到 Korea Central（C 类子网，GlobalStandard SKU）
./scripts/deploy.sh \
  --region koreacentral \
  --name kragent \
  --resource-group rg-agent-korea \
  --model gpt-4o-mini \
  --sku GlobalStandard \
  --template-dir foundry-samples/infrastructure/infrastructure-setup-bicep/15-private-network-standard-agent-setup
```

预期部署结果（来自演练 2 记录）：

```text
All 16 sub-deployments Succeeded (including CapabilityHost)
VNet: 192.168.0.0/24 (agent-subnet) + 192.168.1.0/24 (pe-subnet)
Private Endpoints: 4/4 Succeeded
Private DNS Zones: 6/6 Configured
```

### 4. 在 VNet 内部验证 DNS 解析与 Agent 创建

线上运行 [`scripts/verify.sh`](scripts/verify.sh) 前请注意：第 `77` 行保留了历史脱敏占位符 `--role "<resource-id>"`，请在本地副本中替换为 `Cognitive Services OpenAI Contributor`，或在 Foundry 账户作用域将该角色手动分配给跳板机的 Managed Identity。

```bash
# 部署跳板机 VM 并在 VNet 内运行端到端验证
./scripts/verify.sh \
  --resource-group rg-agent-sweden \
  --vnet-name agent-vnet \
  --account-name <your-account-name>
```

预期输出（来自演练 1 记录）：

```text
<your-resource>.cognitiveservices.azure.com -> 192.168.1.8 [PRIVATE]
<your-resource>.openai.azure.com -> 192.168.1.9 [PRIVATE]
Token: OK
Create Agent: HTTP 200
ID: asst_URPw1iZyFgpFGAcECD2ahQVM
ALL TESTS PASSED
```

### 5. 删除并 purge 资源

```bash
./scripts/cleanup.sh \
  --resource-group rg-agent-sweden \
  --account-name <your-account-name> \
  --region swedencentral
```

预期末尾输出：

```text
=== Cleanup complete ===
```

### 6. Private Endpoint 加固、自定义 RBAC 与 Azure Policy（可选）

按 [`AI-Agent-Private-Endpoint/`](AI-Agent-Private-Endpoint/) 完成关闭公网访问、绑定 Private Endpoint、部署零公网 IP 的 Windows `10` VM 与 Azure Bastion、为子网绑定 NAT Gateway，并在 Bastion 会话内验证：

```bash
az network public-ip create \
  --resource-group $RG \
  --name $PIP_NAME \
  --sku Standard \
  --allocation-method Static \
  --location $LOC

az network nat gateway create \
  --resource-group $RG \
  --name $NATGW_NAME \
  --location $LOC \
  --public-ip-addresses $PIP_NAME \
  --idle-timeout 4

az network vnet subnet update \
  --resource-group $RG \
  --vnet-name $VNET \
  --name $SUBNET \
  --nat-gateway $NATGW_NAME
```

在 Windows `10` VM 内（经 Bastion 连接）运行：

```powershell
nslookup ai.azure.com
Test-NetConnection ai.azure.com -Port 443
```

预期结果：出站访问 `ai.azure.com` 的 `443` 端口经 NAT Gateway 成功，Foundry Portal 中的 Agent 与 `gpt-4o` 均可正常响应，且从 Internet 发起的 `Test-NetConnection -Port 3389` 入站测试失败。

### 某一步停下来时

| 看到报错或现象 | 处理方法 |
|---|---|
| `ERROR: --resource-group is required` 或 `ERROR: --template-dir is required` | 为 `./scripts/deploy.sh` 同时传入 `--resource-group <rg>` 和 `--template-dir <模板 15 路径>` |
| `ERROR: --name must be lowercase, no hyphens, max 10 characters` 或 `not a valid storage account name` | 将 `--name` 缩短至不超过 `10` 个小写字母或数字，且不含连字符 |
| `WARNING: Need <cap> but only <avail> available!` 或模型部署静默失败 | 用 `az cognitiveservices usage list --location <region>` 检查配额，调低 `--capacity`，或切换模型与 SKU（如 `--model gpt-4o-mini --sku GlobalStandard`） |
| `Provided subnet must be of the proper address space. Please provide a subnet which has address space in the range of 172 or 192.` | 改用 B 类（`172.16.0.0/24`）或 C 类（`192.168.0.0/24`），或新建 `172.16.x.x` VNet 与现有 `10.x.x.x` hub 做 VNet Peering |
| 创建 `CapabilityHost` 因未注册 Provider 而失败 | 先运行 `./scripts/deploy.sh --register-providers` |
| 重新部署时报 `Invalid vnet resource ID` 或子网已被占用 | 运行 `az cognitiveservices account list-deleted -o table` 查看软删除账户，并用 `az cognitiveservices account purge --name <name> --resource-group <rg> --location <region>` 彻底清理 |
| `verify.sh` 创建 Agent 返回 `401 PermissionDenied` | 在 Foundry 账户作用域分配 `Cognitive Services OpenAI Contributor` 角色（并在本地运行前替换 `scripts/verify.sh` 第 `77` 行的 `--role "<resource-id>"` 占位符） |
| `Cannot proceed without token. Check Managed Identity setup.` | 确认跳板机已启用系统分配的 Managed Identity，并等待 RBAC 生效 |
| 使用 Managed VNET（`18-managed-virtual-network-preview`）创建 Project connection 报 `InternalServerError` | 改用 GA 状态的官方 BYO VNET 模板 `15-private-network-standard-agent-setup` |
| 轮询 `LIST Agents` 触发 HTTP `429` 且返回 `Retry-After: 59s` | 降低客户端轮询频率、把负载分散到多个 Project，并增加带 jitter 的指数退避 |

