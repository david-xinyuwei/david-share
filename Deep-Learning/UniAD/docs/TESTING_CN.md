# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明本目录中各项检查分别证明了什么、如何运行离线测试、每个测试类断言的内容，以及在没有 GPU 和 NuScenes 数据集时无法验证的范围。

## 三种检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅 Python 3 标准库 | 目录与章节结构、双语 README 与 `docs/` 链接、全部 Python 代码与配置的 `ast.parse` 语法、`FlashMultiheadAttention` / `FlashCrossAttention` 的 AST 结构、直接从 `03_Logs/` 复算 50 个对齐采样点的 6-epoch 耗时/加速比/loss/梯度范数/显存、`05_Results/` 文件或 LFS 指针完整性，以及根 README 与源文件之间的数字一致性 | CUDA 内核执行、FlashAttention 编译或验证集精度 |
| 日志对比脚本 | `python 04_Analysis_Scripts/generate_6epochs_comparison.py` | Python + `pandas`，并将 3 份 6-epoch 日志放入 `training_logs/` | 重新生成 `comparison_6epochs_15iter.csv` 并打印 50 个采样点的耗时、loss 与梯度范数对比表 | 不同 GPU 型号或 PyTorch/CUDA 版本下的实测速度 |
| GPU 实测训练 UniAD | `python tools/train.py projects/configs/stage1_track_map/base_track_map_flashattn.py` | Linux、≥ 40 GB 显存 NVIDIA GPU、PyTorch 2.0.1、MMCV 1.6.x、MMDetection3D `v1.0.0rc6`、`flash-attn >= 2.4.2`、上游 `OpenDriveLab/UniAD` 与 NuScenes 数据集 | 在你的硬件上的实际迭代耗时、显存占用与训练收敛情况 | 验证集 mAP/NDS（除非处理掉评估阶段的 `torch._dynamo` 报错） |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

这 14 项测试不需要 GPU、PyTorch、MMCV、pandas 或网络。测试使用 `ast` 解析源码（自动处理 `02_Configs/base_track_map_fp32.py` 的 UTF-16 LE BOM 编码），并用 Python 标准库直接解析 `03_Logs/` 下的原始训练日志。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `ProjectStructureTests` | 4 | 根目录双语 README（`README.md`、`README-CN.md`）、迁出指南（`docs/RESULTS.md`、`docs/RESULTS_CN.md`）与测试说明（`docs/TESTING.md`、`docs/TESTING_CN.md`）均存在并链接回根目录 README；`01_Code/`..`06_Documentation/`、根部署脚本与 `VAD-Training/` 均存在；中英文根 README 均包含 4 个问题与 4 个带页内锚点的结果；根目录与 `docs/` 页面中的所有相对链接和 `<img>` 目标都在磁盘上存在 |
| `PythonSyntaxAndConfigTests` | 4 | `01_Code/`、`02_Configs/`、`04_Analysis_Scripts/` 与 `VAD-Training/` 下全部 `.py` 文件均通过 `ast.parse` 语法解析；`01_Code/flash_attention.py` 定义了继承 `BaseModule` 且带 `@ATTENTION.register_module()` 与 `forward` 方法的 `FlashMultiheadAttention` 和 `FlashCrossAttention`；`base_track_map_flashattn.py` 配置了 `FlashMultiheadAttention`（`embed_dims=256`、`num_heads=8`）、保留 `CustomMSDeformableAttention`、设定 `loss_scale=512.` 与 `total_epochs = 6`，`base_track_map_fp16.py` 设定 `loss_scale='dynamic'`；两个日志分析脚本均定义了 `parse_training_log` 与 3 个加速比列 |
| `LogEvidenceParityTests` | 4 | `fp32_test.log`、`fp16_test.log` 与 `flashattn_test_6epochs.log` 各自包含 `NVIDIA H100 NVL` 与 `PyTorch: 2.0.1+cu118` 下完整 6 个 epoch 的 192 条迭代日志、`Saving checkpoint at 6 epochs` 及 0 次 `loss: nan`；在原始日志上复现 `generate_6epochs_comparison.py` 得到 50 个对齐采样点，精确还原均值（`4.1169` / `3.2740` / `3.1907` s/iter、`1.257x` / `1.290x` / `1.026x` 加速比、`115.67` / `97.78` / `93.69` loss、`83.05` / `236.99` / `231.14` 梯度范数、`48.33` / `41.20` / `39.91` GiB 显存）及逐 epoch 加速比 `1.287x`–`1.295x`；`05_Results/` 下两份 CSV 为有效 Git LFS 指针（`size 5177` / `8050`）或已拉取的完整 CSV |
| `ReadmeEvidenceParityTests` | 2 | `README.md` 与 `README-CN.md` 引用的全部 UniAD 与 VAD 核心数字均逐字存在于对应源文档（`docs/RESULTS.md`、`06_Documentation/UniAD_FlashAttention2_Complete_Analysis_6Epochs.md`、`VAD-Training/readme.md`）；`VAD-Training/` 双语页面保留 arXiv 论文链接 `2303.12077`，且 `VAD-Training/images/5.png` 与 `6.png` 具备有效图像文件头（PNG 或 JPEG） |

## 离线测试未覆盖的范围

- 在 CUDA 硬件上导入 `01_Code/flash_attention.py` 或执行 `flash_attn_qkvpacked_func` / `flash_attn_func`。
- 用 `deploy.sh` 或 `deploy.ps1` 将代码部署到上游 `OpenDriveLab/UniAD` 并在 NuScenes 数据集上运行 Stage 1 训练。
- 多 GPU 扩展估算值（8 GPU `~1.38x`、16 GPU `~1.45x`），这些数字属于 `06_Documentation/DEPLOYMENT_GUIDE.md` 的估算而非多卡实测日志。
- NuScenes 验证集精度（`mAP` / `NDS`），因为 3 份 6-epoch 日志均在验证步 `0/81` 处因 `torch._dynamo.exc.InternalTorchDynamoError` 中止。
- `VAD-Training/` 的端到端训练或推理，该章节为架构与方法解析文档，未附带训练代码或日志。
