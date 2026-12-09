# 第2章 边缘端高质量数据集的准备与增强

[![随书配套](https://img.shields.io/badge/%E9%9A%8F%E4%B9%A6%E9%85%8D%E5%A5%97-%E7%AC%AC2%E7%AB%A0%20%C2%B7%20%E6%9C%BA%E6%A2%B0%E5%B7%A5%E4%B8%9A%E5%87%BA%E7%89%88%E7%A4%BE%202026-0078D4)](../README-CN.md)
[![模型](https://img.shields.io/badge/%E6%A8%A1%E5%9E%8B-Phi--3.5%20%C2%B7%20Qwen2.5--7B%20%C2%B7%20Qwen2.5--1.5B-0078D4)](#实现效果)
[![数据集](https://img.shields.io/badge/%E6%95%B0%E6%8D%AE%E9%9B%86-FinePersonas--v0.1%20%C2%B7%20ChatGPT%20Prompts-0078D4)](#实现效果)
[![入库日期](https://img.shields.io/badge/%E5%85%A5%E5%BA%93%E6%97%A5%E6%9C%9F-2026--09--18-0078D4)](#目的)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-17%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

微调边缘端小模型时，如果训练样本缺少统一的角色标记、结束标记（EOS）、去重机制或偏好对结构，模型往往在训练早期就出现格式错乱或停不下来的输出。本目录是[《边缘侧AI小模型训练、优化与部署》](../README-CN.md)（*Edge-Side AI: Training, Optimizing and Deploying Small Models*，机械工业出版社，2026）第 2 章《边缘端高质量数据集的准备与增强》的配套代码与数据目录，收录 20 个随书清单文件（6 个 Python 脚本与 `samples/` 下 14 个样本文件）、[`requirements.txt`](requirements.txt) 以及 `projects/` 下 2 个完整项目副本。这些代码、样本与副本记录回答 4 个问题：

1. 第 2.2 节的指令、语音、多角色对话模板与 EOS 结束标记样本分别采用什么格式？
2. 第 2.3 节的四阶段 vLLM 流水线如何把 `argilla/FinePersonas-v0.1` 角色描述合成为去重并拆分好的训练/测试对话数据集？
3. 在第 2.3 节引用的 Azure OpenAI 端到端项目副本中，哪几项数据量与超参数调整让 GPT-3.5 微调损失曲线趋于平稳？
4. 第 2.4 与 2.5 节如何生成成对候选回答与偏好数据记录，第 2.5 节 `LLM-Judgment` 副本记录了怎样的评审胜率？

四个问题的核验结果见[实现效果](#实现效果)，印刷版章节对照表与勘误见[书中代码清单与项目副本](#书中代码清单与项目副本)，复现命令见[操作步骤](#操作步骤)，离线测试覆盖范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

开始之前要知道 4 点：

- **快照日期与版本状态（截至 2026 年 9 月 18 日）。** 本章目录首次入库日期为 2026-09-18（副本标注 2026-09），书中原实验的精确运行日期、Azure 区域与单步耗时未记录。[`requirements.txt`](requirements.txt) 列出 6 个未锁版本的包（`torch`、`transformers`、`datasets`、`vllm`、`tqdm`、`huggingface_hub`），两份 `projects/` 副本均使用旧版 `openai` 0.x 接口（`openai.ChatCompletion.create` 与 `api_version = "2024-02-15-preview"`）。
- **硬件与离线边界。** 书中实验在 Azure GPU VM（NVIDIA A100 80 GB / H100）上完成。本机运行 17 项离线单元测试仅需 Python 3 标准库，无需 GPU、网络、Hugging Face 或 Azure 账号。
- **第 2.3 节脚本间的内存状态依赖。** [`2.3.1_persona_to_prompt.py`](2.3.1_persona_to_prompt.py) 至 [`2.3.4_export_dataset.py`](2.3.4_export_dataset.py) 沿用书中连续演示的内存变量（`questions`、`llm`、`question_prompts`、`generated_dataset`）；[`2.2.4_eos_token_setup.py`](2.2.4_eos_token_setup.py) 中的 `format_dataset(row)` 需由调用方提供 `system_prompt`。
- **范围边界与印刷版修正。** 印刷版 §2.3.3 的 `llm.chat(messages=prompt_messages` 缺少逗号且变量名有误，随书文件 [`2.3.3_generate_answers_vllm.py`](2.3.3_generate_answers_vllm.py) 已修正为 `question_prompts`。本目录未保存 §2.3 vLLM 流水线的实跑日志与去重后实际条数；微调损失曲线与成对评审胜率均来自 `projects/` 内保存的副本截图。

## 实现效果

按工作的先后顺序，4 个结果：

1. [第 2.2 节样本格式与 EOS 结束标记设置](#结果-1第-22-节样本格式与-eos-结束标记设置)：`samples/` 下 7 个样本文件与 1 个脚本（[`2.2.4_eos_token_setup.py`](2.2.4_eos_token_setup.py)）覆盖 3 类数据格式和 2 种面向 `microsoft/Phi-3.5-Mini-instruct` 的 EOS 注入方式，其中 1 条语音 JSONL 与 1 条双字段 prompt-completion JSON 均合法解析。
2. [第 2.3 节基于 Persona 的四阶段问答合成流水线](#结果-2第-23-节基于-persona-的四阶段问答合成流水线)：4 个串联脚本从 `argilla/FinePersonas-v0.1` 过滤 5,000 个 `"Education"` 角色，用 `Qwen/Qwen2.5-7B-Instruct`（`max_model_len=1500`、`temperature=0.7`、`top_p=0.95`、`max_tokens=1024`）执行 5 轮推理生成最多 25,000 条提问提示，按 `question + answer` 去重并按 `test_size=0.05`（95% 训练 / 5% 测试）拆分 `qa_dataset.json`。
3. [Azure OpenAI 副本三轮微调调参稳定损失曲线](#结果-3azure-openai-副本三轮微调调参稳定损失曲线)：从 `argilla/FinePersonas-v0.1` 的 21 million 角色中抽取 500 个 `"Programmer"` 角色（通过 `gpt-4o-2` 生成最多 300 组问答），在三轮 GPT-3.5 监督微调中把训练数据从 100 条增至 500 条、batch size 从 1 调至 12、epochs 从 1 和 3 调至 5 后，训练损失由约 150 步内约 0.3–0.85 的剧烈震荡变为 96 步内由约 0.64 平稳下降至 0.25–0.35。
4. [成对回答生成、偏好格式与 GPT-4 评审胜率](#结果-4成对回答生成偏好格式与-gpt-4-评审胜率)：[`2.5.2_generate_paired_answers.py`](2.5.2_generate_paired_answers.py) 用 `Qwen/Qwen2.5-1.5B-Instruct`（`batch_size=8`、`max_length=1024`）在 `fka/awesome-chatgpt-prompts` 的 `train[:1]` 上以 `top_p=0.8` 对比 `top_p=1.0` 生成成对回答；在 [`projects/LLM-Judgment/`](projects/LLM-Judgment/) 中，Azure OpenAI GPT-4 给出 169 条有效评审，`microsoft/Phi-3.5-mini-instruct` 赢得 143 次（84.62%），`HuggingFaceTB/SmolLM-135M-Instruct` 赢得 26 次（15.38%）。

数据来源：结果 1、结果 2 以及 §2.5.2 脚本行为来自对 2026-09-18 入库的 6 个 Python 脚本与 14 个 `samples/` 文件的静态解析与离线隔离执行，由 [`tests/test_offline.py`](tests/test_offline.py) 校验并在 [`docs/TESTING_CN.md`](docs/TESTING_CN.md) 中说明；结果 3 来自 [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/)（2026-09 副本）保存的文档与 Azure OpenAI Studio 截图；结果 4 的胜率来自 [`projects/LLM-Judgment/`](projects/LLM-Judgment/)（2026-09 副本）保存的终端输出与柱状图截图。

### 结果 1：第 2.2 节样本格式与 EOS 结束标记设置

第 2.2 节对比了三类训练样本格式（指令三段式、语音 ASR JSONL、多角色对话模板），并给出面向 `microsoft/Phi-3.5-Mini-instruct` 添加 EOS 结束标记的两种实现方法。

| 格式或机制 | 对应文件 | 已核验的结构或参数 |
|---|---|---|
| 指令三段式模板（§2.2.1） | [`samples/2.2.1_instruction_sample_format.txt`](samples/2.2.1_instruction_sample_format.txt) | 包含 3 个字段标签（`指令：`、`输入：`、`回答：`） |
| 语音识别 JSONL（§2.2.2） | [`samples/2.2.2_audio_asr_sample.jsonl`](samples/2.2.2_audio_asr_sample.jsonl) | 1 行合法 JSONL，键为 `audio`（`.wav` 路径）与含 `<asr_text>` 的 `text` |
| prompt-completion 与对话模板（§2.2.3） | [`samples/2.2.3_prompt_completion_sample.json`](samples/2.2.3_prompt_completion_sample.json)、[`samples/2.2.3_llama3_chat_template_sample.txt`](samples/2.2.3_llama3_chat_template_sample.txt)、[`samples/2.2.3_custom_multirole_template_sample.txt`](samples/2.2.3_custom_multirole_template_sample.txt) | 双键 JSON（`prompt`、`completion`）；Llama 3 角色与回合标记 `<|start_header_id|>`、`<|eot_id|>`；自定义 `tech_support` 角色 |
| EOS 边界标记设置（§2.2.4） | [`2.2.4_eos_token_setup.py`](2.2.4_eos_token_setup.py)、[`samples/2.2.4_without_eos_sample.txt`](samples/2.2.4_without_eos_sample.txt)、[`samples/2.2.4_with_eos_sample.txt`](samples/2.2.4_with_eos_sample.txt) | 方法一：`AutoTokenizer.from_pretrained("microsoft/Phi-3.5-Mini-instruct", trust_remote_code=True, add_eos_token=True, use_fast=True)`；方法二：`format_dataset(row)` 在 `row['Answer']` 后追加 `tokenizer.eos_token`；样例对照缺失 `<|eos|>` 时的失控续写与带 2 处 `<|eos|>` 标记的受控输出 |

[`samples/2.2.2_audio_asr_sample.jsonl`](samples/2.2.2_audio_asr_sample.jsonl) 原文记录：

```json
{"audio":"/path/to/audio.wav","text":"language Chinese<asr_text>这是训练文本。" }
```

局限：[`2.2.4_eos_token_setup.py`](2.2.4_eos_token_setup.py) 在模块顶层即加载 `microsoft/Phi-3.5-Mini-instruct`，且 `system_prompt` 由调用方注入；离线测试通过 AST 校验源码并用桩分词器（`<|endoftext|>`）验证 `format_dataset` 的拼接格式。

### 结果 2：第 2.3 节基于 Persona 的四阶段问答合成流水线

第 2.3.1 至 2.3.4 节通过 4 个串联脚本，利用 `Qwen/Qwen2.5-7B-Instruct` 与 vLLM 合成、去重并导出教育领域指令数据集。

| 阶段 | 脚本 | 关键输入与参数 | 产出文件或变量 |
|---|---|---|---|
| 1. 筛选角色（§2.3.1） | [`2.3.1_persona_to_prompt.py`](2.3.1_persona_to_prompt.py) | `argilla/FinePersonas-v0.1`（`split="train"`、`streaming=True`），按 `"Education" in example["labels"]` 过滤，`max_personas = 5000` | `questions` 列表，格式对应 [`samples/2.3.1_prompt_template.txt`](samples/2.3.1_prompt_template.txt) |
| 2. 批量生成问题（§2.3.2） | [`2.3.2_generate_questions_vllm.py`](2.3.2_generate_questions_vllm.py) | `vllm.LLM(model="Qwen/Qwen2.5-7B-Instruct", max_model_len=1500)`，`SamplingParams(temperature=0.7, top_p=0.95, max_tokens=1024)`，循环 5 次（`range(5)`） | `question_prompts`（5,000 个角色最多生成 25,000 条） |
| 3. 批量生成回答并去重（§2.3.3） | [`2.3.3_generate_answers_vllm.py`](2.3.3_generate_answers_vllm.py) | 沿用 `llm` 与 `SamplingParams`；按 `example['question'] + example['answer']` 去重 | `generated_dataset`，每条含 `prompt`、`question`、`persona`、`answer` 与 2 轮 `messages` |
| 4. 导出与拆分（§2.3.4） | [`2.3.4_export_dataset.py`](2.3.4_export_dataset.py) | 写入 `qa_dataset.json`，按 `train_test_split(test_size=0.05)` 拆分（95% 训练 / 5% 测试） | `DatasetDict({'train', 'test'})`，调用 `push_to_hub("my_repo", private=True)` |

[`samples/2.3.3_messages_format_sample.json`](samples/2.3.3_messages_format_sample.json) 中的 2 轮 `messages` 输出样例：

```json
[
  {
    "content": "为什么法国大革命对欧洲产生了深远的影响？",
    "role": "user"
  },
  {
    "content": "法国大革命传播了自由、平等等启蒙思想，导致了欧洲多国君主专制的衰落，启发了民主运动，并且刺激了民族国家意识的兴起，深刻影响了后续200年欧洲的政治格局。",
    "role": "assistant"
  }
]
```

局限：本目录未保存书中 vLLM 实跑的日志、GPU 耗时及去重后的实际条数。离线测试在临时目录内用桩模块 `datasets` 与 `vllm` 验证 `"Education"` 过滤、提示词拼装、`question + answer` 去重，以及 `qa_dataset.json` 写出和 `test_size=0.05` 拆分逻辑。

### 结果 3：Azure OpenAI 副本三轮微调调参稳定损失曲线

随书副本 [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) 将同一套 Persona 思路用于 `argilla/FinePersonas-v0.1`（共 21 million 条角色描述）中的 `"Programmer"` 角色：抽取 500 个角色，通过 Azure OpenAI `gpt-4o-2`（`temperature=0.7`、`top_p=0.95`，过滤 `"Hello! How can I assist you today?"`）生成最多 300 组问答，转换为 `aoai-final-sft.jsonl`（`system` / `user` / `assistant`），随后完成三轮 Azure OpenAI GPT-3.5 监督微调。

| 微调轮次 | 训练数据条数 | Batch size | Epochs | Learning rate multiplier |
|---|---:|---:|---:|---:|
| First SFT | 100 | 1 | 1 | 1 |
| Second SFT | 100 | 1 | 3 | 1 |
| Third SFT | 500 | 12 | 5 | 1 |

<img src="projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/images/wx-b2ba783912ea.webp" width="900" alt="Azure OpenAI Studio 优化前损失曲线截图：粉色 training loss 曲线和蓝色 validation loss 曲线在约 150 步内于约 0.3 到 0.85 之间大幅震荡。">

优化前（[`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) 中的作者原图）：数据量 100 条、batch size 为 1 时，训练损失在约 150 步内约 0.3–0.85 区间剧烈波动。

<img src="projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/images/wx-6926256a1b72.webp" width="900" alt="Azure OpenAI Studio 优化后损失曲线截图：粉色 training loss 曲线和蓝色 validation loss 曲线在 96 步内由约 0.64 平稳下降至 0.25 到 0.35 区间。">

优化后（同一副本中的作者原图）：batch size 增至 12、训练数据增至 500 条、epochs 增至 5 后，训练损失在 96 步内由约 0.64 平稳下降至 0.25–0.35。

局限：损失数值系从副本保存的 Azure OpenAI Studio 截图目视读取，副本未附原始指标 CSV；副本末尾 `### Result analyze` 标题下没有正文；其脚本使用旧版 `openai.ChatCompletion.create`（`api_version = "2024-02-15-preview"`）。

### 结果 4：成对回答生成、偏好格式与 GPT-4 评审胜率

第 2.4 节定义了三键偏好记录结构（`input`、`preferred_output`、`non_preferred_output`，见 [`samples/2.5.2_preference_record_sample.json`](samples/2.5.2_preference_record_sample.json)）。第 2.5.2 节的 [`2.5.2_generate_paired_answers.py`](2.5.2_generate_paired_answers.py) 加载 `fka/awesome-chatgpt-prompts`（`split="train[:1]"`），用 `Qwen/Qwen2.5-1.5B-Instruct`（`padding_side='left'`、`torch.float16`、`batch_size=8`、`max_length=1024`）分别在 `top_p=0.8` 与 `top_p=1.0` 下生成成对回答，并由 `extract_generated_text(item)` 统一解析 `list`/`dict` 返回值、在异常类型时抛出 `ValueError`。

随书副本 [`projects/LLM-Judgment/`](projects/LLM-Judgment/) 在 `fka/awesome-chatgpt-prompts`（`split="train"`，vLLM `gpu_memory_utilization=0.2`、`max_model_len=1024`、`temperature=0.0`、`top_p=0.95`、`max_tokens=500`）上对比 `HuggingFaceTB/SmolLM-135M-Instruct`（Model A）与 `microsoft/Phi-3.5-mini-instruct`（Model B），由 Azure OpenAI GPT-4（`temperature=0.0`、`max_tokens=1`、`timeout=30`）执行成对评审。

| 评审指标（`projects/LLM-Judgment/`） | Model A：`HuggingFaceTB/SmolLM-135M-Instruct` | Model B：`microsoft/Phi-3.5-mini-instruct` |
|---|---:|---:|
| 参与评审提示词总数 | 未记录 | 未记录 |
| 有效 GPT-4 评审数 | 169 | 169 |
| 胜场数 | 26 | 143 |
| 胜率（%） | 15.38% | 84.62% |

<img src="projects/LLM-Judgment/images/wx-f383bce18bd4.webp" width="900" alt="projects/LLM-Judgment 代码截图：model_a 为 HuggingFaceTB/SmolLM-135M-Instruct，model_b 为 microsoft/Phi-3.5-mini-instruct，注释写明评审模型是 Azure OpenAI GPT-4，load_dataset 读取 fka/awesome-chatgpt-prompts 的 train 拆分；红框标出两个模型名和数据集名。">

[`projects/LLM-Judgment/`](projects/LLM-Judgment/) 保存的代码截图：对比的两个模型和提示词数据集，图中没有评审结果。

<img src="projects/LLM-Judgment/images/wx-9bf9dc20f12c.webp" width="900" alt="终端输出 Model A wins: 26，Model B wins: 143，Total valid evaluations: 169，Model A win rate: 15.38%，Model B win rate: 84.62%，下方是题为 Model Comparison: Win Rates 的柱状图，蓝色柱 Model A 约 15%，橙色柱 Model B 约 85%。">

同一副本保存的终端输出与胜率柱状图：169 条有效评审中胜场为 26 对 143（`15.38%` 对 `84.62%`）。

局限：[`projects/LLM-Judgment/`](projects/LLM-Judgment/) 代码中的 `desired_prompts = total_prompts * 2; prompts = prompts[:desired_prompts]` 在 Python 切片越界时不会翻倍列表，实际仍保留原列表；这次运行加载了多少条提示词、有多少条评审未返回 `"0"` 或 `"1"`（或超时返回 `"-1"`）、精确运行日期和逐条原始回复，目录中都没有保存。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| §2.3 合成问答数据：4 个脚本，在 vLLM 上运行 `Qwen/Qwen2.5-7B-Instruct`，5,000 个角色各推理 5 轮 | Azure GPU VM，NVIDIA A100 80 GB / H100（本目录没有写明哪次运行用的是哪种） | 未记录 | 无价格：VM 规格未记录 |
| §2.5.2 成对回答：`Qwen/Qwen2.5-1.5B-Instruct` 处理 `train[:1]` | Azure GPU VM，NVIDIA A100 80 GB / H100（本目录没有写明哪次运行用的是哪种） | 未记录 | 无价格：VM 规格未记录 |
| Azure OpenAI 副本的数据合成：500 个角色，最多 300 组问答 | Azure OpenAI 的 `gpt-4o-2` 部署 | 未记录 | 未记录：Azure OpenAI 按 token 计费，副本没有记录 token 数和价格 |
| Azure OpenAI 副本的三轮 GPT-3.5 微调（100、100、500 条数据） | Azure OpenAI 微调 | 未记录；损失曲线只记步数，不记时间 | 未记录 |
| Azure OpenAI 副本的 GPT-4o 微调：229,000 tokens，batch size 12 | Azure OpenAI 微调 | 41 分钟 | 未记录：副本写了 token 数，没有写价格 |
| `LLM-Judgment` 副本：两个模型用 vLLM 生成回答，再由 GPT-4 评审 | vLLM 运行在副本没有写明的 GPU 上（`gpu_memory_utilization=0.2`）；评审模型为 Azure OpenAI GPT-4 | 未记录 | 无价格：GPU 主机和 Azure OpenAI token 用量均未记录 |
| 离线测试（第 1 步） | 本机；实测环境为 Windows、Python 3.13.17 | 不到 1 秒：`Ran 17 tests in 0.035s`，墙钟时间 0.19 秒 | 无 Azure 费用 |

数据来源：GPT-4o 微调任务的 41 分钟、229,000 tokens 和 batch size 12 写在副本页面 [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/readme.md`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/readme.md#training-time-reference) 的 “Training time reference” 一节；其他运行在本目录没有留下日志、Notebook 输出或写明的耗时，[目的](#目的)中“开始之前要知道”的第一条已经说明。离线测试的耗时是 2026 年 12 月 8 日运行第 1 步命令时测得的。表中没有按目录价算出的费用：本目录写了 GPU 型号（A100 80 GB、H100），没有写 Azure VM 规格，所以无法套用 Azure Retail Prices API 的目录价（Linux 按需付费，2026 年 12 月 8 日读取）；本目录也没有记录 Azure OpenAI 的价格。表中不含存储、网络、VM 空闲时间和 Azure OpenAI token 的费用，本目录没有记录这些费用。

## 书中代码清单与项目副本

全部 20 个随书代码与样例文件均保持印刷版原有文件名与路径：

| 章节 | 文件 | 说明 |
|---|---|---|
| 2.2.1 | [`samples/2.2.1_instruction_sample_format.txt`](samples/2.2.1_instruction_sample_format.txt) | 指令/输入/回答 三段式样本模板 |
| 2.2.2 | [`samples/2.2.2_audio_asr_sample.jsonl`](samples/2.2.2_audio_asr_sample.jsonl) | 语音识别样本记录格式 |
| 2.2.3 | [`samples/2.2.3_prompt_completion_sample.json`](samples/2.2.3_prompt_completion_sample.json) | prompt-completion 格式样本 |
| 2.2.3 | [`samples/2.2.3_llama3_chat_template_sample.txt`](samples/2.2.3_llama3_chat_template_sample.txt) | Llama 3 Instruct 聊天模板样本 |
| 2.2.3 | [`samples/2.2.3_custom_multirole_template_sample.txt`](samples/2.2.3_custom_multirole_template_sample.txt) | 自定义多角色对话模板样本（`tech_support`） |
| 2.2.4 | [`samples/2.2.4_without_eos_sample.txt`](samples/2.2.4_without_eos_sample.txt) | 缺少 EOS 标记时的失控输出示例 |
| 2.2.4 | [`samples/2.2.4_with_eos_sample.txt`](samples/2.2.4_with_eos_sample.txt) | 加入 `<|eos|>` 标记后的输出示例 |
| 2.2.4 | [`2.2.4_eos_token_setup.py`](2.2.4_eos_token_setup.py) | 两种为 `microsoft/Phi-3.5-Mini-instruct` 样本添加 EOS 标记的方法 |
| 2.3.1 | [`2.3.1_persona_to_prompt.py`](2.3.1_persona_to_prompt.py) | 从 `argilla/FinePersonas-v0.1` 选取 5,000 个 `"Education"` 角色并生成提问 Prompt |
| 2.3.1 | [`samples/2.3.1_prompt_template.txt`](samples/2.3.1_prompt_template.txt) | Persona → 提问 Prompt 模板 |
| 2.3.2 | [`2.3.2_generate_questions_vllm.py`](2.3.2_generate_questions_vllm.py) | 用 vLLM + `Qwen/Qwen2.5-7B-Instruct` 为每个 Persona 生成 5 个问题 |
| 2.3.3 | [`samples/2.3.3_answer_prompt_sample.txt`](samples/2.3.3_answer_prompt_sample.txt) | 回答生成阶段的 Prompt 样例 |
| 2.3.3 | [`samples/2.3.3_messages_format_sample.json`](samples/2.3.3_messages_format_sample.json) | 两轮 `messages` 字段（`user` / `assistant`）样例 |
| 2.3.3 | [`2.3.3_generate_answers_vllm.py`](2.3.3_generate_answers_vllm.py) | 批量生成回答、去重并组装 `messages` 字段 |
| 2.3.4 | [`2.3.4_export_dataset.py`](2.3.4_export_dataset.py) | 保存 `qa_dataset.json`、拆分训练/测试集（`test_size=0.05`）并推送到 Hugging Face Hub |
| 2.4 | [`samples/2.4_preference_dataset_schema.txt`](samples/2.4_preference_dataset_schema.txt) | 偏好数据集结构（`preferred_output` / `non_preferred_output`） |
| 2.5.2 | [`2.5.2_generate_paired_answers.py`](2.5.2_generate_paired_answers.py) | 同一 Prompt 用 `top_p=0.8` 与 `top_p=1.0` 生成成对回答 |
| 2.5.2 | [`samples/2.5.2_judge_prompt_sample_zh.txt`](samples/2.5.2_judge_prompt_sample_zh.txt) | 让模型判断 A/B 回答优劣的中文提示样例 |
| 2.5.2 | [`samples/2.5.2_preference_record_sample.json`](samples/2.5.2_preference_record_sample.json) | 判定后形成的偏好训练语料 JSON 样例 |
| 2.5.2 | [`samples/2.5.2_judge_prompt_leaderboard_en.txt`](samples/2.5.2_judge_prompt_leaderboard_en.txt) | 英文 Leaderboard 成对评审提示词模板（`0` / `1`） |

第 2 章引用的两个完整 `david-share` 项目副本（保存在 `projects/` 下，快照日期 2026-09）：

| 副本目录 | 对应章节 | 内容 | 原始位置 |
|---|---|---|---|
| [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) | §2.3 | Persona 合成指令数据与三轮 Azure OpenAI GPT-3.5 微调完整流程 | [`Deep-Learning/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/LLM-Fine-Tuning-and-Alignment/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice) |
| [`projects/LLM-Judgment/`](projects/LLM-Judgment/) | §2.5 | 用 GPT-4 成对评审 `SmolLM-135M-Instruct` 与 `Phi-3.5-mini-instruct` 构造偏好数据 | [`Agents/LLM-Judgment`](https://github.com/david-xinyuwei/david-share/tree/master/DL-Algorithm-Insights/Correctness-Training-And-Evaluation/LLM-Judgment) |

与印刷版的差异说明：

- §2.3.3 [`2.3.3_generate_answers_vllm.py`](2.3.3_generate_answers_vllm.py)：书中 `llm.chat(messages=prompt_messages` 缺少逗号且变量名误写，已修正为 §2.3.2 生成的 `question_prompts`。

## 操作步骤

以下步骤先在本机运行离线测试，再说明如何运行 GPU 章节脚本以及可选的 Azure OpenAI 项目副本。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本章目录并运行 17 项离线单元测试 | `git clone`、`python -m unittest discover -s tests -v` | 数秒 |
| 2 | NVIDIA GPU 虚拟机 | 安装 6 个 Python 依赖包 | `pip install -r requirements.txt` | 未记录 |
| 3 | NVIDIA GPU 虚拟机 | 运行 §2.2.4 EOS 设置、§2.3.1–§2.3.4 Persona 流水线或 §2.5.2 成对回答脚本 | `python 2.5.2_generate_paired_answers.py`（或在同一 Python 会话内顺序运行 §2.3.1–§2.3.4） | 未记录 |
| 4 | 本机 + Azure OpenAI（可选） | 复现 `projects/` 下的任意随书项目副本 | 按 [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) 或 [`projects/LLM-Judgment/`](projects/LLM-Judgment/) 说明执行 | 未记录 |

前提条件：

- **离线检查（第 1 步）。** 只需 Python 3 标准库，不需要 GPU、网络、Hugging Face 令牌或 Azure 订阅。
- **GPU 章节脚本（第 2、3 步）。** 一台 NVIDIA GPU 虚拟机（书中实验使用 Azure A100 80 GB / H100），可访问 Hugging Face Hub 下载 `microsoft/Phi-3.5-Mini-instruct`、`Qwen/Qwen2.5-7B-Instruct`、`Qwen/Qwen2.5-1.5B-Instruct`、`argilla/FinePersonas-v0.1` 与 `fka/awesome-chatgpt-prompts`；运行 [`2.3.4_export_dataset.py`](2.3.4_export_dataset.py) 还需 `huggingface-cli login` 写入权限，并把 `"my_repo"` 改为你自己的数据集仓库名。
- **随书项目副本（第 4 步）。** 具备 `gpt-4o-2`、`gpt-4` 或 GPT-3.5 微调权限的 Azure OpenAI 资源，以及旧版 `openai<1` SDK 或已迁移至 `openai>=1` `AzureOpenAI` 客户端的调用代码。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book-Edge-AI/Chapter2-Dataset-Preparation
cd Code-of-Book-Edge-AI/Chapter2-Dataset-Preparation
python -m unittest discover -s tests -v
```

最后一条命令不依赖 GPU 或网络，结束输出为：

```text
Ran 17 tests in <n>s

OK
```

### 2. 安装 GPU 依赖并运行章节脚本

```bash
pip install -r requirements.txt
python 2.3.1_persona_to_prompt.py
python 2.5.2_generate_paired_answers.py
```

运行 [`2.3.1_persona_to_prompt.py`](2.3.1_persona_to_prompt.py) 会打印筛选出的角色提问数量（`5000`）；在同一会话继续运行 [`2.3.2_generate_questions_vllm.py`](2.3.2_generate_questions_vllm.py) 会打印 `总计生成问题数量：25000`；运行 [`2.5.2_generate_paired_answers.py`](2.5.2_generate_paired_answers.py) 处理 `train[:1]` 时的开头输出格式为：

```text
Dataset length: 1

Prompt 1: <prompt text from fka/awesome-chatgpt-prompts>

Output A (top_p=0.8) 的生成结果:
...
Output B (top_p=1.0) 的生成结果:
...
```

如需运行完整的第 2.3 节流水线（`2.3.1` → `2.3.2` → `2.3.3` → `2.3.4`），请在同一 Notebook 或 Python 会话内按顺序执行，保持 `questions`、`llm`、`question_prompts` 与 `generated_dataset` 驻留内存，并将 [`2.3.4_export_dataset.py`](2.3.4_export_dataset.py) 中的 `"my_repo"` 替换为你的 Hugging Face 数据集 ID。

### 3. 运行随书 Azure OpenAI 项目副本

查看 [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) 获取四步 Persona 合成与 GPT-3.5 微调代码，或查看 [`projects/LLM-Judgment/`](projects/LLM-Judgment/) 获取 vLLM + GPT-4 成对评审脚本。运行前请将代码中的占位端点（`https://***.openai.azure.com/`）和密钥替换为你自己的 Azure OpenAI 凭据。

### 某一步停下来时

| 报错或现象 | 处理方法 |
|---|---|
| `NameError: name 'questions' is not defined`（或 `llm`、`question_prompts`、`generated_dataset`） | 在同一个 Python 或 Notebook 会话里按顺序运行 `2.3.1` 至 `2.3.4`，或在各阶段之间通过 JSON 文件读写传递数据 |
| [`2.2.4_eos_token_setup.py`](2.2.4_eos_token_setup.py) 报 `NameError: name 'system_prompt' is not defined` | 调用 `format_dataset(row)` 前先在调用作用域定义 `system_prompt`，并传入含 `Question` 与 `Answer` 键的字典 |
| [`2.5.2_generate_paired_answers.py`](2.5.2_generate_paired_answers.py) 报 `ValueError: 未知的数据结构类型：...` | 检查当前 `transformers` 版本下 `pipeline` 的返回元素类型；`extract_generated_text` 仅接受 `dict` 或单元素 `dict` 列表 |
| [`2.3.4_export_dataset.py`](2.3.4_export_dataset.py) 报 `HfHubHTTPError` 或 `401 Unauthorized` | 先执行 `huggingface-cli login`（或配置 `HF_TOKEN`），并把 `"my_repo"` 改为 `<你的用户名>/<数据集名>` |
| 运行 [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) 报 `APIRemovedInV1` 或 `AttributeError` | 副本代码使用 `openai.ChatCompletion.create`（`openai<1` SDK，`api_version = "2024-02-15-preview"`）；在独立环境中固定 `openai<1`，或将调用迁移至 `AzureOpenAI` |
| AOAI 副本第 3 步转换脚本报 `文件 final-sft.jsonl 未找到` 或 `JSON 解码错误` | 确认第 2 步已在当前工作目录生成 `final-sft.jsonl`，且每一行都是合法 JSON |
| `LLM-Judgment` 出现 `"-1"` 或有效评审数少于总提示数（副本的终端输出记录 169 条有效评审） | 检查 Azure OpenAI 端点、密钥、限流配额与 30 秒超时设置，并保留 `valid_judgments` 过滤后再计算胜率 |

