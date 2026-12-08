# Secure-by-Default Networking and customer role for an AI Foundry Project

Author: Xinyu Wei · [中文](README-CN.md) · back to the [AI-Foundry-Agent-VNET-Deployment README](../README.md)

Step-by-step network hardening workflow

1. Create a Private Endpoint for the AI Foundry project.

    • Location: VNet `A100VM-vnet`, subnet `default`

    • Public network access for the Foundry resource is disabled.

2. Deploy a Windows 10 VM in the same subnet `A100VM-vnet/default`.

    • No public IP is assigned.

    • Its NIC is attached to an NSG that blocks **all inbound** ports (default outbound remains allowed).

3. Provision Azure Bastion.

    • Place the Bastion host in the dedicated subnet `A100VM-vnet/AzureBastionSubnet`.

    • Administrators connect to the VM through Bastion over HTTPS; RDP/SSH ports stay closed on the VM’s NSG.

4. Add a subnet-level NAT Gateway.

    • Create a Standard static public IP for SNAT.

    • Create the NAT Gateway and attach the public IP.

    • Associate the NAT Gateway with subnet `A100VM-vnet/default`.

5. Validate.

    • From the Win10 VM (via Bastion), browse to `ai.azure.com`—traffic egresses through the NAT Gateway.

    • External hosts cannot initiate inbound connections to either the VM or the AI Foundry project.

**Result:** end-to-end private connectivity to the Foundry project, zero  public exposure for the VM, and controlled outbound Internet access via  NAT Gateway.

------

## Running on Azure

This project demonstrates private network connectivity for **Azure AI Foundry** using VNet integration and Private Endpoints.

| Item | Details |
|---|---|
| **Azure Services** | [Azure AI Foundry](https://learn.microsoft.com/en-us/azure/ai-studio/), Azure VNet, Private Endpoint, Azure Bastion |
| **Network** | Fully private — no public exposure; inbound via Bastion, outbound via NAT Gateway |
| **Region** | Australia East (example deployment) |

------

## Architecture Overview

```text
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

## AI foundry configuration

Disable all public network access:

<img src="images/2.png" width="900" alt="Disable all public network access">

Create AI foundry private endpoint and attach a subnet:

<img src="images/7.png" width="900" alt="Create AI foundry private endpoint and attach a subnet">

AI Agent and AOAI model could not be access by my laptop:

<img src="images/3.png" width="900" alt="AI Agent and AOAI model could not be access by my laptop">

<img src="images/4.png" width="900" alt="Figure: AI foundry configuration">



## Create a VM in same subnet with AI Foundry

<img src="images/5.png" width="900" alt="Figure: Create a VM in same subnet with AI Foundry">

Do not allocate public IP for the VM:

<img src="images/6.png" width="900" alt="Do not allocate public IP for the VM">



## Create a baston in different subnet but same vNet with AI Foundry

<img src="images/14.png" width="900" alt="Figure: Create a baston in different subnet but same vNet with AI Foundry">

Check vNet cofiguration:

<img src="images/8.png" width="751" alt="Check vNet cofiguration">

## Create NAT Gateway on subnet

```bash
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

Open egress 80/443 ports on NSG of VM:

<img src="images/13.png" width="900" alt="Open egress 80/443 ports on NSG of VM">

## Validation

Connect VM via Baston:

<img src="images/9.png" width="900" alt="Connect VM via Baston">

<img src="images/10.png" width="900" alt="Figure: Validation">

Inside the Win10 VM (via Bastion session):

```text
nslookup ai.azure.com

# Should succeed – outbound 443 through NAT GW
Test-NetConnection ai.azure.com -Port 443
```

• Curl/Invoke-WebRequest to public sites succeeds.
 • Inbound `Test-NetConnection -Port 3389` from the Internet fails, proving the VM is not exposed

Agent could be accessed within VM:

<img src="images/11.png" width="900" alt="Agent could be accessed within VM">



AODI Model could be accessed within VM:

<img src="images/12.png" width="900" alt="AODI Model could be accessed within VM">



## Summary

A single Virtual Network hosts everything: an AI Foundry project, a jump-host (Azure Bastion) and a workload VM.
 By combining three native services:

1. **Private Endpoint** for Foundry (ingress locked to VNet),
2. **Azure Bastion** for admin access (RDP/SSH over HTTPS only)
3. **Subnet-level NAT Gateway** for outbound-only Internet

we achieve “secure-by-default” networking:

• The Foundry project is visible only on the VNet’s RFC-1918 address; no public DNS/IP exists.
 • The Windows 10 VM has **zero** public IPs yet can browse external sites (ai.azure.com) through the NAT Gateway.
 • NSG keeps every inbound port closed; attackers on the Internet have no path to either resource.



## Define customer role of AI foundry

<img src="images/19.png" width="855" alt="Figure: Define customer role of AI foundry">

This part shows you how to automate RBAC setup for Azure AI Foundry:

1. upload or update a custom role “AI Developer without Compute”;
2. assign that role to a chosen user, group, or service principal;
3. (optionally) create a new Entra ID user with a temporary password and require MFA;
4. verify the assignment.
   After running it, the principal can explore and invoke existing AI resources but cannot deploy online endpoints or create managed compute, giving you fine-grained control over development privileges while keeping infrastructure changes restricted.

```text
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

**Run steps:**

Set env：

```text
#——— 用户可自定义的 5 个变量 ———#
SUBSCRIPTION_ID="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
ROLE_FILE="./role.json"                               # 若文件名不同请修改
ROLE_NAME="AI Developer without Compute"
USER_UPN="user@example.onmicrosoft.com"      # 目标用户或组/应用
TENANT_ID="9812**"      # 可省略；多租户时指定
```

Login azure:

```bash
#——— 登陆租户并切换订阅 ———#
az login --tenant $TENANT_ID            # 已登录可跳过
az account set --subscription $SUBSCRIPTION_ID
```

Define new role:

```bash
#——— 创建或更新自定义角色 ———#
az role definition create  --role-definition $ROLE_FILE \
  || az role definition update --role-definition $ROLE_FILE
  
```

Get  ObjectId and assign role to  ObjectId:

```bash
#——— 获取主体对象 ID（用户 / 组 / 服务主体） ———#
ObjectId=$(az ad user show --id $USER_UPN --query id -o tsv)
echo "ObjectId = $ObjectId"
#——— 分配角色 ———#
az role assignment create \
  --assignee $ObjectId \
  --role "$ROLE_NAME" \
  --scope /subscriptions/$SUBSCRIPTION_ID
```

After login with AI foundry with user@example.onmicrosoft.com, user could only using existing models, rather than create models:

Could not create new deployment:

<img src="images/15.png" width="900" alt="Could not create new deployment"> 

<img src="images/16.png" width="900" alt="Figure: Define customer role of AI foundry"> 

Could use existing model:

<img src="images/18.png" width="900" alt="Could use existing model">

**Refer to：**

***https://learn.microsoft.com/en-us/azure/ai-foundry/how-to/configure-private-link?tabs=azure-portal&pivots=fdp-project***



## Control AI model deployment

We know that there are a large number of models in the AI Foundry Model Catalog. Sometimes, enterprise IT administrators need to control which models can be deployed. This can be achieved by creating an Azure Policy to define a whitelist of allowed models. Any model that is not on this whitelist will be blocked from deployment.

First, you need to create a custom policy：

<img src="images/20.png" width="900" alt="First, you need to create a custom policy">

```json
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

Assign it to a target scope. Assigning it at the subscription level provides the broadest coverage. 

<img src="images/21.png" width="900" alt="Assign it to a target scope. Assigning it at the subscription level provides the broadest coverage.">

Next, configure the list of allowed models. 

<img src="images/22.png" width="900" alt="Next, configure the list of allowed models.">

```json
["gpt-4.1,2025-04-14", "gpt-4.1-mini,2025-04-14"]
```

Finally, validate the results to ensure that the configured policy is working as intended.

Model which is not on the white list could not be deployed:

<img src="images/23.png" width="900" alt="Model which is not on the white list could not be deployed">

Model which is on the white list could be deployed:

<img src="images/24.png" width="728" alt="Model which is on the white list could be deployed">
