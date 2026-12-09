# 第 5 章：GPT 应用开发实践——基于 Azure OpenAI 的 LangChain RAG 与亚马逊 Listing 改写

[![图书](https://img.shields.io/badge/%E5%9B%BE%E4%B9%A6-%E7%AC%AC%205%20%E7%AB%A0%20%C2%B7%20%E6%9C%BA%E6%A2%B0%E5%B7%A5%E4%B8%9A%E5%87%BA%E7%89%88%E7%A4%BE%202024-0078D4)](../README_CN.md)
[![Azure OpenAI](https://img.shields.io/badge/Azure%20OpenAI-LangChain%20%C2%B7%20Ragas%20%C2%B7%20Chat%20Completions-0078D4)](#实现效果)
[![提交日期](https://img.shields.io/badge/%E6%8F%90%E4%BA%A4%E6%97%A5%E6%9C%9F-2024--09--01-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-14%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

从单条提示词走向可用的 GPT 应用，需要围绕模型接口接通外部文档、向量检索、质量评估或多步提示词链路。本目录收录《[大语言模型原理、训练及应用——基于GPT](../README_CN.md)》（机械工业出版社，2024 年 9 月，272 页）第 5 章“GPT应用开发实践”的配套 notebook 与配置文件：5.2.4 节 RAG notebook [`5.2.4-RAG-Example/doc/rag-langchain.ipynb`](5.2.4-RAG-Example/doc/rag-langchain.ipynb)、环境变量模板 [`5.2.4-RAG-Example/doc/.env.example`](5.2.4-RAG-Example/doc/.env.example)、故宫源文档 [`5.2.4-RAG-Example/doc/故宫简介.pdf`](5.2.4-RAG-Example/doc/%E6%95%85%E5%AE%AB%E7%AE%80%E4%BB%8B.pdf)、5.3.2 节亚马逊商品 listing 改写 notebook [`5.3.2-Listing-Example/listing.ipynb`](5.3.2-Listing-Example/listing.ipynb) 以及共享依赖清单 [`requirements.txt`](requirements.txt)。逐格检查全部代码、配置与资产文件，回答三个问题：

1. 5.2.4 节的 notebook 如何在 Azure OpenAI 上串起 PDF/Word 文档加载、LangChain 检索与 Ragas 评估，需要哪些配置？
2. 5.3.2 节的 notebook 如何组织 Azure OpenAI 对话补全来改写亚马逊商品 listing，存在哪些输入缺失与源码问题？
3. 哪些依赖包、环境配置和配套资产可以离线验证，自 [2024 年 9 月](../README_CN.md)图书出版以来，还有哪些运行前置项缺失或已过时？

核对后的答案在[实现效果](#实现效果)，复现方法在[操作步骤](#操作步骤)，离线校验范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

开始之前要知道四点：

- **版本截至 2024 年 9 月。** 两份 notebook 为 [2024 年 9 月出版的图书](../README_CN.md)而写（内核元数据记录 `rag-langchain.ipynb` 使用 Python `3.11.9`，`listing.ipynb` 使用 Python `3.11.8`），首次提交于 2024 年 9 月 1 日（[`4a0fffcd`](https://github.com/david-xinyuwei/david-share/commit/4a0fffcd81b366b9e97b1a11a75b848d2bcc513a)，在标签 [`audio-assets-v1`](https://github.com/david-xinyuwei/david-share/tree/audio-assets-v1) 保留的早期历史中）。[`requirements.txt`](requirements.txt) 列出 5 个未固定版本号的包，且 `rag-langchain.ipynb` 使用早期 LangChain 导入路径（`langchain.chat_models`、`langchain.document_loaders`、`langchain.vectorstores`、`langchain.embeddings`），新版 LangChain 已将这些类迁至 `langchain_community` 与 `langchain_openai`。
- **notebook 未保存运行输出。** 两份 notebook 共 26 个代码单元格的输出全部为空且 `execution_count=None`。本目录不保存在线 Azure OpenAI 回答、Ragas 评分、Azure 区域或运行耗时。
- **示例 PDF 存放在 Git LFS。** [`5.2.4-RAG-Example/doc/故宫简介.pdf`](5.2.4-RAG-Example/doc/%E6%95%85%E5%AE%AB%E7%AE%80%E4%BB%8B.pdf)（`397,166` 字节）由 Git LFS 管理。未执行 `git lfs pull` 时，本地看到的只是 131 字节的指针文件。
- **为忠实于图书而保留的源码缺陷。** `5.2.4-RAG-Example/doc/rag-langchain.ipynb` 第 6 格写死 `docPath = './doc/故宫简介.pdf'`，要求工作目录位于 `5.2.4-RAG-Example/` 而非 `5.2.4-RAG-Example/doc/`。`5.3.2-Listing-Example/listing.ipynb` 缺少含 6 个输入文本文件的 `data/` 目录，且三个辅助函数只打印结果而未 `return`，导致后续提示词格插值异常。

## 实现效果

按工作的先后顺序，三个结果：

1. [5.2.4 节用 10 个代码单元格在 Azure OpenAI 上串起 LangChain RAG 与 4 项 Ragas 指标](#结果-1524-节用-10-个代码单元格在-azure-openai-上串起-langchain-rag-与-4-项-ragas-指标)：10 个代码单元格（0 条保存输出），按 `chunk_size=500`、`chunk_overlap=50` 切分，用 `FastEmbedEmbeddings` 与 Chroma 检索（`k=3`、`score_threshold=0.5`），对 3 个故宫问题计算 4 项 Ragas 指标，`.env.example` 含 6 项配置（API 版本 `2024-02-01`），`故宫简介.pdf` 为 131 字节 Git LFS 指针（原文件 `397,166` 字节）。
2. [5.3.2 节在 16 个代码单元格中组织 6 个 Azure OpenAI 提示词，缺少输入数据与 return 语句](#结果-2532-节在-16-个代码单元格中组织-6-个-azure-openai-提示词缺少输入数据与-return-语句)：16 个代码单元格（0 条保存输出），使用 Azure OpenAI API 版本 `2024-02-15-preview`（`temperature=0.7`、`max_tokens=2048`、`top_p=0.95`），6 个提示词函数依赖未提交的 6 个 `data/*.txt` 文件与 3 项 `azure.env` 配置，目标生成 `80`–`120` 字符标题与 `600`–`700` 字符卖点。
3. [全部 26 个代码单元格均通过离线语法解析，缺少 5 个运行期包且无保存输出](#结果-3全部-26-个代码单元格均通过离线语法解析缺少-5-个运行期包且无保存输出)：26 个代码单元格全部通过 `ast.parse`，`requirements.txt` 列出 5 个包（漏掉 `rag-langchain.ipynb` 用到的 5 个运行期库），14 项离线测试无需 Azure 或网络全部通过。

数据来源：三个结果全部来自对 [`5.2.4-RAG-Example/doc/rag-langchain.ipynb`](5.2.4-RAG-Example/doc/rag-langchain.ipynb)、[`5.2.4-RAG-Example/doc/.env.example`](5.2.4-RAG-Example/doc/.env.example)、[`5.2.4-RAG-Example/doc/故宫简介.pdf`](5.2.4-RAG-Example/doc/%E6%95%85%E5%AE%AB%E7%AE%80%E4%BB%8B.pdf)、[`5.3.2-Listing-Example/listing.ipynb`](5.3.2-Listing-Example/listing.ipynb) 及 [`requirements.txt`](requirements.txt)（首次提交于 2026 年 5 月 3 日，[`a651fbb9`](https://github.com/david-xinyuwei/david-share/commit/a651fbb931744929548fdb3a8b844cb0303a7ed3)）的静态与 AST 核对，由 [`tests/test_offline.py`](tests/test_offline.py) 执行离线校验，详情见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：5.2.4 节用 10 个代码单元格在 Azure OpenAI 上串起 LangChain RAG 与 4 项 Ragas 指标

[`5.2.4-RAG-Example/doc/rag-langchain.ipynb`](5.2.4-RAG-Example/doc/rag-langchain.ipynb) 用 10 个代码单元格串起文档加载（`readPDF`、`readMSWord`、`getDocumentExtension`、`getEmbeddingEntireDoc`）、文本切分、Chroma 向量索引、LCEL 问答链与 Ragas 评估。

| 流水线环节或配置项 | `5.2.4-RAG-Example/doc/` 中的记录值 |
|---|---|
| notebook 结构与 Python 元数据 | `nbformat` 4，10 个代码单元格，0 个 Markdown 单元格，0 条保存输出，Python `3.11.9` |
| 文档加载器（第 2–5 格） | `.pdf` 使用 `PyPDFLoader`；`.doc`/`.docx` 使用 `UnstructuredWordDocumentLoader` 并按每页 `one_page_size = 300` 词自定义分页 |
| 示例文档路径（第 6 格） | `docPath = './doc/故宫简介.pdf'`（Git LFS 文件，原大小 `397,166` 字节，未拉取前为 131 字节指针） |
| 文本切分器（第 6 格） | `CharacterTextSplitter(chunk_size=500, chunk_overlap=50)` |
| 向量存储与嵌入模型（第 7 格） | 内存版 `Chroma.from_documents(..., embedding=FastEmbedEmbeddings())`；使用 `AzureOpenAIEmbeddings` 并持久化到 `persist_directory="./chroma_db"` 的代码行已被注释 |
| 检索器（第 7 格） | `search_type="similarity_score_threshold"`，`k=3`，`score_threshold=0.5` |
| 对话模型与提示词（第 8 格） | `AzureChatOpenAI`，简洁问答提示词限制最多两句话，输出经 `StrOutputParser` 解析 |
| 评估数据集（第 9 格） | 3 个中文故宫问题与 3 条 `ground_truths` 参考答案，组装为 4 列 `datasets.Dataset`（`question`、`answer`、`contexts`、`ground_truths`） |
| Ragas 评估（第 10 格） | 4 项指标：`context_precision`、`context_recall`、`faithfulness`、`answer_relevancy`，传入 `azure_embeddings` 与 `llm`，通过 `result.to_pandas().head()` 展示 |
| 环境变量模板（`.env.example`） | 6 项配置：`AZURE_OPENAI_API_KEY`、`AZURE_OPENAI_API_VERSION="2024-02-01"`、`AZURE_OPENAI_ENDPOINT`、`AZURE_OPENAI_DEPLOYMENT="gpt4-turbo"`、`AZURE_EMBEDDING_DEPLOYMENT="text-embedding-3-small"`、`AZURE_EMBEDDING_MODEL="text-embedding-3-small"` |

[`5.2.4-RAG-Example/doc/.env.example`](5.2.4-RAG-Example/doc/.env.example) 中的配置原文：

```text
AZURE_OPENAI_API_KEY = "xxx"
AZURE_OPENAI_API_VERSION = "2024-02-01"
AZURE_OPENAI_ENDPOINT = "https://<your-resource>.openai.azure.com/"
AZURE_OPENAI_DEPLOYMENT ="gpt4-turbo"
AZURE_EMBEDDING_DEPLOYMENT="text-embedding-3-small"
AZURE_EMBEDDING_MODEL="text-embedding-3-small"
```

5.2.4 节配套文件的局限：

- `rag-langchain.ipynb` 未保存任何单元格输出，仓库里没有记录切分块数、模型回答、检索上下文或 4 项 Ragas 得分。
- 第 7 格建向量库时实际调用 `FastEmbedEmbeddings()`，而第 10 格把 `azure_embeddings` 传给 Ragas `evaluate(...)`；若要改用 `AzureOpenAIEmbeddings` 建库，需取消 `persist_directory="./chroma_db"` 那一行的注释。
- 虽然 notebook 位于 `5.2.4-RAG-Example/doc/`，第 6 格却写着 `docPath = './doc/故宫简介.pdf'`。在 `doc/` 目录下直接运行会找不到文件，需要改为 `./故宫简介.pdf` 或从 `5.2.4-RAG-Example/` 启动。

### 结果 2：5.3.2 节在 16 个代码单元格中组织 6 个 Azure OpenAI 提示词，缺少输入数据与 return 语句

[`5.3.2-Listing-Example/listing.ipynb`](5.3.2-Listing-Example/listing.ipynb) 通过 `openai.AzureOpenAI` 调用 API 版本 `2024-02-15-preview`，从 `azure.env` 读取 3 项配置（`OPENAI_API_BASE`、`OPENAI_API_KEY`、`AZURE_OPENAI_DEPLOYMENT`）。全部请求统一经 `generate_response(prompt)` 发出，参数固定为 `temperature=0.7`、`max_tokens=2048`、`top_p=0.95`、`frequency_penalty=0`、`presence_penalty=0`，共享包含 5 条标题规范（注明亚马逊标题上限 200 字符）和 5 条卖点规范的 `system_prompt`。

| 函数（单元格） | 传给 `load_file(...)` 的输入文件 | 提示词中的输出约束 | 源码现状 |
|---|---|---|---|
| `customer_feedback_keywords()`（5–6） | `data/customer_feedback.txt` | 提炼前 20 个关键词，每行一个，不编号 | 只打印无 `return`；第 6 格把返回值（`None`）赋给同名变量 `customer_feedback_keywords` |
| `product_highlight()`（7–8） | `data/key_words.txt` | 用中文提炼前 20 个关键词，每行一个 | 打印提示词与模型回复 |
| `keywords_from_search()`（9–10） | `data/search_words.txt`、`data/prohibited_words.txt` | 输出前 20 个搜索关键词及同义词，排除违禁词 | 只打印无 `return`；第 10 格把返回值（`None`）赋给同名变量 `keywords_from_search` |
| `generate_title()`（11–12） | `data/title.txt`、`data/key_words.txt` | 保留前半句，总长 `80`–`120` 字符，先生成 5 个候选再选出最佳 1 个且不带双引号 | 插值 `keywords_from_search` 与 `customer_feedback_keywords`（经第 6、10 格后均为 `None`） |
| `customer_feedback_summary()`（13–14） | `data/customer_feedback.txt` | 用中文逐行总结产品优势与亮点 | 只打印无 `return`；第 14 格未保存返回值 |
| `generate_bulletin_points()`（15–16） | `data/title.txt`、`data/bullet_points.txt`、`data/prohibited_words.txt`、`data/key_words.txt` | 总长 `600`–`700` 字符，保持原条数，禁用全角字符，生成 6 行要点 | 直接插值函数对象 `{customer_feedback_summary}` 与为 `None` 的 `{keywords_from_search}` |

5.3.2 节配套文件的局限：

- `5.3.2-Listing-Example/` 仅含 `listing.ipynb`（`nbformat` 4，16 个代码单元格，Python `3.11.8` 元数据，0 条保存输出），仓库未提交 `data/` 目录（6 个 `.txt` 文件），也没有 `azure.env` 模板。
- 不修改源码直接运行第 5 到 16 格时，若未自建 `5.3.2-Listing-Example/data/` 下的 6 个文件会报 `FileNotFoundError`；若不在第 5、9、13 格补全 `return`，第 11 与 15 格发出的提示词中会混入 `None` 或 `<function customer_feedback_summary at ...>`。

### 结果 3：全部 26 个代码单元格均通过离线语法解析，缺少 5 个运行期包且无保存输出

离线检查在不调用 Azure OpenAI、不下载依赖包的前提下覆盖 `Code-of-Book/Chapter5` 内的全部原文件。

| 资产文件 | 离线检查内容 | 观测状态 | 运行缺口或说明 |
|---|---|---|---|
| [`5.2.4-RAG-Example/doc/rag-langchain.ipynb`](5.2.4-RAG-Example/doc/rag-langchain.ipynb) | `nbformat` 4、10 格 `ast.parse`、纯函数 `getDocumentExtension` | 10/10 格语法通过；0 条保存输出 | 使用早期 LangChain 导入路径；需在 `5.2.4-RAG-Example/` 下运行或修改 `docPath` |
| [`5.2.4-RAG-Example/doc/.env.example`](5.2.4-RAG-Example/doc/.env.example) | 键值对解析 | 6 项占位配置（`2024-02-01`、`gpt4-turbo`、`text-embedding-3-small`） | 需复制为 `.env` 并填入真实 Azure OpenAI 凭据 |
| [`5.2.4-RAG-Example/doc/故宫简介.pdf`](5.2.4-RAG-Example/doc/%E6%95%85%E5%AE%AB%E7%AE%80%E4%BB%8B.pdf) | LFS 指针或 `%PDF-` 字节数校验 | 131 字节 LFS 指针，指向 `397,166` 字节原文件（OID `sha256:07171936...`） | 运行第 6 格前必须先执行 `git lfs pull` |
| [`5.3.2-Listing-Example/listing.ipynb`](5.3.2-Listing-Example/listing.ipynb) | `nbformat` 4、16 格 `ast.parse`、纯函数 `load_file`、`data/*.txt` 与缺失 `return` 的 AST 校验 | 16/16 格语法通过；0 条保存输出 | 缺 `azure.env`、缺 `data/`（6 个文件）、3 个函数缺 `return` |
| [`requirements.txt`](requirements.txt) | 依赖清单核对 | 5 个未固定版本的包：`datasets`、`langchain`、`openai`、`python-dotenv`、`ragas` | 漏掉 `rag-langchain.ipynb` 运行所需的 5 个包：`pypdf`、`unstructured`、`chromadb`、`fastembed`、`pandas` |

[`tests/test_offline.py`](tests/test_offline.py) 中的 14 项离线测试仅使用 Python 标准库且全部通过，完整测试说明见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试：14 项 `unittest` 测试（第 1 步） | 本地机器，只用 Python 3 标准库；实测环境为 Windows 11 上的 Python 3.13.17 | 不到 1 秒：2026 年 12 月 8 日跑了 3 次，分别为 200、155 和 172 毫秒，含 Python 启动时间 | 不产生 Azure 费用 |
| 用 `pip install -r requirements.txt` 安装 notebook 依赖（第 2 步） | 本地机器 | 未记录 | 不产生 Azure 费用 |
| 运行 5.2.4 节 RAG notebook：为 `故宫简介.pdf` 建索引、回答 3 个问题、计算 4 项 Ragas 指标（第 3 步，第 1–10 格） | 本地机器 + Azure OpenAI，对话部署和向量部署的名称写在 `.env.example` 中（`gpt4-turbo`、`text-embedding-3-small`）；未记录 Azure 区域 | 未记录 | 无法计价：没有运行记录、token 数和 token 价格 |
| 运行 5.3.2 节 listing notebook：6 个提示词函数（第 4 步，第 1–16 格） | 本地机器 + `azure.env` 中配置的 Azure OpenAI 对话部署；未记录 Azure 区域 | 未记录 | 无法计价：没有运行记录、token 数和 token 价格 |

数据来源：离线测试的耗时是 2026 年 12 月 8 日实测的。第 1 步的命令 `python -m unittest discover -s tests -v` 跑了 3 次，每次执行 [`tests/test_offline.py`](tests/test_offline.py) 中的 14 项测试；`unittest` 自己报告的测试耗时为 21 到 49 毫秒。第 1 步的 `git clone` 和 `git lfs pull` 没有计时。第 2 到 4 步没有耗时记录：[`rag-langchain.ipynb`](5.2.4-RAG-Example/doc/rag-langchain.ipynb) 和 [`listing.ipynb`](5.3.2-Listing-Example/listing.ipynb) 都没有保存输出，本目录也没有运行日志，所以没有记录耗时、token 数、Azure 区域或价格。虚拟机价格本应取自 Azure Retail Prices API（Linux，即用即付，2026 年 12 月 8 日读取），但没有一步运行在 Azure 虚拟机上，所以没有用到。表中不含存储、网络流量、依赖包下载和空闲时间，也不含第 3、4 步在 Azure OpenAI 上消耗的对话和向量 token。

## 操作步骤

以下步骤用于拉取本章文件、运行 14 项离线测试，并准备两份 notebook 在你自己的 Azure OpenAI 部署上运行。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本地机器 | 克隆本章目录、拉取 Git LFS PDF 并运行离线测试 | `git clone`、`git lfs pull`、`python -m unittest discover -s tests -v` | 几秒 |
| 2 | 本地机器 | 安装 notebook 所需 Python 依赖 | `pip install -r requirements.txt` | 未记录 |
| 3 | 本地机器 + Azure OpenAI | 由 `.env.example` 创建 `.env` 并运行 [`rag-langchain.ipynb`](5.2.4-RAG-Example/doc/rag-langchain.ipynb) | 复制 `.env.example` 为 `.env`，在 Jupyter 中按序执行第 1–10 格 | 未记录 |
| 4 | 本地机器 + Azure OpenAI | 创建 `azure.env` 与 `data/*.txt`，再运行 [`listing.ipynb`](5.3.2-Listing-Example/listing.ipynb) | 创建 `azure.env` 与 6 个 `data/*.txt` 文件，在 Jupyter 中按序执行第 1–16 格 | 未记录 |

前置条件：

- **Python。** 离线测试仅需 Python 3（标准库）。两份 notebook 元数据分别记录 Python `3.11.8` 与 `3.11.9`。
- **Git LFS。** 用于把 `5.2.4-RAG-Example/doc/故宫简介.pdf` 从 131 字节指针还原为 `397,166` 字节 PDF。
- **Azure OpenAI 部署（仅第 3、4 步需要）。** 一个带对话模型部署（`.env.example` 示例为 `gpt4-turbo`）的 Azure OpenAI 资源；第 3 步做 Ragas 评估还需向量模型部署（`text-embedding-3-small`）。
- **额外 Python 库（仅第 3 步需要）。** 除 [`requirements.txt`](requirements.txt) 中的 5 个包外，`rag-langchain.ipynb` 还依赖 `pypdf`、`unstructured`、`chromadb`、`fastembed`、`pandas`，并假定使用早期 LangChain 导入路径（或改写为 `langchain_community` 与 `langchain_openai` 导入）。
- **Listing 输入文本（仅第 4 步需要）。** 在 `5.3.2-Listing-Example/data/` 下准备 6 个 UTF-8 文本文件：`customer_feedback.txt`、`key_words.txt`、`search_words.txt`、`prohibited_words.txt`、`title.txt`、`bullet_points.txt`。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book/Chapter5
git lfs pull --include "Code-of-Book/Chapter5/**"
cd Code-of-Book/Chapter5
python -m unittest discover -s tests -v
```

离线测试预期输出：

```text
Ran 14 tests in <n>s

OK
```

### 2. 安装 Python 依赖

```bash
pip install -r requirements.txt
```

`requirements.txt` 仅列出 5 个未固定版本的包名（`datasets`、`langchain`、`openai`、`python-dotenv`、`ragas`）；在执行第 3 步前，需在 notebook 环境中补装 `rag-langchain.ipynb` 所需的 `pypdf`、`unstructured`、`chromadb`、`fastembed` 与 `pandas`。若使用新版 LangChain，需把第 1 格中的 `langchain.*` 导入迁至 `langchain_community` 与 `langchain_openai`。

### 3. 配置并运行 5.2.4 节 RAG notebook

在 `5.2.4-RAG-Example/doc/` 中把 [`.env.example`](5.2.4-RAG-Example/doc/.env.example) 复制为 `.env`，填入你的 Azure OpenAI endpoint、密钥、API 版本、对话部署名和向量部署名。从 `5.2.4-RAG-Example/` 启动 Jupyter 并确保 `find_dotenv()` 能定位到 `.env`（若从 `5.2.4-RAG-Example/doc/` 启动，先把第 6 格的 `docPath = './doc/故宫简介.pdf'` 改为 `docPath = './故宫简介.pdf'`）。

依赖和凭据就绪后，第 6 格与第 9 格的预期打印格式如下（由于原文件无保存输出，具体数值取决于实际运行）：

```text
Number of chunks: <n>
result: {'question': [...], 'answer': [...], 'contexts': [...], 'ground_truths': [...]}
```

第 10 格通过 `df.head()` 输出 4 项 Ragas 指标（`context_precision`、`context_recall`、`faithfulness`、`answer_relevancy`）的 DataFrame。

### 4. 配置并运行 5.3.2 节 listing notebook

在 `5.3.2-Listing-Example/` 下新建 `azure.env`，写入 3 项配置：

```text
OPENAI_API_BASE=https://<your-resource>.openai.azure.com/
OPENAI_API_KEY=<your-api-key>
AZURE_OPENAI_DEPLOYMENT=<your-chat-deployment>
```

在 `5.3.2-Listing-Example/data/` 下创建结果 2 列出的 6 个 UTF-8 文本文件。运行第 11 到 16 格前，给 `customer_feedback_keywords()`、`keywords_from_search()`、`customer_feedback_summary()` 补上 `return` 语句（并在第 14 格承接返回值，或使用不与函数同名的变量），以免下游提示词收到 `None` 或函数对象。

### 某一步停下来时

| 看到的情况 | 怎么处理 |
|---|---|
| 第 2 格报 `Error readPDF(): ...`，随后第 6 格报 `TypeError` | 确认 `5.2.4-RAG-Example/doc/故宫简介.pdf` 为 `397,166` 字节（非 131 字节 LFS 指针），安装 `pypdf`，并从 `5.2.4-RAG-Example/` 运行或把 `docPath` 改为 `./故宫简介.pdf` |
| 第 3 格报 `Error readMSWord_old(): ...` | 安装 `unstructured` 并核对传给 `getEmbeddingEntireDoc` 的 `.doc`/`.docx` 文件路径 |
| 第 4–5 格报 `Error getDocumentExtension(): ...` 或 `Error getEmbeddingEntireDoc(): ...` | 传入以 `.pdf`、`.doc` 或 `.docx` 结尾的有效文件路径字符串 |
| `langchain.chat_models`、`langchain.document_loaders`、`langchain.vectorstores` 或 `langchain.embeddings` 报 `ModuleNotFoundError` / `ImportError` | 将第 1 格导入改写为 `langchain_community` 与 `langchain_openai`，或安装 2024 年对应版本的 LangChain；同时补装 `chromadb`、`fastembed` 与 `pandas` |
| `故宫简介.pdf` 只有 131 字节 | 运行 `git lfs pull --include "Code-of-Book/Chapter5/**"` 拉取 `397,166` 字节的完整 PDF |
| `listing.ipynb` 报 `FileNotFoundError`，找不到 `data/customer_feedback.txt`（或其他 `data/*.txt`） | 创建 `5.3.2-Listing-Example/data/` 并放入 6 个文本文件（`customer_feedback.txt`、`key_words.txt`、`search_words.txt`、`prohibited_words.txt`、`title.txt`、`bullet_points.txt`） |
| `generate_title()` 或 `generate_bulletin_points()` 的提示词中出现 `None` 或 `<function customer_feedback_summary at ...>` | 在第 5、9、13 格补全 `return` 语句，并用独立变量接收返回值后再运行第 11 与 15 格 |
| Azure OpenAI 认证或部署报错（`401` / `404`） | 检查 `.env`（5.2.4 节 6 项）或 `azure.env`（5.3.2 节 3 项）中的真实凭据，并确认部署支持对应的 API 版本（`2024-02-01` 或 `2024-02-15-preview`） |
