# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页说明 `Code-of-Book/Chapter4` 离线测试验证的内容、运行命令以及离线阶段不覆盖的范围。

## 检查项

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | `phi2rag.ipynb` 是合法 JSON，共 38 个单元格、25 个代码单元格，剥离 IPython 魔法命令后全部通过 `ast.parse`；`training.jsonl`（65 行）和 `validation.jsonl`（15 行）逐行符合 Azure OpenAI 对话微调 JSONL 结构，且 15 行验证数据与训练集前 15 行完全重叠；两份 PDF（或 Git LFS 指针）的 SHA-256 OID 与字节数一致；`requirements.txt` 列出 7 个依赖包；`README.md` 与 `README-CN.md` 的核心数字与源文件一致 | Ollama、LlamaIndex、Chroma 或 Azure OpenAI 在本机能否成功运行 |
| 本地 RAG notebook 运行 | 拉取 LFS 文件并修改第 27 格路径后运行 [`../phi2rag.ipynb`](../phi2rag.ipynb) | 11434 端口上的 Ollama 服务、`phi:latest`、`requirements.txt` 中的 Python 包、访问 Hugging Face 获取 `BAAI/bge-small-en-v1.5` | 本地 RAG 链路能够索引行程文档并在你的机器上返回回答 | 在任意文档或新版库 API 下的回答准确率 |
| Azure OpenAI 微调上传 | 向 Microsoft Foundry / Azure OpenAI 上传 `training.jsonl` 与独立拆分出的验证集 | Azure 订阅与微调配额 | 服务端接受该数据集并启动训练任务 | 微调后的下游任务质量（本目录不含微调脚本或评测日志） |

## 离线测试

```bash
python -m unittest discover -s tests -v
```

预期输出：

```text
Ran 14 tests in <n>s

OK
```

14 项测试不访问网络、不使用 GPU，也不调用 Ollama 或 Azure 服务。

| 测试类 | 数量 | 断言内容 |
|---|---|---|
| `NotebookStructureAndSyntax` | 4 | `phi2rag.ipynb` 为 `nbformat` 4，共 38 个单元格（13 个 Markdown、25 个代码格，其中 24 个非空、24 个有执行计数）；剥离 `!`/`%` 行魔法命令与 `var = !cmd` 赋值后，25 个代码格全部通过 `ast.parse`；notebook 源码设定了 `OLLAMA_MODEL='phi:latest'`、`BAAI/bge-small-en-v1.5`、`/root/BeijingTravelGuidebook` 与 `poc-llamaindex-ops-thaipm2`，保存输出记录了 2024 年 3 月 30 日、`NVIDIA A100 80GB PCIe`、`Ubuntu 22.04.3 LTS x86_64`、Python 3.10.14 与 Ollama 0.1.30；保存输出包含 2 个 `/api/generate` HTTP 200 单元格、1 个 `/api/chat` HTTP 200 单元格、`Loaded 3 docs`、`CN¥2,600`、`Prayut Chan-o-cha`（`September 19, 2014`）以及第 37 格的 `NameError: name 'query_engine' is not defined` |
| `FineTuningJsonlData` | 4 | `training.jsonl` 共 65 行有效 JSON，`validation.jsonl` 共 15 行有效 JSON；每行顶层仅有 `messages` 键，严格包含按 `system`、`user`、`assistant` 排列的 3 条消息，键均为非空字符串 `role` 与 `content`；80 行共享系统提示词 `You are an AI assistant help user find answer`，训练集 65 行互不重复、验证集 15 行互不重复；验证集全部 15 行与 `training.jsonl` 第 1 到第 15 行完全一致 |
| `CompanionAssetsAndRequirements` | 3 | `2401.08500.pdf` 和 `4 days Beijing City Highlights Tour.pdf` 均存在，且要么是合法的 131 字节 Git LFS 指针并匹配固定 SHA-256 OID 与原始字节数（`475308` 和 `272989` 字节），要么是 `%PDF-` 开头且字节数完全一致的真实 PDF；`requirements.txt` 包含预期的 7 个包名；6 个原始配套文件与中英文 README 均存在 |
| `EvidenceParity` | 3 | 直接从 `training.jsonl`、`validation.jsonl` 和 PDF 指针算出的计数与字节数（`65`、`15`、`80`、`475,308`、`272,989`、`131`）在 `README.md` 和 `README-CN.md` 中均有体现；从 `phi2rag.ipynb` 保存输出读出的版本号与运行结果（`0.1.30`、`3.10.14`、`11434`、`200`、`2,600`、`2014`、`2024`）在两份 README 中一致；两份 README 徽章标注的离线测试数量与本模块实际发现的 14 项测试一致 |

## 离线测试未覆盖的范围

- **Ollama 与 LlamaIndex 实时运行。** 测试不会启动 `ollama serve`、不会下载 `phi:latest` 或 `BAAI/bge-small-en-v1.5`，也不会创建 Chroma 向量库。
- **PDF 正文内容核对。** 当工作区中存放的是 131 字节 Git LFS 指针时，测试只校验指针元数据，不解析 PDF 页面正文，因此不会核实 `CN¥2,600` 是否印在 `4 days Beijing City Highlights Tour.pdf` 内。
- **Azure OpenAI 微调运行。** 不会提交或评估任何微调任务。
