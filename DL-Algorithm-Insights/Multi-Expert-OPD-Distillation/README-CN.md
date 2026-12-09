# Azure H100 上的 On-Policy Distillation：用 TRL GKDTrainer 融合跨领域能力与普通 SFT 对比

[![方法](https://img.shields.io/badge/%E6%96%B9%E6%B3%95-OPD%20%C2%B7%20Reverse%20KL%20(DeepSeek--V4)-0078D4)](#目的)
[![框架](https://img.shields.io/badge/%E6%A1%86%E6%9E%B6-TRL%201.4.0%20GKDTrainer-0078D4)](#操作步骤)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-Azure%20NC80adis__H100__v5%20%C2%B7%202x%20H100-0078D4)](#实现效果)
[![验证日期](https://img.shields.io/badge/%E9%AA%8C%E8%AF%81%E6%97%A5%E6%9C%9F-2026%E5%B9%B45%E6%9C%88-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-24%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

DeepSeek-V4 在第 3 阶段用 On-Policy Distillation（OPD）完全替代了混合强化学习（Mixed RL），将 10 个以上的领域专家模型融合为单一生产模型（[DeepSeek-V4 技术报告](https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro/blob/main/DeepSeek_V4.pdf) 第 5.1 节）。持有多个微调模型的工程团队面临同样的问题：分别部署 N 个模型会带来 N 倍推理成本，而权重合并或混合 RL 又容易引发跨领域干扰。截至 2026 年中，尚无前沿实验室开源其生产级 OPD 训练栈，因此本项目在 Azure H100 虚拟机上用 HuggingFace TRL `GKDTrainer`（`lmbda=1.0`，`beta=1.0`）完成了 11 轮训练及普通 SFT 对照实验，回答以下 5 个问题：

1. 单卡 TRL `GKDTrainer` 的 OPD 循环在同家族 1.5B 数学模型配对（`DeepSeek-R1-Distill-Qwen-1.5B` 与 `hbx/JustRL-DeepSeek-1.5B`）上能否直接跑通？是什么阻碍了它？
2. 修复 bf16 logit 溢出与 TRL 生成参数覆盖后，换用 4 倍规模的同家族教师（`Qwen2.5-Math-7B-Instruct` 教 `Qwen2.5-Math-1.5B-Instruct`）能否提升 GSM8K 准确率？
3. 改用跨领域教师（`Qwen2.5-Coder-7B-Instruct` 给 `Qwen2.5-Math-1.5B-Instruct` 教写代码）并在 2 × H100 上扩大 14 倍训练量后，HumanEval 代码生成指标能否提升？
4. 改用硬超时评测器（`multiprocessing`）后 Run 11 的增益是否依然成立？在额外 6,944 条代码样本上继续训练（Run 12）能否持续压低 loss？
5. 直接用普通跨领域监督微调（SFT，无教师模型）在同一学生模型和代码数据集上训练，能否替代 OPD？

五个问题的答案在[实现效果](#实现效果)。OPD 与权重平均、任务算术、混合 RL 及 SFT 的简要对比见 [OPD 与其他多专家融合方法的对比](#opd-与其他多专家融合方法的对比)，完整的 1,900 行理论剖析、MoE 梯度推导与 11 轮实验取证记录保留在 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md)。如需运行离线测试或复现 GPU 实验，按[操作步骤](#操作步骤)和 [docs/TESTING_CN.md](docs/TESTING_CN.md) 执行。

<img src="images/multi_teacher_opd.png" width="900" alt="多专家 On-Policy Distillation 架构图：学生模型从提示词采样自身 rollout 轨迹，多个冻结的领域专家教师（数学、代码、写作与其他专家）对同一段学生 token 逐位打分，加权反向 KL 损失仅更新学生参数，教师权重保持冻结。">

图里画的是多专家 OPD 的核心闭环：学生模型从提示词生成自己的轨迹，多个冻结的专家教师在每个 token 位置上对学生生成的轨迹打分，加权反向 KL 梯度只更新学生参数。这是由 [scripts/generate_diagrams.py](scripts/generate_diagrams.py) 生成的原创概念示意图。

开始之前要知道 4 点：全部实验于 2026 年 5 月运行在 Azure `Standard_NC80adis_H100_v5`（Phase 1 至 4 使用单卡 NC40 规格）上，环境为 PyTorch 2.11.0+cu130 与 TRL 1.4.0（2026 年 5 月时 `trl.experimental.gkd` 仍属实验性 API；实验所在 Azure 区域未记录）；DeepSeek-V4 的多教师 OPD 代码并未开源，本实验在 1.5B 学生 / 7B 教师规模上验证单教师机制；`data/` 下 6 个 JSON 结果文件在普通克隆中为 Git LFS 指针，Phase 6 的 Run 12 续训日志与 v3 评测器脚本仅在 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md#状态) 中汇总而未作为独立文件发布；此外 HumanEval 仅有 164 题，各项指标的 95% Wilson 置信区间仍略有重叠，因此 Run 11 属于强方向性三角验证，而非严格的 `p < 0.05` 显著性声明。

## 实现效果

按工作的先后顺序，5 个结果：

1. [同家族 1.5B 模型的 OPD 暴露三类工程故障，且未超过基线](#结果-1同家族-15b-模型的-opd-暴露三类工程故障且未超过基线)：Run 1 至 Run 6 在 GSM8K `test[:100]` 上，Run 5 `ckpt-10` 得分 18.0% 对比基线 19.0%（-1.0 pp），Run 6 `ckpt-20` 虽然 loss 降至 0.5165 却发生坍塌、准确率跌至 0.0%。
2. [换用 4 倍规模的同家族教师后训练稳定，但端任务仍为零结果](#结果-2换用-4-倍规模的同家族教师后训练稳定但端任务仍为零结果)：Run 7e 启用 fp32 `lm_head` 并将教师词表从 152064 行切片至 151936 行后跑满 63 步，GSM8K `test[:100]` 为 65.00% 对比基线 66.00%（-1.00 pp）。
3. [跨领域 OPD 扩大 14 倍算力后，三项 HumanEval 指标全部上升](#结果-3跨领域-opd-扩大-14-倍算力后三项-humaneval-指标全部上升)：继 Run 9 给出 +1.22 pp 初步信号（22.56% 升至 23.78%）后，Run 11（2 × H100 跑 738 步，用时 5h 58min，约 $98）将 greedy pass@1 从 22.56% 提至 26.22%（+3.66 pp），sampling pass@1 从 18.72% 提至 23.48%（+4.76 pp），pass@10 从 49.39% 提至 55.49%（+6.10 pp）。
4. [硬超时 v3 评测器交叉确认增益，Run 12 续训出现 loss 平台期](#结果-4硬超时-v3-评测器交叉确认增益run-12-续训出现-loss-平台期)：在 `multiprocessing` v3 评测器（HumanEval 164 题）下，Run 11 的 greedy pass@1 从 34.15% 升至 36.59%（+2.44 pp），pass@10 从 56.71% 升至 61.59%（+4.88 pp）；Run 12 追加 6,944 条样本续训时 loss 在 1.66 处进入平台期。
5. [直接用普通跨领域监督微调（SFT，无教师模型）在同一学生模型和代码数据集上训练，能否替代 OPD？](#结果-5跨领域普通-sft-导致灾难性遗忘只有-opd-同时提升两项指标)：在同一 v3 评测器下，标准学习率 SFT v2（`lr=2e-5`）令 greedy pass@1 跌至 28.66%（-5.49 pp），pass@10 跌至 53.66%（-3.05 pp）；保守学习率 SFT v1（`lr=2e-7`）的 pass@10 同样跌至 53.66%（-3.05 pp）；而 OPD Run 11 则在两个指标上均有提升。

数据来源：以上 5 个结果均来自 2026 年 5 月在 Azure H100 NVL 虚拟机（`Standard_NC80adis_H100_v5`，2 × 94 GB H100 NVL，规格核对自 [Microsoft Learn](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/gpu-accelerated/ncadsh100v5-series)，日期 2026-05-20；80 vCPU、640 GiB 内存）上的实测运行，完整记录在 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md#附录h100-上的-opd-验证实验)，摘要见 [gbb_share_opd_cn.html](gbb_share_opd_cn.html)。训练与评测代码位于 [scripts/run_opd.py](scripts/run_opd.py)、[scripts/eval_opd.py](scripts/eval_opd.py)、[data/run11_train_script.py](data/run11_train_script.py) 与 [data/sft_v2_train_script.py](data/sft_v2_train_script.py)。结果 JSON 文件（[data/experiment_results.json](data/experiment_results.json)、[data/run11_greedy_results.json](data/run11_greedy_results.json)、[data/run11_pass10_results.json](data/run11_pass10_results.json)、[data/sft_v1_eval_results.json](data/sft_v1_eval_results.json)、[data/sft_v2_eval_results.json](data/sft_v2_eval_results.json)、[data/sft_v2_meta.json](data/sft_v2_meta.json)）由 Git LFS 托管；离线检查说明见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

### 结果 1：同家族 1.5B 模型的 OPD 暴露三类工程故障，且未超过基线

<img src="images/opd_loss_curve.png" width="900" alt="Run 1 至 Run 6 双栏对比图：左图展示 Run 1、3、4、5、6 的反向 KL 训练损失曲线，标注 Run 6 第 20 步损失 0.5165 却发生输出感叹号坍塌；右图对比 GSM8K test[:100] 贪婪解码准确率，基线 19.0%，Run 5 checkpoint-10 为 18.0%，Run 6 checkpoint-20 为 0.0%。">

沿用 [thunlp/OPD](https://arxiv.org/abs/2604.13016) 的同家族配对（学生 `deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B`，教师 `hbx/JustRL-DeepSeek-1.5B`，各 1.78B 参数，GSM8K `train[:500]`，63 步，`lmbda=1.0`，`beta=1.0`，`lr=1e-6`），在单卡 H100（显存占用 36 GB，每 epoch 约 70 分钟）上连续 6 轮运行定位出三类工程陷阱：

| 轮次（GSM8K `train[:500]`） | 配置或修复措施 | GSM8K `test[:100]` 贪婪解码 | 结果与根因 |
|---|---|---|---|
| 基线（未做 OPD） | 原始学生模型 | 19.0% | 修复 `460.` 与 `460` 判分缺陷后的参考基线 |
| Run 1 至 Run 4 | 采样；修改 `model.generation_config` | 未评测（中途崩溃） | Run 1 第 23 步遭遇 VM 内核升级重启；Run 2-4 出现 bf16 softmax NaN（TRL `gkd_trainer.py` 第 439 行用 `self.generation_kwargs` 覆盖了 `model.generation_config`） |
| Run 5（`ckpt-10`） | 修改 `trainer.generation_kwargs["do_sample"] = False` | 18.0%（-1.0 pp） | 保存了 `checkpoint-10`（loss 0.4858）；第 15 步梯度爆炸（`grad_norm=NaN`，loss 1.701 后变为 0.0） |
| Run 6（`ckpt-20`） | 采样 + `register_forward_hook` 事后转 fp32 | 0.0%（-19.0 pp） | loss 降到 0.5165，但 forward hook 在 bf16 矩阵乘之后执行未止住溢出，反向 KL 触发模式坍塌 |

```text
Run 2/3/4 crash: /pytorch/aten/src/ATen/native/cuda/TensorCompare.cu:109:
  Assertion `probability tensor contains either `inf`, `nan` or element < 0` failed.
Run 6 ckpt-20 output on every test question: "!!!!!!" repeated for 200 tokens (loss = 0.5165).
```

边界说明：早期 `N=30` 测试曾出现 6.67% 对比 13.33%（+6.67 pp），修复 `extract_answer` 末尾句号匹配缺陷并扩到 `N=100` 后该伪增益消失。完整排障取证见 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md#bf16-nan-调查--法医取证全过程)。

### 结果 2：换用 4 倍规模的同家族教师后训练稳定，但端任务仍为零结果

Run 7e 落地了全部三项修复：将 `trainer.model.lm_head = trainer.model.lm_head.float()` 在矩阵乘之前转为 fp32、直接修改 `trainer.generation_kwargs`（`do_sample=True`，`top_p=0.9`，`top_k=50`），并将 7B 教师的 `lm_head` 从 152064 行切片至 151936 行以对齐 1.5B 学生词表，同时设置 `max_grad_norm=0.5`、`lr=5e-7`。全部 63/63 步干净完成，无 NaN 也无坍塌（loss 从第 5 步 0.5374 波动至第 63 步 0.5944）。

| GSM8K `test[:100]` 评测模型（贪婪解码） | 答对题数 / 100 | 准确率 | 95% Wilson CI |
|---|---:|---:|---|
| 基线 `Qwen/Qwen2.5-Math-1.5B-Instruct` | 66 | 66.00% | [56.3, 74.5] |
| OPD Run 7e（教师 `Qwen2.5-Math-7B-Instruct`，63 步） | 65 | 65.00% | [55.3, 73.6] |

差值为 -1.00 pp，95% Wilson 置信区间完全重叠。Run 8 改用更难的竞赛题（`HuggingFaceH4/MATH-500`，400 训练 / 100 评测）在第 12/50 步因一条空提示词触发 `RuntimeError: cannot reshape tensor of 0 elements` 中断（保留了 `checkpoint-10`，未重试）。Run 7e 验证了 [arXiv:2604.13016](https://arxiv.org/abs/2604.13016) 的条件 (ii)：同家族同领域的 7B 教师并未提供 1.5B 数学学生未见过的新能力。详见 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md#phase-3--用对的工程--更强-teacher-完整跑一轮)。

### 结果 3：跨领域 OPD 扩大 14 倍算力后，三项 HumanEval 指标全部上升

Phase 4（Run 9）改用跨领域教师：由 `Qwen/Qwen2.5-Coder-7B-Instruct`（HumanEval 贪婪 85.37%）指导 `Qwen/Qwen2.5-Math-1.5B-Instruct`（基线 22.56%），在 MBPP sanitized（427 题，54 步，单卡 H100 用时 54 分钟）上训练。修复评测提示词重复拼接函数签名的缺陷（此前导致无效的 11.59% 对比 10.98%）后，Run 9 首次出现正向移动：22.56%（37/164，CI [16.8, 29.5]）升至 23.78%（39/164，CI [17.9, 30.8]），净增 +1.22 pp（相对 +5.4%）。

Phase 5（Run 11）将同一跨领域配置扩大 14 倍训练量：MBPP（筛选后 120 题）+ CodeAlpaca-20k（从 3,000 条中筛选 2,832 条）= 2,952 题 × 2 个 epoch = 5,904 有效样本，在 `Standard_NC80adis_H100_v5` 上以双卡 DDP 训练 738 步，墙钟耗时 5h 58min（358.0 分钟），云端估算成本约 $98（训练约 12 GPU-hr 计 ~$90，评测约 1 GPU-hr 计 ~$8，按 NC80 约 $15/hr 估算）。训练 loss 从第 20 步 2.581 平滑降至第 540 步最低 1.644，全程均值 2.009。

| HumanEval 指标（164 题，v1 评测器） | 基线 Math-1.5B | OPD Run 11 | 教师 Coder-7B | 差值（OPD 对比基线） |
|---|---:|---:|---:|---:|
| Greedy pass@1（95% Wilson CI） | 22.56%（37/164，[16.8, 29.5]） | 26.22%（43/164，[20.1, 33.4]） | 85.37%（140/164，[79.1, 90.0]） | +3.66 pp（相对 +16.2%） |
| Sampling pass@1（10 次均值） | 18.72% | 23.48% | 81.65% | +4.76 pp（相对 +25.4%） |
| pass@10（95% Wilson CI） | 49.39%（81/164，[41.8, 57.0]） | 55.49%（91/164，[47.8, 62.9]） | 95.73%（157/164） | +6.10 pp（相对 +12.3%） |

```text
[2026-05-10 ...] Training (~6-7 hours expected with DDP)
[2026-05-10 ...] Done in 358.0min
OPD Run11 FINAL pass@10: 91/164 = 55.49%
```

边界说明：由于 HumanEval 样本上限为 164 题（严格过 `p < 0.05` 约需 600 题以上），单项指标的 95% Wilson CI 仍略有重叠。完整 loss 轨迹与日志状态见 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md#phase-5--扩规模跨域-opd三角验证正向信号run-11)。

### 结果 4：硬超时 v3 评测器交叉确认增益，Run 12 续训出现 loss 平台期

Phase 5 的 v1 评测器使用 `signal.SIGALRM` 控制执行超时，遇到 C 层阻塞调用可能失效并误判正确答案。改用 `multiprocessing.Process.kill()` 实现硬超时的 v3 评测器重跑基线与 Run 11 后，两者的绝对分数均抬升，OPD 净增益的方向和幅度保持一致：

| HumanEval 评测模型（164 题，v3 评测器） | Greedy pass@1 | pass@10 | pass@10 对比基线差值 |
|---|---:|---:|---:|
| 基线 `Qwen2.5-Math-1.5B-Instruct` | 34.15%（56/164） | 56.71%（93/164） | — |
| OPD Run 11 | 36.59%（60/164） | 61.59%（101/164） | +4.88 pp（greedy +2.44 pp） |

在 Run 11 检查点上继续用 5 个额外代码数据集（6,944 条样本）开展 Run 12 续训时，loss 从 1.885 降至 1.66 后在 epoch 0.5 处进入平台期（于 epoch 1.1 停止），提示 7B 教师在该学生与数据组合下已接近教学上限。边界说明：Run 12 续训日志与 v3 评测器脚本尚未作为独立文件发布在本仓库，Phase 6 视为二级确认（[docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md#状态)）。

### 结果 5：跨领域普通 SFT 导致灾难性遗忘，只有 OPD 同时提升两项指标

Phase 7 在同一学生模型和同一 v3 HumanEval 评测器上测试了两种学习率的普通监督微调（无教师，对数据集参考代码计算交叉熵）：

| HumanEval 方法对比（164 题，v3 评测器） | 学习率 | Greedy pass@1 | pass@10 | Greedy 对比基线 | pass@10 对比基线 |
|---|---|---:|---:|---:|---:|
| 基线（未训练） | — | 34.15% | 56.71% | — | — |
| SFT v1（保守学习率） | `2e-7` | 34.76% | 53.66% | +0.61 pp | -3.05 pp |
| SFT v2（标准学习率，2,477 样本） | `2e-5` | 28.66% | 53.66% | -5.49 pp | -3.05 pp |
| OPD Run 11（2,952 样本） | `5e-7` | 36.59% | 61.59% | +2.44 pp | +4.88 pp |

边界说明：Phase 7 是实践对比而非严格的机制隔离消融——SFT v2 样本数 2,477（Run 11 为 2,952，多 19%），使用单卡 H100（有效 batch 4 对比 8）、`max_grad_norm=1.0`（对比 `0.5`）、`warmup_ratio=0.03` 与 cosine 调度（对比 linear）。若要严格分离 on-policy 采样与教师 logits 的独立贡献，仍需超参完全对齐的离线蒸馏对照。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试（第 1 步，24 项测试） | 本机 | 不到 1 秒 | 不产生 Azure 费用 |
| Run 1 至 Run 6：GSM8K OPD 训练，每轮都在 epoch 结束前停止（Phase 1、2） | 1 × NVIDIA H100 NVL，Azure NC40（`Standard_NC40ads_H100_v5`） | 26、4、19、43、35、23 分钟，合计 150 分钟 | 17.45 美元（East US） |
| Run 7e：用 7B 教师做 GSM8K OPD 训练，63 步（Phase 3） | 同一台 NC40 虚拟机 | 50.9 分钟 | 5.92 美元（East US） |
| Run 8：在 MATH-500 上做 OPD 训练，第 12 步中断（Phase 3） | 同一台 NC40 虚拟机 | 14 分钟 | 1.63 美元（East US） |
| Run 9：在 MBPP 上做跨领域 OPD 训练，54 步（Phase 4） | 同一台 NC40 虚拟机 | 54 分钟 | 6.28 美元（East US） |
| Run 5、6、7e 的 GSM8K 评测；Run 9 的 HumanEval 评测 | 同一台 NC40 虚拟机 | 未记录 | 每小时 6.98 美元（East US） |
| Run 11：跨领域 OPD 训练，738 步（Phase 5） | 2 × NVIDIA H100 NVL，Azure `Standard_NC80adis_H100_v5` | 358.0 分钟（5 小时 58 分钟） | 83.29 美元（East US） |
| Run 11 的 HumanEval 评测（greedy 与 pass@10） | 同一台 NC80 虚拟机 | 未记录 | 每小时 13.96 美元（East US） |
| Run 12 续训、v3 评测器重跑和 SFT v1 训练（Phase 6、7） | 未记录 | 未记录 | 未记录 VM 规格 |
| SFT v2 训练（Phase 7） | 1 × H100，未记录 VM 规格 | 12.2 分钟 | 未记录 VM 规格 |
| 重绘图表（第 4 步） | 本机 | 未记录 | 不产生 Azure 费用 |

数据来源：Run 1 至 Run 8 的耗时取自 [data/experiment_results.json](data/experiment_results.json) 的 `duration_minutes` 字段；Run 9 的 54 分钟和 Run 11 的 358.0 分钟（日志行 `Done in 358.0min`）见 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md#phase-5--扩规模跨域-opd三角验证正向信号run-11)；SFT v2 的耗时是 [data/sft_v2_meta.json](data/sft_v2_meta.json) 里的 `elapsed_min` = 12.17。这两个 JSON 文件都是 Git LFS 对象。[data/run11_train_script.py](data/run11_train_script.py) 和 [data/sft_v2_train_script.py](data/sft_v2_train_script.py) 在调用 `trainer.train()` 之前才开始计时，所以 Run 11 和 SFT v2 的耗时不含数据集和模型加载。离线测试的耗时来自 2026 年 12 月 8 日运行 `python -m unittest discover -s tests` 的结果（24 项测试，0.488 秒）。项目只把 Phase 1 至 4 的虚拟机记作 NC40，为跑 Run 11 把它升级到 NC80；[NCads H100 v5 系列](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/gpu-accelerated/ncadsh100v5-series)里的 NC40 是 `Standard_NC40ads_H100_v5`，带 1 张 H100 NVL。价格是 Azure Retail Prices API 的目录价（Linux，按需付费，2026 年 12 月 8 日读取）：`Standard_NC40ads_H100_v5` 每小时 6.98 美元，`Standard_NC80adis_H100_v5` 每小时 13.96 美元。项目没有记录区域，表中按 East US 计算。表中费用不含存储、网络、模型和数据集下载，也不含两次运行之间虚拟机空转的时间。结果 3 中 Run 11 的约 $98 是项目自己按每小时约 15 美元估算的，其中含约 30 分钟评测，本仓库没有文件记录这段时间（[docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md#成本分析)）。

## OPD 与其他多专家融合方法的对比

OPD 在学生自身生成的轨迹上对齐全词表概率分布（`L_OPD = sum_i w_i * D_KL(pi_theta || pi_Ei)`，对应 GKD 框架的 `lmbda=1.0`、`beta=1.0`），避开了参数空间干扰和多领域奖励冲突：

| 方法 | 专家融合机制 | 主要失败模式 | DeepSeek-V4 第 3 阶段 |
|---|---|---|---|
| 权重平均（Weight Averaging） | 模型参数算术平均 | 非线性能力相互干扰 | 未使用 |
| 任务算术（TIES、DARE） | 参数任务向量加权求和 | 参数空间启发式，输出漂移 | 未使用 |
| 混合 RL（多任务 PPO / GRPO） | 多领域标量奖励联合优化 | 奖励漏洞、跨领域冲突、训练不稳 | 已替换（V3.2 使用） |
| On-Policy Distillation（OPD） | 学生轨迹上的全词表反向 KL | 单步较慢；上限等于最强教师 | V4 采用 |

<img src="images/opd_vs_offline.png" width="900" alt="离线蒸馏与 On-Policy Distillation 对比图：离线蒸馏中教师生成答案、学生拟合教师轨迹，带来训练与推理分布偏移；On-Policy Distillation 中学生自主生成答案、教师对学生 token 打分，学生在自身分布上更新。">

完整机制解析——包括 MoE 架构专家与 OPD 领域教师的区别、针对 10 万以上词表的 hidden-state 缓存、为何 `top_logprobs <= 20` 的商用 API 无法运行全词表 OPD（[Azure OpenAI REST API 参考](https://learn.microsoft.com/en-us/azure/foundry/openai/reference)），以及 2026 年 OPD 代码生态——见 [docs/EXPLANATION_CN.md](docs/EXPLANATION_CN.md#opd-是什么)。

## 操作步骤

以下步骤先在任意本地机器上执行离线验证，再按需在 Azure H100 虚拟机上复现 2026 年 5 月的实验。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取代码并运行离线测试 | `git clone`，`python -m unittest discover -s tests` | 测试：不到 1 秒（[实测](docs/TESTING_CN.md#离线测试)）；拉取：未记录 |
| 2 | Azure 2 × H100 VM | 安装依赖并运行跨领域 OPD 训练（Run 11） | `OUTPUT_DIR=./outputs/run11 accelerate launch --num_processes 2 --mixed_precision bf16 data/run11_train_script.py` | 5h 58min（358.0 分钟） |
| 3 | Azure 1 × H100 VM | 运行普通 SFT v2 对照或早期单卡 GSM8K 脚本 | `OUTPUT_DIR=./outputs/sft_v2 python data/sft_v2_train_script.py` 或 `python scripts/run_opd.py` | SFT v2 约 13 分钟；GSM8K OPD 约 70 分钟 |
| 4 | 本机 | 可选重绘三张 PNG 图 | `python scripts/generate_diagrams.py --output-dir images` | 未记录 |

前置条件：

- **离线检查（第 1 步）。** 仅需 Python 3 标准库，无需 GPU、Azure 账号或 HuggingFace 下载。
- **GPU 训练（第 2、3 步）。** 运行 Run 11 双卡 DDP 需一台 Azure `Standard_NC80adis_H100_v5` 虚拟机（2 × NVIDIA H100 NVL，每卡 94 GB 显存，80 vCPU，640 GiB 内存，按 ~$15/hr 估算训练加评测约 $98）；运行 SFT v2 或早期 GSM8K 脚本需单卡 H100 NVL。依赖清单见 [requirements.txt](requirements.txt)（`torch>=2.1.0`、`transformers>=4.40.0`、`datasets>=2.18.0`、`accelerate>=0.29.0`、`trl>=0.8.0`；实测环境为 PyTorch 2.11.0+cu130 与 TRL 1.4.0），需可访问 HuggingFace 公开数据集（`google-research-datasets/mbpp`、`sahil2801/CodeAlpaca-20k`、`openai/gsm8k`）与模型（`Qwen/Qwen2.5-Math-1.5B-Instruct`、`Qwen/Qwen2.5-Coder-7B-Instruct`、`deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B`、`hbx/JustRL-DeepSeek-1.5B`）。
- **重绘图表（第 4 步）。** 需安装 `matplotlib>=3.8.0` 与 `Pillow>=10.0.0`。
- **完整 JSON 实体（可选）。** 如需读取 `data/` 下 6 个 LFS 指针对应的完整 JSON，先运行 `git lfs pull`。

### 1. 拉取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/Multi-Expert-OPD-Distillation
cd DL-Algorithm-Insights/Multi-Expert-OPD-Distillation

python -m unittest discover -s tests -v
```

最后一条命令不依赖 GPU 和网络，运行结束时输出：

```text
Ran 24 tests in <n>s

OK
```

每个测试类的具体断言见 [docs/TESTING_CN.md](docs/TESTING_CN.md)。

### 2. 运行跨领域 OPD 训练（Run 11）

```bash
pip install -r requirements.txt
OUTPUT_DIR=./outputs/run11 accelerate launch --num_processes 2 --mixed_precision bf16 data/run11_train_script.py
```

[data/run11_train_script.py](data/run11_train_script.py) 会自动把 7B 教师的 `lm_head` 从 152064 行切片到 151936 行、将学生 `lm_head` 转为 fp32、并修改 `trainer.generation_kwargs`，随后运行 2 个 epoch（738 步 DDP）。2026 年 5 月实测的完成输出示例：

```text
[2026-05-10 ...] Training (~6-7 hours expected with DDP)
[2026-05-10 ...] Done in 358.0min
OPD Run11 FINAL pass@10: 91/164 = 55.49%
```

### 3. 运行普通 SFT v2 对照或早期 GSM8K 脚本

```bash
OUTPUT_DIR=./outputs/sft_v2 python data/sft_v2_train_script.py

python scripts/run_opd.py --output-dir ./outputs/gsm8k_opd
python scripts/eval_opd.py --checkpoint ./outputs/gsm8k_opd/opd/final --n 100 --output ./outputs/eval_results.json
```

`data/sft_v2_train_script.py` 以标准学习率 `lr=2e-5`、cosine 调度训练 2 个 epoch（单卡 H100 预计约 13 分钟），输出 `./outputs/sft_v2/sft/final` 与 `sft_v2_meta.json`。`scripts/run_opd.py` 保留早期 Phase 1-2 单卡 GSM8K 路径，`scripts/eval_opd.py` 在 GSM8K 上对比基线并计算 95% Wilson 置信区间。

### 4. 重绘图表

```bash
python scripts/generate_diagrams.py --output-dir images
python scripts/generate_loss_curve.py --output-dir images
```

运行后生成 `images/opd_vs_offline.png`、`images/multi_teacher_opd.png` 与 `images/opd_loss_curve.png`。

### 某一步停下来时

| 看到的现象 | 处理方式 |
|---|---|
| `RuntimeError: CUDA is required for this OPD training script.` | 在配备 CUDA GPU 的虚拟机上运行 `scripts/run_opd.py`；纯 CPU 环境请运行 `python -m unittest discover -s tests` |
| `Assertion 'probability tensor contains either inf, nan or element < 0' failed` | 在矩阵乘前将学生 `lm_head` 权重转为 fp32（`trainer.model.lm_head = trainer.model.lm_head.float()`），参考 `data/run11_train_script.py`；矩阵乘之后的 `register_forward_hook` 无法阻止 bf16 溢出 |
| 在 `GKDTrainer` 里修改生成参数不生效 | 改写 `trainer.generation_kwargs` 并重建 `trainer.generation_config = GenerationConfig(**trainer.generation_kwargs)`；TRL `gkd_trainer.py` 第 439 行会忽略 `trainer.model.generation_config` |
| Qwen2.5 1.5B（151936）与 7B（152064）词表维度不一致 | 将教师 `lm_head` 权重切片至 `[:151936]` 并设置 `teacher_model.config.vocab_size = 151936`（`data/run11_train_script.py` 已内置） |
| loss 降到 `0.51` 附近但输出全是重复 `"!!!!!!"` | 立即停止；已触发反向 KL 模式坍塌——改用 fp32 `lm_head`、`max_grad_norm=0.5`、开启采样（`top_p=0.9`、`top_k=50`）并增大有效 batch size（DDP） |
| 贪婪解码后出现 `grad_norm=NaN` 且 loss 跌成 `0.0` | 不要在 on-policy rollout 中关闭采样（`do_sample=False`），保持采样开启并配合 fp32 logits |
| MATH-500 上出现 `RuntimeError: cannot reshape tensor of 0 elements` | 构造数据集前过滤掉格式化后 token 长度为 0 的提示词样本 |
| 加载数据集时报 `MBPP FAIL:` 或 `CodeAlpaca FAIL:` | 检查机器访问 HuggingFace 的出网连通性，并确认 `datasets>=2.18.0` |
| `data/*.json` 文件约 130 字节且首行为 `version https://git-lfs.github.com/spec/v1` | 执行 `git lfs pull` 拉取完整 JSON 实体；`tests/test_offline.py` 同时兼容 LFS 指针与拉取后的 JSON |
