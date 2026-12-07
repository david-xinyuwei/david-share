# Azure AI Foundry 模型部署指南

[English](model-deployment-guide.md) · 返回 [中文 README](../README-CN.md)（[English](../readme.md)）

## 概述

本指南提供在 Azure AI Foundry 中部署 MedImageParse 模型（2D 和 3D）的分步说明，包括关键前置条件与常见问题。

> **重要**：本指南基于实际部署经验整理，开始前请完整阅读全部前置条件。

## 前提条件

### 1. Azure 订阅要求

**关键**：必须满足：
- **付费 Azure 订阅**且绑定有效付款方式
- 免费或试用 Azure 订阅**无法使用**

如果没有付费订阅：
1. 打开 [Azure Portal](https://portal.azure.com)
2. 进入 **Subscriptions**
3. 点击 **Add** → 选择 **Pay-As-You-Go**
4. 完成付款方式绑定

### 2. 基于 Hub 的项目要求

**关键**：必须创建**基于 Hub 的项目**（不能是独立项目）。

#### 为什么需要基于 Hub？
- 从 AI Foundry 模型目录部署模型所必需
- 提供共享资源与治理能力
- 支持跨项目共享资源

#### 如何创建基于 Hub 的项目

**方式 1：Azure Portal**
1. 打开 [Azure AI Foundry](https://ai.azure.com)
2. 点击 **+ New project**
3. 选择 **Create a new hub**（如果没有现成 Hub，不要选择 "Use existing hub"）
4. 填写信息：
   - **Hub name**：`medimage-hub`
   - **Resource group**：新建或选择现有资源组
   - **Region**：`Sweden Central`（或你需要的区域）
5. 点击 **Create**

**方式 2：Azure CLI**
```bash
# Create resource group
az group create --name rg-medimage-hub --location swedencentral

# Create AI Hub
az ml workspace create \
  --kind hub \
  --name medimage-hub \
  --resource-group rg-medimage-hub \
  --location swedencentral

# Create project under hub
az ml workspace create \
  --kind project \
  --hub-id /subscriptions/<sub-id>/resourceGroups/rg-medimage-hub/providers/Microsoft.MachineLearningServices/workspaces/medimage-hub \
  --name medimage-project \
  --resource-group rg-medimage-hub
```

### 3. Azure 基于角色的访问控制（RBAC）

**关键**：你的用户账号必须拥有 **Azure AI Developer** 角色。

#### 所需角色
- **角色**：`Azure AI Developer`
- **作用域**：包含 Hub/项目的资源组

#### 检查权限

```bash
# List your role assignments
az role assignment list --assignee <your-email> --output table

# Look for "Azure AI Developer" role in the output
```

#### 授予 Azure AI Developer 角色

**方式 1：Azure Portal**
1. 打开 **Resource Groups** → 选择目标资源组
2. 点击 **Access control (IAM)**
3. 点击 **+ Add** → **Add role assignment**
4. 搜索 **Azure AI Developer**
5. 点击 **Next** → 选择你的用户账号
6. 点击 **Review + assign**

**方式 2：Azure CLI**
```bash
# Get your user object ID
USER_OBJECT_ID=$(az ad signed-in-user show --query id -o tsv)

# Assign Azure AI Developer role
az role assignment create \
  --role "Azure AI Developer" \
  --assignee-object-id $USER_OBJECT_ID \
  --scope /subscriptions/<subscription-id>/resourceGroups/<resource-group-name>
```

### 4. 存储账户公网访问

**关键**：与 Hub 关联的存储账户**必须**启用公网访问。

#### 为什么需要公网访问？
- 模型部署阶段需要下载模型文件
- 端点编排阶段需要读取构建产物
- 如果存储账户仅允许私有访问，部署会静默失败

#### 启用公网访问

**方式 1：Azure Portal**
1. 打开你的资源组
2. 找到对应的 Storage Account（通常命名为 `st<randomstring>`）
3. 进入 **Settings** → **Configuration**
4. 在 **Allow Blob public access** 下选择 **Enabled**
5. 点击 **Save**
6. 进入 **Security + networking** → **Networking**
7. 在 **Firewalls and virtual networks** 下选择 **Enabled from all networks**
8. 点击 **Save**

**方式 2：Azure CLI**
```bash
# Find storage account name
STORAGE_ACCOUNT=$(az storage account list \
  --resource-group <resource-group-name> \
  --query "[0].name" -o tsv)

# Enable public blob access
az storage account update \
  --name $STORAGE_ACCOUNT \
  --resource-group <resource-group-name> \
  --allow-blob-public-access true

# Enable public network access
az storage account update \
  --name $STORAGE_ACCOUNT \
  --resource-group <resource-group-name> \
  --public-network-access Enabled

# Update network rules to allow all
az storage account network-rule add \
  --account-name $STORAGE_ACCOUNT \
  --resource-group <resource-group-name> \
  --action Allow
```

## 部署步骤

### 步骤 1：打开 AI Foundry 门户

1. 访问 [Azure AI Foundry](https://ai.azure.com)
2. 登录你的 Azure 账号
3. 选择基于 Hub 的项目

### 步骤 2：部署 MedImageParse 2D 模型

1. 在左侧菜单点击 **Model catalog**
2. 搜索 **"MedImageParse"**
3. 选择 **MedImageParse**（2D 版本）
4. 点击 **Deploy**
5. 配置部署参数：
   - **Deployment name**：`medimageparse-2d`
   - **Virtual machine**：Standard_DS3_v2（或更高规格）
   - **Instance count**：1
   - **Endpoint type**：Real-time
6. 点击 **Deploy**
7. 等待 5-10 分钟完成部署

### 步骤 3：部署 MedImageParse 3D 模型

1. 返回 **Model catalog**
2. 搜索 **"MedImageParse 3D"**
3. 选择 **MedImageParse 3D**（NIfTI 版本）
4. 点击 **Deploy**
5. 配置部署参数：
   - **Deployment name**：`medimageparse-3d`
   - **Virtual machine**：Standard_DS3_v2（或更高规格）
   - **Instance count**：1
   - **Endpoint type**：Real-time
6. 点击 **Deploy**
7. 等待 5-10 分钟完成部署

### 步骤 4：获取端点信息

1. 在左侧菜单进入 **Endpoints**
2. 点击 **medimageparse-2d**
3. 复制：
   - **REST endpoint URL**（例如 `https://xxx.swedencentral.inference.ml.azure.com/score`）
   - **Primary key**（点击 "Show key"）
4. 对 **medimageparse-3d** 重复以上步骤

### 步骤 5：测试端点

```bash
# Test 2D endpoint
curl -X POST <2d-endpoint-url> \
  -H "Authorization: Bearer <2d-api-key>" \
  -H "Content-Type: application/json" \
  -d '{"test": "connection"}'

# Test 3D endpoint
curl -X POST <3d-endpoint-url> \
  -H "Authorization: Bearer <3d-api-key>" \
  -H "Content-Type: application/json" \
  -d '{"test": "connection"}'
```

预期返回 HTTP 200 或参数校验错误（而不是连接被拒绝）。

## 常见问题与解决方案

### 问题 1："Deployment Failed" 且无明确报错

**现象**：
- 部署状态显示 "Failed"
- 无详细报错信息
- 日志显示 "Unable to download model"

**根因**：存储账户未开启公网访问

**解决方法**：
1. 在存储账户上开启公网访问（见[4. 存储账户公网访问](#4-存储账户公网访问)）
2. 删除失败的部署
3. 重新部署

### 问题 2："Insufficient Permissions"

**现象**：
- 看不到 "Deploy" 按钮
- 尝试部署时提示 "Access Denied"

**根因**：缺少 Azure AI Developer 角色

**解决方法**：
1. 授予 Azure AI Developer 角色（见[3. Azure 基于角色的访问控制（RBAC）](#3-azure-基于角色的访问控制rbac)）
2. 退出并重新登录
3. 等待 5 分钟让权限生效

### 问题 3："Subscription Not Supported"

**现象**：
- 提示 "Your subscription type is not supported for this operation"
- 无法继续部署

**根因**：使用了免费或试用订阅

**解决方法**：
1. 升级为付费订阅
2. 确认付款方式有效
3. 在 Azure Portal 检查订阅状态

### 问题 4："Hub Not Found" 或 "Project Not Found"

**现象**：
- 在 AI Foundry 门户中找不到项目
- 提示 "No hubs available"

**根因**：创建了独立项目而不是基于 Hub 的项目

**解决方法**：
1. 新建基于 Hub 的项目（见[2. 基于 Hub 的项目要求](#2-基于-hub-的项目要求)）
2. 不支持将独立项目转换为基于 Hub 的项目

### 问题 5：端点返回 401 Unauthorized

**现象**：
- API 调用返回 401 状态码
- 报错 "Invalid authentication"

**根因**：API Key 或 Endpoint URL 不正确

**解决方法**：
1. 核对 Endpoint URL 与门户显示完全一致
2. 重新复制 API Key（注意去掉多余空格）
3. 检查密钥是否已过期或重新生成
4. 优先使用 "Primary key"

### 问题 6：部署长期停留在 "Creating" 状态

**现象**：
- 部署停留在 "Creating" 超过 20 分钟
- 无进度更新

**根因**：资源配额不足或后端异常

**解决方法**：
1. 检查配额：Azure Portal → Subscriptions → Usage + quotas
2. 如有需要，申请提高配额
3. 取消当前部署并重试
4. 尝试其他 VM 规格
5. 尝试其他区域

## 配置参考

### 推荐 VM 规格

| 模型 | 最低配置 | 推荐配置 | 高性能配置 |
|-------|---------|-------------|------------------|
| 2D | Standard_DS2_v2 | Standard_DS3_v2 | Standard_DS4_v2 |
| 3D | Standard_DS3_v2 | Standard_DS4_v2 | Standard_DS5_v2 |

### 费用估算

按量付费估算（Pay-As-You-Go，Sweden Central）：

| VM 规格 | vCPU | 内存 | 小时单价 | 月估（730 小时） |
|---------|------|-----|-------------|---------------------|
| Standard_DS2_v2 | 2 | 7 GB | $0.14 | ~$102 |
| Standard_DS3_v2 | 4 | 14 GB | $0.27 | ~$197 |
| Standard_DS4_v2 | 8 | 28 GB | $0.54 | ~$394 |

*价格为估算值，实际费用因区域与订阅类型而异。*

### 扩展建议

**开发/测试**：
- VM：Standard_DS2_v2
- 实例数：1
- 自动扩展：关闭

**生产**：
- VM：Standard_DS3_v2 或更高
- 实例数：2-5
- 自动扩展：开启（按 CPU/请求数）

## 安全实践

### 1. 定期轮换 API Key

```bash
# Regenerate primary key
az ml online-endpoint regenerate-keys \
  --name medimageparse-2d \
  --resource-group <rg-name> \
  --workspace-name <workspace-name> \
  --key primary
```

### 2. 使用 Key Vault 保存密钥

**不要**在代码中硬编码 API Key：

```python
# ❌ BAD - Hardcoded
api_key = "abc123..."

# ✅ GOOD - From Key Vault
from azure.keyvault.secrets import SecretClient
from azure.identity import DefaultAzureCredential

client = SecretClient(vault_url="https://your-kv.vault.azure.net/", credential=DefaultAzureCredential())
api_key = client.get_secret("medimageparse-2d-key").value
```

### 3. 限制网络访问（生产环境）

部署完成后收紧存储账户访问：
1. 进入 Storage Account → Networking
2. 选择 **Enabled from selected virtual networks and IP addresses**
3. 添加应用的出站 IP
4. 保留允许受信任的 Azure 服务访问

### 4. 启用 Managed Identity（进阶）

用 Managed Identity 替代 API Key：
1. 为应用启用托管标识
2. 授予该标识访问 ML 端点的权限
3. 在代码中使用 `DefaultAzureCredential`

## 附加资源

### 官方文档
- [Deploy MedImageParse - Microsoft Learn](https://learn.microsoft.com/en-us/azure/ai-foundry/how-to/healthcare-ai/deploy-medimageparse?tabs=medimageparse)
- [Azure AI Foundry Documentation](https://learn.microsoft.com/en-us/azure/ai-studio/)
- [Azure RBAC Documentation](https://learn.microsoft.com/en-us/azure/role-based-access-control/)

### 支持渠道
- **Azure Support**：在 Azure Portal 提交支持工单
- **Community**：[Microsoft Q&A - Azure AI](https://learn.microsoft.com/en-us/answers/tags/133/azure-ai-studio)
- **GitHub Issues**：[MedImageParse Repository Issues](https://github.com/your-org/MedImageParse/issues)

### 排障核对清单

提交支持工单前，先逐项核对：
- [ ] 使用付费 Azure 订阅（非免费/试用）
- [ ] 已创建基于 Hub 的项目
- [ ] 已分配 Azure AI Developer 角色
- [ ] 已开启存储账户公网访问
- [ ] 部署至少等待 15 分钟
- [ ] 已在 Azure Portal 查看部署日志
- [ ] 已用正确的 Endpoint URL 和密钥测试
- [ ] API Key 无拼写错误或多余空格

## 培训与认证

如果刚接触 Azure AI Foundry：
1. [Microsoft Learn - Azure AI Fundamentals](https://learn.microsoft.com/en-us/training/paths/get-started-with-artificial-intelligence-on-azure/)
2. [Azure AI Engineer Associate Certification](https://learn.microsoft.com/en-us/certifications/azure-ai-engineer/)

---

## 获取帮助

如果遇到本指南未覆盖的问题：

1. **复核前提条件**：重新逐项检查前置要求
2. **查阅常见问题**：多数报错见上文排障条目
3. **提交 GitHub Issue**：附上完整日志与截图
4. **联系支持**：Azure 平台问题联系 Azure Support

---

**文档作者**：Xinyuwei（基于实际部署经验整理）
**最后更新**：2025 年 10 月
**版本**：1.0.0

**致谢**：感谢在早期部署排障过程中协助定位基于 Hub 的项目、RBAC 角色与存储账户配置问题的社区成员。
