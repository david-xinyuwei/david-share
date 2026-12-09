# 测试说明

[English](TESTING.md) · 返回 [README](../README_CN.md)

本页说明本专题目录中的离线检查验证了什么，以及哪些内容未在离线检查中覆盖。

## 检查清单

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 专题离线测试 | `python -m unittest discover -s tests -v` | Python 3.8+（仅标准库） | 三个章节目录与双语 README 均存在，专题 README 引用的核心指标与源章节一致，且目录下全部 Python 脚本语法可解析 | GPU 蒸馏训练、LoRA 图像质量实测或 LPIPS/FID/CLIP 在线计算结果 |

## 专题离线测试

```bash
python -m unittest discover -s tests -v
```

2026-12-09 在一台 Windows 虚拟机上用 Python 3.13 实测：上面的命令运行 3 次，从启动到退出用了 0.14 到 0.20 秒，unittest 报告 0.024 到 0.025 秒。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `ChapterStructureTests` | 2 | 三个章节目录（`Diffusion-Distillation`、`LoRA-Merge-Quality-Impact`、`Image-Similarity-Metrics`）及中英文 README、专题顶层文档齐全 |
| `EvidenceParityTests` | 3 | 专题 README 引用的关键数值（`40–50`、`30–45`、`0.2×`、`0.86`、`SSIM=0.88~0.91`、`SSIM=0.96`、`0.0138`、`0.029`、`0.0009`、`0.329`）均原样存在于源章节文件中 |
| `ChapterPythonSyntaxTests` | 1 | 专题下全部 `.py` 脚本（含 `Image-Similarity-Metrics/scripts/`）均可通过 `ast.parse` 语法解析 |

## 离线测试未覆盖的范围

- 第 1 章 20B 扩散模型蒸馏复现需要 H100 94 GB GPU 与对应训练数据。
- 第 2 章 `fuse_lora` 与 `set_adapters` 对比复跑需要 GPU 与 diffusers 权重。
- 第 3 章运行 LPIPS、FID、CLIP 指标脚本需要安装 PyTorch、`lpips` 并下载视觉骨干网络权重。
