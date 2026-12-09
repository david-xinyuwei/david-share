# 测试说明

[English](TESTING.md) · 返回 [README](../README-CN.md) · [English README](../README.md)

本页说明本目录里每项检查证明了什么、如何运行、每个离线测试类断言了哪些内容，以及哪些部分没有在离线环境测试。

## 两项检查

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | `examples/chunking_strategies.py` 中的五级分块实现能够复现 `5-ways-chunking/` 的文章示例、拒绝非法参数，并且与 `README.md`、`README-CN.md` 和 `docs/EXPLANATION.md` 中的数字一致 | Azure AI Search `2025-11-01-preview` 当前是否接受线上 REST 调用，或预训练向量模型是否给出相同的示意余弦分数 |
| 离线分块示例运行 | `python examples/chunking_strategies.py`（或 `--json`） | 仅需 Python 3 标准库 | 在本机确定性复现第 1 级到第 5 级的分块边界、块数和断词数 | 线上 Azure OpenAI LLM 命题归类或 Azure AI Search 索引流水线行为 |

## 离线测试

```powershell
python -m unittest discover -s tests -v
```

20 项测试不发网络请求，也不调用 Azure 或 LLM。它们直接运行 `examples/chunking_strategies.py`，并核对磁盘上的文档文件。

| 测试类 | 数量 | 断言的内容 |
|---|---|---|
| `FixedSizeChunkingTests` | 4 | 第 1 级将 79 字符首段切为 4 块并产生 2 处词内切分，将 137 字符两段文本切为 7 块并产生 3 处词内切分；正确处理重叠和空输入；对非正 `chunk_size` 或非法 `overlap` 抛出 `ValueError` |
| `RecursiveChunkingTests` | 3 | 第 2 级在 `max_chars=30` 下将 137 字符文本切为精确的 5 个词边界块且有 0 处词内切分；对无分隔符的长串回退到固定切分；对非法 `max_chars` 或空分隔符抛出 `ValueError` |
| `DocumentBasedChunkingTests` | 2 | 第 3 级按 `# ` 将 2 章文本切为 2 个章节块；对空标题前缀抛出 `ValueError` |
| `SemanticChunkingTests` | 4 | `cosine_similarity` 满足单位向量、正交向量和零向量恒等关系；第 4 级在 4 维示意概念向量上算出 `[0.9875, 0.3324]` 并将 3 句示例切为 2 块；不传外部向量时词袋回退逻辑能按相似度分组；非法阈值或向量数量不匹配时抛出 `ValueError` |
| `AgenticChunkingTests` | 3 | 第 5 级在 `group_by_topic=True` 时把文章的 5 条命题归并为 2 个主题块（`dates_and_times` 含 2 条、`performance_and_returns` 含 3 条）；在 `group_by_topic=False` 时复现原代码片段逐条建块的 5 块行为；CLI 文本和 `--json` 模式均返回退出码 0 |
| `EvidenceParityTests` | 4 | `2025-11-01-preview` 的 `activity` 数字（`1455`、`102`、`2341`、`741`、`2985`、`82`、`2796`）、`3072` 维向量、`512-1024` token 范围、`2025-12-09` 验证日期存在于 `docs/EXPLANATION.md`，全部 6 种知识源 `kind` 值同时存在于 `docs/EXPLANATION.md` 与 `README.md`；`examples/chunking_strategies.py` 的示例输入与 `5-ways-chunking/readme.md` 一致；`README.md` 与 `README-CN.md` 报告的分块数和余弦值等于 `run_all_examples()` 的实时计算结果；所需双语 README 和 `docs/` 文件均存在 |

## 未在离线测试覆盖的范围

- **在线 Foundry IQ REST API（`2025-11-01-preview`）。** 创建 Azure AI Search 知识源、知识库并调用 `/retrieve` 需要可用的 Azure AI Search Standard（或更高）服务及 Azure OpenAI 部署（`text-embedding-3-large` 与 `gpt-4o`）。[EXPLANATION_CN.md](EXPLANATION_CN.md) 中的验证结果完成于 2025-12-09 的 East US 环境，`tests/test_offline.py` 不发起任何在线 Azure 调用。
- **预训练向量模型与在线 LLM 代理。** 第 4 级使用显式 4 维示意向量（`ILLUSTRATIVE_SEMANTIC_VECTORS`）离线演示余弦阈值切分算法，第 5 级使用确定性关键词分类器（`default_topic_classifier`）替代对 Azure OpenAI 的调用。
- **外部演示 Web 应用。** 用 Node.js 克隆并运行 `farzad528/azure-ai-search-knowledge-retrieval-demo` 不在 Python 离线测试覆盖范围内。
