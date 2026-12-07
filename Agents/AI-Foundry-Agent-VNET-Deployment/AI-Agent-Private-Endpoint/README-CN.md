# AI Foundry 项目的默认安全网络与自定义角色

[![Area: Agents](https://img.shields.io/badge/Area-Agents-0078D4)](../../README.md) ![Type: Article](https://img.shields.io/badge/Type-Article-6E7781) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

网络加固的分步流程

1. 为 AI Foundry 项目创建 Private Endpoint。

    • 位置：VNet `A100VM-vnet`，子网 `default`

    • Foundry 资源已禁用公网访问。

2. 在同一子网 `A100VM-vnet/default` 中部署一台 Windows 10 VM。

    • 不分配公网 IP。

    • VM 的 NIC 关联一个阻止**所有入站**端口的 NSG（默认出站仍然放行）。

3. 部署 Azure Bastion。

    • 把 Bastion 主机放在专用子网 `A100VM-vnet/AzureBastionSubnet` 中。

    • 管理员通过 Bastion 以 HTTPS 方式连接 VM；VM 的 NSG 上 RDP/SSH 端口保持关闭。

4. 添加子网级 NAT Gateway。

    • 创建一个 Standard 静态公网 IP，用于 SNAT。

    • 创建 NAT Gateway，并关联这个公网 IP。

    • 把 NAT Gateway 关联到子网 `A100VM-vnet/default`。

5. 验证。

    • 在 Win10 VM 上（通过 Bastion 连接）访问 `ai.azure.com`，流量经 NAT Gateway 出站。

    • 外部主机无法向 VM 或 AI Foundry 项目发起入站连接。

**结果**：访问 Foundry 项目全程走私有连接；VM 零公网暴露；VM 通过 NAT Gateway 受控地访问 Internet。

------

## 在 Azure 上运行

本项目演示如何用 VNet 集成和 Private Endpoint 为 **Azure AI Foundry** 实现私有网络连接。

| 项 | 详情 |
|---|---|
| **Azure 服务** | [Azure AI Foundry](https://learn.microsoft.com/en-us/azure/ai-studio/)、Azure VNet、Private Endpoint、Azure Bastion |
| **网络** | 全私有，没有任何公网暴露；入站走 Bastion，出站走 NAT Gateway |
| **区域** | Australia East（示例部署） |

------

## 架构概览

```
+--------------------------------------------------------------+
|  VNet: A100VM-vnet  (region: australiaeast)                  |
|                                                              |
|  Subnet: AzureBastionSubnet                                  |
|  • Azure Bastion host  <─ Use to connect following VM        |
|                                                              |
|  Subnet: default                                             |
|  • AI Foundry Private Endpoint  ──► Foundry project (PaaS)   |
|  • Win10 VM  (no public IP)   ──► outbound via NAT Gateway   |
|                                                              |
|+--------------------------------------------------------------+

• AI Foundry Agent: reachable only through Private Link  
• Win10 VM: outbound-only through NAT Gateway  
```

## AI Foundry 配置

关闭所有公网访问：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/2.png)

创建 AI Foundry 的 Private Endpoint，并关联一个子网：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/7.png)

从我的笔记本电脑无法访问 AI Agent 和 AOAI 模型：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/3.png)

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/4.png)



## 在 AI Foundry 所在的子网中创建 VM

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/5.png)

不要给 VM 分配公网 IP：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/6.png)



## 在 AI Foundry 所在 vNet 的另一个子网中创建 Bastion

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/14.png)

检查 vNet 配置：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/8.png)

## 在子网上创建 NAT Gateway

```
############################################################
# 0.  EDIT THESE FOUR VARIABLES FIRST
############################################################
RG="A100VM_group"              # resource group that hosts the VNet
VNET="A100VM-vnet"             # VNet name
SUBNET="default"               # subnet that needs outbound Internet
LOC="australiaeast"            # Azure region

# You may also change these resource names if you like
NATGW_NAME="natgw-pe"
PIP_NAME="natgw-ip"

############################################################
# 1. Create a static Standard Public IP (used only for SNAT)
############################################################
az network public-ip create \
  --resource-group $RG \
  --name $PIP_NAME \
  --sku Standard \
  --allocation-method Static \
  --location $LOC

############################################################
# 2. Create the NAT Gateway and attach the Public IP
############################################################
az network nat gateway create \
  --resource-group $RG \
  --name $NATGW_NAME \
  --location $LOC \
  --public-ip-addresses $PIP_NAME \
  --idle-timeout 4          # minutes; optional

############################################################
# 3. Bind the NAT Gateway to the target subnet
############################################################
az network vnet subnet update \
  --resource-group $RG \
  --vnet-name $VNET \
  --name $SUBNET \
  --nat-gateway $NATGW_NAME

```

在 VM 的 NSG 上放开出站 80/443 端口：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/13.png)

## 验证

通过 Bastion 连接 VM：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/9.png)

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/10.png)

在 Win10 VM 内（通过 Bastion 会话）：

```
nslookup ai.azure.com

# Should succeed – outbound 443 through NAT GW
Test-NetConnection ai.azure.com -Port 443
```

• 用 Curl/Invoke-WebRequest 访问公网站点成功。
 • 从 Internet 对 VM 执行入站的 `Test-NetConnection -Port 3389` 会失败，证明 VM 没有暴露在公网上。

在 VM 内可以访问 Agent：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/11.png)



在 VM 内可以访问 AOAI 模型：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/12.png)



## 总结

所有资源都放在同一个 Virtual Network 中：一个 AI Foundry 项目、一台跳板机（Azure Bastion）和一台工作负载 VM。
 我们组合了三个原生服务：

1. Foundry 的 **Private Endpoint**（入站只限 VNet 内），
2. **Azure Bastion**，用于管理员访问（RDP/SSH 只走 HTTPS）
3. **子网级 NAT Gateway**，只用于出站访问 Internet

从而实现了“默认安全”（secure-by-default）的网络：

• Foundry 项目只在 VNet 的 RFC-1918 地址上可见，没有公网 DNS/IP。
 • Windows 10 VM 的公网 IP 数为**零**，但可以通过 NAT Gateway 访问外部站点（ai.azure.com）。
 • NSG 关闭所有入站端口；Internet 上的攻击者没有任何路径能到达这两个资源。



## 为 AI Foundry 定义自定义角色

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/19.png)

本节介绍如何为 Azure AI Foundry 自动完成 RBAC 配置：

1. 上传或更新自定义角色“AI Developer without Compute”；
2. 把这个角色分配给指定的用户、组或服务主体；
3. （可选）新建一个 Entra ID 用户，设置临时密码，并要求 MFA；
4. 验证角色分配。
   运行之后，该主体可以浏览和调用现有的 AI 资源，但不能部署 online endpoint，也不能创建 managed compute。这样既能细粒度地控制开发权限，又能限制基础设施变更。

```
(base) root@linuxworkvm:~# cat role.json
{
  "Name": "AI Developer without Compute",
  "IsCustom": true,
  "Description": "Can perform all actions within an Azure AI resource besides managing the resource itself and deploying models",
  "Actions": [
    "Microsoft.MachineLearningServices/workspaces/*/read",
    "Microsoft.MachineLearningServices/workspaces/*/action",
    "Microsoft.MachineLearningServices/workspaces/*/delete",
    "Microsoft.MachineLearningServices/workspaces/*/write",
    "Microsoft.MachineLearningServices/locations/*/read",
    "Microsoft.Authorization/*/read"
  ],
  "NotActions": [
    "Microsoft.MachineLearningServices/workspaces/delete",
    "Microsoft.MachineLearningServices/workspaces/write",
    "Microsoft.MachineLearningServices/workspaces/listKeys/action",
    "Microsoft.MachineLearningServices/workspaces/hubs/write",
    "Microsoft.MachineLearningServices/workspaces/hubs/delete",
    "Microsoft.MachineLearningServices/workspaces/featurestores/write",
    "Microsoft.MachineLearningServices/workspaces/featurestores/delete",
    "Microsoft.MachineLearningServices/workspaces/onlineEndpoints/*/write",
    "Microsoft.MachineLearningServices/workspaces/onlineEndpoints/*/delete",
    "Microsoft.MachineLearningServices/workspaces/onlineEndpoints/deployments/*/write",
    "Microsoft.MachineLearningServices/workspaces/onlineEndpoints/deployments/*/delete",
    "Microsoft.MachineLearningServices/workspaces/computes/*/write",
    "Microsoft.MachineLearningServices/workspaces/computes/*/delete",
    "Microsoft.Resources/deployments/*"
  ],
  "DataActions": [
    "Microsoft.CognitiveServices/accounts/OpenAI/*",
    "Microsoft.CognitiveServices/accounts/SpeechServices/*",
    "Microsoft.CognitiveServices/accounts/ContentSafety/*"
  ],
  "NotDataActions": [],
  "AssignableScopes": [
    "/subscriptions/08f95cf**"
  ]
}
```

**运行步骤：**

设置环境变量：

```
#——— 用户可自定义的 5 个变量 ———#
SUBSCRIPTION_ID="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
ROLE_FILE="./role.json"                               # 若文件名不同请修改
ROLE_NAME="AI Developer without Compute"
USER_UPN="user@example.onmicrosoft.com"      # 目标用户或组/应用
TENANT_ID="9812**"      # 可省略；多租户时指定
```

登录 Azure：

```
#——— 登陆租户并切换订阅 ———#
az login --tenant $TENANT_ID            # 已登录可跳过
az account set --subscription $SUBSCRIPTION_ID
```

定义新角色：

```
#——— 创建或更新自定义角色 ———#
az role definition create  --role-definition $ROLE_FILE \
  || az role definition update --role-definition $ROLE_FILE
  
```

获取 ObjectId，并把角色分配给这个 ObjectId：

```
#——— 获取主体对象 ID（用户 / 组 / 服务主体） ———#
ObjectId=$(az ad user show --id $USER_UPN --query id -o tsv)
echo "ObjectId = $ObjectId"
#——— 分配角色 ———#
az role assignment create \
  --assignee $ObjectId \
  --role "$ROLE_NAME" \
  --scope /subscriptions/$SUBSCRIPTION_ID
```

用 user@example.onmicrosoft.com 登录 AI Foundry 后，该用户只能使用现有模型，不能创建模型：

无法创建新的部署：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/15.png)

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/16.png)

可以使用现有模型：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/18.png)

**参考：**

***https://learn.microsoft.com/en-us/azure/ai-foundry/how-to/configure-private-link?tabs=azure-portal&pivots=fdp-project***



## 控制 AI 模型的部署

我们知道，AI Foundry 的 Model Catalog 里有大量模型。有时企业 IT 管理员需要控制哪些模型可以部署。做法是创建一个 Azure Policy，定义允许部署的模型白名单。不在白名单上的模型一律无法部署。

首先，需要创建一个自定义策略：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/20.png)

```
{
  "parameters": {
    "allowedModels": {
      "type": "Array",
      "metadata": {
        "displayName": "Allowed AI models",
        "description": "The list of allowed models to be deployed."
      }
    }
  },
  "policyRule": {
    "if": {
      "allOf": [
        {
          "field": "type",
          "equals": "Microsoft.CognitiveServices/accounts/deployments"
        },
        {
          "not": {
            "field": "Microsoft.CognitiveServices/accounts/deployments/model.name",
            "in": "[parameters('allowedModels')]"
          }
        }
      ]
    },
    "then": {
      "effect": "deny"
    }
  }
}
```

把它分配到目标作用域。分配在订阅级别时，覆盖范围最广。

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/21.png)

然后，配置允许部署的模型列表。

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/22.png)

```
["gpt-4.1,2025-04-14", "gpt-4.1-mini,2025-04-14"]
```

最后验证结果，确认配置的策略按预期生效。

不在白名单上的模型无法部署：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/23.png)

在白名单上的模型可以部署：

![图片](https://github.com/xinyuwei-david/david-share/blob/master/Agents/AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/images/24.png)
