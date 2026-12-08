# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [EN](../README.md)

本页说明本目录中每项检查证明了什么、每个离线测试类断言了什么、各章节脚本如何运行，以及哪些内容未做离线测试。

## 三项检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅 Python 3 标准库 | 根双语页、docs 页面、2 个章节目录、41 张总览与原稿细节图、8 张章节图以及 CoDeC 结果文件均存在；CoDeC Python 脚本与 `LLM-Judgment` 内嵌代码块均通过 `ast.parse` 且保留文档记录的常量与 CLI 默认值；文章与章节的确定性算术（499 题对账、EP32 与 4 副本 KV 显存、CoDeC 极差与均值、`LLM-Judgment` 胜率、Router 翻转）与页面数字一致；根 `README.md` `Results` 列表中的每个数字都能回到来源文档或章节 | GPU 脚本或 Azure API 在实时环境里能否跑通 |
| CoDeC 污染检测实验 | `python3 -u scripts/codec_experiment.py --models "Qwen/Qwen2.5-3B-Instruct" "microsoft/phi-2" "google/gemma-3-4b-it" "meta-llama/Llama-3.2-3B-Instruct" --benchmarks wikipedia gsm8k mmlu_pro humaneval aime --max-samples 200 --output data/codec_results.json`（在 `Benchmark-Contamination-Detection/` 内执行） | CUDA GPU（原测环境为 Azure `Standard_NC40ads_H100_v5`，1× NVIDIA H100 NVL 95 GB）、`torch`、`transformers`、`datasets`、`numpy`，以及访问受限 Gemma / Llama 模型所需的 `HF_TOKEN` | 4 个模型 × 5 个 Benchmark（共 20 组，不含模型下载约 5 分钟 GPU 时间）的实测 CoDeC 分数 | 训练数据污染的定罪证明（高 CoDeC 既非充分条件也非必要条件） |
| LLM-as-Judge 成对评判运行 | 运行内嵌在 `LLM-Judgment/readme.md` 中的 Python 脚本 | 带 `vllm`、`torch`、`datasets`、`openai`、`aiohttp`、`nest_asyncio`、`matplotlib` 的 CUDA GPU，以及 Azure OpenAI `gpt-4` 部署（`2024-02-15-preview`） | `GPT-4` 在 `fka/awesome-chatgpt-prompts` 上对 `HuggingFaceTB/SmolLM-135M-Instruct` 与 `microsoft/Phi-3.5-mini-instruct` 的成对偏好结果 | 无偏人工偏好或位置无关排序（脚本未交换 Model 0 / Model 1 位置） |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

这 18 项测试不需要 GPU、不需要联网、也不依赖第三方 Python 包。

| 测试类 | 数量 | 断言内容 |
|---|---:|---|
| `ProjectStructureTests` | 5 | 根 `README.md` 与 `README-CN.md`、`docs/EXPLANATION.md`、`docs/EXPLANATION_CN.md`、`docs/TESTING.md`、`docs/TESTING_CN.md`、2 个章节目录（`Benchmark-Contamination-Detection/` 与 `LLM-Judgment/`）及其双语 README、6 张总览图加 35 张原稿细节图（共 41 张根目录图）、6 张 CoDeC 论文图加 2 张 `LLM-Judgment` 结果截图，以及 `Benchmark-Contamination-Detection/data/codec_results.json`（4,007 字节有效 Git LFS 指针或有效 JSON）均存在 |
| `ChapterScriptAstTests` | 4 | 2 个章节目录内的 `.py` 文件精确匹配 `Benchmark-Contamination-Detection/scripts/codec_experiment.py` 并通过 `ast.parse`；`get_logprobs`（`max_length=2048`）、`codec_score`（`num_context=1`、`skip_tokens=10`、`max_samples=200`）、`load_benchmark`（6 个基准名及未知名称抛 `ValueError`）与 `main` 的 CLI 默认值（`--models`、`--benchmarks`、`--max-samples=200`、`--output="/root/codec_results.json"`）与文档一致；`LLM-Judgment/readme.md` 内嵌的单个 Python 代码块通过 `ast.parse` 并定义了 `model_a`、`model_b`、`generate_model_outputs`、`get_judgments`、`call_openai_api` |
| `WorkedFormulaTests` | 5 | 原稿 #6 的 `366 + 133 = 499` 与 `366 / 499 = 73.35%`；原稿 #12 的 DeepSeek-V3 `671B` FP8 算术（`32 × 141 = 4,512 GB`，4 副本权重 `2,684 GB` / KV `1,828 GB` 占 `41%` vs EP32 权重 `671 GB` / KV `3,841 GB` 占 `85%`，差 `2,013 GB`、`2.1×`；`32 × 192 = 6,144 GB` 4 副本 KV `3,460 GB` vs `32 × 141 GB` EP32 总显存少 `27%` 且算术 KV 多 `11%`）；CoDeC 样本判定规则、GSM8K `62.5` 个百分点极差、MMLU-Pro `17.5` 个百分点极差与四模型均值（`50%`、`19%`、`15%`、`35%`）；`LLM-Judgment` 截图胜率算术（`13 + 156 = 169`、`7.69%`、`92.31%`）；原稿 #3 Router `0.0002` 翻转与 BF16（`2` B）相对 FP8（`1` B）的字节比 |
| `EvidenceParityTests` | 4 | 结果 1 的关键数字在 `docs/EXPLANATION.md` 和 `docs/EXPLANATION_CN.md` 中原样出现；结果 2 的关键数字在 `Benchmark-Contamination-Detection/README.md` 和 `README-CN.md` 中原样出现；结果 3 的模型标识、参数、API 版本和截图文件名在 `LLM-Judgment/readme.md` 和 `README-CN.md` 中原样出现；根 `README.md` `## Results` 3 条汇总中的每一个多位或小数数字都能回到对应来源文档、章节 README 或已核验的章节截图 |

## 未做离线测试的内容

- **GPU 推理与 Hugging Face 下载。** `Benchmark-Contamination-Detection/scripts/codec_experiment.py` 需要 `torch`、`transformers`、`datasets`、`numpy` 和 CUDA GPU（原测环境为 Azure `Standard_NC40ads_H100_v5`，1× NVIDIA H100 NVL 95 GB），且受限 Gemma / Llama 模型需要 `HF_TOKEN`。本次目录合并期间未重跑该实验。
- **未拉取 LFS 对象时的 Git LFS 文件内容。** 在轻量检出中，`Benchmark-Contamination-Detection/data/codec_results.json` 是 4,007 字节的 Git LFS 指针；离线套件校验指针格式或 JSON 有效性，数值一致性则对照章节 README 表格核验。
- **ROCm / SGLang、Agent Lightning 与 Microsoft Foundry 实机运行。** `docs/EXPLANATION_CN.md` 记录的是公开源码快照（`sammysun0711/sglang` `878fff156` 与 `b0f860b8`、`ROCm/aiter` `3f4ab482`、`microsoft/agent-lightning` `d2c4d1f` 以及公开 Foundry Custom Code Training commit `2a73df5e`）与确定性算术；`tests/test_offline.py` 不启动 SGLang 服务或 Foundry 作业。
- **`LLM-Judgment/` 的实时 Azure OpenAI GPT-4 与 vLLM 执行。** 该章节脚本内嵌在 `LLM-Judgment/readme.md` 中，需本地 `vllm` 生成再调 Azure OpenAI `gpt-4` 端点；胜场数（`169` 条中 `13` 胜 vs `156` 胜）取自章节保存的原始截图 `LLM-Judgment/images/wx-f383bce18bd4.webp`。
