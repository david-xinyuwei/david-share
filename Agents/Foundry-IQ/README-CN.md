# Azure AI Search 上的 Foundry IQ：Agentic 知识检索与五级文档分块

[![服务](https://img.shields.io/badge/%E6%9C%8D%E5%8A%A1-Azure%20AI%20Search%20%C2%B7%20Foundry%20IQ%20(2025--11--01--preview)-0078D4)](#目的)
[![验证](https://img.shields.io/badge/%E9%AA%8C%E8%AF%81-2025--12--09%20%C2%B7%20East%20US-0078D4)](#实现效果)
[![分块](https://img.shields.io/badge/%E5%88%86%E5%9D%97-5%20%E7%BA%A7%20%C2%B7%20%E7%A6%BB%E7%BA%BF%E7%A4%BA%E4%BE%8B-0078D4)](#结果-4五级分块策略在相同示例上产生不同切分边界)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-20%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

每个 RAG 应用往往都要重复搭建数据连接、文档分块、向量化、路由与引用汇总整条流水线。本目录围绕 [Azure AI Search](https://learn.microsoft.com/en-us/azure/search/) 验证了其中相互衔接的两个环节：**Foundry IQ** 知识存储 REST 层（`2025-11-01-preview`，发布说明见 [Foundry IQ 官方博客](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/foundry-iq-unlocking-ubiquitous-knowledge-for-agents/4470812)）以及并入本目录的五级文档分块章节 [`5-ways-chunking/`](5-ways-chunking/)（最早提交于 2024-09-02，于 2026-12-07 并入本目录，原页面、日期与结果保持不变）。两者共同回答 4 个问题：

1. Foundry IQ 的 Agentic 检索怎样规划、分解并回答 1 次查询？
2. Foundry IQ 支持哪些知识源，哪些能让数据留在 Azure 合规边界内？
3. 独立的知识库能否隔离不同的 Blob 文档集并返回基于向量的准确答案？
4. `5-ways-chunking/` 中的 5 个分块级别怎样切分相同的文章示例，各自产生什么边界？

答案见[实现效果](#实现效果)。完整的 Foundry IQ 概念拆解、ASCII 系统架构图、REST API 请求体与排错记录保留在 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)；原始的 5 级分块原理与代码位于 [`5-ways-chunking/`](5-ways-chunking/)；离线测试覆盖范围与边界见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。要在本机运行离线分块示例、20 项单元测试或在自己的订阅里配置 Azure AI Search，按[操作步骤](#操作步骤)执行。

<img src="5-ways-chunking/images/wx-01b1fb2065e0.webp" width="900" alt="五种分块方法（固定大小、递归、基于文档、语义和代理分块）的中文对比表，列出每种方法的优点、缺点和适用场景。">

图里画的是 2024-09-02 章节 [`5-ways-chunking/`](5-ways-chunking/) 里五种分块方法的对比表：固定大小分块、递归分块、基于文档的分块、语义分块和代理分块，每种列出优点、缺点和适用场景。比如固定大小分块实现简单，但可能破坏文本的语义和结构；代理分块让 LLM 动态调整分块策略，计算量较大，实现也更复杂。这张表在该章节第 5 级之后，章节没有注明其他出处。

开始之前要知道 4 点：截至 2025-12-09，Foundry IQ 是 Azure AI Search 内部的一组 REST API（`2025-11-01-preview`，公开预览版，无 SLA，不建议用于生产环境，无专用 SDK），要求 **Standard** 或更高 SKU；`web` 知识源底层调用 Grounding with Bing Search 或 Bing Custom Search，查询数据会离开 Azure 合规边界且不受 Microsoft 数据保护附录（DPA）覆盖；`5-ways-chunking/` 保留自 2024-09-02（其中内嵌的 `AgenticChunker` 片段使用旧版 `2024-02-15-preview`，且为每条命题新建 1 个块而未合并同类主题）；本目录的离线脚本 [`examples/chunking_strategies.py`](examples/chunking_strategies.py) 与 [`tests/test_offline.py`](tests/test_offline.py) 仅依赖 Python 3 标准库即可本地运行，而复现线上 Foundry IQ REST 调用需要你自己的 Azure AI Search 与 Azure OpenAI 资源。

## 实现效果

按工作的先后顺序，4 个结果：

1. [Agentic 检索在 6 个 activity 步骤内将 1 次查询分解为 3 次子查询](#结果-1agentic-检索在-6-个-activity-步骤内将-1-次查询分解为-3-次子查询)：`modelQueryPlanning` 用时 2,341 ms（1,455 input / 102 output tokens），`agenticReasoning` 在 `low` 力度下消耗 741 个推理 token，`modelAnswerSynthesis` 用时 2,796 ms（2,985 input / 82 output tokens）。
2. [6 种知识源在 Azure 合规边界与 Bing 搜索之间分为两类](#结果-26-种知识源在-azure-合规边界与-bing-搜索之间分为两类)：4 种预索引类型（`azureBlob`、`searchIndex`、`indexedOneLake`、`indexedSharePoint`）与 2 种实时类型（`remoteSharePoint`、`web`），其中 `web` 经由 Grounding with Bing Search 执行，位于 Azure DPA 边界之外。
3. [独立知识库通过全部 3 项检索与数据隔离验证](#结果-3独立知识库通过全部-3-项检索与数据隔离验证)：在 `aisearch-foundry-iq` 上创建的 3 个知识源（Blob 使用 `text-embedding-3-large` 3,072 维向量）与 3 个知识库中，查询 RAG 分块命中 `512-1024` tokens，向 `kb-tech-docs` 查 K8s 部署命中预期策略，向 `kb-blob-only` 查 K8s 部署返回 `"Could not find"`。
4. [五级分块策略在相同示例上产生不同切分边界](#结果-4五级分块策略在相同示例上产生不同切分边界)：在 137 字符的两段示例文本上，第 1 级（20 字符固定大小）切出 7 块并产生 3 处词内切分，第 2 级（`max_chars=30`）切出 5 块且有 0 处词内切分；第 3 级按章节切出 2 块；第 4 级在示意向量的相邻余弦相似度 `0.9875` 与 `0.3324` 下切出 2 块；第 5 级将 5 条命题归并为 2 个主题块（2024-09-02 原代码片段输出 5 个逐命题块）。

数据来源：结果 1 到 3 来自 2025-12-09 在 East US 环境的实测，使用 Azure AI Search `aisearch-foundry-iq`（Standard SKU）、Azure OpenAI `aoai-davidai-di`（`text-embedding-3-large` 与 `gpt-4o`）及采用托管标识的存储账户 `safoundryiqdemo`，完整记录见 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)（首次提交于 2025-12-11）；完整原始 HTTP JSON 抓包与各步骤耗时当时未落盘。结果 4 来自 2024-09-02 提交的 [`5-ways-chunking/`](5-ways-chunking/) 章节，由 [`examples/chunking_strategies.py`](examples/chunking_strategies.py) 离线复现并经 [`tests/test_offline.py`](tests/test_offline.py) 的 20 项单元测试核对（见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)）。

### 结果 1：Agentic 检索在 6 个 activity 步骤内将 1 次查询分解为 3 次子查询

对 `"What is the optimal chunk size for RAG?"` 调用 `POST /knowledgebases('<name>')/retrieve?api-version=2025-11-01-preview` 后，返回的 `activity` 字段记录了查询规划、面向 `blob-demo-vector` 的 3 次 `azureBlob` 分解子查询、推理评估（`retrievalReasoningEffort.kind = "low"`）以及最终答案综合：

| Activity 步骤 | 类型 | 输入 / 输出或推理 token | 耗时（ms） |
|---|---|---|---|
| 1 | `modelQueryPlanning` | 1,455 input / 102 output | 2,341 |
| 2 到 4 | 3 次 `azureBlob` 子查询 | 接口未按子查询返回 | 未记录 |
| 5 | `agenticReasoning`（`low`） | 741 reasoning tokens | 未记录 |
| 6 | `modelAnswerSynthesis` | 2,985 input / 82 output | 2,796 |

[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 记录的 2025-12-09 `/retrieve` 响应摘录：

```json
"activity": [
  {
    "type": "modelQueryPlanning",
    "inputTokens": 1455,
    "outputTokens": 102,
    "elapsedMs": 2341
  },
  {
    "type": "azureBlob",
    "knowledgeSourceName": "blob-demo-vector",
    "azureBlobArguments": {
      "search": "Optimal chunk size for Retrieval-Augmented Generation (RAG)"
    }
  },
  {
    "type": "agenticReasoning",
    "retrievalReasoningEffort": { "kind": "low" },
    "reasoningTokens": 741
  },
  {
    "type": "modelAnswerSynthesis",
    "inputTokens": 2985,
    "outputTokens": 82,
    "elapsedMs": 2796
  }
]
```

局限：截至 2025-12-09，Query Planning 仅支持 `gpt-4o`、`gpt-4.1` 和 `gpt-5` 系列，不支持 `gpt-4-turbo` 与 `gpt-35-turbo`。该次实测的 `activity` 仅采集了 `low` 力度，未记录 `medium` 与 `high` 的耗时与 token 消耗。

### 结果 2：6 种知识源在 Azure 合规边界与 Bing 搜索之间分为两类

Foundry IQ 定义了 6 种知识源 `kind` 值。预索引知识源会自动创建 4 个 Azure AI Search 对象（`{source}-datasource`、`{source}-indexer`、`{source}-skillset`、`{source}-index`）。

| 知识源 `kind` | 底层数据存储 | 索引模式 | Azure 合规边界 |
|---|---|---|---|
| `azureBlob` | Azure Blob Storage 容器 | 预索引（可配置向量化） | 留在 Azure 合规边界内 |
| `searchIndex` | 现有 Azure AI Search 索引 | 预索引（取决于索引） | 留在 Azure 合规边界内 |
| `indexedOneLake` | Microsoft Fabric Lakehouse | 预索引（可配置向量化） | 2025-12-09 文档未标明 |
| `indexedSharePoint` | 索引到 AI Search 的 SharePoint | 预索引（可配置向量化） | 留在 Azure 合规边界内 |
| `remoteSharePoint` | SharePoint 直接查询 | 实时（无索引） | 2025-12-09 文档未标明 |
| `web` | Grounding with Bing Search / Bing Custom Search | 实时（无索引） | 离开 Azure 合规边界（无 Microsoft DPA） |

局限：`web` 知识源查询按 [Grounding with Bing Search 定价](https://azure.microsoft.com/pricing/details/ai-services/) 单独计费。配置 `domains` 数组会改为通过 Bing Custom Search 限定域名，但请求仍经由 Bing 基础设施转发。

### 结果 3：独立知识库通过全部 3 项检索与数据隔离验证

2025-12-09 在 East US 环境（`aisearch-foundry-iq` Standard SKU、`aoai-davidai-di` 配置 `text-embedding-3-large` 3,072 维向量与 `gpt-4o`、`safoundryiqdemo` 托管标识）中，将 3 个知识源（`web-azure-docs`、指向 `demo-docs` 的 `blob-demo-vector`、指向 `tech-docs` 的 `blob-tech-docs`）接入 3 个知识库（`kb-azure-docs`、`kb-blob-only`、`kb-tech-docs`）。

| 验证项 | 查询与目标知识库 | 预期内容 | 实测结果 | 状态 |
|---|---|---|---|---|
| 向量检索 | `"RAG chunk size"` → `kb-blob-only` | `512-1024` tokens | 匹配 | 通过 |
| 数据隔离（域内） | `"K8s deployment"` → `kb-tech-docs` | Rolling / Blue-Green / Canary | 匹配 | 通过 |
| 数据隔离（跨域） | `"K8s deployment"` → `kb-blob-only` | 无结果 | `"Could not find"` | 通过 |

局限：[`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 仅记录了上述 3 条手工查询结果，未记录召回率或精确率基准测试，也未保存完整原始响应报文。

### 结果 4：五级分块策略在相同示例上产生不同切分边界

运行 [`examples/chunking_strategies.py`](examples/chunking_strategies.py) 可在离线环境使用 [`5-ways-chunking/`](5-ways-chunking/) 中的原文输入复现全部 5 个分块级别：

| 分块级别 | 文章示例输入 | 切分规则或阈值 | 输出块数 | 词内切分 / 说明 |
|---|---|---|---|---|
| 第 1 级：固定大小分块 | 第 1 段（79 字符）/ 两段全文（137 字符） | 每块 20 字符 | 4 / 7 | 2 / 3 处词内切分（`pa\|ragraph`、`senten\|ce`） |
| 第 2 级：递归分块 | 两段全文（137 字符） | 分隔符 `["\n\n", ".", " "]`，`max_chars=30` | 5 | 0 处词内切分，词组边界与文章示例一致 |
| 第 3 级：基于文档分块 | 2 章 Markdown 文本 | 按 `# ` 标题标记切分 | 2 | 按自然章节边界切分 |
| 第 4 级：语义分块 | 3 句 ML / DL 文本 | 4 维示意向量余弦阈值 `0.5` | 2 | 相邻余弦值 `0.9875` 与 `0.3324` |
| 第 5 级：Agentic 分块 | 5 条命题（日期 + 回报） | 离线确定性主题分类器 | 归并 2 块（逐条 5 块） | 2 条日期命题 + 3 条回报命题；2024-09-02 原片段输出 5 块 |

`python examples/chunking_strategies.py` 实际输出：

```text
Level 1 (Fixed size, 20 chars): para1 79 chars -> 4 chunks (2 mid-word splits); full 137 chars -> 7 chunks (3 mid-word splits)
  L1-P1 Chunk 1: 'This is the first pa'
  L1-P1 Chunk 2: 'ragraph. This senten'
  L1-P1 Chunk 3: 'ce is a bit long and'
  L1-P1 Chunk 4: ' needs to be split.'
Level 2 (Recursive, max 30 chars): full 137 chars -> 5 chunks (0 mid-word splits)
  L2 Chunk 1: 'This is the first paragraph.'
  L2 Chunk 2: 'This sentence is a bit long'
  L2 Chunk 3: 'and needs to be split.'
  L2 Chunk 4: 'This is the second paragraph.'
  L2 Chunk 5: 'It also needs to be split.'
Level 3 (Document based, '# '): 2 chunks
  L3 Chunk 1: 'Chapter 1\nThis is the content of the first chapter.'
  L3 Chunk 2: 'Chapter 2\nThis is the content of the second chapter.'
Level 4 (Semantic, threshold 0.5, illustrative vectors): adjacent cosines=[0.9875, 0.3324] -> 2 chunks
  L4 Chunk 1: 'Machine learning is a type of artificial intelligence. It enables computers to learn and improve from data.'
  L4 Chunk 2: 'Deep learning is a subfield of machine learning, using neural networks for complex data analysis.'
Level 5 (Agentic, offline rule steward): 5 propositions -> 2 grouped chunks (original snippet behavior: 5 per-proposition chunks)
  L5 g0001 [dates_and_times] (2 props): This chunk contains information about dates and times.
  L5 g0002 [performance_and_returns] (3 props): This chunk contains reflections on performance, effort, and returns.
```

局限：第 4 级使用显式 4 维示意向量（`ILLUSTRATIVE_SEMANTIC_VECTORS`）离线演示余弦阈值切分，而非调用预训练 embedding 模型；第 5 级使用确定性规则分类器替代线上 Azure OpenAI 调用。在 [`5-ways-chunking/`](5-ways-chunking/) 中，2024-09-02 的 `AgenticChunker` 原代码片段为每条命题分配新的 5 位 UUID 且未合并同主题块，因此 5 条命题会输出 5 个独立块。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| Azure AI Search 服务与演示 Web 应用（第 3 步） | Azure AI Search `aisearch-foundry-iq`，Standard SKU，East US，用于 2025-12-09 的验证；演示 Web 应用在本机运行（`npm run dev`，`http://localhost:3000`），Node.js 版本未记录 | 未记录 | 未计算：没有用虚拟机；Azure AI Search 按 AI Search 用量计费，本目录没有记录价格 |
| 知识源与知识库（第 4 步） | `aisearch-foundry-iq`（East US），配合 Azure OpenAI `aoai-davidai-di`（`text-embedding-3-large`，3,072 维向量）和存储账户 `safoundryiqdemo`（托管标识） | 未记录 | 未计算：没有用虚拟机；向量化调用和 Azure AI Search 用量计费，没有记录价格 |
| 结果 1 的 `/retrieve` 调用，2025-12-09 | `aisearch-foundry-iq`（East US）上的知识源 `blob-demo-vector`，知识库名称未记录；`aoai-davidai-di` 上的 `gpt-4o`；推理力度 `low` | `modelQueryPlanning` 2,341 ms，`modelAnswerSynthesis` 2,796 ms（响应里的 `elapsedMs`）；3 次 `azureBlob` 子查询和 `agenticReasoning` 没有返回耗时；整次请求的耗时未记录 | 未计算：没有用虚拟机；响应列出了每个模型步骤的 token 数（结果 1），本目录没有记录 token 价格 |
| 结果 3 的 3 条检索与隔离查询，2025-12-09 | `aisearch-foundry-iq`（East US）上的 `kb-blob-only` 和 `kb-tech-docs` | 未记录 | 未计算：没有用虚拟机；没有记录价格 |
| 离线五级分块示例（第 2 步，结果 4） | 本机，只用 Python 3 标准库；实测环境是 Windows 11 和 Python 3.13.17 | 不到 1 秒：2026-12-08 跑了 3 次，每次 0.101 到 0.108 s，含 Python 启动时间 | 无 Azure 费用 |
| 第 1 步的 20 项离线测试，不含克隆 | 本机，只用 Python 3 标准库；实测环境是 Windows 11 和 Python 3.13.17 | 不到 1 秒：2026-12-08 跑了 3 次，每次 0.138 到 0.235 s，含 Python 启动时间；unittest 报告 0.005 到 0.006 s | 无 Azure 费用 |

数据来源：两个 `elapsedMs` 值、服务名称、SKU、`aisearch-foundry-iq` 所在的 East US 区域和结果 3 的 3 条查询，都记录在 2025-12-09 的 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 里；本目录没有文件记录创建服务、知识源和知识库，或者执行这 3 条查询各用了多长时间。离线耗时来自 2026-12-08 分别运行 3 次 `python -m unittest discover -s tests` 和 `python examples/chunking_strategies.py`，用 PowerShell 的 `Measure-Command` 计时。没有哪个阶段用到 Azure 虚拟机，所以 Azure Retail Prices API（Linux 按需付费，2026-12-08 读取）的目录价都用不上。Azure AI Search Standard、Azure OpenAI 调用（`text-embedding-3-large` 和 `gpt-4o`）、存储账户，以及经 Grounding with Bing Search 对 `web-azure-docs` 知识源的查询（单独计费，见结果 2）都要付费，本目录没有记录其中任何一项的价格。表里各行都不含存储、网络、搜索服务的空闲时间和 Azure OpenAI token。

## 操作步骤

按第 1、2 步可在离线环境验证五级分块示例；如需在自己的 Azure 订阅里复现 Foundry IQ REST 演示，继续执行第 3、4 步。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本机 | 拉取本目录并运行 20 项离线测试 | `git sparse-checkout set Agents/Foundry-IQ`，`python -m unittest discover -s tests` | 测试不到 1 秒 |
| 2 | 本机 | 离线运行 5 级文档分块示例 | `python examples/chunking_strategies.py` | 不到 1 秒 |
| 3 | 本机 + Azure | 创建 Azure AI Search（Standard）并启动外部演示 Web 应用 | `az search service create`、`git clone`、`npm install`、`npm run dev` | 未记录 |
| 4 | 本机 + Azure | 创建知识源、知识库并调用 `/retrieve` | 使用 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md) 中的 `curl -X PUT/POST` 请求体 | 未记录 |

前置条件：

- **离线步骤（第 1、2 步）。** 仅需 Python 3 标准库（无需第三方包、Azure 订阅或网络访问）。已在 Windows 的 Python 3.13 上验证。
- **Azure AI Search（第 3、4 步）。** 需要 **Standard** 或更高 SKU（Basic 不支持 Knowledge Store），API 版本 `2025-11-01-preview`；使用 Blob 知识源时需开启系统分配托管标识，并在存储账户上授予 `Storage Blob Data Reader` 角色。
- **Azure OpenAI（第 3、4 步）。** 需要部署 `text-embedding-3-large`（3,072 维向量）与 `gpt-4o`（或支持 Query Planning 的 `gpt-4.1` / `gpt-5` 系列）。
- **演示 Web 应用（第 3 步）。** 需要 Node.js 与外部演示仓库 [farzad528/azure-ai-search-knowledge-retrieval-demo](https://github.com/farzad528/azure-ai-search-knowledge-retrieval-demo)。2025-12-09 验证时使用的 Node.js 确切版本号未记录。

### 1. 获取代码并运行离线测试

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-IQ
cd Agents/Foundry-IQ

python -m unittest discover -s tests
```

最后一条命令运行 [`tests/test_offline.py`](tests/test_offline.py)，不需要 Azure 权限，结束后输出：

```text
Ran 20 tests in <n>s

OK
```

### 2. 运行离线五级分块示例

```powershell
python examples/chunking_strategies.py
```

加上 `--json` 可输出结构化 JSON。默认文本输出与[结果 4](#结果-4五级分块策略在相同示例上产生不同切分边界)中的 `text` 代码块一致。

### 3. 创建 Azure AI Search 并启动演示应用

以下命令直接取自 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)。请将 `<your-search-name>`、`<your-rg>` 以及 `.env.local` 中的密钥替换为你的实际值：

```bash
az search service create \
  --name <your-search-name> \
  --resource-group <your-rg> \
  --sku standard \
  --location eastus

az search service update \
  --name <your-search-name> \
  --resource-group <your-rg> \
  --identity-type SystemAssigned

git clone https://github.com/farzad528/azure-ai-search-knowledge-retrieval-demo.git
cd azure-ai-search-knowledge-retrieval-demo
cp .env.example .env.local
npm install
npm run dev
```

在 `.env.local` 中填写 `AZURE_SEARCH_ENDPOINT`、`AZURE_SEARCH_API_KEY`、`AZURE_SEARCH_API_VERSION=2025-11-01-preview`、`NEXT_PUBLIC_AZURE_OPENAI_ENDPOINT` 和 `AZURE_OPENAI_API_KEY`，随后打开 `http://localhost:3000`。2025-12-09 文档未记录 `npm run dev` 的原始控制台日志。

### 4. 创建知识源、知识库并调用 /retrieve

完整 `curl` 请求体见 [`docs/EXPLANATION_CN.md`](docs/EXPLANATION_CN.md)（`PUT /knowledgesources/<name>`、`PUT /knowledgebases/<name>` 与 `POST /knowledgebases('<name>')/retrieve`，均使用 `api-version=2025-11-01-preview`）。`/retrieve` 调用成功后返回包含 `response`、`activity`（含 `modelQueryPlanning`、数据源检索、`agenticReasoning` 与 `modelAnswerSynthesis`）和 `references` 的 JSON。

### 某一步停下来时

| 你看到 | 怎么做 |
|---|---|
| `ValueError: chunk_size must be a positive integer` 或 `max_chars must be a positive integer` | 给 `fixed_size_chunk` 或 `recursive_chunk` 传入正整数，并确保 `0 <= overlap < chunk_size` |
| `ValueError: separators must contain at least one non-empty delimiter` | 给 `recursive_chunk` 传入至少一个非空分隔符，例如 `("\n\n", ".", " ")` |
| Azure AI Search 拒绝 Knowledge Store API 请求 | 确认服务使用的是 `--sku standard` 或更高规格；Basic 不支持 Knowledge Store |
| `PUT /knowledgesources` 报 Schema 校验错误 | 使用 `"kind": "azureBlob"`（不是 `"type"`）与 `"containerName"`（不是 `"container"`） |
| 自动创建的搜索索引缺少向量字段 | 在 `azureBlobParameters.ingestionParameters` 中补全 `embeddingModel` 配置 |
| 存储账户禁用密钥访问后连接失败 | 改用 `ResourceId=/subscriptions/{sub}/resourceGroups/{rg}/providers/Microsoft.Storage/storageAccounts/{account}`，并给 AI Search 托管标识分配 `Storage Blob Data Reader` 角色 |
| `PUT /knowledgebases` 报 Schema 校验错误 | 将 `knowledgeSources` 写为对象数组 `[{"name": "my-source"}]`，不要写成字符串数组 `["my-source"]` |
| 在 WSL 挂载盘运行 Node.js 演示时出现 `.next` 目录锁定 | 用 `rsync -av --exclude='.next' --exclude='node_modules' ./ ~/project/` 将项目复制到 WSL 内部文件系统后再运行 |
