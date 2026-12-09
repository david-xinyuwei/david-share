# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明本项目的各项检查分别证明了什么、离线测试断言了哪些内容、GPU 脚本与报告数字的关系，以及哪些内容无法在本地测试。

## 各项检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 文件与双语文档结构完整；所有训练与评测脚本语法合法且超参数与文档一致；GSM8K 答案提取与 Wilson 95% CI 计算正确；OPD / GKD 数学公式恒等式成立；`data/*.json` 为合法 Git LFS 指针或合法 JSON；`scripts/` 下全部 CLI 脚本在无 GPU 环境下 `--help` 退出码为 0；`README.md`、`README-CN.md`、`docs/EXPLANATION.md`、`docs/EXPLANATION_CN.md` 与 `gbb_share_opd_*.html` 的关键指标一致 | HuggingFace 下载、CUDA kernel 或 H100 训练能否通过 |
| 重绘架构图与曲线图 | `python scripts/generate_diagrams.py --output-dir images` 与 `python scripts/generate_loss_curve.py --output-dir images` | `Pillow`、`matplotlib` | `images/` 下三张 PNG 图可由 Run 1 到 Run 6 记录数据与绘图脚本重新生成 | 超出日志记录之外的端任务准确率 |
| 单卡 GSM8K OPD 循环 | `python scripts/run_opd.py` 与 `python scripts/eval_opd.py --checkpoint <dir> --n 100` | 1 × H100 NVL（36 GB 以上显存）、`requirements.txt`、HuggingFace 访问 | 复现 Phase 1–2 的同家族 GSM8K 实验路径（`DeepSeek-R1-Distill-Qwen-1.5B` ← `hbx/JustRL-DeepSeek-1.5B`） | 跨领域 HumanEval 提升 |
| 跨领域 Run 11 DDP 训练 | `OUTPUT_DIR=./outputs/run11 accelerate launch --num_processes 2 --mixed_precision bf16 data/run11_train_script.py` | 2 × H100 NVL（`Standard_NC80adis_H100_v5`），约 6 小时，约 90 美元 Azure 算力 | 复现 Run 11（`Qwen2.5-Math-1.5B-Instruct` ← `Qwen2.5-Coder-7B-Instruct`，738 步，2 个 epoch） | Phase 6 Run 12 续训与 v3 多进程评测器（对应脚本未单独发布） |
| 普通 SFT v2 对照训练 | `OUTPUT_DIR=./outputs/sft_v2 python data/sft_v2_train_script.py` | 1 × H100 NVL，约 13 分钟 | 复现 Phase 7 标准学习率 SFT 对照实验（`lr=2e-5`，MBPP + 2,500 条 CodeAlpaca 采样） | 样本数与 batch size 完全一致的离线蒸馏机制消融 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

24 项测试不访问网络、不使用 GPU 或 Azure，也不依赖第三方机器学习包。2026-12-09 在一台 Windows 虚拟机上用 Python 3.13 实测：上面的命令运行 3 次，从启动到退出用了 0.46 到 0.52 秒，unittest 报告 0.34 到 0.38 秒。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `RepositoryStructure` | 4 | 全部必需文件存在且非空；`docs/` 下每份文档均有对应语言版本并链回根 README；三张 PNG 图像头与尺寸合法；六个 `data/*.json` 文件要么是合法的 Git LFS v1 指针（含 64 位十六进制 SHA-256 `oid` 与正整数 `size`），要么是合法 JSON |
| `ScriptSyntaxAndConfiguration` | 5 | `scripts/`、`data/` 与 `tests/` 下全部 Python 脚本可通过 `ast.parse`；`scripts/run_opd.py` 延迟导入重型库并保留文档化默认值与辅助函数行为；`data/run11_train_script.py` 固定了 `Qwen2.5-Math-1.5B-Instruct`、`Qwen2.5-Coder-7B-Instruct`、`STUDENT_VOCAB=151936`、`lmbda=1.0`、`beta=1.0`、`learning_rate=5e-7`、`lm_head.float()` 与 `generation_kwargs`；`data/sft_v2_train_script.py` 固定了 `learning_rate=2e-5`、cosine 调度与 `warmup_ratio=0.03`；`scripts/generate_loss_curve.py` 中的 Run 1–6 loss 与 GSM8K 准确率（`19.0%`、`18.0%`、`0.0%`）与正文一致 |
| `AnswerExtractorAndWilsonCI` | 6 | `scripts/eval_opd.py` 的 `extract_answer` 正确处理 `#### 460`、末尾标点（`460.`）、千分位逗号、`.0` 整数、负数与无标记回退；`wilson_ci` 正确处理 `n=0` 与边界；精确复现 Run 7e GSM8K、Run 9 HumanEval、Run 11 HumanEval（greedy 与 pass@10）以及 Phase 6–7 v3 评测器的全部百分比、差值与 95% Wilson CI |
| `OpdMathFormulas` | 5 | 反向 KL 满足 Gibbs 不等式与非对称性；GKD 损失在 `beta=0` 与 `beta=1` 间插值前向 KL 与反向 KL；多教师加权 KL 符合 DeepSeek-V4 Eq. (29)；复算 SFT 交叉熵（`-ln(0.70) = 0.36`）与反向 KL（精确值 `0.1365`）算例；复算全词表 logit 存储估算（`100,000` 词表 × 4 字节 = `400 KB/token`，10 教师 × 32K = `128 GB/sample`） |
| `EvidenceParity` | 4 | 五项核心结果的全部关键数字在 `README.md`、`README-CN.md`、`docs/EXPLANATION.md` 与 `docs/EXPLANATION_CN.md` 之间完全一致；`gbb_share_opd_en.html` 与 `gbb_share_opd_cn.html` 的 Run 11 与 SFT v2 数字一致；`README.md` 与 `README-CN.md` 中所有相对链接在磁盘上存在；`scripts/` 下四个脚本在无 GPU 环境下执行 `--help` 均返回退出码 0 |

## 本地未测试的范围

- **GPU 执行与模型权重。** 训练脚本（`run_opd.py`、`run11_train_script.py`、`sft_v2_train_script.py`）与模型评测（`eval_opd.py`）需要 CUDA GPU、PyTorch、TRL 与 HuggingFace 模型下载，不在 `unittest` 覆盖范围内。
- **未拉取 LFS 时的 JSON 实体内容。** `data/*.json` 六个文件由 Git LFS 托管。在仅检出指针的工作树里，`tests/test_offline.py` 校验指针格式，并依据 `docs/EXPLANATION.md`、`scripts/generate_loss_curve.py` 与 `gbb_share_opd_*.html` 核对数字一致性；执行 `git lfs pull` 后，同一测试会直接解析完整的 JSON 实体。
- **未单独发布的 Phase 6 产物。** `data/run11_training.log`、`data/run11_eval_pass10.log`、Run 12 续训日志与 v3 `multiprocessing` 评测器脚本在 [docs/EXPLANATION_CN.md](EXPLANATION_CN.md) 中已有汇总，但未作为独立文件存放在本仓库中。
