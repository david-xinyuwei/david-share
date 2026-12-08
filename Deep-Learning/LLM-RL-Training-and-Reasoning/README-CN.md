# LLM 强化学习训练与推理增强：PPO、GRPO、GSPO、精度失配与 Budget Forcing

[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Qwen2.5--Coder--7B%20%C2%B7%20Qwen3--4B%20%C2%B7%20Phi--4%20%C2%B7%20Qwen2.5--7B-0078D4)](#目的)
[![方法](https://img.shields.io/badge/%E6%96%B9%E6%B3%95-PPO%20%C2%B7%20GRPO%20%C2%B7%20GSPO%20%C2%B7%20Budget%20Forcing-0078D4)](#实现效果)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-H100%2080GB%20%C2%B7%20A100%2080GB%20%2F%2040GB-0078D4)](#操作步骤)
[![日期](https://img.shields.io/badge/%E6%97%A5%E6%9C%9F-2025--02%20%E8%87%B3%202026--12-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-19%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

团队要给开放权重语言模型加入多步推理或可验证代码生成能力时，通常会面对 5 个实际问题：该选哪类 RL 训练与奖励设计、基于编译器的 GRPO 能否让小代码模型通过语法检查、单卡 SFT 和 GRPO 在数学与推理任务上能跑到什么结果、为什么训练和采样用不同引擎时 BF16 会导致奖励崩塌，以及推理阶段的 Budget Forcing 实际改变了什么。本目录整合了完整原理与实操文档（[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)）、`scripts/` 下可直接运行的嵌入式 C++ SFT + GRPO 脚本，以及 2026 年 12 月 7 日并入本目录的两个原独立项目：[`BF16-FP16-RL/`](BF16-FP16-RL/)（RL 流水线中的 BF16 与 FP16）和 [`Budget-Forcing-Inference/`](Budget-Forcing-Inference/)（s1K LoRA 微调与 vLLM Budget Forcing）。本目录也是《边缘侧AI小模型训练、优化与部署》（*Edge-Side AI: Training, Optimizing and Deploying Small Models*，机械工业出版社，2026）第 §3.2.2 节的配套参考目录（书中印刷路径 `Deep-Learning/SLM-DeepSeek-R1` 指向此处，原有路径全部保留）。

1. PPO、GRPO、DeepSeek-R1、DeepSeekMath-V2 和 GSPO 在奖励分配与策略更新稳定性上有什么区别？
2. 两阶段 SFT + GRPO 搭配编译器奖励，能否把 `Qwen/Qwen2.5-Coder-7B`（`scripts/embedded_grpo_train.py`）训练到输出通过语法检查的 STM32 C 代码？
3. `unsloth/Qwen3-4B-Base` 数学 SFT + GRPO，以及书中引用的 `microsoft/phi-4` 和 `google/gemma-3-270m` 单卡实测跑出了什么结果？
4. 为什么 RL 采样与训练使用不同引擎时 BF16 会引发奖励崩塌，改用 FP16 能把散度降低多少（[`BF16-FP16-RL/`](BF16-FP16-RL/)）？
5. 在单卡 NVIDIA A100 40 GB 上跑 s1K LoRA 微调与 vLLM Budget Forcing 会得到什么表现（[`Budget-Forcing-Inference/`](Budget-Forcing-Inference/)）？

5 个问题的答案在[实现效果](#实现效果)。完整机制推导、公式、提示词模板、内嵌的 Qwen3 / Phi-4 / Gemma 3 训练代码与 Test-time Compute Scaling 说明在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)；离线测试与覆盖边界在 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)；两个并入章节的原始文档和文件完整保留在 [`BF16-FP16-RL/`](BF16-FP16-RL/) 和 [`Budget-Forcing-Inference/`](Budget-Forcing-Inference/)。要运行离线检查或在自己的 GPU 虚拟机上复现脚本，按[操作步骤](#操作步骤)执行。

<img src="images/1.png" width="900" alt="三种 RL 推理训练模式对比图：Direct RL 只按最终答案打分；Multi-Step RL with Outcome Reward Model 输出多步推理但只按最终答案打分；Multi-Step RL with Process Reward Model 对每一步推理和最终答案都打分。">

图里展示的是 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) Part 1 讲解的 3 种 RL 推理训练模式：Direct RL（只对最终答案给奖励）、Multi-Step RL + Outcome Reward Model（ORM，显式展开多步推理但仍只按最终答案给奖励，DeepSeek-R1 采用此模式），以及 Multi-Step RL + Process Reward Model（PRM，同时对中间每步和最终答案给奖励）。这是作者绘制的原理示意图。

开始之前要知道 4 点：

- **日期与依赖快照。** 记录的实验跨越 2025 年 2 月至 2025 年 12 月（`requirements.txt` 固定了 `torch==2.7.0`、`transformers==4.52.4`、`trl==0.19.0`、`unsloth==2025.6.3`、`vllm==0.9.1`）。截至 2025 年 7 月 30 日，Unsloth 最高支持到 `TRL 0.19.1`，而 GSPO 的 `importance_sampling_level="sequence"` 需要 `TRL >= 0.20`。
- **实测结果与论文引用区分。** 结果 2、3、5 来自本仓库记录的单卡训练与推理输出；结果 1 和结果 4 中的 DeepSeekMath-V2 竞赛成绩、GSPO 训练曲线以及 BF16 与 FP16 的 KL 对比数据来自所引论文（[DeepSeekMath-V2](https://github.com/deepseek-ai/DeepSeek-Math-V2)、Qwen GSPO 与 [arXiv:2510.26788](https://arxiv.org/abs/2510.26788)）。
- **硬件要求与离线范围。** 训练脚本需要 Linux、40–80 GB 显存的 CUDA GPU，以及外部编译器（`clang`、`arm-none-eabi-gcc`、`cppcheck`）。`tests/` 下的 19 项单元测试只用 Python 标准库，不调用 GPU 或网络。
- **保持原样的历史差异。** `scripts/run_train.sh` 在 `full_compile` 模式传入 `--no-use_syntax_only`，而 `scripts/embedded_grpo_train.py` 用 `action="store_true"` 定义 `--use_syntax_only`；[`Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb`](Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb) 的 Cell 7 源码改为 `microsoft/phi-4`，但保存的输出仍来自 `Qwen/Qwen2.5-7B-Instruct`。两份原文件保持不动，并在[实现效果](#实现效果)和[某一步停下来时](#某一步停下来时)如实说明。

## 实现效果

按工作的先后顺序，5 个结果：

1. [PPO、GRPO、DeepSeek-R1、DeepSeekMath-V2 与 GSPO 的奖励机制](#结果-1ppogrpodeepseek-r1deepseekmath-v2-与-gspo-的奖励机制)：GRPO 用组内相对优势去掉 Critic（4 样本算例均值 `0.625`、标准差 `0.148`）；DeepSeekMath-V2 论文报告 IMO 2025 `83.3%`、CMO 2024 `73.8%`、Putnam 2024 `98.3%`（`118/120`）；GSPO 将裁剪提升到序列级以稳定 MoE（需 `TRL >= 0.20`）。
2. [Qwen2.5-Coder-7B 嵌入式 C 代码 SFT 与 GRPO 实测](#结果-2qwen25-coder-7b-嵌入式-c-代码-sft-与-grpo-实测)：在单卡 NVIDIA H100 `80GB` 上，SFT 损失在 `44` 秒内从 `1.36` 降到 `0.03`（降幅 `98%`）；`50` 步 GRPO 用时 `333` 秒，总奖励从 `1.75` 升至 `3.88`（涨 `122%`，第 `40` 步峰值 `4.95`，最终 KL `0.39`），`scripts/embedded_infer.py` 输出通过 `clang` 语法检查。
3. [Qwen3-4B 数学 GRPO、Phi-4 推理微调与 Gemma 3 270M 实测](#结果-3qwen3-4b-数学-grpophi-4-推理微调与-gemma-3-270m-实测)：`unsloth/Qwen3-4B-Base` SFT 损失从 `5.049` 降到 `4.0272`（困惑度 `156` 降至 `56`，A100 `80GB` 占显存 `41927MiB`），推理正确解析出 `<SOLUTION>19</SOLUTION>`；`microsoft/phi-4` 在 `30,000` 条 `dolphin-r1` 数据上 LoRA SFT 跑 `422` 步用时 `4` 小时（H100 显存 `72149MiB`）；`google/gemma-3-270m` 英译法 BLEU 从 `2.23` 升至约 `18`（第 `3` 轮达峰）。
4. [RL 流水线中的 BF16 与 FP16 训练推理精度失配](#结果-4rl-流水线中的-bf16-与-fp16-训练推理精度失配)：把 RL 采样与训练从 BF16（7 位尾数，`128` 档刻度）切到 FP16（10 位尾数，`1024` 档刻度），单 token KL 散度从 `7.64` 降到 `0.32`（降幅 `24×`），消除了在 `1,460` 道 MATH 题和 AIME 2024 上 `150–600` 步出现的奖励崩塌。
5. [单卡 A100 40 GB 上的 s1K LoRA 微调与 vLLM Budget Forcing](#结果-5单卡-a100-40-gb-上的-s1k-lora-微调与-vllm-budget-forcing)：`Qwen/Qwen2.5-7B-Instruct` 在 `1,000` 条 `simplescaling/s1K_tokenized` 上做 LoRA SFT 跑 `155` 步（`40,370,176` 个可训练参数），A100-SXM4-40GB 用时 `170.49` 分钟，峰值保留显存 `37.047 GB`（`93.655%`）；vLLM `0.7.2` Budget Forcing（`MAX_TOKENS_THINKING = 20000`，插入 `2` 次 `"Wait"`）在 `"How many r in raspberry?"` 上两次延长思考链，但仍答错为 `2` 个 `r`。

数据来源：结果 1 至 3 来自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)（其中 A100 `80GB` Qwen3-4B 实测记录于 2025 年 6 月 23 日，GSPO 的 TRL 版本核对记录于 2025 年 7 月 30 日，DeepSeekMath-V2 整理更新于 2025 年 12 月 13 日，H100 嵌入式 C++、Phi-4 与 Gemma 3 实测原文未记具体日期）以及 [`scripts/embedded_grpo_train.py`](scripts/embedded_grpo_train.py)、[`scripts/embedded_infer.py`](scripts/embedded_infer.py)、[`scripts/run_train.sh`](scripts/run_train.sh)。结果 4 来自 [`BF16-FP16-RL/`](BF16-FP16-RL/)，依据 Qi 等人论文 [arXiv:2510.26788](https://arxiv.org/abs/2510.26788)（2025 年 10 月）。结果 5 来自 [`Budget-Forcing-Inference/`](Budget-Forcing-Inference/) 以及 [`Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb`](Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb) 的已保存输出（日志记录时间为 `02-11`，环境为 `vllm 0.7.2`、`transformers 4.48.3`、`torch 2.5.1+cu124`，输出中未打印年份）。

### 结果 1：PPO、GRPO、DeepSeek-R1、DeepSeekMath-V2 与 GSPO 的奖励机制

| 方法 | 奖励信号 | 策略更新与架构 | 适用边界 |
|---|---|---|---|
| PPO / RLHF | 训练好的 Reward Model | 4 个角色：Actor、Critic（Value）、Reference、Reward Model | Critic 与 Reward 模型显存开销大，容易出现 reward hacking |
| GRPO（DeepSeek-R1） | 基于规则的结果 + 格式奖励 | 去掉 Critic，按同组 `G` 条采样的组内相对优势 $A_i = (r_i - \bar{r}) / \sigma(r)$ 加 KL 惩罚更新；4 阶段流程（`SFT-1` -> `RL-1` -> `SFT-2` -> `RL-2/RLHF`） | MoE 路由漂移时，token 级比率裁剪容易不稳定 |
| DeepSeekMath-V2 | 训练好的证明 Verifier + Meta-Verifier | Verifier 与 Generator 协同演化，面向无简短数值答案的数学证明；论文成绩：IMO 2025 `83.3%`（解出 P1–P5）、CMO 2024 `73.8%`、Putnam 2024 `98.3%`（`118/120`，人类最高 `90`） | 训练代码与数据未开源；推理开销高（约 `5000` 次调用/题） |
| GSPO（Qwen 团队） | 序列级结果奖励 | 序列级重要性采样比率与裁剪，MoE 不再需要 Routing Replay | 需要 `TRL >= 0.20`（截至 2025 年 7 月 30 日 Unsloth 仅支持 `TRL 0.19.1`）；在 Dense 模型上收益有限 |

在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) Part 4 的 GRPO 算例中，4 条输出的奖励 `[0.6, 0.8, 0.4, 0.7]` 对应均值 `0.625`、标准差 `0.148`、相对优势 `[-0.169, 1.182, -1.519, 0.507]`（`tests/test_offline.py` 已做数值复算）。

<img src="images/gspo_experiment_results.png" width="900" alt="Qwen GSPO 论文四子图实验结果：随训练算力增加，红色 GSPO 曲线在 Training Reward、AIME 2024 Pass@1、LiveCodeBench Pass@1 和 CodeForces Elo Rating 四项指标上均高于蓝色 GRPO 曲线。">

来自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) Part 9 引用的 Qwen GSPO 论文原图：在 MoE 训练中，随算力增加，GSPO（红线）在训练奖励与三项基准上均高于 GRPO（蓝线）。

### 结果 2：Qwen2.5-Coder-7B 嵌入式 C 代码 SFT 与 GRPO 实测

在单卡 NVIDIA H100 `80GB` 上，使用 Unsloth（`2025.6.3`）与 TRL（`0.19.0`，`GRPOTrainer`），`scripts/embedded_grpo_train.py` 用 `8` 个 STM32/FreeRTOS C 任务重复 `50` 次（`400` 条 SFT 样本）和 `18` 个任务提示词重复 `20` 次（`360` 条 GRPO 样本）训练 `Qwen/Qwen2.5-Coder-7B`（`lora_rank=16`、`max_seq_len=2048`、`num_gen=4`）。

| 阶段与指标 | 初始值（第 10 步） | 峰值 / 终值（第 40 或 50 步） | 耗时与说明 |
|---|---|---|---|
| SFT 损失 | `1.36` | 第 `50` 步 `0.03`（`-98%`） | `44` 秒（第 `20` 步 `0.56`、第 `30` 步 `0.14`、第 `40` 步 `0.07`） |
| GRPO 总奖励 | `1.75`（格式 `1.75`、语法 `0.0`） | 第 `40` 步峰值 `4.95`；第 `50` 步 `3.88`（`+122%`） | `50` 步用时 `333` 秒（总计约 `6` 分钟） |
| GRPO 语法奖励 | `0.0` | 第 `40` 步 `1.45`；第 `50` 步 `0.38` | 快速模式用 `clang -fsyntax-only` 搭配 `STM32_STUB_HEADERS` |
| 最终 KL 散度 | 未记录 | `0.39` | 按 Part 5 记录处于正常区间 |

[`scripts/embedded_infer.py`](scripts/embedded_infer.py) 的实测推理输出（见 `docs/EXPLANATION_CN.md` Part 5）：

```text
Task: Initialize GPIO PA5 as output for LED control

Generated code:
void GPIO_Init(void) {
    __HAL_RCC_GPIOA_CLK_ENABLE();
    GPIO_InitTypeDef GPIO_InitStruct = {0};
    GPIO_InitStruct.Pin = GPIO_PIN_5;
    GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
    GPIO_InitStruct.Pull = GPIO_NOPULL;
    GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;
    HAL_GPIO_Init(GPIOA, &GPIO_InitStruct);
}

Syntax check: PASSED
```

边界说明：训练数据由 `8` 条内置嵌入式模板重复生成，默认快速模式仅运行语法检查（`clang -fsyntax-only`），未在 STM32 硬件上执行，也未默认执行 `arm-none-eabi-gcc` 完整交叉编译。

### 结果 3：Qwen3-4B 数学 GRPO、Phi-4 推理微调与 Gemma 3 270M 实测

| 模型 | 阶段与数据集 | 硬件与显存 | 耗时 | 实测结果 |
|---|---|---|---|---|
| `unsloth/Qwen3-4B-Base` | SFT（`unsloth/OpenMathReasoning-mini` `cot`，`2.2k` 样本，`280` 步）+ GRPO（`open-r1/DAPO-Math-17k-Processed`） | 单卡 NVIDIA A100 `80GB` PCIe（`41927MiB` / `81920MiB`，`291W / 300W`，2025 年 6 月 23 日） | 未记录 | SFT 损失从 `5.049`（`epoch 0.04`）降到 `4.0272`（`epoch 0.92`，困惑度 `156` 降至 `56`，降幅约 `64%`）；推理测试解析出 `<SOLUTION>19</SOLUTION>` |
| `microsoft/phi-4`（书 §3.2.2） | LoRA SFT（`r=16`，`cognitivecomputations/dolphin-r1` `reasoning-deepseek` `30,000` 条，`90/10` 划分） | 单卡 NVIDIA H100（显存 `72149MiB`） | 约 `4` 小时（`422` 步，`3:55:39`） | 训练损失从第 `25` 步 `1.043900` 降到第 `400` 步 `0.726600`；验证损失从第 `200` 步 `0.766622` 降到第 `400` 步 `0.735911`；在 `<think>` 中正确解出 5L/6L 倒水题与三门问题变体 |
| `microsoft/phi-4` | 4-bit GRPO（`dolphin-r1` `10,000` 条，格式 + `<aha>` 奖励） | 单卡 GPU（原文未写型号） | `8:39:54`（`250` 步） | 奖励第 `5` 步为 `0.318750`，在 `0.260417`（第 `35` 步）到 `0.412500`（第 `105` 步）之间，第 `115` 步为 `0.331250`（截图只显示到 `250` 步中的第 `115` 步），稳定输出 `<reasoning>`、`<answer>` 与 `<aha>` 段落 |
| `google/gemma-3-270m` | 全参数微调（`Helsinki-NLP/opus-100` / `news_commentary`，英译法） | `6–12` GB 显存（RTX 4090） | 数小时 | BLEU 从 `2.23` 升至约 `18`（最高 `30`）；Base 优于 Instruct，第 `3` 轮达峰（评测图约 `11` vs `9.5`），第 `4` 轮开始过拟合且法译英能力退化 |

<img src="images/deepseek_r1_training.png" width="900" alt="Phi-4 在 30,000 条 dolphin-r1 数据上 LoRA 微调的 Jupyter 训练日志截图：422 步耗时 3 小时 55 分 39 秒，训练损失从第 25 步 1.043900 降到第 400 步 0.726600，验证损失在第 200 步为 0.766622、第 400 步为 0.735911。">

作者在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) Part 12（书 §3.2.2）保存的 Jupyter 训练截图：`microsoft/phi-4` LoRA SFT 在 `3:55:39` 内完成 `422` 步训练。

`unsloth/Qwen3-4B-Base` 推理测试输出摘录（见 `docs/EXPLANATION_CN.md` Part 7，该页内嵌完整 `mini_infer.py` 代码）：

```text
(grpo-env) root@a100vm:~# python mini_infer.py \
    --model_dir outputs/qwen3_grpo_f16 \
    --prompt "How many positive integers < 100 are divisible by 6 or 15?"
...
Total = 16 + 6 - 3
Total = 19
So, there are 19 positive integers less than 100 that are divisible by 6 or 15.<end_working_out><SOLUTION>19</SOLUTION>
Parsed answer: 19
```

边界说明：`Qwen3-4B`、`Phi-4` 与 `Gemma 3 270M` 的训练和推理脚本内嵌在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) Part 7、8、12 正文中，未单独拆成 `scripts/` 下的文件；仓库也不包含针对这些权重的独立测试集准确率评测。

### 结果 4：RL 流水线中的 BF16 与 FP16 训练推理精度失配

[`BF16-FP16-RL/`](BF16-FP16-RL/)（依据 Qi 等人 [arXiv:2510.26788](https://arxiv.org/abs/2510.26788)，2025 年 10 月；测试环境为 NVIDIA A100，搭配 VeRL、Oat、DeepSpeed 与 vLLM，数据集为 `1,460` 道 MATH 题与 AIME 2024）指出：BF16 只有 7 位尾数（`128` 档刻度，相对精度 $2^{-7} \approx 0.008$），会把相近的策略 logit（`10.231`、`10.237`、`10.225`）全部舍入到 `10.234`，导致采样引擎（vLLM）与训练引擎（PyTorch FSDP）之间误差逐 token 放大。

| 指标 | BF16（7 位尾数） | FP16（10 位尾数） | 差异 |
|---|---|---|---|
| 尾数刻度与精度 | `128`（`2^-7 ≈ 0.008`） | `1024`（`2^-10 ≈ 0.001`） | 数值密度高 `8×` |
| 单 token KL 散度（采样 vs 训练） | `7.64` | `0.32` | KL 降低 `24×` |
| `1000` token 累计 KL | 约 `7640` | 约 `320` | 累计漂移降低 `24×` |
| 训练稳定性与速度 | `150–600` 步崩塌 | 稳定收敛（快 `1.5–2×`） | 省去 FP32 推理的 `3×` 算力开销 |

<img src="BF16-FP16-RL/images/1.jpg" width="900" alt="来自 arXiv:2510.26788 的三子图训练曲线对比：在 DeepSeek-R1-Distill-Qwen-1.5B GRPO（VeRL）、DeepSeek-R1-Distill-Qwen-1.5B GRPO（Oat，AIME24）与 Qwen2.5-32B-Instruct GSPO（VeRL）上，蓝色 BF16 曲线停滞或崩塌，橙色 FP16 曲线持续上升。">

来自 [`BF16-FP16-RL/`](BF16-FP16-RL/) 引用的 [arXiv:2510.26788](https://arxiv.org/abs/2510.26788) 论文原图：在 GRPO（VeRL、Oat）与 GSPO（VeRL）上，FP16（橙线）避免了 BF16（蓝线）出现的奖励崩塌。

适用边界：该结论面向 RL 流水线。对按 BF16 预训练的模型做普通推理时，[`BF16-FP16-RL/`](BF16-FP16-RL/) 记录了 Gemma 3 案例：直接转成 FP16（`8.322 GB`）因超出 `±65,504` 动态范围而完全失败（只输出 EOS），需使用 BF16（`8.254 GB`）、AMP FP16 转 FP32（`11.029 GB`）或 FP32（`16.426 GB`）。

### 结果 5：单卡 A100 40 GB 上的 s1K LoRA 微调与 vLLM Budget Forcing

[`Budget-Forcing-Inference/`](Budget-Forcing-Inference/) 讲解并实测了 [s1](https://github.com/simplescaling/s1) 的 Budget Forcing 推理循环——拦截停止符、拼入 `"Wait"` 后回喂 vLLM 继续思考，完整代码与已保存输出见 [`Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb`](Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb)。

| 阶段 | 配置 | 实测输出（Notebook 已保存结果） |
|---|---|---|
| LoRA SFT（Cell 5） | `Qwen/Qwen2.5-7B-Instruct`、`simplescaling/s1K_tokenized`（`1,000` 条）、LoRA `r=16`、`batch_size=1`、`grad_accum=32`、`bf16=True`、`max_seq_length=32000`、`5` 轮 | 单卡 NVIDIA A100-SXM4-40GB（`39.557 GB`）；`155` 步，`40,370,176` 个可训练参数；耗时 `10229.2039` 秒（`170.49` 分钟）；峰值显存 `37.047 GB`（`93.655%`）；训练损失从第 `5` 步 `0.458100` 到第 `155` 步 `0.484100` |
| vLLM 引擎初始化（Cell 7） | vLLM `0.7.2`、`Qwen/Qwen2.5-7B-Instruct`、`dtype=torch.bfloat16`、`max_seq_len=32768`、`gpu_memory_utilization=0.90` | 权重占 `14.2487 GB`（`14.25 GiB`），KV 缓存 `16.91 GiB`（`19785` 个 CUDA 块），CUDA graph 捕获 `33` 秒，引擎初始化总计 `41.35` 秒 |
| Budget Forcing 循环（Cell 7） | `MAX_TOKENS_THINKING = 20000`、`NUM_IGNORE = 2`、`ignore_str = "Wait"`、`temperature = 0.0` | 在 `"How many r in raspberry?"` 上两次拦截停止符并续写思考链，但最终仍答错为 `2` 个 `"r"` |

[`Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb`](Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb) Cell 7 保存的标准输出：

```text
With budget forcing:
<|im_start|>system
You are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>
<|im_start|>user
How many r in raspberry?<|im_end|>
<|im_start|>assistant
<|im_start|>think
Raspberry has two "r"s. The word is spelled "raspberry" with the first "r" and the second "r" right after it.Wait, let me double-check the spelling just to be sure.

Raspberry is indeed spelled with two "r"s: "raspberry."Wait, I see the spelling is correct. The word "raspberry" has two "r"s.
```

这一现象印证了 [`Budget-Forcing-Inference/`](Budget-Forcing-Inference/) 正文的结论：Budget Forcing 能阻止模型过早停止、暴露中间推理链，但无法修补模型权重本身缺失的知识或错误判断。Notebook 一致性说明：Cell 4 将输出目录写为 `./s1-LoRA-Qwen2.5-14B-Instruct/`（即使 Cell 5 实际训练的是 `Qwen/Qwen2.5-7B-Instruct`）；Cell 7 源码后来改为 `microsoft/phi-4` 与 `"9.11 and 9.9, which is bigger?"`，但已保存输出仍来自上面的 `Qwen/Qwen2.5-7B-Instruct` 运行。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试，19 个 `unittest` 用例（第 1 步） | 你的机器，仅用 CPU | 不到 1 秒 | 无 Azure 费用 |
| 嵌入式 C++ SFT，`Qwen/Qwen2.5-Coder-7B`，结果 2（第 3 步） | 单卡 NVIDIA H100 80GB | 44 秒 | 不计价：未记录 VM 规格 |
| 嵌入式 C++ GRPO，50 步，结果 2（第 3 步） | 单卡 NVIDIA H100 80GB | 333 秒 | 不计价：未记录 VM 规格 |
| 用 `scripts/embedded_infer.py` 推理并做语法检查，结果 2（第 3 步） | 单卡 NVIDIA H100 80GB | 未记录 | 不计价：未记录 VM 规格 |
| `unsloth/Qwen3-4B-Base` 数学 SFT + GRPO，结果 3 | 单卡 NVIDIA A100 80GB PCIe，主机 `a100vm` | 未记录 | 不计价：未记录 VM 规格 |
| `unsloth/Qwen3-4B-Base` 用 `mini_infer.py` 做推理测试，结果 3 | 单卡 NVIDIA A100 80GB PCIe，主机 `a100vm` | 未记录 | 不计价：未记录 VM 规格 |
| `microsoft/phi-4` LoRA SFT，422 步，结果 3 | 单卡 NVIDIA H100 NVL，主机 `h100vm` | 3 小时 55 分 39 秒 | 不计价：未记录 VM 规格 |
| `microsoft/phi-4` 4-bit GRPO，250 步，结果 3 | 单卡 GPU，原文未写型号 | 8 小时 39 分 54 秒 | 不计价：未记录 VM 规格 |
| `google/gemma-3-270m` 全参数微调，结果 3 | RTX 4090 | 未记录 | 不计价：未记录 VM 规格 |
| s1K LoRA SFT，`Qwen/Qwen2.5-7B-Instruct`，155 步，结果 5（第 4 步） | 单卡 NVIDIA A100-SXM4-40GB，Google Colab | 10229.2039 秒（170.49 分钟） | 无 Azure 目录价：在 Google Colab 上运行 |
| vLLM 引擎启动（profile、KV 缓存、预热），结果 5（第 4 步） | 单卡 NVIDIA A100-SXM4-40GB，Google Colab | 41.35 秒 | 无 Azure 目录价：在 Google Colab 上运行 |
| Budget Forcing 生成，4 次 vLLM 调用，结果 5（第 4 步） | 单卡 NVIDIA A100-SXM4-40GB，Google Colab | 每次调用不到 1 秒 | 无 Azure 目录价：在 Google Colab 上运行 |

数据来源：离线测试的耗时是 2026 年 12 月 8 日实测的：在 Windows 上用 Python 3.13.17 运行 3 次 `python -m unittest discover -s tests`，每次都在 0.1 秒内报告 `Ran 19 tests` 和 `OK`，连同解释器启动不到 0.3 秒。嵌入式 C++ 的耗时和 GPU 来自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) Part 5（`SFT 耗时: 44 秒`、`GRPO 耗时: 333 秒 (50 steps)`）；Qwen3-4B 的 GPU 和主机名来自 Part 7 的 `nvidia-smi` 输出和命令提示符，这部分日志没有记录总耗时。Phi-4 的两个耗时取自训练截图 [`images/deepseek_r1_training.png`](images/deepseek_r1_training.png)（`422/422 3:55:39`）和 [`images/phi4_training_result.png`](images/phi4_training_result.png)（`250/250 8:39:54`）最后的进度条读数；H100 NVL 和主机 `h100vm` 来自 [`images/deepseek_r1_gpu.png`](images/deepseek_r1_gpu.png)。Part 12 对 Gemma 3 270M 只写了“时长：RTX4090 数小时”。s1K 和 Budget Forcing 的耗时是 [`Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb`](Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb) 的已保存输出：Cell 5 打印 `10229.2039 seconds used for training`；Cell 7 打印 `init engine (profile, create kv cache, warmup model) took 41.35 seconds`，还打印了 4 个 `Processed prompts` 进度条，每个的已用时间都是 `00:00`。Notebook 元数据里的 `"colab": {"gpuType": "A100"}` 说明它在 Google Colab 上运行。表里所有行都没有算费用：这些运行只记录了 GPU 型号或 Google Colab，没有记录 Azure VM 规格，所以 Azure Retail Prices API 的目录价（Linux 按需付费，2026 年 12 月 8 日读取）用不上。结果 1 和结果 4 没有记录运行耗时，表里没有对应行。每个耗时只覆盖所在行的阶段，不含环境安装（第 2 步）、从 Hugging Face 下载模型和数据集、存储、网络和机器空闲时间。

## 操作步骤

按下面步骤在本地跑通离线校验，并在 Linux CUDA 机器上复现嵌入式 C++ SFT + GRPO 脚本或 Budget Forcing Notebook。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 你的机器 | 获取目录并运行离线单元测试 | `git clone`（稀疏检出）和 `python -m unittest discover -s tests -v` | 数秒 |
| 2 | Linux GPU 虚拟机 | 安装系统 C 编译工具链与 Python 依赖 | `apt-get install -y clang cppcheck gcc-arm-none-eabi` 和 `pip install -r requirements.txt` | 未记录 |
| 3 | Linux GPU 虚拟机 | 运行嵌入式 C++ SFT + GRPO 训练与语法检查推理 | `cd scripts && ./run_train.sh test`（或 `full`），再运行 `python embedded_infer.py --model_dir outputs_embedded/embedded_coder_final --task "..."` | H100 `80GB` 跑 `50` 步 SFT + `50` 步 GRPO 约 `6` 分钟（SFT `44` 秒 + GRPO `333` 秒） |
| 4 | Linux GPU 虚拟机（可选） | 运行 s1K LoRA SFT + vLLM Budget Forcing，或按章切换 FP16 RL 精度 | `cd Budget-Forcing-Inference && pip install -r requirements.txt` 并运行 Notebook；FP16 AMP 配置见 [`BF16-FP16-RL/`](BF16-FP16-RL/) | A100 `40 GB` 跑 `5` 轮 s1K LoRA SFT 用时 `170.49` 分钟；vLLM 初始化 `41.35` 秒 |

前置条件：

- **硬件。** 第 1 步仅需 CPU。第 3 步实测环境为单卡 NVIDIA H100 `80GB`（建议 `80 GB` 显存；Qwen3-4B 实验用 A100 `80GB`）。第 4 步实测环境为单卡 NVIDIA A100-SXM4-40GB（峰值保留显存 `37.047 GB`）。
- **操作系统与工具链。** 第 2–3 步需要 Linux（`apt-get`）及 `clang`、`cppcheck`、`gcc-arm-none-eabi`。第 1 步离线测试可在 Windows、Linux 或 macOS 运行。
- **Python 与依赖包。** 第 1 步仅需 Python 3 标准库。第 2–3 步使用 [`requirements.txt`](requirements.txt)（固定 `torch==2.7.0`、`transformers==4.52.4`、`trl==0.19.0`、`peft==0.15.2`、`unsloth==2025.6.3`、`vllm==0.9.1`）。第 4 步使用 `Budget-Forcing-Inference/requirements.txt`（Notebook 实测版本为 `torch 2.5.1+cu124`、`transformers 4.48.3`、`trl 0.14.0`、`vllm 0.7.2`、`flash_attn 2.7.4.post1`）。
- **Hugging Face 访问权限。** 第 3–4 步会从 Hugging Face 下载基础模型（`Qwen/Qwen2.5-Coder-7B`、`Qwen/Qwen2.5-7B-Instruct` 或 `microsoft/phi-4`）和数据集（`simplescaling/s1K_tokenized`）；如遇受限模型需设置 `HF_TOKEN`。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Deep-Learning/LLM-RL-Training-and-Reasoning
cd Deep-Learning/LLM-RL-Training-and-Reasoning

python -m unittest discover -s tests -v
```

离线测试不依赖 GPU、编译器或网络，结束时输出：

```text
Ran 19 tests in <n>s

OK
```

### 2. 安装嵌入式 C++ SFT + GRPO 依赖

```bash
apt-get install -y clang cppcheck gcc-arm-none-eabi
pip install -r requirements.txt
```

开始训练前，先确认 `which clang`、`which cppcheck` 和 `which arm-none-eabi-gcc` 都能返回路径。

### 3. 运行嵌入式 C++ SFT + GRPO 训练与推理

请在 `scripts/` 目录下执行，使 [`scripts/embedded_infer.py`](scripts/embedded_infer.py) 能从 [`scripts/embedded_grpo_train.py`](scripts/embedded_grpo_train.py) 导入 `STM32_STUB_HEADERS`，且 [`scripts/run_train.sh`](scripts/run_train.sh) 能找到 `embedded_grpo_train.py`：

```bash
cd scripts
./run_train.sh test
./run_train.sh full
python embedded_infer.py \
    --model_dir outputs_embedded/embedded_coder_final \
    --task "Initialize GPIO PA5 as output for LED"
```

`./run_train.sh test` 跑 `10` 步 GRPO（`--batch_size 1 --num_gen 2`）；`./run_train.sh full` 跑 `2` 轮 SFT 加 `500` 步 GRPO（`--batch_size 2 --num_gen 4`），并将合并后的 16-bit 权重保存到 `outputs_embedded/embedded_coder_final`。当 `clang` 配合 `STM32_STUB_HEADERS` 验证通过提取的 C 代码时，`embedded_infer.py` 打印 `Syntax check: PASSED`。

### 4. 运行并入章节的实验流程

要复现 s1K LoRA SFT 与 vLLM Budget Forcing，在至少 `40 GB` 显存的 Linux GPU 上安装子目录依赖并运行 [`Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb`](Budget-Forcing-Inference/_Thinking__LLMs_with_Simple_Fine_tuning_and_Budget_Forcing.ipynb)：

```bash
cd Budget-Forcing-Inference
pip install -r requirements.txt
```

要在 RL 流水线（训练与 vLLM 采样）中全链路启用 FP16 并监控采样与训练间的 KL 散度（`assert kl_div < 1.0`），按 [`BF16-FP16-RL/`](BF16-FP16-RL/) 中的 PyTorch AMP 代码与排查清单配置。

### 某一步停下来时

| 看到的报错或现象 | 处理方法 |
|---|---|
| `fatal error: 'stm32f4xx_hal.h' file not found` | 在代码前拼入 [`scripts/embedded_grpo_train.py`](scripts/embedded_grpo_train.py) 中的 `STM32_STUB_HEADERS`；在 `scripts/` 目录下运行 `check_syntax`、`check_compile` 和 `scripts/embedded_infer.py` 时会自动拼入。 |
| `error: use of undeclared identifier 'GPIO_PIN_RESET'` | 确认 `STM32_STUB_HEADERS` 中包含 `#define GPIO_PIN_RESET 0` 和 `#define GPIO_PIN_SET 1`（见 `scripts/embedded_grpo_train.py` 第 149–150 行）。 |
| `scripts/embedded_infer.py` 输出 `Could not run syntax check:` | 安装 `clang`（`apt-get install -y clang`）并确认 `which clang` 可用。 |
| `scripts/run_train.sh` 报错 `Unknown mode:` | 仅传入 `test`、`sft`、`grpo`、`full` 或 `full_compile`。 |
| 运行 `./run_train.sh full_compile` 时报 `unrecognized arguments: --no-use_syntax_only` | `scripts/embedded_grpo_train.py` 用 `action="store_true", default=True`（而非 `BooleanOptionalAction`）定义 `--use_syntax_only`；可先直接运行 `embedded_grpo_train.py`（快速语法模式），或在本地副本中修改该参数定义后再跑完整交叉编译模式。 |
| s1K Notebook 出现 `use_cache=True is incompatible with gradient checkpointing` | 正常提示信息；`SFTTrainer` 会自动切换为 `use_cache=False`。 |
| BF16 预训练模型切到 FP16 推理时只输出 EOS 或出现 `NaN`/`Inf` | 在 A100 / H100 / RTX 40xx 上使用原生 BF16，或在 V100 / RTX 30xx 上改用 AMP（`float16` 权重加 `float32` autocast，见 [`BF16-FP16-RL/`](BF16-FP16-RL/)）。 |
| 为 GSPO 设置 `importance_sampling_level="sequence"` 时 `TRL` 报错 | 升级到 `TRL >= 0.20`；当前固定的 `requirements.txt` 版本为 `trl==0.19.0`。 |
| Notebook `pip install` 时提示 `gcsfs ... requires fsspec==2024.10.0` | Notebook Cell 2 记录的 Colab 预装包冲突，不影响独立 Linux 环境训练。 |
