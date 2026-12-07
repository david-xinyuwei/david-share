# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页说明 `Code-of-Book-Edge-AI/Chapter2-Dataset-Preparation` 中各项检查证明的内容、离线测试的运行方式，以及哪些环节需要 GPU 或云端服务。

## 检查项

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 全部 6 个 `.py` 脚本通过 `ast.parse` 语法检查；隔离执行 `format_dataset`、Persona `"Education"` 过滤、vLLM 提示词解析与去重、临时目录内 `qa_dataset.json` 写出与 `test_size=0.05` 拆分以及 `extract_generated_text` 异常分支均符合代码逻辑；`samples/` 下全部 14 个样本（JSON、JSONL 与文本模板）合法；`requirements.txt` 包含 6 个依赖包；两份 `projects/` 副本的图片及内嵌 JSONL 均完整合法；`README.md` 与 `README-CN.md` 的关键数字与测试数量和源文件一致 | `vllm`、`transformers`、Hugging Face Hub 或 Azure OpenAI 在本机能否实时运行 |
| 章节 GPU 脚本运行 | 安装 `pip install -r requirements.txt` 后依次运行 `2.2.4` 至 `2.5.2` | 带 NVIDIA GPU 的机器（书中实验使用 Azure A100 80GB / H100）、Hugging Face 访问权限以及 `push_to_hub` 所需令牌 | 模型能正常下载并生成真实的合成问题、回答与成对候选回答 | 微调后模型在下游任务上的准确率 |
| 随书 Azure OpenAI 项目副本 | 按 [`../projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](../projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) 或 [`../projects/LLM-Judgment/`](../projects/LLM-Judgment/) 步骤运行 | Azure OpenAI 部署（`gpt-4o-2` / `gpt-4` / GPT-3.5 微调）及旧版 `openai<1` SDK 或迁移至 v1 客户端 | 实时 API 微调与成对评审可在你的订阅下执行 | 在更新版本模型快照上得到完全相同的胜率或损失值 |

## 离线测试

```bash
python -m unittest discover -s tests -v
```

预期输出：

```text
Ran 17 tests in <n>s

OK
```

全部 17 项测试仅使用 Python 3 标准库，不联网、不使用 GPU，也不调用 Hugging Face 或 Azure 服务。

| 测试类 | 数量 | 断言内容 |
|---|---|---|
| `TestScriptSyntaxAndPureLogic` | 6 | 6 个 `.py` 清单脚本全部存在并通过 `ast.parse`；`2.2.4_eos_token_setup.py` 为 `microsoft/Phi-3.5-Mini-instruct` 设置 `add_eos_token=True`，且 `format_dataset` 在末尾拼接 `tokenizer.eos_token`；`2.3.1_persona_to_prompt.py` 对 `argilla/FinePersonas-v0.1` 按 `"Education"` 过滤、上限 `max_personas = 5000`，生成内容与 `samples/2.3.1_prompt_template.txt` 一致；`2.3.2_generate_questions_vllm.py` 与修正变量 `question_prompts` 后的 `2.3.3_generate_answers_vllm.py` 能正确提取 `persona`、`question`、`answer`，按 `question + answer` 去重并组装 2 轮 `user`/`assistant` 对话；`2.3.4_export_dataset.py` 在临时目录中使用桩模块写出 `qa_dataset.json`、按 `test_size=0.05` 拆分并调用 `push_to_hub("my_repo", private=True)`；`2.5.2_generate_paired_answers.py` 对 `Qwen/Qwen2.5-1.5B-Instruct` 配置 `top_p=0.8` 与 `top_p=1.0`，`extract_generated_text` 能处理 `list`/`dict` 并在非法类型上抛出 `ValueError` |
| `TestSampleFilesAndSchemas` | 6 | `samples/` 包含全部 14 个文件；`2.2.2_audio_asr_sample.jsonl` 为 1 行含 `<asr_text>` 的合法 JSONL；`2.2.3_prompt_completion_sample.json` 包含非空 `prompt` 与 `completion`；`2.3.3_messages_format_sample.json` 为 `user`/`assistant` 两轮消息；`2.5.2_preference_record_sample.json` 符合三键偏好结构（`input`、`preferred_output`、`non_preferred_output`）；10 个 `.txt` 模板均包含预期标记与占位符 |
| `TestSnapshotsAndRequirements` | 3 | `requirements.txt` 列出预期的 6 个依赖包；`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/` 包含双语说明、全部 8 张 `.webp` 图片及 1 条合法的内嵌 3 轮对话 JSONL 训练样例；`projects/LLM-Judgment/` 包含双语说明、2 张 `.webp` 图片以及预期的模型和数据集名称 |
| `TestEvidenceParity` | 2 | 文件数、脚本参数与副本截图中的关键数字（`20`、`14`、`6`、`5,000`、`25,000`、`1500`、`0.7`、`0.95`、`1024`、`0.05`、`0.8`、`1.0`、`500`、`300`、`100`、`12`、`153`、`151`、`13`、`138`、`8.61`、`91.39`）在 `README.md` 与 `README-CN.md` 中一致出现；两份 README 徽章及预期输出中的测试数量与本模块实际发现的 17 项测试一致 |

## 离线测试未覆盖的范围

- **实时模型推理与数据集下载。** 测试在内存中替换 `datasets`、`tqdm` 与 `vllm`，不会加载 `microsoft/Phi-3.5-Mini-instruct`、`Qwen/Qwen2.5-7B-Instruct` 或 `Qwen/Qwen2.5-1.5B-Instruct`，也不会在线读取 `argilla/FinePersonas-v0.1` 或 `fka/awesome-chatgpt-prompts`。
- **Hugging Face Hub 推送。** `2.3.4_export_dataset.py` 仅在临时目录中对接桩对象 `DatasetDict.push_to_hub`，不会创建或修改任何远程仓库。
- **Azure OpenAI 微调与 GPT-4 评审。** 不会向 Azure OpenAI 发送 API 请求；微调损失曲线（`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/images/`）与评审胜率（`153` 条提示词、`151` 条有效、`13` 对 `138`、`8.61%` 对 `91.39%`，见 `projects/LLM-Judgment/images/wx-f383bce18bd4.webp`）均取自随书项目副本中保存的截图。
