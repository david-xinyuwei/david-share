# 测试说明

[English](TESTING.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本页说明 `Code-of-Book/Chapter5` 离线测试验证的内容、运行命令以及离线阶段不覆盖的范围。

## 检查项

| 检查 | 命令 | 需要什么 | 证明了什么 | 证明不了什么 |
|---|---|---|---|---|
| 离线测试 | `python -m unittest discover -s tests -v` | 仅需 Python 3 标准库 | 两份 notebook（10 个代码单元格的 `rag-langchain.ipynb` 与 16 个代码单元格的 `listing.ipynb`）均为合法 `nbformat` 4 JSON 且全部代码格通过 `ast.parse`；纯函数 `getDocumentExtension` 与 `load_file` 在样例输入下工作正常；`.env.example` 包含全部 6 项预期配置键；`故宫简介.pdf` 匹配 131 字节 Git LFS 指针（`397,166` 字节、固定 SHA-256 OID）或完整 PDF；`requirements.txt` 列出全部 5 个包并标出漏掉的 5 个运行期包；`README.md` 与 `README-CN.md` 的核心数字与源文件一致 | Azure OpenAI、LangChain、Chroma、FastEmbed 或 Ragas 在你的环境里能否成功运行 |
| 5.2.4 节 RAG notebook 运行 | 执行 `git lfs pull` 并配置 `.env` 后运行 [`../5.2.4-RAG-Example/doc/rag-langchain.ipynb`](../5.2.4-RAG-Example/doc/rag-langchain.ipynb) | Azure OpenAI 对话与向量部署、`requirements.txt` 加上 `pypdf`、`unstructured`、`chromadb`、`fastembed`、`pandas` 以及兼容的 LangChain 导入路径 | RAG 链路能够索引 `故宫简介.pdf`、回答 3 个问题并返回 4 项 Ragas 指标表 | 在任意文档上的准确率，或不改导入路径直接兼容新版 LangChain |
| 5.3.2 节 listing notebook 运行 | 创建 `azure.env`、6 个 `data/*.txt` 文件并补全缺失的 `return` 语句后运行 [`../5.3.2-Listing-Example/listing.ipynb`](../5.3.2-Listing-Example/listing.ipynb) | Azure OpenAI 对话部署（`2024-02-15-preview`）、`openai`、`python-dotenv` 与本地 `data/` 输入文件 | Azure OpenAI 对话补全能够按提示词生成商品标题与卖点 | 商品 listing 的转化效果或亚马逊平台合规性 |

## 离线测试

```bash
python -m unittest discover -s tests -v
```

预期输出：

```text
Ran 14 tests in <n>s

OK
```

14 项测试不访问网络，也不调用 Azure OpenAI、LangChain 或任何第三方库。

| 测试类 | 数量 | 断言内容 |
|---|---|---|
| `RagNotebookAndConfig` | 4 | `5.2.4-RAG-Example/doc/rag-langchain.ipynb` 为 `nbformat` 4，含 10 个代码单元格、0 条保存输出与 Python `3.11.9` 元数据，10 格全部通过 `ast.parse`；源码定义了 `one_page_size = 300`、`docPath = './doc/故宫简介.pdf'`、`chunk_size=500`、`chunk_overlap=50`、`FastEmbedEmbeddings()`、`k=3`、`score_threshold=0.5`、3 个故宫问题与 4 项 Ragas 指标（`context_precision`、`context_recall`、`faithfulness`、`answer_relevancy`）；通过 AST 提取的 `getDocumentExtension` 返回预期扩展名并在非法输入时记日志返回 `None`；`.env.example` 包含准确的 6 个键与占位值 |
| `ListingNotebookStructure` | 4 | `5.3.2-Listing-Example/listing.ipynb` 为 `nbformat` 4，含 16 个代码单元格、0 条保存输出与 Python `3.11.8` 元数据，16 格全部通过 `ast.parse`；源码加载 `azure.env`（`OPENAI_API_BASE`、`OPENAI_API_KEY`、`AZURE_OPENAI_DEPLOYMENT`），固定 `api_version="2024-02-15-preview"`，设置 `temperature=0.7`、`max_tokens=2048`、`top_p=0.95`、`frequency_penalty=0`、`presence_penalty=0` 以及 `200`、`80`–`120`、`600`–`700` 字符规则；AST 检查确认全部 8 个函数和 6 个 `data/*.txt` 文件路径，并确认 `data/` 目录未提交；AST 检查确认 `customer_feedback_keywords`、`keywords_from_search`、`customer_feedback_summary` 缺少 `return` 语句，并验证通过 AST 提取的 `load_file` 可读取 UTF-8 临时文件 |
| `CompanionAssetsAndRequirements` | 3 | `5.2.4-RAG-Example/doc/故宫简介.pdf` 存在，且要么是合法的 131 字节 Git LFS 指针（OID 为 `sha256:07171936a236d394f1b42bbdd02a65d84926f9233b2a836cf77c88806ee44fa5`，原大小为 `397,166` 字节），要么是精确为 `397,166` 字节的 `%PDF-` 文件；`requirements.txt` 列出预期的 5 个包（`datasets`、`langchain`、`openai`、`python-dotenv`、`ragas`）且不含 5 个运行期包（`pypdf`、`unstructured`、`chromadb`、`fastembed`、`pandas`）；5 个原始配套文件与中英文 README 均存在 |
| `EvidenceParity` | 3 | 从源文件读取的 RAG 计数、配置项与 PDF 字节数（`10`、`500`、`50`、`300`、`0.5`、`6`、`2024-02-01`、`131`、`397,166`、`3.11.9`）在 `README.md` 与 `README-CN.md` 中均有体现；listing 计数与参数（`16`、`26`、`2024-02-15-preview`、`0.7`、`2048`、`0.95`、`200`、`80`、`120`、`600`、`700`、`20`、`3.11.8`）在两份 README 中一致；两份 README 徽章与预期输出块中的离线测试数与本模块发现的 14 项测试一致 |

## 离线测试未覆盖的范围

- **Azure OpenAI 实时调用与 Ragas 评分。** 不会向 Azure OpenAI 发送 API 请求，也不计算 Ragas 得分。
- **PDF 正文提取与向量索引。** 工作树中存放 131 字节 Git LFS 指针时，测试只校验指针元数据而不解析 PDF 页面内容，也不导入 Chroma 或 FastEmbed。
- **端到端 listing 改写。** 由于仓库中未提交 `5.3.2-Listing-Example/data/` 与 `azure.env`，6 个 listing 提示词函数仅做结构与语法校验，不在真实模型上执行。
