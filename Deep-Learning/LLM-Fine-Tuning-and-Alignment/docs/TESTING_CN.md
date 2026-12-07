# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md)（[English README](../README.md)）

本页说明本目录中离线测试验证的内容、运行命令、各测试类的断言范围，以及离线测试不覆盖的范围。

## 验证项总览

| 检查项 | 命令 | 依赖 | 能证明 | 不能证明 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅 Python 3 标准库 | 10 个子章节目录与双语 README 完整存在；根 README 与 `docs/` 页面互链准确；全部 9 个章节 `.py` 脚本通过 `ast` 语法解析并定义文档所述模块与函数；4 份 EXAONE 训练 JSONL 各含 80 条有效 ShareGPT 数据，`corpus.jsonl` 含 800 条有效文本；`rag_compare_report.csv` 为合法 Git LFS 指针或有效 CSV；根 README 实现效果列表中的每个核心数字均原字存在于 `docs/EXPLANATION.md` 或对应章节 README 中 | GPU 微调、vLLM 服务、FAISS 检索、`llama.cpp` 推理或 Azure OpenAI 任务在真实运行环境能成功执行 |
| EXAONE Multi-LoRA 服务与压测（手动） | 在 `EXAONE-Multi-LoRA-on-Azure` 内运行 `bash scripts/train_all.sh`，再运行 `python scripts/test_multi_lora.py` 与 `python scripts/benchmark_multi_lora.py` | Azure GPU 虚拟机（`NC40ads_H100_v5`）、`vllm==0.15.1`、`peft`、`transformers`（训练 5.1.0 / 服务 4.57.6 + 补丁）及已下载的 `EXAONE-3.5-2.4B-Instruct` | 训练 4 个领域 LoRA 并验证串行与并发 Multi-LoRA 吞吐及输出质量 | 商业许可合规性（EXAONE 3.5 为非商用协议） |
| 句向量 RAG 评测（手动） | 在 `Fine-Tuning-Sentence-Embeddings` 内依次运行 `1_train_embedding.py`、`0_build_corpus.py --size 800`、`2_eval_retrieval.py`、`3-rag_batch_eval.py` | Python + `requirements.txt`（`torch`、`sentence-transformers`、`datasets`、`faiss-gpu`）与 Hugging Face 访问 | 训练双塔句向量模型并复现 Hit@K 与 MRR@10 检索指标 | 下游 LLM 生成质量（除非开启 `WRITE_LLM=True` 并配置 Azure OpenAI 凭据） |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

19 项测试仅使用 Python 标准库，不调用 GPU、Azure 服务或外部网络。

| 测试类 | 测试数 | 断言内容 |
|---|---:|---|
| `HubAndChapterStructureTests` | 4 | 全部 10 个子章节目录及精确大小写的中英文 README 存在且非空；`README.md`、`README-CN.md`、`docs/EXPLANATION.md`、`docs/EXPLANATION_CN.md`、`docs/TESTING.md`、`docs/TESTING_CN.md` 存在；双语根 README 均链接全部 10 个章节与 docs 页面；4 个 docs 页面均正确链接回根 README |
| `ChapterScriptsSyntaxTests` | 3 | 全部 9 个章节 `.py` 脚本（`EXAONE-Multi-LoRA-on-Azure/scripts/` 下 5 个、`Fine-Tuning-Sentence-Embeddings/` 下 4 个）通过 `ast.parse`；`train_lora_sft.py` 定义了 EXAONE 4 个注意力 + 3 个 FFN 模块与核心函数，`train_all.sh` 覆盖 4 个领域；`0_build_corpus.py` 包含负样本池不足时的 `ValueError` 检查，两个评测脚本均定义了 `evaluate()` |
| `ChapterDataFilesTests` | 3 | `EXAONE-Multi-LoRA-on-Azure/data/*.jsonl` 4 份文件各含 80 条合法 JSONL 且每条含 `human`/`gpt` 对话轮次；`Fine-Tuning-Sentence-Embeddings/corpus.jsonl` 含 800 条合法 JSONL 且 `text` 非空；`rag_compare_report.csv` 为有效 Git LFS 指针（`size 70328`）或包含 `Hit@1` 与 `MRR@10` 的可读 CSV |
| `HeadlineEvidenceParityTests` | 9 | 动态解析 `README.md` `## Results` 下全部 8 条编号结果中的多位/小数数字，断言每项数字均出现在 `docs/EXPLANATION.md` 或 10 个章节 README 中；其余 8 项逐结果核对 `README.md`、`README-CN.md` 与对应源文件的一致性 |

## 离线测试不覆盖的范围

- [docs/EXPLANATION_CN.md](EXPLANATION_CN.md) 中记录的 GPU SFT、QLoRA、GaLore、DPO、DeepSpeed ZeRO-3 与 Accelerate FSDP 训练任务。
- `4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice` 中的在线 Azure OpenAI 微调任务，以及 `DenseMixer-Better-MoE-Fine-Tuning`、`Fine-Tuning-Tools-Axolotl-LLaMA-Factory`、`GGUF-LoRA`、`Knowledge-Distillation`、`Multi-LoRA-adapter`、`SmolLM-Full-Fine-Tuning`、`Unsloth-Full-SFT` 中的 GPU/CPU 实际训练与推理。
- `EXAONE-Multi-LoRA-on-Azure/scripts/*` 与 `Fine-Tuning-Sentence-Embeddings/*.py` 针对真实模型权重或远程端点的运行期行为。
