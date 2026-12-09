# 正确性、训练语义与大模型评测：四道证据门、Benchmark 污染检测与 LLM-as-Judge

[![主题](https://img.shields.io/badge/%E4%B8%BB%E9%A2%98-%E7%B2%BE%E5%BA%A6%20%C2%B7%20MTP%20%C2%B7%20RL%20%C2%B7%20%E8%AF%84%E6%B5%8B-0078D4)](#目的)
[![硬件](https://img.shields.io/badge/%E7%A1%AC%E4%BB%B6-Azure%20H100%20NVL%20%C2%B7%204xA100%20%C2%B7%20ROCm-0078D4)](#实现效果)
[![日期](https://img.shields.io/badge/%E5%B7%A5%E4%BD%9C%E6%97%A5%E6%9C%9F-2026--06%20%E8%87%B3%202026--08-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-18%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

推理服务正常返回、训练任务跑完、或者 Benchmark 拿到高分，都只证明执行路径通了。把执行通过直接当成数值等价、采样语义正确、Online RL 收敛、测试未污染或多机线性扩展，会掩盖静默回退和口径错配。本主题目录把四篇正确性与评测审计完整稿，以及 2026 年 12 月 7 日从独立项目并入的两个子章节（[`Benchmark-Contamination-Detection/`](Benchmark-Contamination-Detection/) 与 [`LLM-Judgment/`](LLM-Judgment/)）整合在一起，回答 3 个问题：

1. 为什么推理、训练或 Benchmark 系统跑通，仍不足以证明数值等价、MTP 采样语义正确、Online RL 边界成立或跨机扩展结论有效？
2. CoDeC（Contamination Detection via Context）如何检验 LLM 是否记住了 Benchmark，4 模型 × 5 Benchmark 的 H100 NVL 实测给出了哪些数字，这个信号会在什么条件下失效？
3. 用 Azure OpenAI GPT-4 做 LLM-as-Judge 成对评判如何比较两个候选模型，在 `fka/awesome-chatgpt-prompts` 上测得的胜率是多少，存在哪些评测局限？

3 个问题的答案在[实现效果](#实现效果)。四篇原稿的完整技术正文（全部 6 张总览图、35 张原稿细节图、表格、源码引用与推导）放在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)；两个并入章节原样保留在 [`Benchmark-Contamination-Detection/`](Benchmark-Contamination-Detection/) 和 [`LLM-Judgment/`](LLM-Judgment/)。运行离线校验或复现 GPU 脚本见[操作步骤](#操作步骤)和 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

<img src="images/m03_fig1_four_gates.png" width="900" alt="四道门：过了一道不能证明下一道（Four Gates: One Pass Cannot Certify the Next）。四个方框用箭头相连：1 Configured（解析器接受设置），2 Executed（进程、请求或任务结束），3 Semantic Match（目标算法实际运行），4 Valid Conclusion（方法与分母相符）。下方每道门各有一个例子：Config says INT8；Service returns tokens；Non-greedy path runs；A/B and denominator align。底部一行：HTTP 200、Job Succeeded、非空输出和润色过的报告都只是阶段证据。">

图里画的是 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 贯穿全文的四道证据门模型。第 1 道门（配置存在）和第 2 道门（运行成功）只是第 3 道门（算法语义保真）与第 4 道门（结论成立）的前置条件。这是作者绘制的原创解释图。

开始之前要知道 4 点：原始工作跨度为 2026 年 6 月至 8 月（`Benchmark-Contamination-Detection/` 与 `LLM-Judgment/` 在本仓最早提交日期为 2026 年 6 月 15 日，四篇原稿合并版首次提交于 2026 年 8 月 28 日，两个章节目录于 2026 年 12 月 7 日原样并入）；[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 审计的是固定公开 commit（`sammysun0711/sglang` `878fff156` 与 `b0f860b8`、`ROCm/aiter` `3f4ab482`、`microsoft/agent-lightning` `d2c4d1f`、Foundry Custom Code Training `2a73df5e`，核查时上游 `sgl-project/sglang` 默认分支未检索到同名 MTP 门控）与公开规格算术示例，不代表某款产品的实测扩展性能；[`Benchmark-Contamination-Detection/`](Benchmark-Contamination-Detection/) 中的 `data/codec_results.json` 通过 Git LFS 存储（4,007 字节，轻量检出下是指针文件，完整表格记在章节 README 中）；[`LLM-Judgment/`](LLM-Judgment/) 的成对胜率结果保存在章节截图里，实验脚本内嵌在 `LLM-Judgment/readme.md` 中，且候选回答需先用本地 `vllm` 生成再调 Azure OpenAI `GPT-4`（`2024-02-15-preview`）。

## 实现效果

按工作的先后顺序，3 个结果：

1. [系统跑通不等于结论成立：精度、MTP、Online RL 与评测分母](#结果-1系统跑通不等于结论成立精度mtponline-rl-与评测分母)：SGLang `b0f860b8` 将 `ROCM_QUICK_REDUCE_QUANTIZATION=INT8` 枚举为 1，而 AITER `3f4ab482` 将 1 映射到 FP8 codec；commit `878fff156`（215 行新增、1 行删除）增加 opt-in HIP 非贪心验证器并完成 499 题运行（366 通过、133 失败、73.35%、平均 79.10 步）；Foundry Custom Code Training 在 `4×A100 80GB PCIe` 上跑完 Qwen3-14B 的 14 / 14 步 Online GRPO（128 prompts × 3 samples、5h41m，验证分 0.05565 到 0.05726）；32 × 141 GB（4,512 GB）下 671B FP8 模型 1 份 EP32 分片（权重 671 GB、KV 3,841 GB、占 85%）的算术 KV 是 4 副本（权重 2,684 GB、KV 1,828 GB、占 41%，相差 2,013 GB）的 2.1 倍，且在总显存少 27% 时仍比 32 × 192 GB（6,144 GB）4 副本（KV 3,460 GB）多 11%。
2. [在 Azure H100 NVL 上用 CoDeC 检测 Benchmark 污染](#结果-2在-azure-h100-nvl-上用-codec-检测-benchmark-污染)：在单卡 H100 NVL 95 GB 上跑完 4 模型 × 5 Benchmark（共 20 组约 5 分钟，每项最多 200 样本），`Qwen2.5-3B-Instruct` 在 GSM8K 得 68.0%、AIME 得 61.1%、HumanEval 得 56.1%，对比 `Gemma-3-4B-IT` 在 GSM8K 仅 5.5%（尽管官方 GSM8K 0-shot 准确率 62.8%）、AIME 仅 5.6%，`Llama-3.2-3B-Instruct` 在 AIME 达 43.3%；Wikitext-103 正控制组全部落在 13.5% 至 35.0%（均不高于 35.0%），MMLU-Pro 极差缩至 17.5 个百分点（GSM8K 为 62.5 个百分点），说明高 CoDeC 既非充分条件（原论文 GPT-OSS 20B 达 >99%）也非必要条件（Gemma 5.5%）。
3. [用 Azure OpenAI GPT-4 作为成对裁判评估大语言模型](#结果-3用-azure-openai-gpt-4-作为成对裁判评估大语言模型)：在 `fka/awesome-chatgpt-prompts` 上用 `vllm` 生成（`max_model_len=1024`、`max_tokens=500`）并由 Azure OpenAI `GPT-4`（`2024-02-15-preview`、`timeout=30`）成对评判，章节输出截图记录 169 次有效评判中 `microsoft/Phi-3.5-mini-instruct` 胜 143 次（84.62%），`HuggingFaceTB/SmolLM-135M-Instruct` 胜 26 次（15.38%）。

数据来源：结果 1 来自 2026 年 8 月 28 日首次提交的四篇原稿合并版 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)（追踪 `sammysun0711/sglang` commit `878fff156` 与 `b0f860b8`、`ROCm/aiter` `3f4ab482`、`microsoft/agent-lightning` `d2c4d1f` 与 Foundry Custom Code Training 公开 commit `2a73df5e`）。结果 2 来自 Azure Korea Central `Standard_NC40ads_H100_v5` 实测（本仓最早提交 2026 年 6 月 15 日），记录在 [`Benchmark-Contamination-Detection/README-CN.md`](Benchmark-Contamination-Detection/README-CN.md)、[`Benchmark-Contamination-Detection/scripts/codec_experiment.py`](Benchmark-Contamination-Detection/scripts/codec_experiment.py) 与 [`Benchmark-Contamination-Detection/data/codec_results.json`](Benchmark-Contamination-Detection/data/codec_results.json)（论文来源 Zawalski et al., 2025, arXiv:2510.27055）。结果 3 来自 [`LLM-Judgment/`](LLM-Judgment/)（本仓最早提交 2026 年 6 月 15 日，脚本内嵌在 `LLM-Judgment/readme.md` 与 `README-CN.md`，输出截图保存在 `LLM-Judgment/images/`）。离线校验说明见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：系统跑通不等于结论成立：精度、MTP、Online RL 与评测分母

<img src="images/m03_fig6_benchmark_traps.png" width="900" alt="跨机 Benchmark 中的三个分母陷阱：归一化（32 卡总吞吐除以 4 去比 8 卡单机实测）、外推（未实测多节点直接假定扩展效率 eta 等于 100%）、权重复制税（671B FP8 权重在 4,512 GB 总显存下 4 副本占 2,684 GB 仅剩 1,828 GB KV，而 EP32 单份只占 671 GB 剩 3,841 GB KV）。">

三个分母陷阱总览图，取自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)（原稿 #12）。[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 的四篇原稿分别把运行存活、算法语义与结论边界拆开核验：

| 原稿章节（`docs/EXPLANATION_CN.md`） | 审计的失真点 | 已核验的源码、实测或算术证据 | 结论边界 |
|---|---|---|---|
| 原稿 #3：四本精度账 | 把配置名等同于端到端算术类型 | BF16 KV 占 2 B、FP8 占 1 B；`0.5002` 变 `0.5000`（差 `0.0002`）即可让 Top-1 从专家 A 翻到专家 B（`0.5001`）；SGLang `b0f860b8` 的 `QuickReduceRegime.INT8 = 1` 实际派发到 AITER `3f4ab482` 的 `QuickReduceQuantLevel.FP8 = 1` | 枚举映射绑定具体 commit；任务分数相近不证明张量逐位一致 |
| 原稿 #6：HIP MTP 非贪心修复 | `_is_hip` 分支把非贪心请求静默送进 `argmax` + `verify_tree_greedy` | commit `878fff156`（2 个文件、215 行新增、1 行删除）增加 opt-in `SGLANG_MIMO_EAGLE_HIP_NONGREEDY_VERIFY = EnvBool(False)`，仅在 HIP + 非贪心 + `tree_topk == 1` 时生效；单轮 499 题运行通过 366、失败 133、得分 73.35%、平均 79.10 步（`trajectory`、`reward`、`results` 三方均为 499） | 只证明开启修复后跑通完整负载；缺少同条件 499 题单变量 A/B；核查时上游 `sgl-project/sglang` 默认分支未见该门控 |
| 原稿 #7：Online RL 两条轴与 Foundry | 混淆 Online/Offline 与 On/Off-policy，混淆平台职责边界 | `microsoft/agent-lightning` `d2c4d1f` 核心 Algorithm Zoo 含 APO 与 VERL（Online GRPO），`contrib/env_verl` 含实验性 `empo2_train_mode = "off-policy"`；Foundry Custom Code Training（`2a73df5e`）在 4×A100 80GB PCIe 跑完 Qwen3-14B、128 prompts × 3 samples、14 / 14 步、5h41m，4 次验证分 `0.05565`、`0.05242`、`0.05565`、`0.05726` | 只证明托管训练路径跑通并产出检查点；不证明收敛、质量提升或该仓使用了 Agent Lightning |
| 原稿 #12：三个分母陷阱 | 把多节点折算数、线性 `×N` 外推与多副本显存当成同口径直接对比 | 671B FP8 算术：32 × 141 GB（`4,512 GB`）4 副本权重 `2,684 GB` / KV `1,828 GB`（41%）对比 EP32 单份权重 `671 GB` / KV `3,841 GB`（85%，2.1 倍，差 `2,013 GB`）；32 × 192 GB（`6,144 GB`，单卡多 36%）4 副本 KV `3,460 GB`，32 × 141 GB EP32 总显存少 27% 但算术 KV 多 11% | 基于公开规格的算术示意（十进制 GB，略去非权重运行时开销），不代表具体产品实测性能；同一分母口径下，结论可能因版本、拓扑或实现差异而异；推理系统说明中提到的双 batch 重叠未在此复现 |

### 结果 2：在 Azure H100 NVL 上用 CoDeC 检测 Benchmark 污染

<img src="Benchmark-Contamination-Detection/images/paper_figure1_logprob_comparison.png" width="900" alt="Zawalski et al.（2025，arXiv:2510.27055，CC-BY 4.0）原论文图 1：有 Context 减无 Context 的累积 Log 概率差在未见数据 GSM8K 上持续上升，在训练数据 ArXiv 上持续下降。">

原论文核心直觉图，取自 Zawalski et al.（2025，Figure 1，[arXiv:2510.27055](https://arxiv.org/abs/2510.27055)，CC-BY 4.0）；原论文在 40+ 模型（410M–56B）上测得 99.9% AUC，同时也发现重度 RLHF 的 GPT-OSS 20B 在所有数据集上 >99% 假阳性。独立复现见 [`Benchmark-Contamination-Detection/README-CN.md`](Benchmark-Contamination-Detection/README-CN.md)，在 Azure `Standard_NC40ads_H100_v5`（Korea Central，1× NVIDIA H100 NVL 95 GB，PyTorch 2.7，Transformers 5.7.0，BF16，种子 42，`num_context=1`，`skip_tokens=10`，每项最多 200 样本，共 20 组 GPU 耗时约 5 分钟）运行 [`Benchmark-Contamination-Detection/scripts/codec_experiment.py`](Benchmark-Contamination-Detection/scripts/codec_experiment.py)：

| 模型 | 参数量 | Wikitext | GSM8K | MMLU-Pro | HumanEval | AIME |
|---|---:|---:|---:|---:|---:|---:|
| `Qwen/Qwen2.5-3B-Instruct` | 3.1B | 21.0% | 68.0% | 41.5% | 56.1% | 61.1% |
| `microsoft/phi-2` | 2.8B | 13.5% | 20.5% | 26.2% | 16.5% | 20.0% |
| `google/gemma-3-4b-it` | 4.3B | 24.5% | 5.5% | 24.0% | 15.9% | 5.6% |
| `meta-llama/Llama-3.2-3B-Instruct` | 3.2B | 35.0% | 31.0% | 39.5% | 26.2% | 43.3% |

节选自 [`Benchmark-Contamination-Detection/README-CN.md`](Benchmark-Contamination-Detection/README-CN.md) 的实测日志：

```text
Device: cuda
GPU: NVIDIA H100 NVL
VRAM: 99.9 GB
Qwen/Qwen2.5-3B-Instruct:       wikipedia 21.0% (200, 41.0s) | gsm8k 68.0% (200, 12.5s) | mmlu_pro 41.5% (195, 15.7s) | humaneval 56.1% (164, 11.9s) | aime 61.1% (90, 8.5s)
microsoft/phi-2:                wikipedia 13.5% (200, 12.9s) | gsm8k 20.5% (200, 9.0s)  | mmlu_pro 26.2% (195, 8.7s)  | humaneval 16.5% (164, 8.7s)  | aime 20.0% (90, 5.2s)
google/gemma-3-4b-it:           wikipedia 24.5% (200, 18.9s) | gsm8k 5.5%  (200, 15.2s) | mmlu_pro 24.0% (196, 14.9s) | humaneval 15.9% (164, 13.8s) | aime 5.6%  (90, 8.5s)
meta-llama/Llama-3.2-3B-Instruct: wikipedia 35.0% (200, 11.4s) | gsm8k 31.0% (200, 9.0s)  | mmlu_pro 39.5% (195, 8.7s)  | humaneval 26.2% (164, 8.5s)  | aime 43.3% (90, 5.2s)
```

局限：`Gemma-3-4B-IT` 在 [Google Gemma 3 Model Card](https://ai.google.dev/gemma/docs/core/model_card_3) 上官方 GSM8K 0-shot 准确率达 62.8% 且明确训练过数学文本，但 CoDeC 仅 5.5%，说明 CoDeC 检验的是对精确 Token 序列的背诵记忆，而不是是否学过该领域数据。Wikitext-103 正控制组全部落在 13.5%–35.0%（低于 >80% 污染阈值和 60–80% 灰色地带），MMLU-Pro 极差缩至 17.5 个百分点（GSM8K 为 62.5 个百分点），说明高 CoDeC 既非充分条件（原论文 GPT-OSS 20B 达 >99%）也非必要条件（Gemma 5.5%）。此外，`scripts/codec_experiment.py` 中的 `load_benchmark("gpqa")` 因 GPQA 受限而回退读取 `TIGER-Lab/MMLU-Pro`（`test[:500]`），章节表写的是 `2048 characters` 而代码实际参数为 `max_length=2048` token。

### 结果 3：用 Azure OpenAI GPT-4 作为成对裁判评估大语言模型

<img src="LLM-Judgment/images/wx-f383bce18bd4.webp" width="900" alt="LLM-Judgment 章节的代码截图：model_a 设为 HuggingFaceTB/SmolLM-135M-Instruct，model_b 设为 microsoft/Phi-3.5-mini-instruct，由 Azure OpenAI GPT-4 当裁判，并以 split train 加载 fka/awesome-chatgpt-prompts。">

<img src="LLM-Judgment/images/wx-9bf9dc20f12c.webp" width="900" alt="LLM-Judgment 章节保存的输出截图：Model A wins: 26、Model B wins: 143、Total valid evaluations: 169、Model A win rate: 15.38%、Model B win rate: 84.62%，下方是画出这两个胜率的柱状图 Model Comparison: Win Rates。">

两张截图都取自 [`LLM-Judgment/`](LLM-Judgment/)：选定两个模型和数据集的代码（`LLM-Judgment/images/wx-f383bce18bd4.webp`），以及打印的结果和柱状图（`wx-9bf9dc20f12c.webp`）。该章节梳理了 3 种评判方式（成对比较、单一评估、基于参考评估）与 5 步设计流程，并在 `fka/awesome-chatgpt-prompts`（`split="train"`）上对比 `HuggingFaceTB/SmolLM-135M-Instruct`（Model A / `"0"`）与 `microsoft/Phi-3.5-mini-instruct`（Model B / `"1"`）：本地先用 `vllm` 生成回答（`gpu_memory_utilization=0.2`、`max_model_len=1024`、`temperature=0.0`、`top_p=0.95`、`max_tokens=500`），再异步调用 Azure OpenAI `GPT-4`（`api_version="2024-02-15-preview"`、`temperature=0.0`、`max_tokens=1`、`timeout=30`）打分。截图中的输出原文：

```text
Model A wins: 26
Model B wins: 143
Total valid evaluations: 169
Model A win rate: 15.38%
Model B win rate: 84.62%
```

局限：章节开头表格称裁判仅通过 API 调用、不需要 GPU VM，但内嵌在 `LLM-Judgment/readme.md` 中的脚本会先用 `vllm.LLM` 在本地 GPU 上加载两个候选模型生成回答，再调用 Azure OpenAI 裁判接口。此外，脚本未交换 Model 0 / Model 1 位置以消除位置偏见，`prompts[:total_prompts * 2]` 在 Python 切片中不会翻倍列表长度，异常返回 `"-1"` 时未统计失败条数，原始运行日期与总耗时也未记录。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 开启 HIP 非贪心修复后跑 499 题 Coding Agent 测试（结果 1，原稿 #6） | 运行 `sammysun0711/sglang` 分支的 ROCm（HIP）主机；未记录 GPU 型号和虚拟机规格 | 未记录 | 无法计价：未记录虚拟机规格 |
| Qwen3-14B 的 Online GRPO 训练，14 / 14 步（结果 1，原稿 #7） | Microsoft Foundry Custom Code Training 任务，单节点 4 × A100 80GB PCIe | 5 小时 41 分钟（Foundry 任务） | 无法计价：来源只记录了 GPU，没有记录虚拟机规格 |
| CoDeC 污染检测，4 模型 × 5 Benchmark 共 20 组（结果 2，第 2 步） | 1 × NVIDIA H100 NVL 95 GB，Azure Standard_NC40ads_H100_v5，Korea Central | 248.2 秒，约 4.1 分钟：20 组单组耗时之和（每组加载一个 Benchmark 并打分）；章节正文写 20 组共用约 5 分钟 GPU 时间；模型下载和加载时间未记录 | 0.65 美元（248.2 秒，每小时 9.423 美元，Korea Central） |
| LLM-as-Judge 成对评判：先用 `vllm` 生成，再由 Azure OpenAI `GPT-4` 评判（结果 3，第 4 步） | 一块 CUDA GPU 跑 `vllm`（未记录 GPU 型号和虚拟机规格），加一个 Azure OpenAI `gpt-4` 部署 | 未记录 | 无法计价：未记录 GPU 虚拟机规格和 GPT-4 的 token 用量 |
| 离线测试（第 1 步） | 本机；计时环境是 Windows 上的 Python 3.13.17 | 不到 1 秒：2026 年 12 月 8 日跑了 3 次，每次墙钟时间 0.16 到 0.25 秒 | 不产生 Azure 费用 |

数据来源：499 题测试和 Foundry 任务记录在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)（原稿 #6 和原稿 #7）。该页没有记录 499 题测试的耗时和硬件；5h41m 的任务耗时和 4 × A100 80GB PCIe 单节点，来自原稿 #7 引用的公开仓库 commit `2a73df5e`。CoDeC 的耗时取自 [`Benchmark-Contamination-Detection/data/codec_results.json`](Benchmark-Contamination-Detection/data/codec_results.json) 中的 20 个 `time_seconds` 值，与 [`Benchmark-Contamination-Detection/README-CN.md`](Benchmark-Contamination-Detection/README-CN.md) 实验日志里的单组耗时一致；硬件和区域取自该页的实验配置。[`LLM-Judgment/`](LLM-Judgment/) 没有记录运行日期、耗时、GPU 和 token 数。离线测试的耗时来自 2026 年 12 月 8 日运行 3 次 `python -m unittest discover -s tests` 的计时。每小时价格是 Standard_NC40ads_H100_v5 在 Korea Central 的 Linux 按需目录价，取自 Azure Retail Prices API，读取日期为 2026 年 12 月 8 日。费用不含存储、网络、模型下载和加载、虚拟机准备和空闲时间，也不含 Azure OpenAI 的 token 费用。原稿 #3（读代码）和原稿 #12（算术推导）没有运行任务，所以不列行。

## 操作步骤

按以下步骤先在本地运行全部离线检查，再按需复现各章节的 GPU 实验或检查运行中的 SGLang 进程。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本目录并运行离线测试 | `git sparse-checkout`、`python -m unittest discover -s tests -v` | 几秒 |
| 2 | CUDA GPU 虚拟机（可选） | 运行 4 模型 × 5 Benchmark 的 CoDeC 汴染检测实验 | `python3 -u scripts/codec_experiment.py --models ... --benchmarks ... --max-samples 200 --output data/codec_results.json` | 单卡 H100 NVL 约 5 分钟（不含下载） |
| 3 | ROCm / SGLang 主机（可选） | 核查运行中模型进程的 HIP MTP 非贪心门控 | `tr '\0' '\n' < /proc/<MODEL_PID>/environ \| grep '^SGLANG_MIMO_EAGLE_HIP_NONGREEDY_VERIFY='` | 未记录 |
| 4 | CUDA GPU 虚拟机 + Azure OpenAI（可选） | 运行内嵌在 `LLM-Judgment/readme.md` 中的 GPT-4 成对评判脚本 | 保存 `LLM-Judgment/readme.md` 中的代码块、填入 Azure OpenAI 凭据后用 Python 运行 | 未记录 |

前置条件：

- **离线测试（第 1 步）。** 仅需 Python 3 标准库，无需 GPU、联网或第三方包。已在 Windows 的 Python 3.13 上验证。
- **CoDeC 实验（第 2 步）。** CUDA GPU（原测环境为 Azure `Standard_NC40ads_H100_v5`，1× NVIDIA H100 NVL 95 GB，Ubuntu 22.04 / 24.04），安装 `torch`、`transformers`、`datasets`、`numpy`（原测为 PyTorch 2.7 与 Transformers 5.7.0）；访问受限模型 `google/gemma-3-4b-it` 与 `meta-llama/Llama-3.2-3B-Instruct` 需要 `HF_TOKEN`。
- **HIP MTP 门控核查（第 3 步）。** 运行在 `sammysun0711/sglang` commit `878fff156` 及之后版本上的 Linux ROCm 主机，启动参数包含 `--speculative-algorithm EAGLE --speculative-eagle-topk 1 --enable-multi-layer-eagle`。
- **LLM-as-Judge 脚本（第 4 步）。** 带 `vllm`、`torch`、`datasets`、`openai`、`aiohttp`、`nest_asyncio`、`matplotlib` 的 CUDA GPU，以及 [Azure OpenAI Service](https://learn.microsoft.com/en-us/azure/ai-services/openai/) 的 `gpt-4` 部署（`api_version="2024-02-15-preview"`）。
- **Git LFS（可选）。** 如果需要原始 4,007 字节 JSON 文件 [`Benchmark-Contamination-Detection/data/codec_results.json`](Benchmark-Contamination-Detection/data/codec_results.json) 而非直接阅读 [`Benchmark-Contamination-Detection/README-CN.md`](Benchmark-Contamination-Detection/README-CN.md) 中的表格，请执行 `git lfs pull`。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set DL-Algorithm-Insights/Correctness-Training-And-Evaluation
cd DL-Algorithm-Insights/Correctness-Training-And-Evaluation
python -m unittest discover -s tests -v
```

预期输出：

```text
Ran 18 tests in <n>s

OK
```

### 2. 在 CUDA GPU 上运行 CoDeC 污染检测实验（可选）

```bash
cd Benchmark-Contamination-Detection
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
pip3 install torch transformers datasets numpy
export HF_TOKEN="<your-hf-token>"
python3 -u scripts/codec_experiment.py \
    --models "Qwen/Qwen2.5-3B-Instruct" "microsoft/phi-2" \
             "google/gemma-3-4b-it" "meta-llama/Llama-3.2-3B-Instruct" \
    --benchmarks wikipedia gsm8k mmlu_pro humaneval aime \
    --max-samples 200 \
    --output data/codec_results.json
```

来自 [`Benchmark-Contamination-Detection/README-CN.md`](Benchmark-Contamination-Detection/README-CN.md) 的预期日志片段：

```text
Device: cuda
GPU: NVIDIA H100 NVL
Loading model: Qwen/Qwen2.5-3B-Instruct
  Benchmark: gsm8k
  CoDeC Score: 68.0% (200 samples, 12.5s)
```

### 3. 在运行中的 SGLang 服务上核查 HIP MTP 非贪心门控（可选）

```bash
export SGLANG_MIMO_EAGLE_HIP_NONGREEDY_VERIFY=1
tr '\0' '\n' < /proc/<MODEL_PID>/environ | grep '^SGLANG_MIMO_EAGLE_HIP_NONGREEDY_VERIFY='
git -C /path/to/sglang rev-parse HEAD
```

进程环境变量检查的预期输出：

```text
SGLANG_MIMO_EAGLE_HIP_NONGREEDY_VERIFY=1
```

### 4. 运行 LLM-as-Judge 成对评判脚本（可选）

从 [`LLM-Judgment/`](LLM-Judgment/)（`LLM-Judgment/readme.md`）复制内嵌 Python 代码块，把占位的 `openai.api_base` 和 `openai.api_key` 替换为你的 Azure OpenAI `gpt-4` 部署凭据，并在安装好 `vllm` 的 GPU 主机上运行。预期汇总输出格式见[结果 3](#结果-3用-azure-openai-gpt-4-作为成对裁判评估大语言模型)中的截图。

### 某一步停下来时

| 看到的现象 | 处理方式 |
|---|---|
| `codec_experiment.py` 报 `ValueError: Unknown benchmark: <name>` | 传入 `wikipedia`、`gsm8k`、`mmlu_pro`、`humaneval`、`aime` 之一（或 `gpqa`，脚本会加载 `TIGER-Lab/MMLU-Pro`） |
| 下载 `google/gemma-3-4b-it` 或 `meta-llama/Llama-3.2-3B-Instruct` 时报 Hugging Face 权限错误 | 在 Hugging Face 同意模型协议并导出 `HF_TOKEN`，或仅向 `--models` 传入公开模型（`Qwen/Qwen2.5-3B-Instruct`、`microsoft/phi-2`） |
| `Benchmark-Contamination-Detection/data/codec_results.json` 开头是 `version https://git-lfs.github.com/spec/v1` | 运行 `git lfs pull` 拉取 4,007 字节 JSON，或直接查看 `Benchmark-Contamination-Detection/README-CN.md` 中的结果表 |
| `ps -ef \| grep sglang.launch_server` 里看不到 `SGLANG_MIMO_EAGLE_HIP_NONGREEDY_VERIFY` | 环境变量门控不会出现在启动参数中；请查 `/proc/<MODEL_PID>/environ` 并用 `git rev-parse HEAD` 确认包含 commit `878fff156` |
| `LLM-Judgment` 返回大量 `"-1"` 或在计算胜率时报 `ZeroDivisionError` | 检查 Azure OpenAI 的 `api_base`、`api_key`、`gpt-4` 部署名、`api_version="2024-02-15-preview"` 及 30 秒超时内的网络连通性 |
| `LLM-Judgment` 初始化 `vllm.LLM` 失败 | 在带 CUDA GPU 且安装了 `vllm` 的主机上运行候选模型生成；只有 `GPT-4` 评判阶段是纯 API 调用 |
