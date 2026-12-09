# Azure AI Foundry 上的 MedImageParse：2D/3D 医学影像分割 Web 应用与 BiomedParse v2 微调

[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-MedImageParse%202D%2F3D%20%C2%B7%20BiomedParse%20v2%20(371M)-0078D4)](#目的)
[![平台](https://img.shields.io/badge/%E5%B9%B3%E5%8F%B0-Azure%20AI%20Foundry%20%C2%B7%20App%20Service%20B1-0078D4)](#结果-2通过-bicep-与-azd-部署到-azure)
[![微调](https://img.shields.io/badge/%E5%BE%AE%E8%B0%83-Azure%20NV36ads%20A10%20v5%20%C2%B7%2024%20GB-0078D4)](#结果-32d-ct-器官微调将-dice-从-425-提升至-910)
[![验证时间](https://img.shields.io/badge/%E9%AA%8C%E8%AF%81%E6%97%B6%E9%97%B4-2024%20%E5%B9%B4%2012%20%E6%9C%88%20--%202025%20%E5%B9%B4%2010%20%E6%9C%88-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-24%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](readme.md)

## 目的

医疗影像团队试用微软 MedImageParse 模型时，通常需要两套配套能力：一个支持自然语言提示词、多用户隔离配置的前端界面去调用部署在 Azure AI Foundry 上的 2D 和 3D 分割端点；以及在预训练 BiomedParse v2 权重对特定器官精度不足时，用自有标注数据微调模型的训练脚本。本目录汇集了这两部分内容（2026 年 12 月 7 日之前 [`BiomedParse-Fine-Tuning/`](BiomedParse-Fine-Tuning/) 曾是独立项目，现并入此处并保留原 README、脚本与图像；它被《边缘侧AI小模型训练、优化与部署》[第 7 章 Vision-Language Models](../../Code-of-Book-Edge-AI/Chapter7-Vision-Language-Models/README-CN.md#书中代码清单与项目副本) 引用）。代码与实验记录回答四个问题：

1. Streamlit Web 应用如何用自然语言调用 Azure AI Foundry 上的 MedImageParse 2D 和 3D 端点，并实现多用户登录与端点配置隔离？
2. 在 Azure 上部署 MedImageParse 模型与这套 Web 应用，需要哪些基础设施和前置条件？
3. 预训练 BiomedParse v2 在自定义 2D CT 器官切片上精度不足时，全参数微调能把分割 Dice 提高多少？
4. 对 CT 体数据中的 3D 肾上腺小器官做 3D 微调，Dice 能提高多少？

实证结果在[实现效果](#实现效果)，可复现命令在[操作步骤](#操作步骤)。完整说明见 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md)（由原根目录 README 移入）、[`docs/model-deployment-guide_CN.md`](docs/model-deployment-guide_CN.md)（Azure AI Foundry 2D/3D 模型部署）、[`docs/deployment-guide_CN.md`](docs/deployment-guide_CN.md)（`azd` 与 App Service 运维）、[`docs/TESTING_CN.md`](docs/TESTING_CN.md)（离线测试范围），以及 [`BiomedParse-Fine-Tuning/README-CN.md`](BiomedParse-Fine-Tuning/README-CN.md)（完整 2D/3D 训练日志与原理说明）。

开始之前要知道四点：

- **时间与版本范围。** BiomedParse v2 微调实验于 2024 年 12 月在 Azure `Standard_NV36ads_A10_v5`（NVIDIA A10 24 GB）上验证；Azure AI Foundry 模型与应用部署指南标注为 2025 年 10 月（版本 1.0.0）；本目录在 `david-share` 中的最早提交日期为 2026 年 6 月 15 日，2026 年 12 月 7 日并入 `BiomedParse-Fine-Tuning/` 并保留所有书中引用路径（`readme.md`、`README-CN.md`、`BiomedParse-Fine-Tuning/`）。
- **必须使用付费订阅与 Hub 型项目。** 部署 MedImageParse 2D 与 3D 模型需要付费 Azure 订阅（免费和试用订阅会失败）以及 Azure AI Foundry 中基于 Hub 的项目（不支持独立项目），同时需要资源组级别的 `Azure AI Developer` 角色和存储账户公网访问权限。
- **原始代码与旧文档中的已知差异。** `user_auth.py` 创建的默认 `admin` 密码为 `admin123`（旧版 README 写成 `admin123!`），`infra/modules/app-service.bicep` 中的 `ADMIN_PASSWORD` 环境变量（`ChangeThisPassword123!`）并未被 `user_auth.py` 或 `app_clean.py` 读取；依赖文件位于根目录 `requirements.txt`（仓库中无 `src/` 目录，但 `.github/workflows/azure-deploy.yml` 仍指向 `src/requirements.txt`）；旧版 README 提及的 `+81%` 提升在 `BiomedParse-Fine-Tuning/README.md` 原始记录中查无对应数据，本页只采用章节实测数据（2D 平均 `+48.5%`、单张最高 `+62.8%`，3D 平均 `+16.3%`）。
- **持续计费与生产安全。** 已部署的实时 ML 端点（推荐 `Standard_DS3_v2`，Sweden Central 估算约 `$0.27`/小时，约 `$197`/月）与 `B1` App Service Plan（估算约 `$13`/月）在删除前持续计费。当前 `infra/main.bicep` 未编排 Microsoft Entra ID 或 Key Vault，面向生产使用前需自行补齐 IP 白名单或外部认证。

## 实现效果

按工作的先后顺序，四个结果：

1. [带多用户登录的 Streamlit 2D/3D 分割 Web 应用](#结果-1带多用户登录的-streamlit-2d3d-分割-web-应用)：`app_clean.py` 与 `user_auth.py` 基于 `5` 个固定版本依赖提供双语界面，支持 `1024` × `1024` 2D 缩放、`16` 个生物医学类别、`300` 秒请求超时与 `348` 字节 NIfTI 文件头校验。
2. [通过 Bicep 与 azd 部署到 Azure](#结果-2通过-bicep-与-azd-部署到-azure)：`infra/main.bicep` 编排 Linux `B1` App Service Plan（估算约 `$13`/月）、端口 `8000` + TLS `1.2` 的 Python `3.11` Web 应用，以及保留 `30` 天的 Log Analytics，`azd up` 约 `5`-`7` 分钟；前置部署的 MedImageParse 端点推荐 `Standard_DS3_v2`（约 `$0.27`/小时，约 `$197`/月）。
3. [2D CT 器官微调将 Dice 从 42.5% 提升至 91.0%](#结果-32d-ct-器官微调将-dice-从-425-提升至-910)：在 `72` 张训练切片和 `18` 张测试切片上保持 `0`-`255` 像素输入，全参数微调 BiomedParse v2（`371M` 参数），平均 Dice 提高 `48.5` 个百分点（`slice025` 左肾单张提高最多，为 `62.8` 个百分点，从 `34.9%` 升至 `97.7%`）。
4. [3D 肾上腺微调将 Dice 从 73.9% 提升至 90.2%](#结果-43d-肾上腺微调将-dice-从-739-提升至-902)：冻结 backbone 并启用带梯度前向传播，在 `30` 层 CT 切片（`512` × `512`）上训练 `100` 轮，平均 Dice 提高 `16.3` 个百分点（左肾上腺 `70.8%` 升至 `87.7%`，右肾上腺 `76.9%` 升至 `92.6%`）。

数据来源：结果 1 和结果 2 直接核自 [`app_clean.py`](app_clean.py)、[`user_auth.py`](user_auth.py)、[`requirements.txt`](requirements.txt)、[`azure.yaml`](azure.yaml)、[`infra/main.bicep`](infra/main.bicep)、[`infra/modules/app-service.bicep`](infra/modules/app-service.bicep)、[`infra/modules/monitor.bicep`](infra/modules/monitor.bicep)、[`docs/model-deployment-guide_CN.md`](docs/model-deployment-guide_CN.md)、[`docs/deployment-guide_CN.md`](docs/deployment-guide_CN.md) 与 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md)（更新于 2025 年 10 月）。结果 3 和结果 4 来自 2024 年 12 月在 Azure `Standard_NV36ads_A10_v5`（NVIDIA A10 24 GB）上完成的实验，完整日志见 [`BiomedParse-Fine-Tuning/README-CN.md`](BiomedParse-Fine-Tuning/README-CN.md)，对应脚本为 [`finetune_2d.py`](BiomedParse-Fine-Tuning/finetune_2d.py)、[`finetune_3d.py`](BiomedParse-Fine-Tuning/finetune_3d.py)、[`visualize_2d.py`](BiomedParse-Fine-Tuning/visualize_2d.py) 和 [`visualize_3d.py`](BiomedParse-Fine-Tuning/visualize_3d.py)。覆盖语法、`UserManager` 逻辑、AST 静态契约、基础设施配置与 Dice 复算的离线测试说明见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：带多用户登录的 Streamlit 2D/3D 分割 Web 应用

`app_clean.py`（1,734 行）与 `user_auth.py`（159 行）基于 5 个固定版本依赖（`streamlit==1.31.0`、`Pillow==10.2.0`、`matplotlib==3.8.3`、`numpy==1.26.4`、`nibabel==5.2.1`）提供应用内登录页与中英双语（`中文` / `English`）分割界面。

- **多用户认证与配置隔离。** `user_auth.UserManager` 将 SHA-256 密码哈希与每用户的端点配置存入 `~/.medimageparse_users.json`，默认创建密码为 `admin123` 的 `admin` 管理员，校验用户名长度 >= 3、密码长度 >= 6，禁止删除 `admin`，并在 JSON 文件损坏时回退重建默认账户。
- **2D 推理链路（`MedImageParse (2D)`）。** 支持 PNG、JPG、JPEG、BMP、TIFF；按纵横比等比缩放并居中填充至 `1024` × `1024` 黑色画布（`LANCZOS`）；按 `50`-`100`（默认 `85`）JPEG 质量压缩并 Base64 编码，按 `{"input_data": {"columns": ["image", "text"], "index": [0], "data": [[image_base64, text_prompt]]}}` 携带 `Bearer` 令牌发送请求，超时 `300` 秒；支持用 `&` 分隔多目标并归类至 16 个生物医学类别；兼容标准图像或原始 `uint8` 掩码数组（`1024` × `1024`、`512` × `512`、正方形或去掉 3 字节头的 `1024` × `1024`），支持下载 PNG 掩码和原始 JSON。2D 示例图：[`test_images/heart.png`](test_images/heart.png)（`97,443` 字节）。
- **3D 推理链路（`MedImageParse 3D`）。** 支持 `.nii`、`.nii.gz`、`.gz`；对空文件或小于 `348` 字节的文件发出告警；调用 `nibabel` 渲染轴位（Axial）、冠状位（Coronal）、矢状位（Sagittal）三视图和交互式切片浏览器；解码 Base64 NIfTI 响应并自动转置匹配维度，最多同屏展示 `8` 组原始/掩码/叠加对比切片（降级时最多 `16` 张掩码切片），支持导出 `segmentation_3d_result.json`。3D 示例体数据：[`test_images/chris_t1.nii.gz`](test_images/chris_t1.nii.gz)（Git LFS 指针，原文件 `4,183,263` 字节）。

| 临床影像领域 | `app_clean.py` 支持的影像模态与预设提示词示例 |
|---|---|
| 眼科 | 2D 眼底 PNG/JPG：`retinal vessels`、`optic disc`、`macula`、`diabetic retinopathy lesions & microaneurysms & hemorrhages` |
| 病理科 | 2D 病理切片 PNG/JPG：`neoplastic cells & inflammatory cells`、`tumor tissue & necrosis`、`histology structure` |
| 放射科 | 2D X 光/CT 切片与 3D NIfTI 体数据：`liver`、`liver & kidney & pancreas`、`pulmonary nodule`、`tumor core` |
| 神经科 | 3D NIfTI 脑部 MRI/CT 体数据：`brain anatomies`、`brain tumor`、`brain hemorrhage` |

边界：本目录未保存实时调用 Azure AI Foundry 端点的响应日志；运行 `app_clean.py` 时需在侧边栏填入真实 REST Endpoint URL 和 Primary Key（或设置环境变量 `AI_FOUNDRY_MedImageParse2D_ENDPOINT`、`AI_FOUNDRY_MedImageParse2D_KEY`、`AI_FOUNDRY_MedImageParse3D_ENDPOINT`、`AI_FOUNDRY_MedImageParse3D_KEY`）。

### 结果 2：通过 Bicep 与 azd 部署到 Azure

[`azure.yaml`](azure.yaml) 将服务 `web`（`language: python`、`host: appservice`）绑定到订阅级模板 [`infra/main.bicep`](infra/main.bicep)。先在 Azure AI Foundry 部署 2D 和 3D 模型（每个约 `5`-`10` 分钟，见 [`docs/model-deployment-guide_CN.md`](docs/model-deployment-guide_CN.md)），再执行 `azd up` 约 `5`-`7` 分钟完成 Web 栈编排（[`docs/deployment-guide_CN.md`](docs/deployment-guide_CN.md) 记为 `5`-`10` 分钟）。

| 资源层与组件 | 仓库中的实际配置 | 依据文件 |
|---|---|---|
| 模型端点（`medimageparse-2d`、`medimageparse-3d`） | 基于 Hub 的 Azure AI Foundry 项目；实时端点可选 `Standard_DS2_v2`（约 `$0.14`/小时，约 `$102`/月）、推荐 `Standard_DS3_v2`（约 `$0.27`/小时，约 `$197`/月）或 `Standard_DS4_v2`（约 `$0.54`/小时，约 `$394`/月），按 Sweden Central 估算 | [`docs/model-deployment-guide_CN.md`](docs/model-deployment-guide_CN.md) |
| App Service Plan（`asp-<env>`） | Linux `B1` Basic，1 个实例，`reserved: true`，估算约 `$13`/月（备选 `S1` 约 `$70`、`P0v3` 约 `$100`、`P1v2` 约 `$146`） | [`infra/modules/app-service.bicep`](infra/modules/app-service.bicep)、[`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) |
| Web App（`app-<env>-<unique>`） | `PYTHON|3.11`、`httpsOnly: true`、`minTlsVersion: '1.2'`、`alwaysOn: true`、`ftpsState: 'Disabled'`、SystemAssigned Managed Identity、启动命令 `python -m streamlit run app_clean.py --server.port=8000 --server.address=0.0.0.0`、健康检查 `/healthz`、HTTP 日志保留 `7` 天 | [`infra/modules/app-service.bicep`](infra/modules/app-service.bicep) |
| 监控组件（`log-<env>`、`appi-<env>`） | Log Analytics `PerGB2018`（保留 `30` 天，日上限 `1` GB）+ Application Insights（`web`） | [`infra/modules/monitor.bicep`](infra/modules/monitor.bicep) |

边界：[`docs/deployment-guide_CN.md`](docs/deployment-guide_CN.md) 仍保留了早期版本的 Key Vault 和 Entra ID 说明，而当前 `infra/main.bicep` 只部署资源组、Log Analytics、Application Insights、App Service Plan 与 App Service（[`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 记录已为简化部署移除 Entra ID）。

### 结果 3：2D CT 器官微调将 Dice 从 42.5% 提升至 91.0%

<img src="BiomedParse-Fine-Tuning/images/biomedparse_2d_comparison.png" width="900" alt="BiomedParse-Fine-Tuning/visualize_2d.py 生成的 6 行 4 列 2D CT 器官分割对比图：原始输入、绿色医生标注、橙色微调前模型结果（Dice 37.0% 至 53.7%）与青色微调后模型结果（Dice 68.7% 至 97.7%）。图上没有标切片名和器官名；按微调后的 Dice 看，各行依次是下表的 6 张测试切片：slice025 左肾、slice025 右肾、slice030 左肾、slice030 肝脏、slice030 右肾和 slice035 左肾。">

图中展示的是 2024 年 12 月在 Azure `Standard_NV36ads_A10_v5`（NVIDIA A10 `24` GB）上对 BiomedParse v2（`371M` 参数，`biomedparse_v2.ckpt` `4.4` GB）全参数微调前（橙色）与微调后（青色）在 6 张 CT 测试切片上的分割掩码与 Dice 分数对比。该图由作者脚本 [`BiomedParse-Fine-Tuning/visualize_2d.py`](BiomedParse-Fine-Tuning/visualize_2d.py) 生成。图上标的 Dice 来自该脚本自己的一次评估（微调前 `37.0%` 至 `53.7%`，微调后 `68.7%` 至 `97.7%`）；下表是 `BiomedParse-Fine-Tuning/README-CN.md` 记录的数值（微调前 `34.9%` 至 `53.2%`）。

| 测试切片 | 文本提示词 | 微调前 Dice | 微调后 Dice | Dice 提升 |
|---|---|---|---|---|
| `slice025` | `left kidney` | `34.9%` | `97.7%` | `+62.8%` |
| `slice025` | `right kidney` | `47.6%` | `97.5%` | `+50.0%` |
| `slice030` | `left kidney` | `41.7%` | `95.9%` | `+54.2%` |
| `slice030` | `liver` | `53.2%` | `92.0%` | `+38.8%` |
| `slice030` | `right kidney` | `39.8%` | `94.2%` | `+54.4%` |
| `slice035` | `left kidney` | `37.9%` | `68.7%` | `+30.8%` |
| **平均（6 张切片）** | — | **`42.5%`** | **`91.0%`** | **`+48.5%`** |

[`BiomedParse-Fine-Tuning/README-CN.md`](BiomedParse-Fine-Tuning/README-CN.md) 记录的训练日志摘要（72 张训练切片、18 张测试切片、保持 `0`-`255` Float32 原始像素、AdamW `lr=1e-5`、`weight_decay=0.01`、Dice Loss、FP16 AMP、`batch_size=1`）：

```text
[1/4] Loading model...
   Loaded 1050/1050 params
[2/4] Loading data...
   Train: 72, Test: 18
   Sample input range: 0 - 255
[3/4] Evaluating ORIGINAL model...
   Original Dice: 42.5%
[4/4] Training for 30 epochs...
Epoch   1: Loss=0.7854
Epoch  10: Loss=0.3012, Dice=68.4%
Epoch  20: Loss=0.1535, Dice=85.4%
Epoch  30: Loss=0.1359, Dice=91.0%
DONE! Original: 42.5% -> Best: 91.0%
Improvement: +48.5%
```

边界：输入像素必须保持 `0`-`255`（不可除以 `255.0`），并从文件名提取完整器官名（`slice025_left_kidney.png` -> `"left kidney"`）才能收敛。[`BiomedParse-Fine-Tuning/finetune_2d.py`](BiomedParse-Fine-Tuning/finetune_2d.py) 脚本中的 `NUM_EPOCHS` 设为 `100`，而 `BiomedParse-Fine-Tuning/README-CN.md` 日志记录了 `30` 轮；训练耗时未记录。

### 结果 4：3D 肾上腺微调将 Dice 从 73.9% 提升至 90.2%

<img src="BiomedParse-Fine-Tuning/images/biomedparse_3d_comparison.png" width="900" alt="BiomedParse-Fine-Tuning/visualize_3d.py 生成的 2 行 4 列 3D CT 肾上腺分割对比图：输入切片、绿色医生标注、微调前模型结果（第 1 行 70.8%、第 2 行 76.9%）与微调后模型结果（第 1 行 87.7%、第 2 行 92.6%），绿色为正确预测、红色为假阳性、橙色为漏检体素。图上没有标器官名；visualize_3d.py 把左肾上腺（Left Adrenal Gland）画在第 1 行，把右肾上腺（Right Adrenal Gland）画在第 2 行。">

图中展示的是 `CT_AMOS_amos_0018.npz`（第 `15`-`45` 层共 `30` 层切片，输入张量 `[1, 30, 512, 512]`，范围 `0`-`255`；左肾上腺 `1,247` 体素，右肾上腺 `892` 体素）在冻结 backbone 并启用带梯度的 `forward_eval_with_grad` 训练 `100` 轮前后的最优切片叠加对比。该图由作者脚本 [`BiomedParse-Fine-Tuning/visualize_3d.py`](BiomedParse-Fine-Tuning/visualize_3d.py) 于 2024 年 12 月生成。

| 目标 3D 器官 | 标注体素数 | 微调前 Dice | 微调后 Dice | Dice 提升 |
|---|---|---|---|---|
| 左肾上腺（Left adrenal gland） | `1,247` | `70.8%` | `87.7%` | `+16.9%` |
| 右肾上腺（Right adrenal gland） | `892` | `76.9%` | `92.6%` | `+15.7%` |
| **平均（2 个器官）** | — | **`73.9%`** | **`90.2%`** | **`+16.3%`** |

[`BiomedParse-Fine-Tuning/README-CN.md`](BiomedParse-Fine-Tuning/README-CN.md) 记录的训练日志摘要：

```text
[2/4] Loading data...
   Input shape: torch.Size([1, 30, 512, 512]), range: 0-255
   Left adrenal: 1247 voxels
   Right adrenal: 892 voxels
[3/4] Evaluating ORIGINAL model...
   Left Adrenal: 70.8%
   Right Adrenal: 76.9%
   Average: 73.9%
[4/4] Training for 100 epochs...
Epoch  10: Loss=0.4521, Dice=75.6%
Epoch  50: Loss=0.1187, Dice=88.2%  -> New best!
Epoch 100: Loss=0.0745, Dice=90.2%  -> New best!
DONE! Original: 73.9% -> Best: 90.2%
Improvement: +16.3%
```

边界：[`BiomedParse-Fine-Tuning/finetune_3d.py`](BiomedParse-Fine-Tuning/finetune_3d.py) 在同一套 3D 体积（`CT_AMOS_amos_0018.npz` 第 `15`-`45` 层）上训练并评估，未划分独立 3D 测试卷。保留的原始脚本中，`finetune_3d.py` 将 ID `11` 对应为 `"right adrenal gland"`、`12` 对应为 `"left adrenal gland"`，而 `visualize_3d.py` 将 `11` 标为 `"Left Adrenal Gland"`、`12` 标为 `"Right Adrenal Gland"`；且 `finetune_3d.py` 第 318 行和第 348 行使用了未加引号的 f-string 标识符（`{Organ:<25}`、`{Average:<25}`），打印末尾汇总表时会触发 `NameError`。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（第 1 步） | 本地机器；只用 Python 标准库 | 不到 1 秒：2026 年 12 月 8 日实测，24 项测试用时 0.12 秒 | 不产生 Azure 费用 |
| 部署 `medimageparse-2d` 和 `medimageparse-3d` 实时端点，并用 `curl` 探测（第 2 步） | Azure AI Foundry 中基于 Hub 的项目；每个端点一台 `Standard_DS3_v2`（或更高规格）实例；部署指南以 Sweden Central 为例 | 未记录 | 未记录 `Standard_DS3_v2` 的目录价 |
| 用 `azd up` 创建资源并部署 Web 应用（第 3 步） | Azure，区域由 `AZURE_LOCATION` 指定（未记录）：App Service Plan `B1`（Linux，1 个实例）、Web App、Log Analytics 工作区、Application Insights | 未记录 | 未记录 App Service、Log Analytics 和 Application Insights 的目录价 |
| 改为在本地运行应用（第 3 步） | 本地机器，`streamlit run app_clean.py` | 未记录 | 应用本身不产生 Azure 费用 |
| 在应用里发起分割请求（结果 1） | 浏览器、Web 应用和两个端点 | 未记录：本目录没有保存请求日志 | 计入端点按小时计的费用；未记录目录价 |
| 2D 全参数微调：在 72 张训练切片上训练 30 轮，用 18 张测试切片评估（第 4 步，结果 3） | Azure `Standard_NV36ads_A10_v5`，NVIDIA A10 24 GB，2024 年 12 月；未记录区域 | 未记录 | 每小时 3.20 美元（East US） |
| 3D 微调：在 `CT_AMOS_amos_0018.npz` 的 30 层切片上训练 100 轮（第 4 步，结果 4） | 同一 VM 规格 | 未记录 | 每小时 3.20 美元（East US） |
| 用 `visualize_2d.py` 和 `visualize_3d.py` 生成对比图（结果 3 和结果 4） | 同一 VM 规格 | 未记录 | 每小时 3.20 美元（East US） |
| 删除 App Service 资源和两个端点（第 5 步） | 本地机器和 Azure AI Foundry | 未记录 | 删除操作不产生 Azure 费用 |

数据来源：离线测试的耗时是 2026 年 12 月 8 日在 Windows 上用 Python 3.13 运行 `python -m unittest discover -s tests` 实测的。本目录没有文件记录任何 Azure 阶段的实际耗时：[`docs/model-deployment-guide_CN.md`](docs/model-deployment-guide_CN.md) 让每个模型等待 5-10 分钟，[`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 写 `azd up` 需要 5-7 分钟，[`docs/deployment-guide_CN.md`](docs/deployment-guide_CN.md) 写 5-10 分钟，这些都是预计时间；[`BiomedParse-Fine-Tuning/README-CN.md`](BiomedParse-Fine-Tuning/README-CN.md) 里的训练日志没有时间戳。VM 规格取自这份 README，它没有写区域，所以按 East US 的目录价计算。目录价来自 Azure Retail Prices API（Linux，即用即付，2026 年 12 月 8 日读取），只有 GPU VM 规格，所以 `Standard_DS3_v2`、App Service、Log Analytics 和 Application Insights 在这里没有目录价；本目录自己的估算（Sweden Central 每个 `Standard_DS3_v2` 端点每小时 `$0.27`，`B1` 每月约 `$13`）见[结果 2](#结果-2通过-bicep-与-azd-部署到-azure)。未计入：存储（包括 `4.4` GB 的权重文件）、网络流量、步骤之间的空闲时间，以及端点和 App Service Plan 一直部署着的时长。

## 操作步骤

按以下步骤可离线校验代码，将 MedImageParse 模型与 Streamlit 应用部署到 Azure，或在自己的 GPU 虚拟机上复现 BiomedParse v2 微调。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 稀疏拉取本目录并运行离线测试 | `git sparse-checkout set Multimodal-Models/MedImageParse`、`python -m unittest discover -s tests -v` | 数秒（未记录） |
| 2 | Azure AI Foundry 门户 | 部署 `medimageparse-2d` 与 `medimageparse-3d` 实时端点并保存 REST URL 与 Primary Key | Model Catalog -> `MedImageParse` / `MedImageParse 3D` -> Deploy；用 `curl` 探活 | 每个模型 `5`-`10` 分钟 |
| 3 | 本机 | 用 `azd` 将 Streamlit 应用部署到 Azure App Service，或本地运行 | `azd auth login --use-device-code`、`azd up`、`azd show`（或 `pip install -r requirements.txt`、`streamlit run app_clean.py`） | `azd up` 约 `5`-`7` 分钟（部署指南记 `5`-`10` 分钟）；本地启动未记录 |
| 4（可选） | Azure GPU 虚拟机（`Standard_NV36ads_A10_v5`） | 在自定义 2D 切片或 3D NPZ 数据上微调 BiomedParse v2 | 在 `microsoft/BiomedParse` 目录下执行 `python finetune_2d.py` 或 `python finetune_3d.py` | 未记录 |
| 5 | 本机与 Azure AI Foundry | 删除 App Service 资源和模型端点以停止计费 | `azd down --purge` 并删除 `medimageparse-2d` / `medimageparse-3d` 端点 | 未记录 |

前提条件：

- **Azure 订阅与 RBAC。** 付费 Azure 订阅（不支持免费或试用订阅）、基于 Hub 的 Azure AI Foundry 项目、资源组范围的 `Azure AI Developer` 角色、开启 Hub 关联存储账户的公网访问，以及注册资源提供程序（`Microsoft.PolicyInsights`、`Microsoft.Cdn`、`Microsoft.MachineLearningServices`、`Microsoft.CognitiveServices`、`Microsoft.Storage`、`Microsoft.Compute`、`Microsoft.Network`、`Microsoft.KeyVault`）。
- **工具与 Python。** Git、Python `3.9+`（App Service 运行环境为 `PYTHON|3.11`）和 [Azure Developer CLI (`azd`)](https://aka.ms/azure-dev/install)。离线测试仅需 Python 标准库；本地运行 Web 应用需安装 [`requirements.txt`](requirements.txt)。
- **可选微调 GPU 环境。** Azure `Standard_NV36ads_A10_v5`（NVIDIA A10 `24` GB）或同等 CUDA GPU、PyTorch `2.0+`、[`BiomedParse-Fine-Tuning/requirements.txt`](BiomedParse-Fine-Tuning/requirements.txt)、[`microsoft/BiomedParse`](https://github.com/microsoft/BiomedParse) 仓库及 `4.4` GB 的 `biomedparse_v2.ckpt` 权重。
- **示例测试影像。** [`test_images/heart.png`](test_images/heart.png)（2D）与 [`test_images/chris_t1.nii.gz`](test_images/chris_t1.nii.gz)（3D NIfTI，通过 Git LFS 管理；如果检出后只有 `132` 字节指针文件，请先运行 `git lfs pull`）。

### 1. 获取代码并运行离线测试

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/MedImageParse
cd Multimodal-Models/MedImageParse

python -m unittest discover -s tests -v
```

离线测试无需 Azure 账号、GPU 或第三方包，结束后输出：

```text
Ran 24 tests in <n>s

OK
```

### 2. 在 Azure AI Foundry 部署 MedImageParse 2D 和 3D 模型

按 [`docs/model-deployment-guide_CN.md`](docs/model-deployment-guide_CN.md) 创建基于 Hub 的项目、分配 `Azure AI Developer` 角色、开启存储账户公网访问，并在 `Standard_DS3_v2`（或更高规格）上部署 `medimageparse-2d` 与 `medimageparse-3d`。完成后用 `curl` 验证端点连通性：

```bash
curl -X POST <2d-endpoint-url> \
  -H "Authorization: Bearer <2d-api-key>" \
  -H "Content-Type: application/json" \
  -d '{"test": "connection"}'

curl -X POST <3d-endpoint-url> \
  -H "Authorization: Bearer <3d-api-key>" \
  -H "Content-Type: application/json" \
  -d '{"test": "connection"}'
```

预期结果：返回 HTTP 200 或 Azure ML 的请求体校验提示（而非连接被拒绝或 HTTP 401）。

### 3. 用 azd 部署 Web 应用或本地启动

部署到 Azure App Service：

```bash
azd auth login --use-device-code
azd up
azd show
```

如需本地启动：

```bash
pip install -r requirements.txt
streamlit run app_clean.py
```

打开 `azd show` 返回的 URL（本地为 `http://localhost:8501`），使用 `user_auth.py` 创建的默认账户 `admin` 和密码 `admin123` 登录（登录后请立刻在账户设置中改密），选择 `中文` 或 `English`，在左侧边栏填入 2D 或 3D 的 REST 端点 URL 和主密钥并点击**保存配置**，上传测试图像（如 `test_images/heart.png`）即可执行分割。

### 4. 在自定义 2D 或 3D 数据上微调 BiomedParse v2（可选）

在 GPU 机器上克隆 `microsoft/BiomedParse`，将 `biomedparse_v2.ckpt`（`4.4` GB）放到其根目录，从 `BiomedParse-Fine-Tuning/` 复制脚本并修改 `SAVE_DIR` 和数据路径（2D 改 `data_root`，3D 改 `IMG_PATH` / `GT_PATH`）：

```bash
git clone https://github.com/microsoft/BiomedParse.git
cd BiomedParse

cp /path/to/BiomedParse-Fine-Tuning/finetune_2d.py .
python finetune_2d.py
```

3D 微调在同一目录下复制并运行 `finetune_3d.py`：

```bash
cp /path/to/BiomedParse-Fine-Tuning/finetune_3d.py .
python finetune_3d.py
```

预期启动输出（取自 [`BiomedParse-Fine-Tuning/README-CN.md`](BiomedParse-Fine-Tuning/README-CN.md)）：

```text
BiomedParse 2D Fine-tuning - CORRECT (0-255 input)
[1/4] Loading model...
   Loaded 1050/1050 params
[2/4] Loading data...
   Sample input range: 0 - 255
```

### 5. 清理 Azure 资源

删除由 `azd up` 创建的 App Service、App Service Plan、Log Analytics Workspace 与 Application Insights：

```bash
azd down --purge
```

同时在 Azure AI Foundry 门户的 **Endpoints** 页面删除 `medimageparse-2d` 和 `medimageparse-3d` 实时端点，避免持续产生 VM 费用。

### 某一步停下来时

| 现象或报错 | 处理方式 |
|---|---|
| Azure AI Foundry 模型部署显示 `Failed` 且无详细报错 | 注册资源提供程序（`Microsoft.PolicyInsights`、`Microsoft.Cdn`、`Microsoft.MachineLearningServices`、`Microsoft.CognitiveServices`、`Microsoft.Storage`、`Microsoft.Compute`、`Microsoft.Network`、`Microsoft.KeyVault`），在资源组范围为用户分配 `Azure AI Developer` 角色，并开启存储账户公网访问（见 [`docs/model-deployment-guide_CN.md`](docs/model-deployment-guide_CN.md)） |
| 报错 `Your subscription type is not supported for this operation` 或 `No hubs available` | 切换为付费 Azure 订阅，并新建基于 Hub 的 Azure AI Foundry 项目而非独立项目 |
| `azd up` 因 App Service 配额 `Limit: 0` 失败 | 按 [`docs/GUIDE_CN.md`](docs/GUIDE_CN.md) 中的 `az rest` 命令查询各区域配额，通过 `azd env set AZURE_LOCATION <region>` 切换区域，或修改 `infra/modules/app-service.bicep` 中的 SKU |
| 端点返回 HTTP `401`（`Invalid authentication`） | 从 Azure AI Foundry -> **Endpoints** 重新完整复制 REST Endpoint URL 与 Primary Key，去掉首尾空格 |
| 登录时提示用户名或密码错误 | 使用 `user_auth.py` 创建的默认凭据 `admin` / `admin123`（不是 `admin123!` 或 Bicep 中的 `ADMIN_PASSWORD`） |
| 报错缺少 `nibabel` 或文件小于 `348` 字节 | 执行 `pip install -r requirements.txt`；若 `test_images/chris_t1.nii.gz` 只有 `132` 字节，请运行 `git lfs pull` 拉取 `4,183,263` 字节的真实 NIfTI 文件 |
| BiomedParse 2D/3D 微调输出空白或错误掩码 | 输入张量必须保持 `0`-`255` Float32 原始范围，切勿除以 `255.0` |
| 2D 查询 `"left kidney"` 却同时分割出双侧肾脏 | 从文件名去掉切片前缀后拼接完整器官名（`" ".join(base.split("_")[1:])`），不要只取最后一个下划线后的单词 |
| 报错 `GlobalHydra is already initialized` 或 `Batch size > 1 is not supported.` | 重新初始化前调用 `GlobalHydra.instance().clear()`，并在不同样本使用不同提示词时保持 `batch_size=1` |
| `finetune_3d.py` 运行到最后打印汇总表时报 `NameError` | 保留的原始脚本第 318、348 行存在未加引号的 f-string 标识符；最佳权重已在训练循环中保存至 `output/finetune_3d/biomedparse_3d_adrenal_best.pt` |

