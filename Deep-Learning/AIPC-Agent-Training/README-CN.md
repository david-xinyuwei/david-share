# Azure A100 上的 AIPC Agent 训练飞轮：SFT、混合奖励 GRPO、增量 DPO 与 Agent Lightning

[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Llama--3.2--3B%20%C2%B7%20Qwen2.5--3B%20%C2%B7%20Phi--3.5--mini-0078D4)](#目的)
[![方法](https://img.shields.io/badge/%E6%96%B9%E6%B3%95-SFT%20%C2%B7%20GRPO%20%C2%B7%20DPO%20%C2%B7%20Agent%20Lightning-0078D4)](#实现效果)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-Azure%20Standard__NC24ads__A100__v4%20%C2%B7%20A100%2080GB-0078D4)](#操作步骤)
[![日期](https://img.shields.io/badge/%E6%97%A5%E6%9C%9F-2026--01%20%E8%87%B3%202026--03-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-20%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

团队在训练 3B 参数的领域助手（客服支持与 AI PC 技术问答）时，需要把监督微调、强化学习和偏好对齐串起来，同时避免输出质量退化。本仓库在单台 Azure [Standard_NC24ads_A100_v4](https://learn.microsoft.com/en-us/azure/virtual-machines/nc-a100-v4-series) 虚拟机（NVIDIA A100 80 GB PCIe）上，从 [meta-llama/Llama-3.2-3B-Instruct](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct) 出发跑完 5 阶段训练飞轮（`SFT` → `GRPO` → `DPO V1.2 风格` → `DPO V1.3 反馈` → `DPO V1.4 代码`），并对比了 3 轮 GRPO 奖励函数设计。本目录还收拢了 2026 年 12 月 7 日并入的章节子目录 [`Agent-Lighting/`](Agent-Lighting/)（保留原有 README 和全部脚本不变），包含用 Microsoft Agent Lightning（`agl.VERL` + GRPO）训练 `Qwen/Qwen2.5-3B-Instruct` 数学推理与 `Phi-3.5-mini-instruct` AIPC 飞轮的实验。本目录同时也是图书《边缘侧AI小模型训练、优化与部署》（*Edge-Side AI: Training, Optimizing and Deploying Small Models*，2026 年）第 3 章 [§3.6 / §3.6.3](../../Code-of-Book-Edge-AI/Chapter3-Training-and-Deployment/README-CN.md) 引用的配套仓库（`train_sft_aipc.py`、`train_grpo_aipc.py`、`train_dpo_style.py` 及全部根目录脚本均保持书中印制的路径）。

1. 用 [`download_and_prepare_data.py`](download_and_prepare_data.py) 准备的公开客服与 IT 工单数据跑监督微调（[`train_sft_aipc.py`](train_sft_aipc.py)），`meta-llama/Llama-3.2-3B-Instruct` 在单卡 A100 80 GB 上能否收敛？
2. 在 3B 模型上做 GRPO 强化学习时，纯规则奖励、纯 GPT-5.2 判分奖励和混合奖励（规则 + GPT-5.2）三轮方案表现如何（[`train_grpo_aipc.py`](train_grpo_aipc.py)、[`grpo_gpt_judge_pipeline.py`](grpo_gpt_judge_pipeline.py)、[`l5_hybrid_pipeline.py`](l5_hybrid_pipeline.py)）？
3. 在 GRPO 检查点之上串联 3 个增量 DPO 阶段（`V1.2 风格`、`V1.3 反馈`、`V1.4 代码`），实际训练过程产出什么结果（[`train_dpo_style.py`](train_dpo_style.py)、[`train_dpo_v1.3.py`](train_dpo_v1.3.py)、[`train_dpo_v1.4.py`](train_dpo_v1.4.py)、[`l5_hybrid_pipeline.py`](l5_hybrid_pipeline.py)）？
4. 最终 V1.4 模型相对基座 `meta-llama/Llama-3.2-3B-Instruct` 在 8 题 GPT-5.2 评测和 5 题中文推理对比中表现如何（[`logs/l5_hybrid.log`](logs/l5_hybrid.log)、[`EXPERIMENT-REPORT.md`](EXPERIMENT-REPORT.md)、[`logs/inference_compare.log`](logs/inference_compare.log)）？
5. 并入的 [`Agent-Lighting/`](Agent-Lighting/) 目录中，Microsoft Agent Lightning（`agl.VERL` + GRPO）在 `Qwen2.5-3B-Instruct` 数学推理和 `Phi-3.5-mini-instruct` AIPC 闭环飞轮上测出了哪些结果？

5 个问题的答案在[实现效果](#实现效果)。归档的完整训练说明、设计取舍和示例输出移至 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)；三轮 GRPO 实验分析保留在 [`EXPERIMENT-REPORT.md`](EXPERIMENT-REPORT.md)；离线测试覆盖范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)；并入的 Agent Lightning 章节原样保留在 [`Agent-Lighting/`](Agent-Lighting/)。要在本地运行离线测试或在 GPU 虚拟机上复现训练流程，按[操作步骤](#操作步骤)执行。

```mermaid
flowchart LR
    V0["V1.0 Base<br/>Llama-3.2-3B-Instruct"] --> SFT["SFT<br/>850 train / 50 val"]
    SFT --> GRPO["GRPO Hybrid<br/>200 prompts · 2 epochs"]
    GRPO --> DPO1["DPO V1.2 Style<br/>33 pairs"]
    DPO1 --> DPO2["DPO V1.3 Feedback<br/>33 pairs"]
    DPO2 --> DPO3["DPO V1.4 Code<br/>34 pairs"]
    DPO3 --> EVAL["GPT-5.2 Eval<br/>8 questions"]
```

图里展示的是 [`l5_hybrid_pipeline.py`](l5_hybrid_pipeline.py) 和 [`train_sft_aipc.py`](train_sft_aipc.py) 执行的 5 阶段根目录训练飞轮，数据来自 [`download_and_prepare_data.py`](download_and_prepare_data.py)。这是作者绘制的原创解释图。

开始之前要知道 4 点：

- **日期与依赖快照。** 根目录三轮 GRPO 实验报告日期为 2026 年 3 月 13 日（`Python 3.11`、`PyTorch 2.10.0`、`Transformers 4.57.6`、`TRL 0.26.1`）；原 README 验证日期为 2026 年 1 月 2 日；并入的 [`Agent-Lighting/aipc_flywheel/EXPERIMENT-REPORT.md`](Agent-Lighting/aipc_flywheel/EXPERIMENT-REPORT.md) 运行日期为 2026 年 1 月 3–4 日，[`Agent-Lighting/README-CN.md`](Agent-Lighting/README-CN.md) 日志时间戳为 `11/25/25`（`PyTorch 2.5.1`、`verl 0.5.0`、`vllm 0.7.0`、`ray 2.10.0`）。Azure 区域未记录。
- **API 与模型版本快照。** 截至 2026 年 3 月 13 日，根目录判分脚本调用 Azure OpenAI `gpt-5.2`（`api-version=2025-04-01-preview`），[`Agent-Lighting/`](Agent-Lighting/) 使用 `gpt-5.1-chat` / `gpt-5.2`（`2025-01-01-preview` / `2025-04-01-preview`）。重跑前需核对当前可用的 Azure OpenAI 模型和 API 版本。
- **已提交数据集的实际构成。** `data/` 下全部 9 个 JSONL 文件均由 [`download_and_prepare_data.py`](download_and_prepare_data.py) 从 `bitext` 客服数据集与 `Console-AI/IT-helpdesk-synthetic-tickets` 生成；因上游 Hugging Face 偏好数据集无数据文件，3 个 DPO 文件均按回答长短回退构造。`tests/` 下 20 项离线测试只依赖 Python 标准库，无需 GPU、Azure 密钥或联网。
- **保留文件中的既有差异（未修改原件）。** [`logs/l5_hybrid.log`](logs/l5_hybrid.log) 记录 Base `4.5/10` 对 V1.4 `5.0/10`（`+11.1%`），而 [`EXPERIMENT-REPORT.md`](EXPERIMENT-REPORT.md) 在同 8 个问题上记为 Base `4.0/10` 对 V1.4 `5.0/10`（`+25%`，推理采用 `do_sample=True, temperature=0.6`）。[`EXPERIMENT-REPORT.md`](EXPERIMENT-REPORT.md) 将 SFT `2.22 → 0.05` 归入 [`logs/sft_train.log`](logs/sft_train.log)（实际为 2 步冒烟日志），而真实 850 样本日志位于 [`logs/sft_train_v2.log`](logs/sft_train_v2.log)。[`l5_hybrid_pipeline.py`](l5_hybrid_pipeline.py) 与 [`grpo_gpt_judge_pipeline.py`](grpo_gpt_judge_pipeline.py) 在评测阶段硬编码了 `/root/Llama-3.2-3B-Instruct`，[`Agent-Lighting/run_full_evaluation_v5.sh`](Agent-Lighting/run_full_evaluation_v5.sh) 调用了未提交的 `inference_validation.py`。全部原有日志、报告、脚本与 `Agent-Lighting/` 文件保持原样未改。

## 实现效果

按工作的先后顺序，5 个结果：

1. [数据准备与 SFT 收敛（V1.0 到 V1.1）](#结果-1数据准备与-sft-收敛v10-到-v11)：`850` 条 SFT 训练数据与 `50` 条验证数据跑 `3` 个 epoch、`162` 步，耗时 `867.19` 秒（`14.5` 分钟），训练损失从第 10 步的 `2.2245` 降到第 150 步的 `0.0537`（第 160 步 `0.0601`）。
2. [3B 模型上的三轮 GRPO 奖励函数迭代](#结果-23b-模型上的三轮-grpo-奖励函数迭代)：纯规则奖励在 `212` 步内饱和于 `0.4847–0.5454`；纯 GPT-5.2 判分奖励全为负值（`-0.5950` 到 `-0.4650`，均值 `-0.5195`），令 V1.4 退化至 `2.8/10`（相对 Base `3.2/10` 为 `-12.5%`）；混合奖励在 `100` 步（`3,277` 秒）内保持正值（`0.1778–0.2658`，均值 `0.2191`，末步升至 `0.2658`），`20` 个记录区间中有 `18` 个 `frac_reward_zero_std = 0.0`。
3. [增量 DPO 链（V1.2 风格、V1.3 反馈与 V1.4 代码）](#结果-3增量-dpo-链v12-风格v13-反馈与-v14-代码)：在 `33`、`33`、`34` 对偏好数据上各跑 `27` 步（`beta = 0.1`、`lr = 5e-7`），混合奖励分支 DPO 耗时分别为 `40.78`、`26.69` 和 `41.43` 秒，末步损失 `0.6821`、`0.6309`、`0.6883`（`train_loss` 分别为 `0.6837`、`0.6802`、`0.6889`）；规则 GRPO 分支记录的末步/最小损失对应 `0.6342`、`0.6442`、`0.6676`。
4. [Base 与 V1.4 的 GPT-5.2 评测和中文推理对比](#结果-4base-与-v14-的-gpt-52-评测和中文推理对比)：V1.4 在 `8` 题 GPT-5.2 评测中两份记录均分均为 `5.0/10`——在 [`logs/l5_hybrid.log`](logs/l5_hybrid.log) 中比 Base `4.5/10` 高 `+11.1%`，在 [`EXPERIMENT-REPORT.md`](EXPERIMENT-REPORT.md) 中比 Base `4.0/10` 高 `+25%`；通用 IT 支持题提分明显（Active Directory 密码重置最高 `+6` 分），但本地 7B 部署题下降（`4 → 1`）。
5. [Agent Lightning VERL GRPO 数学推理与 Phi-3.5-mini 闭环飞轮](#结果-5agent-lightning-verl-grpo-数学推理与-phi-35-mini-闭环飞轮)：在 [`Agent-Lighting/`](Agent-Lighting/) 中，GRPO 训练 `Qwen2.5-3B-Instruct` 将 `GSM8K`（`1,319` 题）从 `81.0%` 提到 `84.0%`（`+3.0%`）、`MATH`（`5,000` 题）从 `69.0%` 提到 `73.0%`（`+4.0%`），第 22 步奖励 `2.88/4.0`；在 `Phi-3.5-mini-instruct` 上，`50` 样本 GPT-5.2 GRPO 达到 `2/10`（`20%`），高于 DPO/SFT 的 `0/10`（`0%`），而 `115` 样本 GRPO 在 `-0.54` 负奖励均值下回落至 `1/10`（`10%`）。

数据来源：结果 1 到 4 来自 2026 年 3 月 13 日在单台 Azure `Standard_NC24ads_A100_v4` 虚拟机上的运行日志与报告，见 [`logs/data_download.log`](logs/data_download.log)、[`logs/sft_train_v2.log`](logs/sft_train_v2.log)、[`logs/full_pipeline.log`](logs/full_pipeline.log)、[`logs/l5_pipeline.log`](logs/l5_pipeline.log)、[`logs/l5_hybrid.log`](logs/l5_hybrid.log)、[`logs/inference_compare.log`](logs/inference_compare.log) 与 [`EXPERIMENT-REPORT.md`](EXPERIMENT-REPORT.md)，归档完整说明见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)。结果 5 来自并入章节 [`Agent-Lighting/README-CN.md`](Agent-Lighting/README-CN.md) 与 [`Agent-Lighting/aipc_flywheel/EXPERIMENT-REPORT.md`](Agent-Lighting/aipc_flywheel/EXPERIMENT-REPORT.md)（2026 年 1 月 3–4 日）；`Agent-Lighting/` 对应的原始 parquet/JSON 评测文件未存放在本仓库中。离线检查细则见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：数据准备与 SFT 收敛（V1.0 到 V1.1）

[`download_and_prepare_data.py`](download_and_prepare_data.py) 从 [bitext/Bitext-customer-support-llm-chatbot-training-dataset](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset)（`26,872` 行）中随机抽样 `400` 行（`seed = 42`），并与 [Console-AI/IT-helpdesk-synthetic-tickets](https://huggingface.co/datasets/Console-AI/IT-helpdesk-synthetic-tickets) 全部 `500` 行合并为 `900` 条 SFT 数据。由于 `debabrata-ai/llama3-customer-support-preference` 仓库内不含数据文件（[`logs/data_download.log`](logs/data_download.log)），脚本自动回退为从 `bitext` 按回答长度构造 `100` 对偏好数据（较短为 `chosen`，较长为 `rejected`）。

| 阶段 | 数据文件 | 行数 | 格式与来源 |
|---|---|---|---|
| V1.1 SFT 训练集 | `data/aipc_sft_train.jsonl` | 850 | `{prompt, completion}`，来自 `bitext`（400）+ `IT-helpdesk`（500），按 850/50 划分 |
| V1.1 SFT 验证集 | `data/aipc_sft_val.jsonl` | 50 | `{prompt, completion}`，留出验证集 |
| V1.2 DPO 风格 | `data/aipc_style_dpo.jsonl` | 33 | `{prompt, chosen, rejected}`，由 `bitext` 按回答长度自动配对 |
| V1.3 DPO 反馈 | `data/aipc_feedback_v1.3.jsonl` | 33 | `{prompt, chosen, rejected}`，由 `bitext` 按回答长度自动配对 |
| V1.4 DPO 代码 | `data/aipc_code_feedback_v1.4.jsonl` | 34 | `{prompt, chosen, rejected}`，由 `bitext` 按回答长度自动配对 |

使用 [`train_sft_aipc.py`](train_sft_aipc.py) 在 `850` 条训练数据和 `50` 条验证数据上微调 `meta-llama/Llama-3.2-3B-Instruct`（`3` epochs、`162` 步、`lr = 2e-5`、`bf16`），用时 `867.19` 秒（`14.5` 分钟；摘自 [`logs/sft_train_v2.log`](logs/sft_train_v2.log)）：

```text
{'loss': 2.2245, 'grad_norm': 0.5390625, 'learning_rate': 1.888888888888889e-05, 'epoch': 0.19}
{'loss': 0.1093, 'grad_norm': 0.349609375, 'learning_rate': 1.7654320987654324e-05, 'epoch': 0.38}
{'loss': 0.0852, 'grad_norm': 0.3515625, 'learning_rate': 1.3950617283950617e-05, 'epoch': 0.94}
{'loss': 0.0537, 'grad_norm': 0.2578125, 'learning_rate': 1.6049382716049383e-06, 'epoch': 2.79}
{'loss': 0.0601, 'grad_norm': 0.298828125, 'learning_rate': 3.7037037037037036e-07, 'epoch': 2.98}
{'train_runtime': 867.1941, 'train_samples_per_second': 2.941, 'train_steps_per_second': 0.187, 'train_loss': 0.20199016472439707, 'epoch': 3.0}
```

局限：[`logs/sft_train_v2.log`](logs/sft_train_v2.log) 仅记录训练损失，日志中未打印 `eval_loss`。[`logs/sft_train.log`](logs/sft_train.log) 为早期 2 步冒烟运行（`36.84` 秒，损失 `10.6573 → 1.3019`），但 [`EXPERIMENT-REPORT.md`](EXPERIMENT-REPORT.md) 汇总表误将 `2.22 → 0.05` 标注到 `logs/sft_train.log`。

### 结果 2：3B 模型上的三轮 GRPO 奖励函数迭代

在 `checkpoints/aipc_sft_v1` 上依次验证了 3 套 GRPO 奖励函数设计（详见 [`EXPERIMENT-REPORT.md`](EXPERIMENT-REPORT.md)）：

| GRPO 轮次 | 奖励设计 | 日志奖励均值 | 零方差比例 | GPT-5.2 评测结果 |
|---|---|---|---|---|
| 第 1 轮：纯规则（[`logs/full_pipeline.log`](logs/full_pipeline.log)、[`logs/grpo_train_v2.log`](logs/grpo_train_v2.log)） | 关键词 + 长度 + 结构 + 无幻觉（`train_grpo_aipc.py`），`850` 条 prompt，`212` 步，`1,926.80` 秒（`32.1` 分钟） | `0.4847` 到 `0.5454`（饱和；报告记 `0.50–0.55`） | `0.0` 到 `0.075`（冒烟日志 [`logs/grpo_train.log`](logs/grpo_train.log) 第 1、3 步为 `1.0`） | 未做 GPT-5.2 评测 |
| 第 2 轮：纯 GPT-5.2 判分（[`logs/l5_pipeline.log`](logs/l5_pipeline.log)） | `1–10` 分映射为 `(score - 5) / 5`（`grpo_gpt_judge_pipeline.py`），`200` 条 prompt，`50` 步，`1,779.96` 秒（`29.7` 分钟） | `-0.5950` 到 `-0.4650`，均值 `-0.5195`（报告记 `-0.50`） | 10 个记录区间中为 `0.05` 到 `0.40` | 5 题均分从 `3.2/10` 降至 `2.8/10`（`-12.5%`） |
| 第 3 轮：规则 + GPT-5.2 混合（[`logs/l5_hybrid.log`](logs/l5_hybrid.log)） | `rule_reward`（`0–0.5`）+ `(score - 3) / 14`（`-0.143` 到 `+0.500`；`l5_hybrid_pipeline.py`），`200` 条 prompt，`100` 步，`3,276.70` 秒（`54.6` 分钟） | `0.1778` 到 `0.2658`，均值 `0.2191`（报告记 `+0.22`） | 20 个区间中有 18 个为 `0.0`（第 20、55 步为 `0.05`） | 8 题均分 `5.0/10`（日志 `+11.1%`，报告 `+25%`） |

[`logs/l5_hybrid.log`](logs/l5_hybrid.log) 关键轨迹摘录：

```text
[Test] Hybrid reward...
  Good response: 0.664 (expect > 0.3)
  Bad response:  -0.143 (expect < 0.1)
Step   5 (epoch 0.1): reward=0.2299, reward_std=0.0978, frac_reward_zero_std=0.0
Step  25 (epoch 0.5): reward=0.2390, reward_std=0.1156, frac_reward_zero_std=0.0
Step  50 (epoch 1.0): reward=0.2192, reward_std=0.1063, frac_reward_zero_std=0.0
Step  65 (epoch 1.3): reward=0.2541, reward_std=0.1136, frac_reward_zero_std=0.0
Step 100 (epoch 2.0): reward=0.2658, reward_std=0.1021, frac_reward_zero_std=0.0
GRPO done in 3277s
```

局限：[`l5_hybrid_pipeline.py`](l5_hybrid_pipeline.py) 注释写 GPT 调节区间为 `-0.3 ~ +0.5`，而代码公式 `(score - 3) / 14` 在整数 `1..10` 上实际取值为 `-0.143` 到 `+0.500`。第 2 轮纯 GPT-5.2 判分评测了 `5` 题（`logs/l5_pipeline.log`），第 3 轮混合奖励评测了 `8` 题（`logs/l5_hybrid.log`）。

### 结果 3：增量 DPO 链（V1.2 风格、V1.3 反馈与 V1.4 代码）

3 个 DPO 阶段均在 `data/` 已提交的偏好切片上训练 `3` 个 epoch（`27` 步、`beta = 0.1`、`lr = 5e-7`、有效 batch 为 `4`）：

| DPO 阶段 | 偏好数据文件（对数） | 混合 GRPO 分支损失（首步 → 末步，train_loss） | 规则 GRPO 分支损失（首步 → 末步，train_loss） | 运行时间 |
|---|---|---|---|---|
| V1.2 风格（`checkpoints/aipc_dpo_v1.2`） | `data/aipc_style_dpo.jsonl`（33） | `0.6931 → 0.6821`（第 24 步最小 `0.6375`；`train_loss 0.6837`） | `0.6931 → 0.7059`（第 9 步最小 `0.6342`；`train_loss 0.6881`） | 混合 `40.78` 秒 / 规则 `34.19` 秒 |
| V1.3 反馈（`checkpoints/aipc_dpo_v1.3`） | `data/aipc_feedback_v1.3.jsonl`（33） | `0.6931 → 0.6309`（`train_loss 0.6802`） | `0.6931 → 0.6442`（`train_loss 0.6873`） | 混合 `26.69` 秒 / 规则 `27.47` 秒 |
| V1.4 代码（`checkpoints/aipc_dpo_v1.4`） | `data/aipc_code_feedback_v1.4.jsonl`（34） | `0.6931 → 0.6883`（第 16 步最小 `0.6443`；`train_loss 0.6889`） | `0.6931 → 0.6676`（`train_loss 0.6853`） | 混合 `41.43` 秒 / 规则 `30.93` 秒 |

早期在 2–3 对样本上运行的 5-epoch 独立冒烟日志保存在 `logs/dpo_style.log`（`4.09` 秒）、`logs/dpo_v1.3.log`（`2.33` 秒）与 `logs/dpo_v1.4.log`（`3.59` 秒）。

局限：已提交的 `data/aipc_*dpo*.jsonl` 由 `bitext` 按回答长度自动配对生成，并非由 `generate_feedback_v1.4.py` 经 AST 筛选产出，因此现有日志未单独量化 V1.4 的 Python 代码语法通过率。

### 结果 4：Base 与 V1.4 的 GPT-5.2 评测和中文推理对比

[`logs/l5_hybrid.log`](logs/l5_hybrid.log) 和 [`EXPERIMENT-REPORT.md`](EXPERIMENT-REPORT.md) 都给出 V1.4 在 `8` 题上的均分为 `5.0/10`，但两份记录的 Base 均分及其中 4 题单题分数存在差异（生成使用 `do_sample=True, temperature=0.6`）：

| 评测问题 | `logs/l5_hybrid.log` 中 Base 对 V1.4 | `EXPERIMENT-REPORT.md` 中 Base 对 V1.4 | 变化方向 |
|---|---|---|---|
| AI PC 与普通笔记本区别 | `3/10` → `6/10` | `3/10` → `6/10` | 两份记录均为 `+3` |
| 本地部署 7B 语言模型 | `4/10` → `1/10` | `4/10` → `1/10` | 两份记录均为 `-3` |
| VPN 断连排查 | `7/10` → `6/10` | `7/10` → `6/10` | 两份记录均为 `-1` |
| NPU 相对 GPU 的推理优势 | `6/10` → `1/10` | `4/10` → `5/10` | 日志 `-5` 对报告 `+1` |
| 检查 Intel Core Ultra NPU 利用率 | `3/10` → `2/10` | `2/10` → `2/10` | 日志 `-1` 对报告 `0` |
| 无法安装最新 Windows 更新 | `6/10` → `8/10` | `4/10` → `6/10` | 两份记录均为 `+2` |
| 重置 Active Directory 密码 / 账户 | `3/10` → `9/10` | `4/10` → `7/10` | 日志 `+6` 对报告 `+3` |
| CPU 占用过高诊断 | `4/10` → `7/10` | `4/10` → `7/10` | 两份记录均为 `+3` |
| **8 题平均分** | **`4.5/10` → `5.0/10`（`+11.1%`）** | **`4.0/10` → `5.0/10`（`+25%`）** | **两份记录均分均为正提升** |

[`logs/l5_hybrid.log`](logs/l5_hybrid.log) 原始评测汇总：

```text
AVERAGE                                                  4.5/10  5.0/10

Improvement: +11.1%

=== L5 PIPELINE COMPLETE ===
```

在 5 题中文推理并排对比中（[`logs/inference_compare.log`](logs/inference_compare.log)，使用 [`inference_aipc_sft.py`](inference_aipc_sft.py)），V1.4 给出了分点结构化回答，但在第 3 题仍建议用数据中心显卡（`NVIDIA V100`、`NVIDIA A100`）做本地大模型部署，在第 4 题仍把 `Snapdragon X Elite` 说成手机处理器。这印证了 [`EXPERIMENT-REPORT.md`](EXPERIMENT-REPORT.md) 的数据覆盖边界：`850` 条 SFT 训练数据以通用 IT 支持与客服工单为主，缺少端侧 AI PC 硬件规格样本。

### 结果 5：Agent Lightning VERL GRPO 数学推理与 Phi-3.5-mini 闭环飞轮

并入章节 [`Agent-Lighting/`](Agent-Lighting/) 包含两组在 Azure `Standard_NC24ads_A100_v4`（NVIDIA A100 80 GB）上完成的实验：

| `Agent-Lighting/` 实验项 | 基座模型 | 数据集或评分标准 | 基线 → 训练后 | 关键指标 |
|---|---|---|---|---|
| 数学推理 GRPO（[`Agent-Lighting/README-CN.md`](Agent-Lighting/README-CN.md)、[`train_math_agent_vllm.py`](Agent-Lighting/train_math_agent_vllm.py)） | `Qwen/Qwen2.5-3B-Instruct` | `GSM8K`（`1,319` 道小学应用题） | `81.0%` → `84.0%` | 准确率 `+3.0%`；GPT-5.1 生成 `5,000+` 数学训练题 |
| 数学推理 GRPO（[`Agent-Lighting/README-CN.md`](Agent-Lighting/README-CN.md)） | `Qwen/Qwen2.5-3B-Instruct` | `MATH`（`5,000` 道竞赛题） | `69.0%` → `73.0%` | 准确率 `+4.0%`；第 22 步 `training/reward = 2.88`（上限 `4.0`），平均长度 `395.9` tokens，`kl_penalty = 0.108` |
| 显存门槛实测（[`Agent-Lighting/README-CN.md`](Agent-Lighting/README-CN.md)） | `Qwen2.5-0.5B` 对 `Qwen2.5-3B` | 单卡 VERL + vLLM + Ray 显存 | A10 `24 GB` OOM → A100 `80 GB` 通过 | A100 80 GB 占用约 `~69 GB`（`2` 小时）；A10 24 GB 在 `ref_init_model` 阶段 OOM |
| AIPC 飞轮 DPO / 蒸馏 SFT（[`EXPERIMENT-REPORT.md`](Agent-Lighting/aipc_flywheel/EXPERIMENT-REPORT.md)，2026 年 1 月 3–4 日） | `Phi-3.5-mini-instruct`（3.8B） | `10` 道 AIPC 题，GPT-5.2 五维度评分（满分 `20`，通过线 `>= 60%`） | DPO V1.3 / V1.4 / Distill V1（`50` 条） | 均为 `0/10`（`0%`），均分约 `~6.7`、`~6.2`、`~8.2`（满分 `20`） |
| AIPC 飞轮 GRPO V1 对 V2（[`EXPERIMENT-REPORT.md`](Agent-Lighting/aipc_flywheel/EXPERIMENT-REPORT.md)，2026 年 1 月 3–4 日） | `Phi-3.5-mini-instruct`（3.8B） | 同上 `10` 道 AIPC 题，纯 GPT-5.2 奖励 | `50` 条：`2/10`（`20%`，均分 `6.4/20`）→ `115` 条：`1/10`（`10%`，均分 `5.0/20`） | 负奖励均值 `-0.54` 导致数据扩充反而退化，直接促成根目录第 3 轮混合奖励设计 |

局限：[`Agent-Lighting/README-CN.md`](Agent-Lighting/README-CN.md) 与 [`Agent-Lighting/aipc_flywheel/EXPERIMENT-REPORT.md`](Agent-Lighting/aipc_flywheel/EXPERIMENT-REPORT.md) 中提到的原始 `validation_report.txt`、`validation_llm_judged.parquet` 与 `test_*_results.json` 未提交在本仓库中。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试，20 个 `unittest` 用例（第 1 步） | 本机，只用 CPU | 不到 1 秒 | 不产生 Azure 费用 |
| 下载并转换数据集，`download_and_prepare_data.py`（第 2 步） | Azure `Standard_NC24ads_A100_v4`，1 × A100 80GB PCIe | 未记录 | 每小时 3.673 美元（East US） |
| 下载基座模型 `meta-llama/Llama-3.2-3B-Instruct` 的 16 个文件，第 4 步要用 | 未记录；目标目录 `/root/Llama-3.2-3B-Instruct` | 7 秒 | 不计价：未记录在哪台机器上运行 |
| SFT `V1.0 → V1.1`，162 步，结果 1（第 3 步） | Azure `Standard_NC24ads_A100_v4`，1 × A100 80GB PCIe | 867.19 秒（14.5 分钟） | 0.88 美元（East US） |
| 第 1 轮 GRPO，纯规则奖励，212 步，结果 2 | Azure `Standard_NC24ads_A100_v4`，1 × A100 80GB PCIe | 1,926.80 秒（32.1 分钟） | 1.97 美元（East US） |
| 第 1 轮之后的 DPO V1.2、V1.3 与 V1.4，结果 3 | Azure `Standard_NC24ads_A100_v4`，1 × A100 80GB PCIe | 34.19、27.47 与 30.93 秒（合计 92.6 秒） | 0.09 美元（East US） |
| 第 2 轮 GRPO，纯 GPT-5.2 判分，50 步，结果 2 | Azure `Standard_NC24ads_A100_v4`，1 × A100 80GB PCIe | 1,779.96 秒（29.7 分钟） | 1.82 美元（East US） |
| 第 2 轮之后的 DPO V1.2、V1.3 与 V1.4 | Azure `Standard_NC24ads_A100_v4`，1 × A100 80GB PCIe | 22.67、29.24 与 35.41 秒（合计 87.3 秒） | 0.09 美元（East US） |
| 第 2 轮之后的 5 题 GPT-5.2 评测，结果 2 | Azure `Standard_NC24ads_A100_v4`，1 × A100 80GB PCIe | 未记录 | 每小时 3.673 美元（East US） |
| 第 3 轮 GRPO，混合奖励，100 步，结果 2（第 4 步） | Azure `Standard_NC24ads_A100_v4`，1 × A100 80GB PCIe | 3,276.70 秒（54.6 分钟） | 3.34 美元（East US） |
| 第 3 轮之后的 DPO V1.2、V1.3 与 V1.4，结果 3（第 4 步） | Azure `Standard_NC24ads_A100_v4`，1 × A100 80GB PCIe | 40.78、26.69 与 41.43 秒（合计 108.9 秒） | 0.11 美元（East US） |
| 8 题 GPT-5.2 评测，Base 对 V1.4，结果 4（第 4 步） | Azure `Standard_NC24ads_A100_v4`，1 × A100 80GB PCIe | 5 分钟，取自报告计时表，按整分钟记 | 0.31 美元（East US） |
| 5 题中文推理对比，`inference_aipc_sft.py`，结果 4（第 5 步） | Azure `Standard_NC24ads_A100_v4`，1 × A100 80GB PCIe | 未记录 | 每小时 3.673 美元（East US） |
| 冒烟运行：SFT 2 步，GRPO 3 步，独立 DPO V1.2、V1.3 与 V1.4 各 5 个 epoch | Azure `Standard_NC24ads_A100_v4`，1 × A100 80GB PCIe | 36.84、19.87、4.09、2.33 与 3.59 秒 | 0.07 美元（East US） |
| Agent Lightning 训练数据：用 Azure OpenAI GPT-5.1 生成 5,000+ 道数学题，结果 5 | Azure OpenAI；未记录运行脚本的机器 | 未记录 | 不计价：未记录 token 数和单价 |
| Agent Lightning 数学推理 GRPO，`Qwen/Qwen2.5-3B-Instruct`，结果 5（第 5 步） | Azure `Standard_NC24ads_A100_v4`，NVIDIA A100 80GB | 2 小时 | 7.35 美元（East US） |
| Agent Lightning 在 `Qwen2.5-0.5B` 上的尝试，`ref_init_model` 阶段 OOM，结果 5 | NVIDIA A10（24GB） | 未记录 | 不计价：未记录虚拟机规格 |
| Agent Lightning 的 GSM8K 与 MATH 评测，`run_full_evaluation_v5.sh`，结果 5 | Azure `Standard_NC24ads_A100_v4`，NVIDIA A100 80GB | 未记录 | 每小时 3.673 美元（East US） |
| `Phi-3.5-mini-instruct` 上的 AIPC 飞轮：DPO、蒸馏 SFT、GRPO V1 与 V2，以及 10 题评测，结果 5 | Azure A100 80GB 虚拟机；规格 `Standard_NC24ads_A100_v4` 取自章节 README | 未记录 | 每小时 3.673 美元（East US） |

数据来源：根目录各行写的虚拟机规格和 GPU 取自 [`EXPERIMENT-REPORT.md`](EXPERIMENT-REPORT.md)（`Standard_NC24ads_A100_v4`、`NVIDIA A100 80GB PCIe`），根目录的训练、评测和数据日志显示的都是同一个 conda 环境 `/root/miniconda3/envs/aipc_test`。SFT、GRPO、DPO 和冒烟运行的耗时是训练器打印的 `train_runtime`，分别见 [`logs/sft_train_v2.log`](logs/sft_train_v2.log)、[`logs/full_pipeline.log`](logs/full_pipeline.log)、[`logs/l5_pipeline.log`](logs/l5_pipeline.log)、[`logs/l5_hybrid.log`](logs/l5_hybrid.log)、[`logs/sft_train.log`](logs/sft_train.log)、[`logs/grpo_train.log`](logs/grpo_train.log)、[`logs/dpo_style.log`](logs/dpo_style.log)、[`logs/dpo_v1.3.log`](logs/dpo_v1.3.log) 和 [`logs/dpo_v1.4.log`](logs/dpo_v1.4.log)。7 秒是 [`logs/download_llama.log`](logs/download_llama.log) 里 Hugging Face 进度条的读数，这份日志只写了目标目录。8 题评测没有日志计时：5 分钟是 [`EXPERIMENT-REPORT.md`](EXPERIMENT-REPORT.md) 计时表里的一行，这张表按整分钟记（SFT 15 分钟，混合奖励 GRPO 55 分钟，每个 DPO 阶段 2 分钟）。[`logs/data_download.log`](logs/data_download.log)、[`logs/inference_compare.log`](logs/inference_compare.log) 以及 [`logs/l5_pipeline.log`](logs/l5_pipeline.log) 里的 5 题评测都没有记录耗时。Agent Lightning 各行的虚拟机规格取自 [`Agent-Lighting/README-CN.md`](Agent-Lighting/README-CN.md) 的「在 Azure 上运行」表；2 小时是该页 A100 成功验证一节写的「稳定训练2小时」（`Qwen2.5-3B`）；该页「快速开始」里的「A100约2-3小时」是预估，不是实测。[`Agent-Lighting/aipc_flywheel/EXPERIMENT-REPORT.md`](Agent-Lighting/aipc_flywheel/EXPERIMENT-REPORT.md) 只写了「Azure A100 80GB VM」，没有记录耗时。价格取自 Azure Retail Prices API，Linux 按需付费，读取日期为 2026 年 12 月 8 日；本目录没有记录 Azure 区域，因此按 East US 计价，`Standard_NC24ads_A100_v4` 每小时 3.673 美元。离线测试耗时是 2026 年 12 月 8 日实测的：在 Windows 上用 Python 3.13.17 运行 3 次 `python -m unittest discover -s tests`，每次都输出 `Ran 20 tests` 和 `OK`，测试本身不超过 0.81 秒，算上解释器启动也在 0.95 秒内结束。表中数字不含存储、网络、虚拟机空闲时间、`train_runtime` 之外的模型加载和检查点保存、环境安装，也不含 GPT-5.2 判分和 GPT-5.1 数据生成消耗的 Azure OpenAI token；本目录没有记录 token 数和单价。

## 操作步骤

以下步骤先在本地运行离线检查，再在 Azure A100 GPU 虚拟机上复现 2026 年 3 月 13 日的根目录训练飞轮。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 稀疏拉取目录并运行离线单元测试 | `git sparse-checkout set Deep-Learning/AIPC-Agent-Training`，`python -m unittest discover -s tests -v` | 数秒 |
| 2 | Azure A100 虚拟机 | 安装依赖并准备 SFT 与 DPO JSONL 数据 | `pip install -r requirements.txt`，`python download_and_prepare_data.py` | 1 分钟 |
| 3 | Azure A100 虚拟机 | 运行 SFT 训练（`V1.0 → V1.1`） | `python train_sft_aipc.py --model_name_or_path meta-llama/Llama-3.2-3B-Instruct --train_file data/aipc_sft_train.jsonl --val_file data/aipc_sft_val.jsonl --output_dir checkpoints/aipc_sft_v1 --report_to none` | 15 分钟（实测 `867` 秒） |
| 4 | Azure A100 虚拟机 | 运行混合奖励 GRPO + DPO V1.2/V1.3/V1.4 + 8 题 GPT-5.2 评测 | `python l5_hybrid_pipeline.py` | 61 分钟（GRPO `3,277` 秒 + DPO `109` 秒，见 [logs/l5_hybrid.log](logs/l5_hybrid.log)；评测约 5 分钟，见 [EXPERIMENT-REPORT.md](EXPERIMENT-REPORT.md#timing-a100-80gb)） |
| 5 | Azure A100 虚拟机 | 可选：运行独立 DPO、推理对比或 `Agent-Lighting/` 数学 GRPO | `python inference_aipc_sft.py --model checkpoints/aipc_dpo_v1.4 --compare` 或 `cd Agent-Lighting && python train_math_agent_vllm.py` | 推理：未记录；数学 GRPO：2 至 3 小时 |

第 3 步以及第 4 步中的 GRPO 和 DPO 部分是训练器记录的 `train_runtime`（[logs/sft_train_v2.log](logs/sft_train_v2.log)、[logs/l5_hybrid.log](logs/l5_hybrid.log)），其余时间是首次运行的估计，不是实测。

前置条件：

- **离线测试（第 1 步）。** 仅需 Python 3.11+ 标准库，不需要 GPU、Azure 凭据或网络连接。
- **硬件（第 2–5 步）。** 配备单张 NVIDIA A100 80 GB PCIe 的 Linux 虚拟机（`Standard_NC24ads_A100_v4`）。`Agent-Lighting/` 的 VERL GRPO 在 24 GB 显存（`A10`）上会 OOM，至少需要 40 GB 显存（80 GB 已验证）。
- **软件环境。** 根目录流程在 `Python 3.11`、`PyTorch 2.10.0`、`Transformers 4.57.6`、`TRL 0.26.1` 下测通（`requirements.txt`）。`Agent-Lighting/` 在 `Python 3.11.14`、`PyTorch 2.5.1`（CUDA 12.1）、`verl==0.5.0`、`vllm==0.7.0`、`ray==2.10.0` 与 `agentlightning` 下测通（`Agent-Lighting/agentL_h100.yml`）。
- **模型权重与 Azure OpenAI 凭据。** 需要 Hugging Face 上 [meta-llama/Llama-3.2-3B-Instruct](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct) 的访问权限（第 4 步评测循环默认读取 `/root/Llama-3.2-3B-Instruct`）。第 4 步（`l5_hybrid_pipeline.py`）、`grpo_gpt_judge_pipeline.py`、`generate_aipc_new_data.py` 与 `Agent-Lighting/judge_with_llm_agl.py` 需配置指向 `gpt-5.2`（或 `gpt-5.1-chat`）部署的 `AZURE_OPENAI_ENDPOINT` 和 `AZURE_OPENAI_API_KEY`。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/AIPC-Agent-Training
cd Deep-Learning/AIPC-Agent-Training

python -m unittest discover -s tests -v
```

预期输出（仅依赖标准库，不调用 GPU 或网络）：

```text
Ran 20 tests in <n>s

OK
```

### 2. 安装依赖并准备数据集

```bash
pip install -r requirements.txt
python download_and_prepare_data.py
```

预期输出（摘自 [`logs/data_download.log`](logs/data_download.log)）：

```text
=== Converting SFT data ===
Total SFT samples: 900
SFT train: 850, val: 50

=== Data preparation complete ===
  data/aipc_code_feedback_v1.4.jsonl: 34 rows
  data/aipc_feedback_v1.3.jsonl: 33 rows
  data/aipc_sft_train.jsonl: 850 rows
  data/aipc_sft_val.jsonl: 50 rows
  data/aipc_style_dpo.jsonl: 33 rows
```

### 3. 运行 SFT 训练（V1.0 到 V1.1）

```bash
python train_sft_aipc.py \
    --model_name_or_path meta-llama/Llama-3.2-3B-Instruct \
    --train_file data/aipc_sft_train.jsonl \
    --val_file data/aipc_sft_val.jsonl \
    --output_dir checkpoints/aipc_sft_v1 \
    --report_to none
```

预期输出（摘自 [`logs/sft_train_v2.log`](logs/sft_train_v2.log)）：

```text
{'train_runtime': 867.1941, 'train_samples_per_second': 2.941, 'train_steps_per_second': 0.187, 'train_loss': 0.20199016472439707, 'epoch': 3.0}
✅ Training complete. Model saved to checkpoints/aipc_sft_v1
```

### 4. 运行混合奖励 GRPO、增量 DPO 与评测

导出 Azure OpenAI 凭据，并确认 [`l5_hybrid_pipeline.py`](l5_hybrid_pipeline.py) 评测循环引用的基座权重位于 `/root/Llama-3.2-3B-Instruct`：

```bash
export AZURE_OPENAI_ENDPOINT="https://<your-apim-or-aoai-endpoint>/openai"
export AZURE_OPENAI_API_KEY="<your-api-key>"
python l5_hybrid_pipeline.py
```

预期输出（摘自 [`logs/l5_hybrid.log`](logs/l5_hybrid.log)）：

```text
[Test] Hybrid reward...
  Good response: 0.664 (expect > 0.3)
  Bad response:  -0.143 (expect < 0.1)
  GRPO done in 3277s
  V1.2 Style done
  V1.3 Feedback done
  V1.4 Code done
AVERAGE                                                  4.5/10  5.0/10
Improvement: +11.1%
=== L5 PIPELINE COMPLETE ===
```

### 5. 运行独立 DPO、推理或 Agent Lightning 脚本

按单阶段运行根目录脚本或查看中文并排推理对比（归档完整命令见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)）：

```bash
python train_grpo_aipc.py
python train_dpo_style.py
python train_dpo_v1.3.py
python train_dpo_v1.4.py
python inference_aipc_sft.py --model checkpoints/aipc_dpo_v1.4 --compare
```

运行并入章节的 Agent Lightning 数学推理流程（完整说明见 [`Agent-Lighting/README-CN.md`](Agent-Lighting/README-CN.md)）：

```bash
cd Agent-Lighting
conda env create -f agentL_h100.yml
conda activate agentL
python generate_training_data_gpt5_agl.py
python train_math_agent_vllm.py
python convert_checkpoint.py --checkpoint_dir checkpoints/math_agent/global_step_100 --base_model Qwen/Qwen2.5-3B-Instruct --output_dir merged_model
bash run_full_evaluation_v5.sh
```

### 某一步停下来时

| 看到什么 | 怎么处理 |
|---|---|
| `DPO preference download failed: ... doesn't contain any data files`（`download_and_prepare_data.py`） | 正常回退：脚本会自动从 `bitext` 生成 `33` / `33` / `34` 对 DPO 数据。确认 `data/aipc_style_dpo.jsonl`、`data/aipc_feedback_v1.3.jsonl` 与 `data/aipc_code_feedback_v1.4.jsonl` 已写出即可。 |
| `AZURE_OPENAI_API_KEY not set. Cannot generate data.`（`generate_aipc_new_data.py`） | 导出 `AZURE_OPENAI_API_KEY` 和 `AZURE_OPENAI_ENDPOINT`，或加 `--test` 生成本地样例，或直接用无需 API Key 的 `download_and_prepare_data.py`。 |
| `l5_hybrid_pipeline.py` 打印的 `Good response` 停在 `0.45` 左右且 GPT 调节项始终为 `0.0` | `AZURE_OPENAI_ENDPOINT` 或 `AZURE_OPENAI_API_KEY` 仍为占位符，或接口返回非 200 状态码（`gpt_judge` 捕获异常后返回 `0.0`）；核对端点 URL、密钥与 `gpt-5.2` 部署名。 |
| 第 4 步评测阶段报 `OSError` 或找不到 `/root/Llama-3.2-3B-Instruct` | 参照 `logs/download_llama.log` 将 `meta-llama/Llama-3.2-3B-Instruct` 下载到 `/root/Llama-3.2-3B-Instruct`，或在本地副本中修改硬编码评测路径。 |
| GRPO 训练在 `num_generations=4` 时报 `OutOfMemoryError` | 把 `num_generations` 降到 `2`，`per_device_train_batch_size` 设为 `1`，`gradient_accumulation_steps` 提高到 `16`（见 [`docs/RESULTS_CN.md`](docs/RESULTS_CN.md)）。 |
| V1.2–V1.4 增量 DPO 损失持平或上升 | 保持 `beta=0.1`，把学习率压到 `1e-7` 至 `5e-7`。 |
| `FileNotFoundError: No .safetensors, .bin, or .pt files found in checkpoint directory!`（`convert_checkpoint.py`） | 向 `--checkpoint_path` 传入直接包含权重文件的目录路径。 |
| `Error: Training data not found: ...`（`Agent-Lighting/train_math_agent_vllm.py`） | 先在 `Agent-Lighting/` 目录运行 `generate_training_data_gpt5_agl.py`、`prepare_gsm8k.py` 或 `prepare_math.py`。 |
| `Error: Cannot find trained model!` 或 `Warning: inference_validation.py not found, skipping`（`Agent-Lighting/run_full_evaluation_v5.sh`） | 先 `export TRAINED_MODEL=/path/to/converted_model`；`inference_validation.py` 未提交在 `Agent-Lighting/` 中，且同时拉起两个 vLLM 服务（各占 `gpu_memory_utilization=0.35`）需要 80 GB 显存。 |
| `Error: AZURE_OPENAI_API_KEY and AZURE_OPENAI_ENDPOINT must be set.`（`Agent-Lighting/judge_with_llm_agl.py`） | 运行判分脚本前先导出 `AZURE_OPENAI_ENDPOINT`、`AZURE_OPENAI_API_KEY`、`AZURE_OPENAI_DEPLOYMENT` 和 `AZURE_OPENAI_API_VERSION`。 |

