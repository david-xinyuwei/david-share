# LLM 推理内存估算工具

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Azure](https://img.shields.io/badge/Azure-Ready-0078D4?logo=microsoft-azure)](https://azure.microsoft.com/)

作者：魏新宇 · [English](readme.md) · 返回 [Azure-GPU-Selection-and-Capacity-Planning README](../README_CN.md)

一个全面估算大语言模型（LLM）推理内存消耗的工具。支持多种使用界面（CLI、Web、Notebook），并可一键部署到 Azure。



## 目录

- [场景](#场景)
- [Azure 一键部署](#azure-一键部署)
- [本地部署](#本地部署)
- [使用方式](#使用方式)
- [架构](#架构)
- [内存计算公式](#内存计算公式)
- [训练与推理中的内存消耗](#训练与推理中的内存消耗)
  - [模型参数加载](#加载模型参数的内存消耗)
  - [优化器状态与梯度](#优化器状态与梯度的内存消耗)
  - [激活值](#激活值的内存消耗)
  - [vLLM 中的 KV Cache](#vllm-中的-kv-cache)
  - [DeepSpeed ZeRO 策略](#用-deepspeed-zero-策略节省内存)
- [局限性](#局限性)
- [参与贡献](#参与贡献)

---

## 场景

部署大语言模型做推理时，弄清内存需求对以下工作至关重要：

- **基础设施规划**：部署前确定 GPU/CPU 内存需求
- **成本优化**：选择合适的硬件配置，平衡性能与成本
- **性能调优**：评估各种优化技术（FlashAttention、GQA、KV Cache）的效果
- **batch size 规划**：在硬件限制下找到最优的 batch size

本工具综合考虑以下几部分，给出准确的内存估算：
- 模型参数内存（FP32、FP16、INT8、INT4 等）
- 激活值内存（中间计算结果）
- KV Cache 内存（用于高效的自回归生成）
- 优化技术（FlashAttention、Grouped Query Attention）

**典型用例**：
- 估算部署启用 FlashAttention 的 Llama 3.1 70B 需要多少内存
- 比较不同量化级别下的内存需求
- 为批量推理场景规划 GPU 需求
- 找到精度与硬件的合适平衡点，降低部署成本

---

## Azure 一键部署

### 使用 Azure Developer CLI 部署（推荐）

用一条命令把 Streamlit Web 应用部署到 Azure App Service。

#### 前提条件

- **Azure Developer CLI**（azd）
- **Azure CLI**（az） 
- **Azure 订阅**

#### 五步部署

**在 Linux 上**：

```bash
# 1. Clone only this project directory (sparse checkout)
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Estimate-Inference-Memory
cd Deep-Learning/Estimate-Inference-Memory

# 2. Install Azure Developer CLI
curl -fsSL https://aka.ms/install-azd.sh | bash

# 3. Login to Azure CLI (device code authentication)
az login --use-device-code

# 4. Login to Azure Developer CLI (device code authentication)
azd auth login --use-device-code

# 5. Deploy!
azd up
```

**在 Windows 上**：

```powershell
# 1. Clone only this project directory (sparse checkout)
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/Estimate-Inference-Memory
cd Deep-Learning\Estimate-Inference-Memory

# 2. Install Azure Developer CLI
winget install microsoft.azd

# 3. Login to Azure CLI (device code authentication)
az login --use-device-code

# 4. Login to Azure Developer CLI (device code authentication)
azd auth login --use-device-code

# 5. Deploy!
azd up
```

**就这么简单！** 

部署过程会：
- 创建 Azure 资源（App Service Plan、Web App、Application Insights）
- 配置 HTTPS 和安全设置
- 部署 Streamlit Web 应用
- 设置监控和日志
- 返回应用的 URL

#### 首次部署

首次运行 `azd up` 时，会提示你输入以下内容：

```text
? Enter a new environment name: dev
? Select an Azure Subscription: [Select your subscription]
? Select an Azure location: East US
```

**推荐配置**：
- 环境名称：`dev`（开发）或 `prod`（生产）
- 区域：`eastus`、`westus2`、`eastasia`，或离你的用户最近的区域

#### 部署后常用命令

```powershell
# View application URL
azd env get-value WEB_URI

# Open in browser
azd browse

# View monitoring dashboard
azd monitor

# View real-time logs
azd monitor --logs

# Redeploy after code changes
azd deploy

# Delete all Azure resources
azd down
```

#### 会部署哪些资源

Azure 部署会创建以下资源：

| 资源 | 配置 | 用途 |
|----------|--------------|---------|
| **App Service Plan** | B1 SKU（Basic），Linux | 托管环境 |
| **Web App** | Python 3.11 | Streamlit 应用 |
| **Application Insights** | Standard 层级 | 监控和日志 |
| **Log Analytics** | 按用量付费（Pay-as-you-go） | 日志存储（5GB 免费） |

所有资源都满足：
- **仅允许 HTTPS**（TLS 1.2+）
- **自动配置**监控
- **基础设施即代码**（Bicep 模板）
- **按环境隔离**（dev/test/prod）

#### 成本估算

**开发环境（免费层 - F1 SKU）**：
```text
App Service Plan (F1):  $0/month
Application Insights:   $0/month (free tier)
Total:                  $0/month
```
F1 的限制：CPU 配额每天 60 min，磁盘 1GB，不支持自定义域名

**生产环境（基础层 - B1 SKU）**：
```text
App Service Plan (B1):  ~$55/month
Application Insights:   ~$5/month
Log Analytics:          $0 (5GB free quota)
Total:                  ~$60/month
```

如需使用免费层，请在部署前编辑 `infra/main.bicep`：
```bicep
sku: {
  name:  F1
  tier:  Free
}
```

#### 环境变量

为 Hugging Face token 设置环境变量（可选）：

```powershell
# Using azd
azd env set HF_API_TOKEN "your-huggingface-token"
azd deploy

# Or using Azure CLI
az webapp config appsettings set \
  --name app-<env-name> \
  --resource-group rg-<env-name> \
  --settings HF_API_TOKEN="your-token"
```

---

## 本地部署

### 前提条件

- Python 3.8 或更高版本
- 能访问 Hugging Face Hub 的网络
- Hugging Face API token（可选，用于访问 gated 模型）

### 快速开始（自动安装）

#### Windows PowerShell

```powershell
# Clone repository
git clone https://github.com/david-xinyuwei/david-share.git
cd david-share/Deep-Learning/Estimate-Inference-Memory

# Run setup script
.\scripts\setup.ps1

# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Run CLI tool
python src/cli_estimator.py
```

#### Linux/Mac

```bash
# Clone repository
git clone https://github.com/david-xinyuwei/david-share.git
cd david-share/Deep-Learning/Estimate-Inference-Memory

# Run setup script
chmod +x scripts/setup.sh
./scripts/setup.sh

# Activate virtual environment
source venv/bin/activate

# Run CLI tool
python src/cli_estimator.py
```

安装脚本会自动完成以下工作：
- 检查 Python 是否已安装
- 创建虚拟环境
- 从 `requirements.txt` 安装依赖
- 给出使用说明

### 手动安装

如果你想手动安装：

```bash
# 1. Clone repository
git clone https://github.com/david-xinyuwei/david-share.git
cd david-share/Deep-Learning/Estimate-Inference-Memory

# 2. Create virtual environment (recommended)
python -m venv venv

# 3. Activate virtual environment
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# 4. Install dependencies
pip install -r requirements.txt
```

**依赖**：
- `transformers>=4.30.0` - Hugging Face 模型配置
- `torch>=2.0.0` - PyTorch（用于模型计算）
- `streamlit>=1.28.0` - Web 界面框架

### 设置 Hugging Face Token（可选）

用于访问 gated 模型，或获得更高的速率限制：

```bash
# Windows PowerShell
$env:HF_API_TOKEN="your_huggingface_token_here"

# Linux/Mac
export HF_API_TOKEN="your_huggingface_token_here"
```

在这里获取 token：https://huggingface.co/settings/tokens

---

## 使用方式

本工具提供三种界面，适用于不同场景：

### 1. 命令行界面（快速估算）

适用于：快速计算、脚本、CI/CD 集成

```bash
python src/cli_estimator.py
```

**交互式提示**：
```text
Enter the model name from Hugging Face Hub: meta-llama/Meta-Llama-3-70B
Enter the precision (fp32/fp16/int8/int4): fp16
Enable FlashAttention? (yes/no): yes
Enter the number of layers to run: 80
Enter the sequence length: 2048
Enter the batch size: 1
```

**输出**：
```text
Model Configuration:
  Model: meta-llama/Meta-Llama-3-70B
  Parameters: 70.55B
  Precision: FP16
  FlashAttention: Enabled

Memory Breakdown:
  Parameters:    141.10 GB
  Activations:   12.58 GB  
  KV Cache:      5.24 GB
  Total:         158.92 GB

Recommendation: Use 2x A100 80GB GPUs with tensor parallelism
```

### 2. Streamlit Web 界面（交互式分析）

适用于：交互式探索、参数调优、可视化

```bash
streamlit run src/web_estimator.py
```

运行后会打开浏览器，交互界面提供以下功能：
- 实时计算内存
- 用滑块调节 batch size 和序列长度
- 用复选框开关优化技术
- 可视化的内存分解
- 导出结果

**访问地址**：http://localhost:8501

**功能**：
- 输入 Hugging Face Hub 上的模型名称
- 用滑块调整参数
- 开关 FlashAttention、GQA 优化
- 内存结果即时更新
- 比较不同配置

### 3. Jupyter Notebook（深入学习）

适用于：学习、定制、详细分析

```bash
jupyter notebook notebooks/memory_estimation.ipynb
```

**内容包括**：
- 公式的详细解释
- 分步计算
- 内存分解的可视化
- 可定制的计算
- 优化建议

---

## 架构

### 系统概览

```text
User Interface Layer
  CLI Tool      Streamlit      Jupyter
  (Terminal)     Web App       Notebook

Core Calculation Layer
  Memory Estimator Engine
  - Parameter Memory Calculator
  - Activation Memory Calculator
  - KV Cache Calculator
  - Optimization Adjuster (FlashAttention, GQA)

Model Configuration Layer
  Hugging Face Hub Integration
  - AutoConfig loader
  - Model architecture parser
  - Parameter extraction
```

### 项目结构

```text
LLM-Memory-Estimation/
 azure.yaml                      # Azure Developer CLI configuration
 infra/                          # Infrastructure as Code (Bicep)
    main.bicep                  # Main Azure resources template
    core/
        host/                   # App Service modules
        monitor/                # Monitoring modules
 src/                            # Application source code
    __init__.py
    cli_estimator.py            # Command-line interface
    web_estimator.py            # Streamlit web interface
 notebooks/
    memory_estimation.ipynb     # Educational Jupyter notebook
 scripts/
    deploy-azd.ps1              # Azure deployment (azd)
    setup.ps1                   # Local setup (Windows)
    setup.sh                    # Local setup (Linux/Mac)
 requirements.txt                # Python dependencies
 startup.sh                      # Azure App Service startup script
 .streamlit/
    config.toml                 # Streamlit configuration
 README.md                       # This file
```

### 技术栈

- **Python 3.8+**：核心语言
- **Transformers**：Hugging Face 模型配置
- **PyTorch**：张量运算与计算
- **Streamlit**：Web 界面框架
- **Bicep**：Azure 基础设施模板
- **Azure App Service**：云托管平台

---

## 内存计算公式

### 组成部分

工具按下式计算推理总内存：

```text
Total Memory = Parameter Memory + Activation Memory + KV Cache Memory
```

#### 1. 参数内存

```text
Parameter Memory = Number of Parameters × Bytes per Parameter
```

**精度与字节数的对应关系**：
- FP32：每个参数 4 字节
- FP16：每个参数 2 字节
- INT8：每个参数 1 字节
- INT4：每个参数 0.5 字节

**示例**：
```text
Llama 3.1 70B in FP16:
= 70.55B parameters × 2 bytes
= 141.10 GB
```

#### 2. 激活值内存

激活值是前向传播过程中产生的中间张量：

```text
Activation Memory = Batch Size × Sequence Length × Hidden Size × Number of Layers × Multiplier
```

**系数**：
- 标准 Attention：~34（Q、K、V 投影、attention 分数等）
- FlashAttention：~10（优化了内存访问模式）

**示例**：
```text
Llama 3.1 70B, batch=1, seq_len=2048, hidden=8192, 80 layers, FlashAttention:
= 1 × 2048 × 8192 × 80 × 10 × 2 bytes (FP16)
= 26.84 GB
```

#### 3. KV Cache 内存

自回归生成时，会缓存之前的 key-value 对：

```text
KV Cache = 2 × Batch Size × Sequence Length × Num Layers × Num KV Heads × Head Dim × Precision
```

**使用 Grouped Query Attention（GQA）时**：
```text
KV Heads = Total Heads / GQA Groups
```

**示例**：
```text
Llama 3.1 70B, batch=1, seq_len=2048, 80 layers, 8 KV heads, head_dim=128, FP16:
= 2 × 1 × 2048 × 80 × 8 × 128 × 2 bytes
= 6.71 GB
```

### 优化技术

| 技术 | 内存节省 | 实现方式 |
|-----------|------------------|----------------|
| **FlashAttention** | 激活值内存减少约 70% | 即时重算 attention |
| **Grouped Query Attention** | KV cache 减少约 60% | KV head 数少于 Q head 数 |
| **INT8 量化** | 参数内存减少约 50% | 8-bit 整数精度 |
| **INT4 量化** | 参数内存减少约 75% | 4-bit 整数精度 |
| **Paged Attention** | 动态 KV cache | 高效的内存分页 |

### 准确性说明

本工具基于标准 Transformer 架构给出**估算值**。实际内存占用可能因以下因素而不同：

- 框架开销（PyTorch、ONNX、TensorRT）
- Gradient checkpointing（如果微调时开启）
- 自定义模型架构
- batch padding 和可变的序列长度
- CUDA kernel 优化

**建议**：生产部署预留 10-20% 的余量。

---

## 训练与推理中的内存消耗

本节从理论上详细分析训练和推理两个阶段中各组成部分的内存消耗。

不同模型、不同配置下，各部分内存的占比差别很大，但了解总体情况有助于判断各部分的相对重要性：

- **模型参数**：这部分占用的内存通常比较固定，取决于模型规模（层数、参数量）。对大模型来说，这部分可能占内存的很大比例，参数量大时尤其如此。推理场景中，内存主要消耗在加载模型参数上。
- **优化器状态**：推理过程中如果不更新模型，优化器状态的内存消耗可以忽略不计。但在训练场景中，这部分会消耗大量内存，甚至超过模型参数。
- **梯度**：训练阶段，梯度是内存消耗的重要组成部分。模型的每个参数都有一个对应的梯度，反向传播时用它来更新参数。模型越大，存储这些梯度需要的内存越可观。理解这一点，对把握训练时的整体内存需求至关重要。需要注意，梯度的内存消耗通常计入优化器的内存占用。
- **激活值**：推理时，激活值不是内存消耗的主要部分。但在训练场景中，尤其是 batch size 很大或模型很深时，这部分会消耗大量内存。
- **vLLM 推理中的 KV Cache**：用 vLLM 推理时，处理长序列会占用大量内存。这是在常规模型训练和推理所需的 KV cache 内存之外，额外需要的内存。
- **框架开销**：通常只占很小一部分内存，但如果内存管理不善，或框架本身很复杂，也可能成为不可忽视的因素。

**总体而言**：
- 训练阶段：***所需内存 = 模型参数 + 优化器状态 + 梯度 + 激活值***
- 推理阶段：***所需内存 = 模型参数 + 激活值 + vLLM KV Cache（如果使用 vLLM）***

推理示例：

<img src="images/4.webp" width="817" alt="推理示例">

以 Llama 3.1 为例，看看推理需要多少内存：

<img src="images/12.webp" width="900" alt="以 Llama 3.1 为例，看看推理需要多少内存">

训练示例（梯度计入优化器）：

<img src="images/9.webp" width="811" alt="训练示例（梯度计入优化器）">

以 Llama 3.1 为例，看看训练需要多少内存：

<img src="images/11.webp" width="900" alt="以 Llama 3.1 为例，看看训练需要多少内存">

下面还有一个示例，用来快速评估模型训练时需要多少内存。它只是快速参考，不一定 100% 准确，准确的计算步骤见下文。

<img src="images/example.png" width="900" alt="下面还有一个示例，用来快速评估模型训练时需要多少内存。它只是快速参考，不一定 100% 准确，准确的计算步骤见下文。">


### 加载模型参数的内存消耗

训练和推理加载模型参数时的内存消耗相同。

例如，要计算加载 Llama 3 70B 模型需要多少 GPU 显存，可以按以下步骤：

- 确定参数数量：Llama 3 70B 模型有 700 亿（即 70 billion，也就是 70,000,000,000）个参数。

- 计算参数所需的总内存：每个参数占用 16 bit（即 2 字节）内存（参数以 bfloat16 格式存储，16 bit 等于 2 字节）。

总内存 = 参数数量 x 每个参数占用的内存

- 总内存 = 70,000,000,000 个参数 x 2 字节/参数 = 140,000,000,000 字节
- 把字节换算成 GB：
1 GB = 1,073,741,824 字节（注意这里用的是二进制换算，即 2^30）
总内存（GB）= 140,000,000,000 字节 / 1,073,741,824 字节/GB ≈ 130.4 GB

这个值和 HF（Hugging Face）工具给出的结果非常接近。

<img src="images/3.webp" width="834" alt="这个值和 HF（Hugging Face）工具给出的结果非常接近。">


### 优化器状态与梯度的内存消耗

训练过程中，优化器带来的内存增量主要包括以下两部分：
- 优化器新建的参数
- 模型参数的副本

#### 优化器新建的参数

AdamW 是常用的优化器，它的特点是调整模型参数时会参考参数的历史更新数据。这就像一位经验丰富的工程师调校机器：不仅看当前的表现，还会参考过去的调整记录，把机器调得更精准。下面看看内存消耗。使用 AdamW 优化器时，每个模型参数会额外记录两项信息：动量（momentum）和方差（variance）。

- **动量（Momentum）**：反映之前训练过程中参数变化的趋势，帮助优化器在调整时平滑地改变参数。
- **方差（Variance）**：帮助优化器了解每个参数在不同训练阶段的稳定性，让调整更稳健。

优化器为每个模型参数都记录这两项信息，因此需要额外的内存来存储。接下来看看微调模型时的内存消耗。以 Mixtral-8x22B 模型为例，优化器为模型的每个参数新建并存储两个新参数（动量和方差），这需要额外的内存。具体来说：

新参数包括动量和方差，共有 2820 亿（282 billion）个，每个都是 float32 类型，占 4 字节内存。同样，可以用下面的公式计算优化器新建参数占用的总内存：

内存 = 新参数数量 × 每个新参数占用的内存

代入具体数值，得到：

<img src="images/7.webp" width="267" alt="代入具体数值，得到">

换算成 GB，优化器新建的参数大约占用 1050.53 GB 内存。

#### 优化器保存的模型参数副本

模型有 1410 亿（141 billion，即 141B）个参数，每个都是 float32 类型，占 4 字节内存。因此，模型参数副本占用的总内存可以用下面的公式计算：

内存 = 参数数量 × 每个参数占用的内存

代入具体数值，得到：

<img src="images/5.webp" width="291" alt="代入具体数值，得到">

结果的单位是字节，通常换算成 GB 更便于理解。1GB 等于 1,024^3 字节，由此可得模型参数副本占用的总内存约为 525.27 GB。

#### 梯度的内存消耗

模型有 1410 亿（141 billion）个梯度，每个都是 float16 类型，占 2 字节内存。同样，可以用下面的公式计算梯度占用的总内存：

内存 = 梯度数量 × 每个梯度占用的内存

代入具体数值，得到：

<img src="images/6.webp" width="294" alt="代入具体数值，得到">

换算成 GB，梯度大约占用 262.63 GB 内存。

### 激活值的内存消耗

***注意：***
本部分计算激活值的内存消耗时，公式没有考虑具体的数据类型。也就是说，如果使用 FP16，下面公式的结果需要乘以 2。

估算激活值的内存消耗，需要知道以下信息：
- **s**：最大序列长度（输入的 token 数）
- **b**：batch size
- **h**：模型的隐藏维度（hidden dimension）
- **a**：attention head 的数量

一个标准 Transformer 层由一个 self-attention 块和一个 MLP 块组成，两者分别通过两个 layer normalization 连接。

<img src="images/1.webp" width="900" alt="一个标准 Transformer 层由一个 self-attention 块和一个 MLP 块组成，两者分别通过两个 layer normalization 连接。">

#### 推理

推理时只需存储单层的激活值，然后把它们传给下一层，激活值的内存开销就来自这里。

各组成部分的内存消耗估算如下：

**1. Self-Attention 块**

Attention 块包括 self-attention 机制和线性投影。内存需求包括：
- 线性投影：保留输入激活值，大小为 2sbh。
- 线性投影和 self-attention 的输入激活值：各需要 2sbh。
- self-attention 的 Query（Q）和 Key（K）矩阵：共需要 4sbh。
- Softmax：需要 2as²b。
- 存储 self-attention 作用到 Value（V）上的 attention：共需要 2as²b + 2sbh。

Attention 块需要的总内存为：**10sbh + 4as²b**。

**2. MLP 块**

MLP 块包含两个线性层：
- 线性层：存储输入，分别需要 2sbh 和 8sbh。
- GeLU 非线性：同样需要 8sbh。

总的来说，MLP 块需要 **18sbh** 的存储。

**3. Layer Normalization**

每个 layer normalization 存储自己的输入，各需要 2sbh，两个共需 **4sbh**。

**一个 Transformer 层的总内存**

存储一个 Transformer 层的激活值需要的总内存为：
- Attention 块：10sbh + 4as²b
- MLP 块：18sbh
- Layer normalization：4sbh

**每层激活值总内存 = 32sbh + 4as²b**

结论：推理时激活值的内存开销为：

**推理时每层的激活值内存消耗 = 32sbh + 4as²b**

需要根据所用的数据类型，相应调整总内存消耗。

#### 训练

训练和推理的激活值计算看起来类似，但训练需要存储所有层的激活值，用于反向传播和梯度计算，因此需要更多内存。相比之下，推理时只需逐层计算，每层计算完就能释放该层的激活值，从而节省内存。计算每层的激活值开销时，还要考虑 self-attention 和 MLP 模块中的 dropout mask，它们会额外增加 2sbh。

**训练时每层的激活值内存消耗 = L(34sbh + 5as²b)**


### vLLM 中的 KV Cache

vLLM 推理时会用到 HF accelerate 库，因此加载模型时默认会预分配 90% 的 GPU 显存。

<img src="images/10.webp" width="900" alt="vLLM 推理时会用到 HF accelerate 库，因此加载模型时默认会预分配 90% 的 GPU 显存。">

要解决这个问题，可以在推理时指定 `gpu_memory_utilization`。当然，这个比例必须满足模型的推理需求。实测表明，只要 GPU 显存能满足推理需要，设置 `gpu_memory_utilization` 不会降低推理性能。下面分析两次测试的结果：第一次测试把 `gpu_memory_utilization` 设为 0.2，第二次测试不设置。测试环境为 H100 + vLLM + Phi3 Mini 4K。

不过，vLLM 团队目前正在借助 AMMO 实现 KV cache 的 FP8，但支持的模型有限。等它支持大多数 HF 模型后，会非常有用。

#### 模型加载与内存分配

**模型加载：**
- 第一次测试：加载模型权重占用 7.1183 GB 内存。
- 第二次测试：加载模型权重同样占用 7.1183 GB 内存。

**内存使用：**
- 第一次测试：
  - 最大 RAM 使用量：6085.128192 MB
  - 最大全局 VRAM 使用量：21886.861312 MB
  - 最大进程 VRAM 使用量：21254.635520 MB
- 第二次测试：
  - 最大 RAM 使用量：6089.269248 MB
  - 最大全局 VRAM 使用量：91814.297600 MB
  - 最大进程 VRAM 使用量：91182.071808 MB

从内存使用数据看，第二次测试的 VRAM 使用量明显高于第一次。

#### 延迟与吞吐量

**Prefill 延迟：**

两次测试的 prefill 延迟非常接近，平均延迟和标准差几乎相同。

| 指标 | 第一次测试 | 第二次测试 |
|--------|-----------|-------------|
| 总计 | 9.958572 s | 9.958938 s |
| 平均 | 0.026276 s | 0.026346 s |
| 标准差 | 0.000201 s (0.77%) | 0.000212 s (0.80%) |
| p50 | 0.026256 s | 0.026328 s |
| p90 | 0.026402 s | 0.026469 s |
| p95 | 0.026436 s | 0.026500 s |
| p99 | 0.027318 s | 0.027580 s |

**Decode 延迟：**

两次测试的 decode 延迟同样非常接近，平均延迟和标准差几乎相同。

| 指标 | 第一次测试 | 第二次测试 |
|--------|-----------|-------------|
| 总计 | 9.272923 s | 9.259893 s |
| 平均 | 0.299127 s | 0.298706 s |
| 标准差 | 0.000345 s (0.12%) | 0.000405 s (0.14%) |
| p50 | 0.299020 s | 0.298628 s |
| p90 | 0.299618 s | 0.299288 s |
| p95 | 0.299694 s | 0.299376 s |
| p99 | 0.299866 s | 0.299385 s |

**吞吐量：**

两次测试的吞吐量也非常接近，差异极小。

| 指标 | 第一次测试 | 第二次测试 |
|--------|-----------|-------------|
| Prefill 吞吐量 | 19485.523696 tokens/s | 19433.397122 tokens/s |
| Decode 吞吐量 | 163.810265 tokens/s | 164.040766 tokens/s |

#### 小结

- **内存使用**：第二次测试的 VRAM 使用量明显高于第一次，可能是因为第二次测试用了更多 GPU 资源。
- **延迟与吞吐量**：两次测试的延迟和吞吐量几乎相同，性能非常稳定。

总体来看，除了 VRAM 使用量差异明显，两次测试的各项性能指标都非常接近，说明在相同的测试环境和配置下，模型性能稳定。


### 用 DeepSpeed ZeRO 策略节省内存

#### DeepSpeed ZeRO 的各个阶段

这张图来自 DeepSpeed 论文，展示了不同优化阶段（ZeRO-DP 优化）下每个设备的内存消耗。图中详细说明了模型训练过程中参数、梯度和优化器状态如何切分，以及每种切分方式对内存消耗的影响。每个 GPU 的内存消耗用不同颜色表示：

- 蓝色：参数
- 橙色：梯度
- 绿色：优化器状态

<img src="../../LLM-Training-Fundamentals/Distributed-Training-Parallelism-Guide/images/deepspeed_zero3stage.png" width="900" alt="绿色：优化器状态">

几种优化策略如下：
- **Baseline**（未优化）：所有 GPU 都存储完整的参数、梯度和优化器状态：上图中为 120GB。
- **P_os**：只切分优化器状态，即 Stage 1：上图中为 31.4GB。
- **P_os+g**：同时切分优化器状态和梯度，即 Stage 2：上图中为 16.6GB。
- **P_os+g+p**：切分优化器状态、梯度和参数，即 Stage 3：上图中为 1.9GB。

#### ZeRO 各阶段的通信

1. **P_os**：反向传播之后，每个设备基于本地数据计算本地梯度。然后在所有设备之间对本地梯度求平均。每个设备用平均后的梯度更新权重。由于所有设备拿到的平均梯度相同，它们执行相同的更新，因此所有设备上的模型副本保持一致。为了提高效率，梯度上的这个 all-reduce 操作分两步实现；对一个有 P 个参数的模型，总共需要 2P 的通信量：
   - reduce-scatter：每个进程对一部分梯度求平均（对一个有 P 个参数的模型，梯度的通信量为 O(P)）。
   - all-gather：每个进程收集其他所有进程归约后的梯度（通信量同样为 O(P)）。这两步以流水线方式执行，所以整个过程受通信限制（communication-bound），GPU 不会空闲。

2. **P_os+g**：所需通信量与经典数据并行相同。reduce-scatter 操作需要 P 的通信量，用来归约每个进程负责的那部分梯度。每个进程只需更新自己负责的那部分参数，然后把更新后的参数传给其他所有设备，all-gather 操作的通信量共为 P。总通信量仍是 2P。

3. **P_os+g+p**：在这个优化阶段，每个设备只存储 P 个模型参数中的 1/N。因此，前向和反向传播时，每个进程需要把 P/N（部分参数）传给全部 N 个设备。也就是说，每次传播的通信量是 P/N * N = P，共 2P。梯度的 reduce-scatter 操作需要 P 的通信量。总通信量为 3P，是经典数据并行的 1.5 倍。通信是分布式的：参数只在需要时出现在节点上，用完立即丢弃，因此仍能保持前面讨论的节省内存的特性。

如今想用 DeepSpeed 做 CPT 或 FT，可以直接使用 Axolotl，请参考：

***https://github.com/davidsajare/david-share/tree/master/Deep-Learning/Fine-tuning-with-Axolotl***

---

## 局限性

### 当前的局限

1. **训练内存估算**
   - 本工具的 CLI/Web/Notebook 界面只估算**推理**内存
   - 训练内存的估算，请参考上文 [训练与推理中的内存消耗](#训练与推理中的内存消耗) 一节中的理论公式
   - 训练还需要额外的内存，用于：
     - 梯度（与参数内存相等）
     - 优化器状态（使用 Adam 时为参数内存的 2-3 倍）
     - 反向传播的中间梯度

2. **仅支持标准 Transformer 架构**
   - 假设使用标准的 attention 机制
   - 对以下模型可能估算不准：
     - 混合专家（MoE）模型
     - 稀疏 attention 模型
     - 自定义架构

3. **不包含框架开销**
   - 估算值不包括：
     - PyTorch 框架内存（~1-2GB）
     - CUDA context 内存（~0.5-1GB）
     - 模型加载开销

4. **动态 batch size**
   - 估算假设 batch size 固定
   - 动态 batching 的内存模式可能不同

5. **模型特有的优化**
   - 有些模型做了自定义的内存优化
   - 请用实际部署验证估算结果

### 最佳实践

- 生产部署预留 15-20% 的余量
- 上生产前用实际模型测试
- 在真实部署中监控内存使用
- 使用性能分析工具（NVIDIA NSight、PyTorch Profiler）
- 考虑生产环境中 batch size 的变化

---

## 参与贡献

欢迎贡献！欢迎随时提交 Pull Request。

### 如何贡献

1. Fork 本仓库
2. 创建功能分支（`git checkout -b feature/AmazingFeature`）
3. 提交修改（`git commit -m 'Add some AmazingFeature'`）
4. 推送到分支（`git push origin feature/AmazingFeature`）
5. 发起 Pull Request

### 开发环境搭建

```bash
# Clone your fork
git clone https://github.com/your-username/david-share.git
cd david-share/Deep-Learning/Estimate-Inference-Memory

# Create virtual environment
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows

# Install dependencies
pip install -r requirements.txt

# Run tests
python -m pytest tests/
```

### 可以贡献的方向

- Bug 修复
- 文档改进
- 新功能（例如支持 MoE 模型）
- 更多测试用例
- UI/UX 改进
- 国际化

---

## 参考资料

- ***https://kaitchup.substack.com/p/estimate-the-memory-consumption-of***
- ***https://github.com/microsoft/DeepSpeed***

---

## 许可证

本项目采用 MIT License 授权，详情见 LICENSE 文件。

---

## 致谢

- **Hugging Face** 提供了 Transformers 库和 model hub
- **Streamlit** 提供了出色的 Web 框架
- **Microsoft Azure** 提供了云基础设施支持
- **开源社区** 提供了灵感和工具

---

## 支持

- **Issues**：[GitHub Issues](https://github.com/david-xinyuwei/david-share/issues)
- **讨论**：[GitHub Discussions](https://github.com/david-xinyuwei/david-share/discussions)
- **Email**：通过 GitHub 个人主页联系

---

## 相关资源

- [Hugging Face Model Hub](https://huggingface.co/models)
- [Azure App Service 文档](https://learn.microsoft.com/azure/app-service/)
- [Azure Developer CLI](https://learn.microsoft.com/azure/developer/azure-developer-cli/)
- [Streamlit 文档](https://docs.streamlit.io/)
- [Transformers 文档](https://huggingface.co/docs/transformers/)

---

**用 ❤ 为 AI/ML 社区打造**

**如果觉得本仓库有帮助，请点个 Star ⭐！**
