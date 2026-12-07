# UniAD FlashAttention-2 优化包

[![Area: Deep Learning](https://img.shields.io/badge/Area-Deep%20Learning-0078D4)](../README.MD) ![Type: Code](https://img.shields.io/badge/Type-Code-2E7D32) ![Language: English · 中文](https://img.shields.io/badge/Language-English%20%C2%B7%20%E4%B8%AD%E6%96%87-8250DF) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](../../LICENSE)

> **作者**: 魏新宇 (Xinyu Wei) — Microsoft AI Lead Senior System Engineer

[English](README.md) | **中文**

**版本**：2.0  
**日期**：2025 年 11 月 13 日  
**验证硬件**：NVIDIA H100 NVL（94GB 显存）  
**训练状态**：✅ 所有配置均已完成 6 个 epoch 的训练

---


## 在 Azure 上运行

本项目的所有实验都在 **Azure GPU VM** 上完成。

| 项目 | 详情 |
|---|---|
| **Azure VM** | [NC40ads_H100_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-h100-v5-series) |
| **GPU** | NVIDIA H100 NVL 94GB |


## 📦 交付包内容

这个交付包提供了在 UniAD 自动驾驶模型上部署和验证 FlashAttention-2 优化所需的**全部内容**。

### 目录结构

```
UniAD_FlashAttention2_Delivery/
├── 01_Code/                          # Core implementation
│   ├── flash_attention.py           # FlashAttention-2 module (359 lines)
│   └── __init__.py                  # Module registration
│
├── 02_Configs/                       # Training configurations
│   ├── base_track_map_fp32.py       # FP32 baseline
│   ├── base_track_map_fp16.py       # FP16 baseline
│   └── base_track_map_flashattn.py  # FP16 + FlashAttention-2
│
├── 03_Logs/                          # Complete training logs (6 epochs)
│   ├── fp32_test.log                # FP32 baseline (1144 KB)
│   ├── fp16_test.log                # FP16 baseline (1144 KB)
│   └── flashattn_test_6epochs.log   # FP16+FA2 (1144 KB)
│
├── 04_Analysis_Scripts/              # Performance analysis tools
│   ├── generate_6epochs_comparison.py   # Main comparison script
│   ├── generate_simple_table.py         # 3-epoch analysis
│   └── add_speedup_column.py            # CSV enhancement
│
├── 05_Results/                       # Analysis results
│   ├── comparison_6epochs_15iter.csv    # 50 samples (every 15 iters)
│   └── comparison_with_speedup.csv      # 3-epoch data with speedup
│
├── 06_Documentation/                 # Complete documentation
│   ├── UniAD_FlashAttention2_Complete_Analysis_6Epochs.md  # Full report
│   ├── UniAD_Architecture_Complete.md                       # System architecture
│   └── DEPLOYMENT_GUIDE.md                                  # Deployment manual
│
└── README.md                         # This file
```

---

## 🚀 端到端完整安装指南

### 前提条件

- **硬件**：显存 ≥40GB 的 NVIDIA GPU（推荐 A100/H100）
- **操作系统**：Linux（推荐 Ubuntu 20.04/22.04），或装有 WSL2 的 Windows
- **CUDA**：11.8 或 12.x
- **Python**：3.8 或 3.9

---

## 📋 分步部署（完整流程）

### 第 1 步：搭建基础环境

```bash
# Create conda environment
conda create -n uniad_fa2 python=3.8 -y
conda activate uniad_fa2

# Install PyTorch (CUDA 11.8 example)
pip install torch==2.0.1 torchvision==0.15.2 --index-url https://download.pytorch.org/whl/cu118

# Or for CUDA 12.1
# pip install torch==2.0.1 torchvision==0.15.2 --index-url https://download.pytorch.org/whl/cu121

# Verify CUDA availability
python -c "import torch; print(f'CUDA Available: {torch.cuda.is_available()}, Version: {torch.version.cuda}')"
```

### 第 2 步：克隆 UniAD 原始仓库

```bash
# Clone official UniAD repository
git clone https://github.com/OpenDriveLab/UniAD.git
cd UniAD

# Checkout stable branch (v2.0 recommended)
git checkout v2.0

# Record the path for later
export UNIAD_ROOT=$(pwd)
echo "UniAD installed at: $UNIAD_ROOT"
```

### 第 3 步：安装 UniAD 依赖

```bash
cd $UNIAD_ROOT

# Install MMCV (critical: match your CUDA version)
# For CUDA 11.8
pip install mmcv-full==1.6.0 -f https://download.openmmlab.com/mmcv/dist/cu118/torch2.0/index.html

# For CUDA 12.1
# pip install mmcv-full==1.6.0 -f https://download.openmmlab.com/mmcv/dist/cu121/torch2.0/index.html

# Install MMDetection
pip install mmdet==2.28.2

# Install MMSegmentation
pip install mmsegmentation==0.30.0

# Install MMDetection3D
git clone https://github.com/open-mmlab/mmdetection3d.git
cd mmdetection3d
git checkout v1.0.0rc6
pip install -e .
cd ..

# Install other dependencies
pip install yapf==0.40.1 einops lyft_dataset_sdk networkx==2.2 numba==0.53.0 numpy pandas plyfile scikit-image tensorboard trimesh==2.35.39

# Verify installation
python -c "import mmcv; import mmdet; import mmdet3d; print('✓ All MM packages installed')"
```

### 第 4 步：下载 NuScenes 数据集（测试时可选）

```bash
# Create data directory
mkdir -p $UNIAD_ROOT/data/nuscenes

# Download from https://www.nuscenes.org/download
# Required files:
# - Full dataset (v1.0) trainval: ~300GB
# Or for quick testing:
# - Mini dataset: ~5GB

# Extract to data/nuscenes/
# Expected structure:
# data/nuscenes/
# ├── maps/
# ├── samples/
# ├── sweeps/
# ├── v1.0-trainval/
# └── v1.0-test/ (optional)

# Prepare data (run from UniAD root)
cd $UNIAD_ROOT
python tools/create_data.py nuscenes --root-path ./data/nuscenes --out-dir ./data/nuscenes --extra-tag nuscenes
```

### 第 5 步：安装 FlashAttention-2

```bash
# Install FlashAttention (required for FA2 config)
pip install flash-attn>=2.4.2 --no-build-isolation

# This may take 5-10 minutes to compile
# Verify installation
python -c "import flash_attn; print(f'FlashAttention version: {flash_attn.__version__}')"
```

### 第 6 步：把 FlashAttention 代码部署到 UniAD

**方案 A：自动部署（推荐）**

```bash
# Extract this delivery package
cd /path/to/UniAD_FlashAttention2_Delivery

# Run deployment script
./deploy.sh $UNIAD_ROOT

# Or on Windows PowerShell:
# .\deploy.ps1 -UniadRoot "C:\path\to\UniAD"
```

**方案 B：手动部署**

```bash
cd /path/to/UniAD_FlashAttention2_Delivery

# Copy FlashAttention module
cp 01_Code/flash_attention.py $UNIAD_ROOT/projects/mmdet3d_plugin/uniad/modules/
cp 01_Code/__init__.py $UNIAD_ROOT/projects/mmdet3d_plugin/uniad/modules/

# Copy configuration files
cp 02_Configs/base_track_map_fp32.py $UNIAD_ROOT/projects/configs/stage1_track_map/
cp 02_Configs/base_track_map_fp16.py $UNIAD_ROOT/projects/configs/stage1_track_map/
cp 02_Configs/base_track_map_flashattn.py $UNIAD_ROOT/projects/configs/stage1_track_map/

echo "✓ FlashAttention module deployed"
```

### 第 7 步：验证安装

```bash
cd $UNIAD_ROOT

# Test import
python -c "from projects.mmdet3d_plugin.uniad.modules import FlashMultiheadAttention; print('✓ FlashAttention module registered')"

# Check config files
ls -lh projects/configs/stage1_track_map/base_track_map_*.py
```

```bash
cd $UNIAD_ROOT

# Single GPU training

# Option 1: FP32 Baseline
python tools/train.py projects/configs/stage1_track_map/base_track_map_fp32.py \
    --work-dir work_dirs/stage1_fp32

# Option 2: FP16 Baseline
python tools/train.py projects/configs/stage1_track_map/base_track_map_fp16.py \
    --work-dir work_dirs/stage1_fp16

# Option 3: FP16 + FlashAttention-2 (Recommended)
python tools/train.py projects/configs/stage1_track_map/base_track_map_flashattn.py \
    --work-dir work_dirs/stage1_flashattn
```

### 第 9 步：多 GPU 训练（可选）

```bash
cd $UNIAD_ROOT

# 2 GPUs
bash tools/uniad_dist_train.sh \
    projects/configs/stage1_track_map/base_track_map_flashattn.py 2 \
    --work-dir work_dirs/stage1_flashattn_2gpu

# 8 GPUs (Recommended for production)
bash tools/uniad_dist_train.sh \
    projects/configs/stage1_track_map/base_track_map_flashattn.py 8 \
    --work-dir work_dirs/stage1_flashattn_8gpu
```

```bash
# Copy your training logs to analysis directory
cd /path/to/UniAD_FlashAttention2_Delivery

# Place logs in 03_Logs/
cp $UNIAD_ROOT/work_dirs/stage1_flashattn/train.log 03_Logs/my_flashattn_test.log

# Run comparison analysis
python 04_Analysis_Scripts/generate_6epochs_comparison.py

# Expected output: Console tables + CSV file
# Check: comparison_6epochs_15iter.csv
```

---

## 🔧 环境配置参考

### 完整依赖列表

```bash
# Core ML frameworks
torch==2.0.1
torchvision==0.15.2
flash-attn>=2.4.2

# OpenMMLab ecosystem
mmcv-full==1.6.0
mmdet==2.28.2
mmsegmentation==0.30.0
mmdet3d==1.0.0rc6

# Utilities
yapf==0.40.1
einops
lyft_dataset_sdk
networkx==2.2
numba==0.53.0
numpy
pandas
plyfile
scikit-image
tensorboard
trimesh==2.35.39
```

### 快速验证环境

```bash
# Run this to verify everything is installed correctly
python -c "
import torch
import mmcv
import mmdet
import mmdet3d
import flash_attn

print('✓ PyTorch:', torch.__version__)
print('✓ CUDA Available:', torch.cuda.is_available())
print('✓ MMCV:', mmcv.__version__)
print('✓ MMDet:', mmdet.__version__)
print('✓ MMDet3D:', mmdet3d.__version__)
print('✓ FlashAttention:', flash_attn.__version__)
print('\n✅ All dependencies installed correctly!')
"
```

---

## 📝 快速上手汇总（TL;DR）

```bash
# 1. Setup environment
conda create -n uniad_fa2 python=3.8 -y && conda activate uniad_fa2
pip install torch==2.0.1 torchvision==0.15.2 --index-url https://download.pytorch.org/whl/cu118

# 2. Clone UniAD
git clone https://github.com/OpenDriveLab/UniAD.git && cd UniAD
git checkout v2.0

# 3. Install dependencies
pip install mmcv-full==1.6.0 -f https://download.openmmlab.com/mmcv/dist/cu118/torch2.0/index.html
pip install mmdet==2.28.2 mmsegmentation==0.30.0
git clone https://github.com/open-mmlab/mmdetection3d.git && cd mmdetection3d && git checkout v1.0.0rc6 && pip install -e . && cd ..
pip install yapf==0.40.1 einops lyft_dataset_sdk networkx==2.2 numba==0.53.0 numpy pandas plyfile scikit-image tensorboard trimesh==2.35.39
pip install flash-attn>=2.4.2 --no-build-isolation

# 4. Deploy FlashAttention code
cd /path/to/UniAD_FlashAttention2_Delivery
./deploy.sh $(pwd)/../UniAD

# 5. Prepare dataset (download NuScenes first)
cd ../UniAD
python tools/create_data.py nuscenes --root-path ./data/nuscenes --out-dir ./data/nuscenes --extra-tag nuscenes

# 6. Start training
python tools/train.py projects/configs/stage1_track_map/base_track_map_flashattn.py
```

---

## 📊 已验证的性能指标

### 单 GPU（H100）- 6 个 epoch 平均值

| 配置 | 每次迭代耗时 | Loss | 显存 | 相对 FP32 的加速比 |
|--------------|-----------|------|--------|-----------------|
| **FP32** | 4.1169s | 115.67 | 48.32 GB | 1.000x（基线） |
| **FP16** | 3.2740s | 97.78 | 41.20 GB | **1.257x** |
| **FP16+FA2** | 3.1907s | 93.69 | 39.91 GB | **1.290x** |

**主要成果**：
- ✅ 比 FP32 基线**快 29.0%**
- ✅ 比 FP16 基线**快 2.6%**  
- ✅ **显存减少 17.4%**（节省 8.41 GB）
- ✅ **loss 收敛更好**（93.69 vs 97.78）
- ✅ **6 个 epoch 间表现稳定**（范围 1.287x-1.295x）

### 多 GPU 性能估算

| GPU 数量 | FP16 加速比 | FP16+FA2 加速比 | FA2 额外收益 |
|------|--------------|------------------|---------------------|
| 1 个 GPU | 1.257x | 1.290x | +2.6% |
| 8 个 GPU | 1.257x | ~1.38x | **+10%** |
| 16 个 GPU | 1.257x | ~1.45x | **+15%** |

**注**：多 GPU 的收益来自通信开销的降低和更大的 batch size。

---

## 📖 文档导读

### 快速落地
👉 阅读：`06_Documentation/DEPLOYMENT_GUIDE.md`
- 分步部署说明
- 常见问题排查
- 多 GPU 训练配置

### 性能分析
👉 阅读：`06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md`
- 完整的 6 个 epoch 性能分析
- ROI 计算与成本节省
- 生产部署建议

### 了解架构
👉 阅读：`06_Documentation/UniAD_Architecture_Complete.md`
- UniAD 组件完整拆解（50+ 个模块）
- FlashAttention 的集成范围
- 调用链与数据流

---

## 🔧 文件使用说明

### 01_Code/ - 核心实现

**flash_attention.py**（359 行）：
```python
class FlashMultiheadAttention(BaseModule):
    """
    FlashAttention-2 optimized multi-head attention.
    
    Key Features:
    - Fused attention kernel (flash_attn_qkvpacked_func)
    - Reduced HBM memory access
    - batch_first=False support for UniAD
    """
```

**部署**：
```bash
# Place in UniAD module directory
cp flash_attention.py <UniAD>/projects/mmdet3d_plugin/uniad/modules/
cp __init__.py <UniAD>/projects/mmdet3d_plugin/uniad/modules/
```

### 02_Configs/ - 训练配置

**base_track_map_fp32.py**（591 行）：
- 全程 FP32 精度训练
- 基线配置
- 不使用 FlashAttention

**base_track_map_fp16.py**（继承自 fp32）：
- FP16 混合精度
- 动态 loss scaling
- 优化了显存占用

**base_track_map_flashattn.py**（继承自 base）：
- FP16 + FlashAttention-2
- 固定 loss_scale=512
- 优化了 decoder 的 self-attention（6 层）

**部署**：
```bash
cp base_track_map_*.py <UniAD>/projects/configs/stage1_track_map/
```

### 03_Logs/ - 训练日志

**完整的 6 个 epoch 日志**（每个 1144 KB）：
- 每个 epoch 323 次迭代 × 6 个 epoch
- 包含耗时、loss 和梯度范数
- 用于性能验证

**用法**：
```bash
# Analyze logs with provided scripts
python 04_Analysis_Scripts/generate_6epochs_comparison.py
```

### 04_Analysis_Scripts/ - 性能分析工具

**generate_6epochs_comparison.py**：
- 解析全部 3 份训练日志
- 每 15 次迭代采样一次
- 生成 CSV 和控制台表格
- 计算加速比

**运行**：
```bash
python generate_6epochs_comparison.py
# Output: comparison_6epochs_15iter.csv
```

**generate_simple_table.py**：
- 每 10 次迭代采样一次
- 用于 3 个 epoch 的分析
- 输出格式更简单

**add_speedup_column.py**：
- 给已有的 CSV 添加加速比列
- 计算 FP16/FP32、FA2/FP32、FA2/FP16 的比值

### 05_Results/ - 分析结果

**comparison_6epochs_15iter.csv**（50 行 × 13 列）：
```
Epoch,Iter,FP32_Time,FP16_Time,FA2_Time,FP16_Speedup_vs_FP32,FA2_Speedup_vs_FP32,FA2_Speedup_vs_FP16,FP32_Loss,FP16_Loss,FA2_Loss,FP32_Grad,FP16_Grad,FA2_Grad
1,30,4.0810,3.2420,3.1590,1.259,1.292,1.026,181.59,150.84,135.89,116.24,149.32,136.23
...
```

**comparison_with_speedup.csv**（3 个 epoch 的数据）：
- 早期训练阶段的历史分析
- 每 10 次迭代采样一次

---

## ✅ 验证清单

部署到生产环境之前，请确认：

- [ ] **环境配置**
  - [ ] 已安装 PyTorch 2.0+
  - [ ] 已配置 CUDA 12.x
  - [ ] 已安装 FlashAttention 2.4.2+（`pip list | grep flash-attn`）
  - [ ] 已满足 MMDetection3D 的依赖

- [ ] **代码部署**
  - [ ] `flash_attention.py` 已放到 `projects/mmdet3d_plugin/uniad/modules/` 下
  - [ ] `__init__.py` 已更新，注册了 FlashMultiheadAttention
  - [ ] 配置文件已放到 `projects/configs/stage1_track_map/` 下

- [ ] **功能测试**
  - [ ] 每种配置各跑 1 个 epoch
  - [ ] 在日志中检查 FlashAttention 的初始化信息
  - [ ] 确认没有 CUDA 错误或 OOM 问题

- [ ] **性能验证**
  - [ ] FP32 速度为 ~4.1s/iter
  - [ ] FP16 速度为 ~3.3s/iter（加速 1.25x）
  - [ ] FA2 速度为 ~3.2s/iter（加速 1.29x）
  - [ ] 显存占用：FP32≈48GB，FP16≈41GB，FA2≈40GB

- [ ] **生产就绪**
  - [ ] 已验证 loss 收敛（与基线相差在 ±10% 以内）
  - [ ] 梯度范数稳定（没有梯度爆炸）
  - [ ] 多 epoch 训练全程没有报错
  - [ ] 已在验证集上测试最终模型的精度

---

## 🐛 常见问题与解决方法

### 问题 1：ModuleNotFoundError: flash_attn

**报错**：
```
ModuleNotFoundError: No module named 'flash_attn'
```

**解决方法**：
```bash
pip install flash-attn>=2.4.2 --no-build-isolation
```

**备选方案**：如果 FlashAttention 安装失败，改用 FP16 基线配置。

### 问题 2：CUDA 显存不足

**报错**：
```
RuntimeError: CUDA out of memory. Tried to allocate X GB
```

**解决方法**：
```python
# Option 1: Enable gradient checkpointing (modify config)
model = dict(
    pts_bbox_head=dict(
        transformer=dict(decoder=dict(with_cp=True))
    )
)

# Option 2: Reduce batch size (if using batch>1)
data = dict(samples_per_gpu=1)

# Option 3: Use FP32 config (requires more memory but verify setup)
```

### 问题 3：Loss 发散

**现象**：loss 变成 NaN，或者急剧上升

**解决方法**：
```python
# Option 1: Use dynamic loss scaling (in config)
fp16 = dict(loss_scale='dynamic')

# Option 2: Lower learning rate
optimizer = dict(lr=1e-4)  # Default is 2e-4

# Option 3: Check data loading (corrupted data can cause NaN)
```

### 问题 4：加速比低于预期

**可能原因**：
- Batch size = 1（batch 越大，FlashAttention 的收益越明显）
- 只用了单 GPU（多 GPU 的收益更大）
- CPU 瓶颈（数据加载太慢）

**检查**：
```bash
# Check GPU utilization
nvidia-smi dmon -s u -d 1

# Should show >90% utilization during training
```

## 并入本目录的早期内容

2026 年 12 月 7 日之前，下面这些目录都是独立项目。它们各自保留原来的 README 和文件；其中的日期、版本和结果都以原项目为准。

- [VAD-Training/](VAD-Training/)：VAD：面向自动驾驶感知的向量化场景表征
