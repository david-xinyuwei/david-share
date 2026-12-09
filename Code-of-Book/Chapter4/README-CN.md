# 第 4 章：基于 Ollama、LlamaIndex 与 Chroma 的本地 RAG 及对话微调数据

[![图书](https://img.shields.io/badge/%E5%9B%BE%E4%B9%A6-%E7%AC%AC%204%20%E7%AB%A0%20%C2%B7%20%E6%9C%BA%E6%A2%B0%E5%B7%A5%E4%B8%9A%E5%87%BA%E7%89%88%E7%A4%BE%202024-0078D4)](../README_CN.md)
[![RAG 栈](https://img.shields.io/badge/RAG-Ollama%20%C2%B7%20LlamaIndex%20%C2%B7%20Chroma-0078D4)](#实现效果)
[![实测日期](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B%E6%97%A5%E6%9C%9F-2024--03--30-0078D4)](#实现效果)
[![离线测试](https://img.shields.io/badge/%E7%A6%BB%E7%BA%BF%E6%B5%8B%E8%AF%95-14%20%E9%A1%B9%20unittest-0078D4)](docs/TESTING_CN.md)

作者：魏新宇 · [English](README.md)

## 目的

单机运行的小语言模型只记住冻结在权重里的静态知识，而监督微调需要符合托管平台结构的对话数据。本目录收录《[大语言模型原理、训练及应用——基于GPT](../README_CN.md)》（机械工业出版社，2024 年 9 月，272 页）第 4 章“GPT的优化与编排”的配套文件：本地检索增强生成（RAG）notebook [`phi2rag.ipynb`](phi2rag.ipynb)、Python 依赖清单 [`requirements.txt`](requirements.txt)、对话格式微调文件 [`training.jsonl`](training.jsonl) 与 [`validation.jsonl`](validation.jsonl)，以及两份 PDF 源文档（[`2401.08500.pdf`](2401.08500.pdf) 和 [`4 days Beijing City Highlights Tour.pdf`](4%20days%20Beijing%20City%20Highlights%20Tour.pdf)）。notebook 保存的运行输出与数据文件回答四个问题：

1. 单机用 Ollama 运行的小模型，能否通过 LlamaIndex 正常响应请求？
2. 不接外部知识库时，`phi:latest` 会给出什么回答？
3. 接入 `BAAI/bge-small-en-v1.5` 与 Chroma 做 RAG 后，模型能否基于北京行程文档作答？保存的 notebook 在哪里中断？
4. `training.jsonl` 和 `validation.jsonl` 是否符合 Azure OpenAI 对话微调格式？验证集样本是否独立于训练集？

核对后的答案在[实现效果](#实现效果)，复现方法在[操作步骤](#操作步骤)，离线校验范围见 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

开始之前要知道四点：

- **版本截至 2024 年 3 月 30 日。** [`phi2rag.ipynb`](phi2rag.ipynb) 中保存的输出录自 2024 年 3 月 30 日，当时使用 Python 3.10.14、Ollama 0.1.30、`llama-index` 0.10.25 和 `chromadb` 0.4.24。[`requirements.txt`](requirements.txt) 列出 7 个未固定版本号的包，LlamaIndex 与 Chroma 的 API 自 2024 年 3 月后已有变更。
- **notebook 出处与元数据差异。** [`phi2rag.ipynb`](phi2rag.ipynb) 改编自 [Korkrid Kyle Akepanidtaworn](https://github.com/korkridake) 的 Kaggle notebook，第 1 格保留了原作者署名。文件元数据仍保留 2024 年 3 月 7 日 Kaggle Tesla T4 上 `papermill` 耗时 265 秒的记录，但保存下来的单元格输出实际来自 2024 年 3 月 30 日 Azure NVIDIA A100 80GB PCIe 虚拟机上的重跑。
- **PDF 存放在 Git LFS。** [`2401.08500.pdf`](2401.08500.pdf)（arXiv [2401.08500](https://arxiv.org/abs/2401.08500)，475,308 字节）与 [`4 days Beijing City Highlights Tour.pdf`](4%20days%20Beijing%20City%20Highlights%20Tour.pdf)（272,989 字节）均由 Git LFS 管理。未执行 `git lfs pull` 时，本地看到的只是 131 字节的指针文件。
- **范围边界。** 第 27 格硬编码了 2024 年虚拟机上的路径 `/root/BeijingTravelGuidebook`，并未直接读取当前目录；本目录也不包含 Azure OpenAI 微调任务脚本、训练日志或评测结果。

## 实现效果

按工作的先后顺序，四个结果：

1. [本地 Ollama 通过 LlamaIndex 以 HTTP 200 提供 phi:latest 服务](#结果-1本地-ollama-通过-llamaindex-以-http-200-提供-philatest-服务)：11434 端口上的 Ollama 0.1.30 以 HTTP 200 响应了两次 LlamaIndex 的 `/api/generate` 调用。
2. [不接知识库时，phi:latest 返回 2014 年的过时事实](#结果-2不接知识库时philatest-返回-2014-年的过时事实)：询问现任泰国总理返回 Prayut Chan-o-cha（2014 年就任），询问 Perelman 时在末尾续写了一道概率为 18.75% 的无关题目。
3. [Chroma RAG 检索出每人 CN¥2,600，第二条 RAG 查询报 NameError](#结果-3chroma-rag-检索出每人-cn2600第二条-rag-查询报-nameerror)：用 `BAAI/bge-small-en-v1.5` 与 Chroma 索引 3 份文档后，`/api/chat` 返回 HTTP 200 并给出每人 CN¥2,600，随后一条查询报 `NameError`。
4. [全部 80 行对话 JSONL 均通过解析，但 15 行验证数据与训练集前 15 行重复](#结果-4全部-80-行对话-jsonl-均通过解析但-15-行验证数据与训练集前-15-行重复)：`training.jsonl` 含 65 行唯一数据，`validation.jsonl` 含 15 行，与 `training.jsonl` 第 1 到第 15 行逐字相同。

数据来源：结果 1 到 3 来自 2024 年 3 月 30 日在 Azure Ubuntu 22.04.3 LTS（NVIDIA A100 80GB PCIe GPU）上运行的 [`phi2rag.ipynb`](phi2rag.ipynb) 保存输出（共 38 格：13 个 Markdown、25 个代码格，其中 24 格有执行计数）；结果 4 来自对 [`training.jsonl`](training.jsonl)、[`validation.jsonl`](validation.jsonl) 及两份 Git LFS PDF 指针的离线核对，由 [`tests/test_offline.py`](tests/test_offline.py) 校验并记录在 [`docs/TESTING_CN.md`](docs/TESTING_CN.md)。

### 结果 1：本地 Ollama 通过 LlamaIndex 以 HTTP 200 提供 phi:latest 服务

2024 年 3 月 30 日，`phi2rag.ipynb` 在后台启动 `ollama serve`，先通过终端命令 `ollama run phi:latest` 测试了两条提示词（第 13、15 格），随后通过 LlamaIndex 的 `Ollama(model=OLLAMA_MODEL)` 客户端调用同一个本地模型（`phi:latest`，[Ollama `phi` 模型页](https://ollama.com/library/phi)标注其为微软研究院 2.7B Phi-2 模型，体积 1.6 GB）。

| 环境项 | 2024 年 3 月 30 日实测记录（`phi2rag.ipynb`） |
|---|---|
| 操作系统与内核 | Ubuntu 22.04.3 LTS x86_64，内核 `6.2.0-1011-azure` |
| CPU 与内存 | AMD EPYC 7V13（24 核，2.910 GHz），221,439 MiB 内存 |
| GPU、驱动与 CUDA | NVIDIA A100 80GB PCIe，驱动 535.54.03，CUDA 12.2 |
| Python 与 Ollama | Python 3.10.14（`/opt/miniconda/envs/rag`），Ollama 0.1.30 |
| LlamaIndex 包版本 | `llama-index` 0.10.25、`llama-index-core` 0.10.25.post3、`llama-index-llms-ollama` 0.1.2 |
| 向量模型与存储包 | `llama-index-embeddings-huggingface` 0.2.0、`llama-index-vector-stores-chroma` 0.1.6、`chromadb` 0.4.24 |
| 机器学习与工具包 | `sentence-transformers` 2.6.1、`transformers` 4.39.2、`torch` 2.2.2、`pandas` 2.2.1 |
| 目标模型与端点 | `OLLAMA_MODEL='phi:latest'`，`http://localhost:11434` |

第 11 格的 CLI 版本输出与第 23、24 格的 LlamaIndex HTTP 日志：

```text
ollama version is 0.1.30
INFO:httpx:HTTP Request: POST http://localhost:11434/api/generate "HTTP/1.1 200 OK"
```

第 23、24、36 格中每条 `httpx` 日志都重复出现了 7 行（1 行带 `INFO:httpx:` 前缀、6 行纯文本），原因是第 21 格重复调用 `logging.getLogger().addHandler(...)` 而未清理旧 handler；每格实际只发了 1 次 HTTP 请求，而非 7 次。Azure 区域、虚拟机规格名称与端到端耗时未记录。

### 结果 2：不接知识库时，phi:latest 返回 2014 年的过时事实

第 23 和 24 格在未接入任何文档索引的情况下，直接用 `llm.complete(...)` 调用 `Ollama(model=OLLAMA_MODEL)`。第 24 格提问 `Who is the current Prime Minister of Thailand?`，保存输出如下：

```text
INFO:httpx:HTTP Request: POST http://localhost:11434/api/generate "HTTP/1.1 200 OK"
 The current Prime Minister of Thailand is Prayut Chan-o-cha. He took office on September 19, 2014, following the resignation of Yingluck Shinawatra. Prayut is a member of the Palang Pracharath Party and has been involved in Thai politics since 2011.
```

第 23 格提问 `Who is Grigori Perelman and why is he so important in mathematics?` 时，`phi:latest` 在介绍完庞加莱猜想后，自行续写了一道与提示词无关的四维流形概率题，结尾算出 `6/32 = 0.1875 or 18.75%`。notebook 未对这两条回答做自动事实核验。

### 结果 3：Chroma RAG 检索出每人 CN¥2,600，第二条 RAG 查询报 NameError

第 27 到 35 格从 `/root/BeijingTravelGuidebook` 加载文档，用 `BAAI/bge-small-en-v1.5` 生成向量并持久化到 `./chroma_db` 的集合 `poc-llamaindex-ops-thaipm2`，再创建 `query_engine = index.as_query_engine()`。第 36 格（`execution_count=75`）查询 `"How much money will it take of 4 days Beijing City Highlights Tour"`，第 37 格（`execution_count=1`）查询 `"Tell me about MuTianyu and how long it will take from beijing to MuTianyu"`：

```text
Loaded 3 docs
INFO:httpx:HTTP Request: POST http://localhost:11434/api/chat "HTTP/1.1 200 OK"
From the provided context, there is no direct mention of the total cost for a 4-day tour in Beijing. However, you mentioned that the price per person is CN¥2,600. To calculate the total cost for a group of people, you need to know how many people are going on the tour.
NameError: name 'query_engine' is not defined
```

这次保存的 RAG 运行有以下边界：

- 第 27 格读取 `/root/BeijingTravelGuidebook` 并打印 `Loaded 3 docs`，但未记录该目录下具体有哪些文件名。
- 由于工作树中保存的是 131 字节的 LFS 指针，离线检查未验证 `CN¥2,600` 是否与 [`4 days Beijing City Highlights Tour.pdf`](4%20days%20Beijing%20City%20Highlights%20Tour.pdf)（Git LFS 中为 272,989 字节）正文一致。
- 第 37 格在内核重启后直接运行（`execution_count=1`），尚未重建 `query_engine`，因此慕田峪问题没有保存下来的回答。
- [`2401.08500.pdf`](2401.08500.pdf)（arXiv [2401.08500](https://arxiv.org/abs/2401.08500)，Git LFS 中为 475,308 字节）未被 `phi2rag.ipynb` 加载，本目录也未记录它在第 4 章具体对应的节次。

### 结果 4：全部 80 行对话 JSONL 均通过解析，但 15 行验证数据与训练集前 15 行重复

[`training.jsonl`](training.jsonl) 和 [`validation.jsonl`](validation.jsonl) 的每一行都是合法 JSON，顶层仅有 `messages` 一个键，严格按 `system`、`user`、`assistant` 顺序包含 3 条消息，系统提示词统一为 `You are an AI assistant help user find answer`。

| 文件 | 行数 | 唯一行数 | 与 `training.jsonl` 重叠行数 | 文件大小（字节） |
|---|---|---|---|---|
| [`training.jsonl`](training.jsonl) | 65 | 65 | 65 | 15,177 |
| [`validation.jsonl`](validation.jsonl) | 15 | 15 | 15（第 1 到 15 行） | 3,369 |

两个文件的第 1 行原文：

```json
{"messages": [{"role": "system", "content": "You are an AI assistant help user find answer"}, {"role": "user", "content": "Whenever I start my computer,"}, {"role": "assistant", "content": "it takes a long time to boot up."}]}
```

`validation.jsonl` 的全部 15 行与 `training.jsonl` 第 1 到 15 行逐字相同（0 行独立验证样本），不符合 [Microsoft Foundry 监督微调文档](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/fine-tuning)中将验证集排除在训练集之外的要求。为忠实保留图书配套文件，本目录未改动原数据，也不包含微调脚本或训练指标。

### 耗时与费用

| 阶段 | 运行位置 | 实测耗时 | 按目录价计算的费用 |
|---|---|---|---|
| 离线测试：14 项 `unittest` 测试（第 1 步） | 本机，只用 Python 3 标准库；实测环境为 Windows 11 上的 Python 3.13.17 | 不到 1 秒：2026 年 12 月 8 日跑了 3 次，分别为 202、222 和 204 毫秒，含 Python 启动时间 | 不产生 Azure 费用 |
| 安装 Ollama、在 11434 端口启动服务并拉取 `phi:latest`（第 2 步，第 5 到 15 格），2024 年 3 月 30 日的保存运行 | Azure 虚拟机，1 块 NVIDIA A100 80GB PCIe，Ubuntu 22.04.3 LTS；未记录 VM 规格和区域 | 未记录 | 无法计价：未记录 VM 规格 |
| 安装 Python 依赖并运行 RAG notebook（第 3 步，第 17 到 37 格），2024 年 3 月 30 日的保存运行 | 同第 2 步的虚拟机 | 未记录 | 无法计价：未记录 VM 规格 |
| 第 2、3 步在 Kaggle 上的一次 notebook 运行，2024 年 3 月 7 日（papermill 记录） | Kaggle notebook，NVIDIA Tesla T4（`accelerator: nvidiaTeslaT4`） | 265 秒（4 分 25 秒） | 不产生 Azure 费用（运行在 Kaggle 上） |
| 拆出独立验证集并上传 JSONL 文件做 Azure OpenAI 微调（第 4 步） | Azure OpenAI / Microsoft Foundry；本目录没有微调任务记录 | 未记录 | 无法计价：没有记录微调任务、token 数或价格 |

数据来源：离线测试的耗时是 2026 年 12 月 8 日实测的。第 1 步的命令 `python -m unittest discover -s tests -v` 跑了 3 次，每次执行 [`tests/test_offline.py`](tests/test_offline.py) 中的 14 项测试；`unittest` 自己报告的测试耗时为 19 到 31 毫秒。第 2、3 步两行来自 [`phi2rag.ipynb`](phi2rag.ipynb) 保存的输出：第 3 格和第 6 格记录了这台 Azure 虚拟机的 GPU、CPU 和操作系统，但没有一格记录第 2、3 步的耗时、VM 规格或区域。265 秒取自同一个 notebook 元数据中 `papermill` 块的 `duration` 字段，由 2024 年 3 月 7 日那次 Kaggle 运行写入；第 19、20 和 37 格没有 papermill 记录。价格本应取自 Azure Retail Prices API（Linux，即用即付，2026 年 12 月 8 日读取），但本目录没有记录 Azure VM 规格，所以每一行都没有计价。表中不含存储、网络流量和空闲时间，也不含第 4 步在 Azure OpenAI 上的训练 token 和托管费用，本目录没有这些记录。

## 操作步骤

以下步骤用于运行离线测试、复现本地 RAG notebook，以及在上传 Azure OpenAI 微调前处理数据集。

| 顺序 | 在哪里 | 做什么 | 命令 | 大约用时 |
|---|---|---|---|---|
| 1 | 本地机器 | 克隆本章目录、拉取 Git LFS PDF 并运行离线测试 | `git clone`、`git lfs pull`、`python -m unittest discover -s tests -v` | 几秒 |
| 2 | 本地机器 | 安装 Ollama、在 11434 端口启动服务并拉取 `phi:latest` | `ollama serve`、`ollama run phi:latest "..."` | 未记录 |
| 3 | 本地机器 | 安装 Python 依赖并运行 [`phi2rag.ipynb`](phi2rag.ipynb) | `pip install -r requirements.txt` | 未记录 |
| 4 | Azure OpenAI / Foundry | 拆分独立验证集后上传 JSONL 文件 | 门户或 SDK 上传微调数据 | 未记录 |

前置条件：

- **硬件。** Ollama 支持 CPU 或 GPU 运行（第 1 格说明）；2024 年 3 月 30 日的保存运行使用配备 NVIDIA A100 80GB PCIe GPU 的 Azure Ubuntu 22.04.3 LTS 虚拟机。
- **Git LFS。** 用于把 131 字节的指针替换为完整 PDF（475,308 字节和 272,989 字节）。
- **Ollama。** 从 [ollama.com](https://ollama.com) 安装并在 `http://localhost:11434` 启动服务。保存的 notebook 运行于 Ollama 0.1.30。
- **Python 与依赖包。** 离线测试仅需 Python 3。运行 [`phi2rag.ipynb`](phi2rag.ipynb) 需要 [`requirements.txt`](requirements.txt) 中的 7 个包以及用于 Jupyter 进度条的 `ipywidgets`；2024 年 3 月 30 日运行环境为 Python 3.10.14、`llama-index` 0.10.25 与 `chromadb` 0.4.24。
- **Azure OpenAI（仅第 4 步需要）。** 若要上传 JSONL 文件启动微调，需要具备微调权限的 Azure 订阅。

### 1. 获取代码并运行离线测试

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book/Chapter4
git lfs pull --include "Code-of-Book/Chapter4/**"
cd Code-of-Book/Chapter4
python -m unittest discover -s tests -v
```

离线测试套件的预期输出：

```text
Ran 14 tests in <n>s

OK
```

### 2. 启动 Ollama 并拉取 `phi:latest`

```bash
ollama -v
ollama serve
ollama run phi:latest "Translate the following emoji sentence to a meaningful text : 💙🤓💻📱🔧🌀💡"
```

第 11 格记录的版本号输出（本地新装版本可能更新）：

```text
ollama version is 0.1.30
```

### 3. 安装依赖并运行 RAG notebook

```bash
pip install -r requirements.txt
```

运行 [`phi2rag.ipynb`](phi2rag.ipynb) 第 27 格前，把 `SimpleDirectoryReader("/root/BeijingTravelGuidebook")` 改为存放已拉取 `4 days Beijing City Highlights Tour.pdf` 的本地目录，再按顺序执行第 21 到 37 格。第 27 格与第 36 格的预期日志：

```text
Loaded 3 docs
INFO:httpx:HTTP Request: POST http://localhost:11434/api/chat "HTTP/1.1 200 OK"
```

### 4. 在 Azure OpenAI 微调前先拆分独立验证集

把 [`training.jsonl`](training.jsonl) 和 [`validation.jsonl`](validation.jsonl) 上传到 Microsoft Foundry / Azure OpenAI 微调任务前，先从训练集中移除与验证集重复的 15 行（或重新划分独立验证样本），以免验证损失无法反映未见样本表现。

### 某一步停下来时

| 看到的情况 | 怎么处理 |
|---|---|
| 第 37 格报 `NameError: name 'query_engine' is not defined` | 内核重启后，先按顺序运行第 21 到 35 格重建索引和 `query_engine`，再执行第 36 或 37 格 |
| 第 27 格提示目录 `/root/BeijingTravelGuidebook` 不存在 | 新建本地目录放入拉取后的 `4 days Beijing City Highlights Tour.pdf`，并把 `SimpleDirectoryReader(...)` 指向该目录 |
| 第 5 格安装 `neofetch` 时 `libde265-0` 报 `404 Not Found` | 先执行 `sudo apt-get update`，或直接跳过第 5、6 格（`neofetch` 只打印系统信息） |
| `2401.08500.pdf` 或 `4 days Beijing City Highlights Tour.pdf` 只有 131 字节 | 运行 `git lfs pull --include "Code-of-Book/Chapter4/**"` 拉取完整 PDF（475,308 字节和 272,989 字节） |
| 第 31 格 Chroma 报错提示集合 `poc-llamaindex-ops-thaipm2` 已存在 | 删除 `./chroma_db` 或把 `create_collection` 改为 `get_or_create_collection` |
| 请求 `http://localhost:11434` 连接被拒绝 | 在另一个终端启动 `ollama serve` 并用 `ollama -v` 确认服务可用，再执行第 23 格 |
| Azure OpenAI 微调时验证损失与训练损失完全同步下降 | 先拆出独立验证集；`validation.jsonl` 的 15 行与 `training.jsonl` 前 15 行完全重复 |
