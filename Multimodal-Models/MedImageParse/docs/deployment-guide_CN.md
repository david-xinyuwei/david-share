# 应用部署指南

[English](deployment-guide.md) · 返回 [中文 README](../README-CN.md)（[English](../readme.md)）

## 前提条件

### 所需工具

1. **Azure Developer CLI (azd)**
   ```bash
   # Windows (PowerShell)
   powershell -ex AllSigned -c "Invoke-RestMethod 'https://aka.ms/install-azd.ps1' | Invoke-Expression"
   
   # Verify installation
   azd version
   ```

2. **Azure CLI**（可选，用于手动操作）
   ```bash
   # Windows
   winget install Microsoft.AzureCLI
   
   # Verify installation
   az version
   ```

3. **Python 3.9+**
   ```bash
   python --version
   ```

4. **Git**
   ```bash
   git --version
   ```

### Azure 要求

- 有效的 Azure 订阅
- 创建资源的权限
- 访问 Azure AI Model Catalog 的权限（用于 MedImageParse 模型）

## 首次部署

### 步骤 1：克隆仓库

```bash
git clone https://github.com/your-org/MedImageParse.git
cd MedImageParse
```

### 步骤 2：登录 Azure

```bash
azd auth login
```

执行后会打开浏览器完成身份验证。

### 步骤 3：初始化环境

```bash
azd init
```

系统会提示输入以下参数：
- **Environment Name**：选择唯一名称（例如 `medimage-prod`）
- **Azure Location**：选择区域（例如 `swedencentral`、`eastus`）

### 步骤 4：设置必需参数

需要提供 MedImageParse 模型端点和密钥：

```bash
azd env set AZURE_OPENAI_ENDPOINT_2D "https://your-2d-endpoint.ml.azure.com/score"
azd env set AZURE_OPENAI_KEY_2D "your-2d-api-key"
azd env set AZURE_OPENAI_ENDPOINT_3D "https://your-3d-endpoint.ml.azure.com/score"
azd env set AZURE_OPENAI_KEY_3D "your-3d-api-key"
```

### 步骤 5：部署基础设施和应用

```bash
azd up
```

这一条命令会完成：
1. 编排所有 Azure 资源（Resource Group、App Service、Key Vault、Application Insights）
2. 配置安全设置（Managed Identity、RBAC）
3. 将密钥存入 Key Vault
4. 部署应用
5. 启用身份验证

**预计耗时**：5-10 分钟

### 步骤 6：验证部署

```bash
azd show
```

输出会显示：
- 应用 URL
- 资源名称
- 部署状态

在浏览器中打开应用 URL，应跳转至 Microsoft 账号登录页。

## 后续部署

### 仅部署应用代码变更

```bash
azd deploy
```

仅更新应用代码，不重新编排基础设施。

### 部署基础设施变更

```bash
azd provision
```

按 Bicep 模板的变更更新基础设施。

### 完整重新部署

```bash
azd up
```

## 环境管理

### 列出环境

```bash
azd env list
```

### 切换环境

```bash
azd env select <environment-name>
```

### 查看环境变量

```bash
azd env get-values
```

### 更新环境变量

```bash
azd env set VARIABLE_NAME "new-value"
```

## 手动 Azure Portal 配置

### 启用 Entra ID 身份验证（如未自动配置）

1. 打开 Azure Portal → 你的 App Service
2. 进入 **Settings > Authentication**
3. 点击 **Add identity provider**
4. 选择 **Microsoft**
5. 选择 **Create new app registration**
6. 将 **Supported account types** 设为你的组织
7. 点击 **Add**

### 配置自定义域名（可选）

1. 打开 App Service → **Custom domains**
2. 点击 **Add custom domain**
3. 输入域名
4. 按指引完成 DNS 验证
5. 添加 SSL 证书

### 纵向与横向扩展

#### 纵向扩展（Scale Up）

1. 打开 App Service → **Scale up (App Service plan)**
2. 选择目标层（B1、S1、P1V2 等）
3. 点击 **Apply**

#### 横向扩展（Scale Out）

1. 打开 App Service → **Scale out (App Service plan)**
2. 配置自动扩展规则：
   - CPU 阈值：70%
   - 实例数量：1-10
3. 保存配置

## 监控配置

### 查看 Application Insights

1. 打开 Application Insights 资源
2. 进入 **Application map** 查看服务拓扑
3. 检查 **Live metrics** 查看实时指标
4. 使用 **Logs** 执行 KQL 查询

### 创建告警

1. 打开 Application Insights → **Alerts**
2. 点击 **New alert rule**
3. 选择信号（例如 Failed requests）
4. 设置阈值（例如 5 分钟内 > 10）
5. 添加操作组（邮件、短信、Webhook）
6. 命名并创建告警

### 示例告警规则

**高错误率**
- 信号：`Failed requests`
- 阈值：5 分钟内 > 5%
- 动作：发送邮件通知团队

**响应过慢**
- 信号：`Server response time`
- 阈值：P95 > 10 秒
- 动作：发送邮件通知团队

**高 CPU 使用率**
- 信号：`CPU Percentage`
- 阈值：持续 10 分钟 > 80%
- 动作：自动扩展 + 邮件通知

## 故障排查

### 部署失败

**错误**："Resource group already exists"
```bash
# Solution: Choose different environment name or delete existing
azd down --purge
azd up
```

**错误**："Key Vault name already taken"
```bash
# Solution: Key Vault name must be globally unique
# Edit infra/main.bicep and change naming pattern
```

**错误**："Insufficient permissions"
```bash
# Solution: Ensure you have Contributor role on subscription
az role assignment create --assignee <your-email> --role Contributor --scope /subscriptions/<subscription-id>
```

### 应用未启动

**查看 App Service 日志**
```bash
az webapp log tail --name <app-service-name> --resource-group <resource-group>
```

**常见问题**：
- 缺少依赖：检查 `requirements.txt`
- 启动命令不对：检查 `app-service.bicep` 中的 `appCommandLine`
- 缺少环境变量：检查 Key Vault 与应用设置

### Key Vault 访问被拒

**错误**："The user, group or application does not have secrets list permission"

```bash
# Grant yourself Key Vault Secrets Officer role
az role assignment create \
  --role "Key Vault Secrets Officer" \
  --assignee <your-email> \
  --scope /subscriptions/<sub-id>/resourceGroups/<rg>/providers/Microsoft.KeyVault/vaults/<kv-name>
```

### 模型端点超时

**检查端点健康状态**：
```bash
curl -X POST <endpoint-url> \
  -H "Authorization: Bearer <api-key>" \
  -H "Content-Type: application/json" \
  -d '{"test": "data"}'
```

**解决方法**：
- 提高应用代码中的超时设置
- 检查网络连通性
- 确认端点处于运行状态
- 检查 Azure ML 端点配额

## 清理资源

### 删除所有资源

```bash
azd down
```

该命令会删除：
- 资源组
- 组内所有资源
- 本地环境配置

### 无提示删除

```bash
azd down --no-prompt
```

### 彻底清除软删除资源

```bash
azd down --purge
```

同时清除：
- 软删除状态的 Key Vault
- 软删除状态的 Application Insights

## 使用 GitHub Actions 实现 CI/CD

### 配置步骤

1. **创建服务主体**
   ```bash
   az ad sp create-for-rbac --name "MedImageParse-CI" --role Contributor --scopes /subscriptions/<subscription-id>
   ```

2. **添加 GitHub Secrets**
   
   进入 GitHub 仓库 → Settings → Secrets → Actions
   
   添加以下密钥：
   - `AZURE_CLIENT_ID`
   - `AZURE_TENANT_ID`
   - `AZURE_SUBSCRIPTION_ID`
   - `AZURE_ENV_NAME`
   - `AZURE_LOCATION`
   - `AZURE_OPENAI_ENDPOINT_2D`
   - `AZURE_OPENAI_KEY_2D`
   - `AZURE_OPENAI_ENDPOINT_3D`
   - `AZURE_OPENAI_KEY_3D`

3. **启用工作流**
   
   `.github/workflows/azure-deploy.yml` 会在以下事件触发：
   - PR 时运行测试
   - 推送到 `main` 时执行部署

## 成本管理

### 监控费用

```bash
az consumption usage list --query "[].{name: instanceName, cost: pretaxCost}" --output table
```

### 设置预算告警

1. 打开 Azure Portal → **Cost Management + Billing**
2. 进入 **Budgets**
3. 点击 **Add**
4. 设置预算金额（例如 $50/月）
5. 在 80% 和 100% 处配置告警
6. 添加邮件通知

### 停止 App Service（非生产环境）

```bash
az webapp stop --name <app-name> --resource-group <rg-name>
```

### 启动 App Service

```bash
az webapp start --name <app-name> --resource-group <rg-name>
```

## 安全加固

### 启用 VNET 集成（可选）

1. 创建虚拟网络（Virtual Network）
2. 进入 App Service → **Networking**
3. 点击 **VNET integration**
4. 选择你的 VNET 与子网
5. 更新 Key Vault 与 ML 端点的防火墙规则

### 为 ML 端点启用 Managed Identity

1. 创建 Managed Identity
2. 将托管标识分配给 App Service
3. 授予该标识访问 ML 端点的权限
4. 更新应用代码以使用 `DefaultAzureCredential`

### 查看安全建议

```bash
az security assessment list --query "[?status.code=='Unhealthy']"
```

## 备份与恢复

### 备份基础设施

基础设施即代码（Bicep），已随 Git 自动版本管理。

### 备份 Key Vault 密钥

```bash
az keyvault secret backup --vault-name <kv-name> --name <secret-name> --file backup.blob
```

### 恢复 Key Vault 密钥

```bash
az keyvault secret restore --vault-name <kv-name> --file backup.blob
```

## 支持

遇到问题可按以下途径排查：
- 查阅[故障排查](#故障排查)章节
- 阅读[详细指南](./GUIDE_CN.md)（原稿曾引用 `./ARCHITECTURE.md`，但仓库中不存在该文件）
- 提交 [GitHub Issue](https://github.com/your-org/MedImageParse/issues)
- 联系：support@example.com

---

**最后更新**：2025 年 10 月
**版本**：1.0.0
