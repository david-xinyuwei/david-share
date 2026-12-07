# 🤖 MedImageParse - AI 医学影像 Agent

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](readme.md) | **中文**

## 基于自然语言理解的智能医学影像分析

**由 Xinyuwei 开发**

[![Azure](https://img.shields.io/badge/Azure-0078D4?style=for-the-badge&logo=microsoft-azure&logoColor=white)](https://azure.microsoft.com)
[![Python](https://img.shields.io/badge/Python-3.9+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org)
[![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io)
[![AI Agent](https://img.shields.io/badge/AI-Agent-blueviolet?style=for-the-badge&logo=openai&logoColor=white)](https://azure.microsoft.com/products/ai-services)

基于 Azure AI Foundry 的企业级 **AI Agent**，用于医学影像分割。  
支持 **2D/3D 医学影像**和**对话式自然语言 prompt**，适用于眼科、放射科和病理科应用。

**快速链接**：[🚀 快速开始](#-快速开始) • [📖 文档](#-文档) • [💡 示例](#-使用方法)

---

## 🎬 演示视频

https://github.com/user-attachments/assets/<resource-id>

---

## ✨ 功能特性

### 🤖 AI Agent 能力
- **对话式交互** - 用自然语言与医学影像交互
- **智能理解** - 自动理解医学术语和上下文
- **多模态分析** - 无缝处理 2D 图像和 3D 体数据
- **自主执行任务** - 从 prompt 到分割，全程自动化

### 🔬 医学影像支持
- **2D 图像** - PNG、JPG 格式，用于病理图像、X 光片和眼底照片
- **3D 体数据** - NIfTI 格式，用于 CT、MRI 扫描
- **交互式可视化** - 实时预览，可逐层浏览 3D 切片
- **多目标** - 同时分割多个解剖结构

### 🌐 用户体验
- **双语界面** - 完整支持中文和英文
- **对话式 prompt** - “segment the liver”、“find the tumor”、“analyze retinal vessels”
- **可视化反馈** - 即时预览和结果验证

### 🔒 企业级特性
- **可用于生产环境** - Azure Entra ID 身份验证、Key Vault、仅限 HTTPS
- **一键部署** - 用 `azd up` 部署整套技术栈
- **可观测性** - Application Insights，支持分布式追踪

### 应用场景

| 领域 | 应用 |
|--------|--------------|
| 👁️ 眼科 | 视网膜血管分割、糖尿病视网膜病变检测 |
| 🔬 病理科 | 肿瘤细胞识别、组织结构分析 |
| 🏥 放射科 | 器官分割（肝、肺、肾）、肿瘤检测 |
| 🧠 神经科 | 脑解剖结构分割、出血检测 |

---

## 📦 前提条件

### 1. Azure 订阅
⚠️ **需要付费订阅**（免费订阅和试用订阅都不能用）

### 2. 先部署 ML 模型（关键！）

**部署本应用之前，必须先部署 MedImageParse 模型。**

#### 必需的设置：
- ✅ Azure AI Foundry 中基于 Hub 的项目（不能是独立项目）
- ✅ 你的账号已分配 Azure AI Developer 角色
- ✅ 存储账户已启用公网访问

#### 部署步骤：
1. 打开 https://ai.azure.com
2. 创建 AI Hub → 在这个 Hub 下创建项目
3. Hub → IAM → 给自己添加“Azure AI Developer”角色
4. Storage Account → Networking → 启用“Public network access”
5. Model Catalog → 搜索“MedImageParse” → 部署 2D 和 3D 两个模型
6. **保存 endpoint 和 API key**（后面会用到）

📖 **详细指南**：[docs/model-deployment-guide.md](./docs/model-deployment-guide.md)

### 3. 所需工具
- [Azure Developer CLI (azd)](https://aka.ms/azure-dev/install)
- [Python 3.9+](https://www.python.org/downloads/)

### 4. 测试图像
仓库的 `test_images/` 目录提供了测试用的示例图像：
- **2D 示例**：`heart.png` - 心脏影像，用于 2D 分割
- **3D 示例**：`chris_t1.nii.gz` - 脑部 MRI 体数据，用于 3D 分割

---

## 🚀 快速开始

### 部署到 Azure（推荐）

**步骤 1：克隆本目录**
```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/MedImageParse
cd Multimodal-Models/MedImageParse
```

**步骤 2：登录并部署**
```bash
# Login to Azure (use device code for headless/SSH environments)
azd auth login --use-device-code

# Deploy infrastructure and application
azd up
```

⏱️ **部署耗时**：5-7 分钟

**如果部署时报配额错误**，请参阅下面的“故障排查”一节，了解如何查看实际配额。

**步骤 3：访问应用**
```bash
azd show
```
在浏览器中打开显示的 URL。

**步骤 4：登录并配置 ML endpoint**

1. 用管理员密码**登录**（默认密码：`admin123!`）
2. 选择语言（中文/英文）
3. 输入 MedImageParse 2D Endpoint URL 和 API Key
4. 输入 MedImageParse 3D Endpoint URL 和 API Key
5. 点击“Save Config”
6. 开始使用应用

---

### 本地运行（开发）

```bash
# Install dependencies
pip install -r src/requirements.txt

# Run application
streamlit run app_clean.py

# Open browser: http://localhost:8501
```

应用启动后，在界面侧边栏输入你的 ML endpoint。

---

## 💡 使用方法

### 2D 图像分割

1. 在侧边栏选择语言（中文/英文）
2. 选择“MedImageParse (2D)”模型
3. 上传 PNG 或 JPG 格式的医学图像
4. 输入 prompt（例如“segment retinal vessels”）
5. 点击分析，查看结果
6. 下载分割掩码

### 3D 体数据分割

1. 选择“MedImageParse 3D”模型
2. 上传 NIfTI 文件（.nii 或 .nii.gz）
3. 输入 prompt（例如“segment brain”）
4. 拖动滑块逐层浏览 3D 切片
5. 下载 3D 分割掩码

### 示例 prompt

**眼科：**
- "segment retinal vessels"
- "detect optic disc"
- "find hemorrhages"

**放射科：**
- "segment liver"
- "segment left lung"
- "find tumor"

**神经科：**
- "segment brain"
- "segment gray matter"
- "detect lesions"

---

## 🔧 配置

### ML Endpoint 配置

应用（`app_clean.py`）采用**在界面中配置**的方式：

1. 启动应用后，打开侧边栏
2. 选择你需要的语言（中文/英文）
3. 输入以下信息：
   - **2D 模型 Endpoint URL**：你的 MedImageParse 2D endpoint
   - **2D 模型 API Key**：你的 2D 模型 API key
   - **3D 模型 Endpoint URL**：你的 MedImageParse 3D endpoint
   - **3D 模型 API Key**：你的 3D 模型 API key
4. 点击“Save Configuration”

**不需要硬编码凭据** - 所有配置都在运行时通过界面完成。

---

## 🐛 故障排查

### 常见问题

**问题：在 Azure AI Foundry 中部署模型失败（没有错误信息）**

常见原因按可能性从高到低排列：

1. **资源提供程序未注册** ⭐（最常见）
   
   **解决方法：在 Azure Portal 中注册（推荐）**
   ```
   Azure Portal → Subscriptions → [Your Subscription] 
   → Settings → Resource providers → Register these:
   
   ⭐ Microsoft.PolicyInsights (Critical!)
   ⭐ Microsoft.Cdn (Critical!)
   - Microsoft.MachineLearningServices
   - Microsoft.CognitiveServices
   - Microsoft.Storage
   - Microsoft.Compute
   - Microsoft.Network
   - Microsoft.KeyVault
   ```

2. **未分配 Azure AI Developer 角色**
   - 分配给：**用户、组或服务主体**（不是 Managed Identity）
   - 作用域：资源组

3. **存储账户的网络限制**
   - 如果 Configuration 中找不到“Allow Blob public access”：**受策略限制**
   - 解决方法：在 Networking 中启用“Allow Azure services on trusted services list”
   - 或者联系管理员申请策略豁免

**问题：NIfTI 文件无法加载**
- ✅ 确认文件是有效的 NIfTI 格式（.nii 或 .nii.gz）
- ✅ 检查文件大小 < 100MB
- ✅ 确认文件没有损坏


**如何查看实际的 App Service 配额：**

```bash
# Replace YOUR_SUBSCRIPTION_ID with your subscription ID
SUBSCRIPTION_ID="YOUR_SUBSCRIPTION_ID"

# Check quota for specific region and SKU
REGION="eastus"  # Change to your target region
az rest --method get \
  --uri "https://management.azure.com/subscriptions/$SUBSCRIPTION_ID/providers/Microsoft.Web/locations/$REGION/usages?api-version=2024-04-01" \
  --query "value[?contains(name.localizedValue, 'Basic') || contains(name.localizedValue, 'Standard') || contains(name.localizedValue, 'Premium')].{SKU:name.localizedValue, Current:currentValue, Limit:limit}" \
  -o table

# Check multiple regions at once
for region in canadacentral eastus westus northeurope; do
  echo "=== $region ==="
  az rest --method get \
    --uri "https://management.azure.com/subscriptions/$SUBSCRIPTION_ID/providers/Microsoft.Web/locations/$region/usages?api-version=2024-04-01" \
    --query "value[?contains(name.localizedValue, 'Basic') || contains(name.localizedValue, 'Standard') || contains(name.localizedValue, 'Premium')].{SKU:name.localizedValue, Current:currentValue, Limit:limit}" \
    -o table
  echo ""
done
```

**如何理解配额值：**
- `Limit: 0` = 没有配额（无法部署）
- `Limit: -1` = 配额不限 ✅
- `Limit: 360` = 有 360 个核可用
- `Current: 2, Limit: 0` = 旧资源仍在占用已失效的配额

**解决方案：**

1. **换一个有配额的区域**（推荐）：
   ```bash
   # Delete current environment
   azd env delete your-env-name
   
   # Create new environment with working region
   azd env new your-new-env
   azd env set AZURE_LOCATION canadacentral  # Use region with quota
   azd up
   ```

2. **在 bicep 中更换 SKU**：
   编辑 `infra/modules/app-service.bicep` 的第 13-18 行：
   ```bicep
   sku: {
     name: 'P0v3'  // Change to SKU with quota
     tier: 'PremiumV3'
     size: 'P0v3'
     family: 'Pv3'
     capacity: 1
   }
   ```
   
   常用 SKU 及价格：
   - `B1`（Basic）- 约 $13/月，不支持 Always On
   - `S1`（Standard）- 约 $70/月，支持 Always On
   - `P0v3`（Premium v3）- 约 $100/月，性能最好
   - `P1v2`（Premium v2）- 约 $146/月

3. **申请提高配额**：
   - 打开 [Azure Portal 配额页面](https://portal.azure.com/#view/Microsoft_Azure_Capacity/QuotaMenuBlade/~/myQuotas)
   - 搜索“App Service Plan”
   - 为目标区域/SKU 申请提高配额
   - 等待 1-3 个工作日完成审批

---

## 🔒 安全特性

- ✅ 仅限 HTTPS（TLS 1.2+）
- ✅ 没有硬编码的密钥 - 所有配置都通过界面完成
- ✅ 用 Managed Identity 访问 Azure 资源
- ✅ 配置持久化保存在用户目录中
- ⚠️ 公开访问（无身份验证）- 适合演示
- 💡 用于生产环境时：请添加 IP 限制或身份验证

**注意**：为了简化部署，已移除企业级身份验证（Entra ID）。如果用于生产环境，建议添加：
- App Service 网络设置中的 IP 白名单
- 应用级身份验证
- 带 WAF 的 Azure Front Door

---

## 📚 文档

- [模型部署指南](./docs/model-deployment-guide.md) - 如果还没有部署模型，**从这里开始**
- [应用部署指南](./docs/deployment-guide.md) - 详细的部署说明
- [Azure AI Foundry 文档](https://learn.microsoft.com/azure/ai-foundry/) - Azure 官方文档
- [MedImageParse 研究项目](https://www.microsoft.com/research/project/medimageparse/) - 研究项目详情

---

## 📄 许可证

MIT 许可证 - 详见 [LICENSE](./LICENSE)

---

## 👨‍💻 作者

**由 Xinyuwei 开发**

如有疑问或遇到问题，请在 GitHub 上提交 issue。

---

## 🙏 致谢

- 提供 MedImageParse 模型的 Microsoft Azure AI 团队
- Azure Machine Learning 团队
- Streamlit 社区

---

## 🔗 相关项目

- **[BiomedParse 微调指南](BiomedParse-Fine-Tuning/)** - 如果预训练模型的精度达不到要求，可以按这份指南，用你自己的医学影像数据微调 BiomedParse。指南包含 2D/3D 训练脚本，以及 Dice 最高提升 +81% 的实验结果。

## 并入本目录的早期内容

下面这些目录在 2026-12-07 之前是独立项目，各自保留原来的 README 和文件；其中的日期、版本和结果以原文为准。

- [`BiomedParse-Fine-Tuning/`](BiomedParse-Fine-Tuning/)：BiomedParse 微调指南
