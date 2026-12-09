# Chapter 5: Building GPT Applications — LangChain RAG with Ragas and Amazon Listing Rewriting on Azure OpenAI

[![Book](https://img.shields.io/badge/book-Chapter%205%20%C2%B7%20China%20Machine%20Press%202024-0078D4)](../README.md)
[![Azure OpenAI](https://img.shields.io/badge/Azure%20OpenAI-LangChain%20%C2%B7%20Ragas%20%C2%B7%20Chat%20Completions-0078D4)](#results)
[![Committed](https://img.shields.io/badge/committed-2024--09--01-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-14%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Moving from a single prompt to a working GPT application requires wiring external documents, retrieval, evaluation, or multi-step prompt chains around an API. This folder holds the companion notebooks and configuration files for Chapter 5 (*Building GPT applications*) of [*The Principles, Training and Applications of Large Language Models — Based on GPT*](../README.md) (China Machine Press, September 2024, 272 pages): the section 5.2.4 RAG notebook [`5.2.4-RAG-Example/doc/rag-langchain.ipynb`](5.2.4-RAG-Example/doc/rag-langchain.ipynb), its environment template [`5.2.4-RAG-Example/doc/.env.example`](5.2.4-RAG-Example/doc/.env.example), the Palace Museum source PDF [`5.2.4-RAG-Example/doc/故宫简介.pdf`](5.2.4-RAG-Example/doc/%E6%95%85%E5%AE%AB%E7%AE%80%E4%BB%8B.pdf), the section 5.3.2 Amazon listing notebook [`5.3.2-Listing-Example/listing.ipynb`](5.3.2-Listing-Example/listing.ipynb), and the shared package list [`requirements.txt`](requirements.txt). Inspecting every notebook cell, configuration file, and asset answers three questions:

1. How does the section 5.2.4 notebook wire PDF/Word document loading, LangChain retrieval, and Ragas evaluation on Azure OpenAI, and what configuration does it require?
2. How does the section 5.3.2 notebook structure Azure OpenAI chat completions to rewrite an Amazon product listing, and what inputs and source-code gaps remain?
3. Which dependencies, environment settings, and companion assets are verified offline, and which runtime pieces are missing or have become outdated since the book's publication in [September 2024](../README.md)?

The verified answers are under [Results](#results), reproduction instructions are under [Steps](#steps), and the offline check scope is documented in [`docs/TESTING.md`](docs/TESTING.md).

Four things to know before you start:

- **Versions as of September 2024.** Both notebooks were written for the [September 2024 book](../README.md) (kernel metadata Python `3.11.9` in `rag-langchain.ipynb` and Python `3.11.8` in `listing.ipynb`); they were first committed on 1 September 2024 ([`4a0fffcd`](https://github.com/david-xinyuwei/david-share/commit/4a0fffcd81b366b9e97b1a11a75b848d2bcc513a), in the earlier history kept by the tag [`audio-assets-v1`](https://github.com/david-xinyuwei/david-share/tree/audio-assets-v1)). [`requirements.txt`](requirements.txt) lists 5 unpinned packages, and `rag-langchain.ipynb` uses early LangChain import paths (`langchain.chat_models`, `langchain.document_loaders`, `langchain.vectorstores`, `langchain.embeddings`) that newer LangChain releases moved to `langchain_community` and `langchain_openai`.
- **No saved notebook outputs.** All 26 code cells across both notebooks have empty outputs and `execution_count=None`. No live Azure OpenAI answers, Ragas scores, Azure regions, or run durations are recorded in this folder.
- **Git LFS pointer for the sample PDF.** [`5.2.4-RAG-Example/doc/故宫简介.pdf`](5.2.4-RAG-Example/doc/%E6%95%85%E5%AE%AB%E7%AE%80%E4%BB%8B.pdf) (`397,166` bytes) is stored in Git LFS. Without `git lfs pull`, the local file is a 131-byte pointer.
- **Source-code gaps preserved for book fidelity.** In `5.2.4-RAG-Example/doc/rag-langchain.ipynb`, cell 6 sets `docPath = './doc/故宫简介.pdf'`, which expects the working directory to be `5.2.4-RAG-Example/` rather than `5.2.4-RAG-Example/doc/`. In `5.3.2-Listing-Example/listing.ipynb`, the `data/` directory with 6 input text files is not committed, and three helper functions print instead of returning values before downstream prompt cells interpolate them.

## Results

Three results, in the order of the work:

1. [Section 5.2.4 wires 10-cell LangChain RAG and 4 Ragas metrics on Azure OpenAI](#result-1-section-524-wires-10-cell-langchain-rag-and-4-ragas-metrics-on-azure-openai): 10 code cells (0 saved outputs), `chunk_size=500` with `chunk_overlap=50`, `FastEmbedEmbeddings` + Chroma retriever (`k=3`, `score_threshold=0.5`), 3 Palace Museum questions scored on 4 Ragas metrics, 6 keys in `.env.example` (API version `2024-02-01`), and a 131-byte Git LFS pointer for `故宫简介.pdf` (`397,166` bytes).
2. [Section 5.3.2 structures 6 Azure OpenAI prompts across 16 cells, with missing data and return statements](#result-2-section-532-structures-6-azure-openai-prompts-across-16-cells-with-missing-data-and-return-statements): 16 code cells (0 saved outputs), Azure OpenAI API version `2024-02-15-preview` (`temperature=0.7`, `max_tokens=2048`, `top_p=0.95`), 6 prompt functions reading 6 uncommitted `data/*.txt` files and 3 `azure.env` keys, targeting an `80`–`120`-character title and `600`–`700`-character bullet points.
3. [All 26 notebook cells parse cleanly offline, while 5 runtime packages and saved outputs are absent](#result-3-all-26-notebook-cells-parse-cleanly-offline-while-5-runtime-packages-and-saved-outputs-are-absent): all 26 code cells pass `ast.parse`, `requirements.txt` lists 5 packages (omitting 5 runtime libraries used by `rag-langchain.ipynb`), and 14 offline tests pass without Azure or network access.

Where they come from: all three results come from direct static and AST inspection of [`5.2.4-RAG-Example/doc/rag-langchain.ipynb`](5.2.4-RAG-Example/doc/rag-langchain.ipynb), [`5.2.4-RAG-Example/doc/.env.example`](5.2.4-RAG-Example/doc/.env.example), [`5.2.4-RAG-Example/doc/故宫简介.pdf`](5.2.4-RAG-Example/doc/%E6%95%85%E5%AE%AB%E7%AE%80%E4%BB%8B.pdf), [`5.3.2-Listing-Example/listing.ipynb`](5.3.2-Listing-Example/listing.ipynb), and [`requirements.txt`](requirements.txt) (first committed on 3 May 2026, [`a651fbb9`](https://github.com/david-xinyuwei/david-share/commit/a651fbb931744929548fdb3a8b844cb0303a7ed3)), verified offline by [`tests/test_offline.py`](tests/test_offline.py) and documented in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: Section 5.2.4 wires 10-cell LangChain RAG and 4 Ragas metrics on Azure OpenAI

[`5.2.4-RAG-Example/doc/rag-langchain.ipynb`](5.2.4-RAG-Example/doc/rag-langchain.ipynb) implements a 10-cell pipeline covering document loading (`readPDF`, `readMSWord`, `getDocumentExtension`, `getEmbeddingEntireDoc`), text splitting, Chroma vector indexing, LCEL question answering, and Ragas evaluation.

| Pipeline stage or setting | Value recorded in `5.2.4-RAG-Example/doc/` |
|---|---|
| Notebook structure and Python metadata | `nbformat` 4, 10 code cells, 0 markdown cells, 0 saved outputs, Python `3.11.9` |
| Document loaders (cells 2–5) | `PyPDFLoader` for `.pdf`; `UnstructuredWordDocumentLoader` with custom `one_page_size = 300` words per page for `.doc`/`.docx` |
| Sample input path (cell 6) | `docPath = './doc/故宫简介.pdf'` (Git LFS file, `397,166` bytes; 131-byte pointer before pull) |
| Text splitter (cell 6) | `CharacterTextSplitter(chunk_size=500, chunk_overlap=50)` |
| Vector store and embeddings (cell 7) | In-memory `Chroma.from_documents(..., embedding=FastEmbedEmbeddings())`; the `AzureOpenAIEmbeddings` line with `persist_directory="./chroma_db"` is commented out |
| Retriever (cell 7) | `search_type="similarity_score_threshold"`, `k=3`, `score_threshold=0.5` |
| Chat model and prompt (cell 8) | `AzureChatOpenAI` with a concise QA prompt capped at two sentences (`StrOutputParser`) |
| Evaluation dataset (cell 9) | 3 Chinese questions on the Palace Museum and 3 `ground_truths` rows packed into a 4-column `datasets.Dataset` (`question`, `answer`, `contexts`, `ground_truths`) |
| Ragas evaluation (cell 10) | 4 metrics: `context_precision`, `context_recall`, `faithfulness`, `answer_relevancy`, using `azure_embeddings` and `llm`, displayed via `result.to_pandas().head()` |
| Environment template (`.env.example`) | 6 keys: `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_API_VERSION="2024-02-01"`, `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_DEPLOYMENT="gpt4-turbo"`, `AZURE_EMBEDDING_DEPLOYMENT="text-embedding-3-small"`, `AZURE_EMBEDDING_MODEL="text-embedding-3-small"` |

Verbatim environment template from [`5.2.4-RAG-Example/doc/.env.example`](5.2.4-RAG-Example/doc/.env.example):

```text
AZURE_OPENAI_API_KEY = "xxx"
AZURE_OPENAI_API_VERSION = "2024-02-01"
AZURE_OPENAI_ENDPOINT = "https://<your-resource>.openai.azure.com/"
AZURE_OPENAI_DEPLOYMENT ="gpt4-turbo"
AZURE_EMBEDDING_DEPLOYMENT="text-embedding-3-small"
AZURE_EMBEDDING_MODEL="text-embedding-3-small"
```

Limits of the section 5.2.4 companion files:

- Because `rag-langchain.ipynb` keeps no saved outputs, chunk counts, generated answers, retrieved contexts, and all 4 Ragas scores are not recorded in the repository.
- Cell 7 uses `FastEmbedEmbeddings()` to index the PDF while passing `azure_embeddings` to Ragas `evaluate(...)`; switching the vector index to `AzureOpenAIEmbeddings` requires uncommenting the `persist_directory="./chroma_db"` line.
- Cell 6 sets `docPath = './doc/故宫简介.pdf'` even though the notebook sits in `5.2.4-RAG-Example/doc/`. Running with the working directory inside `doc/` fails unless `docPath` is changed to `./故宫简介.pdf` or the notebook is launched from `5.2.4-RAG-Example/`.

### Result 2: Section 5.3.2 structures 6 Azure OpenAI prompts across 16 cells, with missing data and return statements

[`5.3.2-Listing-Example/listing.ipynb`](5.3.2-Listing-Example/listing.ipynb) uses `openai.AzureOpenAI` with `api_version="2024-02-15-preview"` and reads 3 variables from `azure.env` (`OPENAI_API_BASE`, `OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT`). Every call goes through `generate_response(prompt)` with `temperature=0.7`, `max_tokens=2048`, `top_p=0.95`, `frequency_penalty=0`, `presence_penalty=0`, and a shared `system_prompt` listing 5 Amazon title rules (noting Amazon's 200-character ceiling) and 5 bullet-point rules.

| Function (cells) | Input files passed to `load_file(...)` | Output constraints in prompt | Source-code state |
|---|---|---|---|
| `customer_feedback_keywords()` (5–6) | `data/customer_feedback.txt` | top 20 keywords, one per line, unnumbered | Prints only (no `return`); cell 6 assigns its result (`None`) to `customer_feedback_keywords` |
| `product_highlight()` (7–8) | `data/key_words.txt` | top 20 keywords in Chinese, one per line | Prints prompt and response |
| `keywords_from_search()` (9–10) | `data/search_words.txt`, `data/prohibited_words.txt` | top 20 search keywords + synonyms, excluding prohibited words | Prints only (no `return`); cell 10 assigns its result (`None`) to `keywords_from_search` |
| `generate_title()` (11–12) | `data/title.txt`, `data/key_words.txt` | preserve first half, `80`–`120` characters, generate 5 candidates and return best 1 without double quotes | Interpolates `keywords_from_search` and `customer_feedback_keywords` (both `None` after cells 6 and 10) |
| `customer_feedback_summary()` (13–14) | `data/customer_feedback.txt` | advantages and highlights in Chinese, one per line | Prints only (no `return`); cell 14 discards the return value |
| `generate_bulletin_points()` (15–16) | `data/title.txt`, `data/bullet_points.txt`, `data/prohibited_words.txt`, `data/key_words.txt` | `600`–`700` total characters, keep original count, no full-width characters, 6 lines | Interpolates the function object `{customer_feedback_summary}` and `None` for `{keywords_from_search}` |

Limits of the section 5.3.2 companion files:

- `5.3.2-Listing-Example/` contains only `listing.ipynb` (`nbformat` 4, 16 code cells, Python `3.11.8` metadata, 0 saved outputs). Neither the `data/` directory (6 `.txt` files) nor an `azure.env` template is present in the repository.
- Running cells 5 through 16 unmodified raises `FileNotFoundError` unless you supply the 6 files under `5.3.2-Listing-Example/data/`, and sends `None` or `<function customer_feedback_summary at ...>` into cells 11 and 15 unless cells 5, 9, and 13 return their response strings.

### Result 3: All 26 notebook cells parse cleanly offline, while 5 runtime packages and saved outputs are absent

Offline inspection covers every file in `Code-of-Book/Chapter5` without calling Azure OpenAI or downloading packages.

| Asset | Checked offline | Observed state | Runtime gap or caveat |
|---|---|---|---|
| [`5.2.4-RAG-Example/doc/rag-langchain.ipynb`](5.2.4-RAG-Example/doc/rag-langchain.ipynb) | `nbformat` 4, `ast.parse` on 10 cells, pure helper `getDocumentExtension` | 10/10 cells parse; 0 saved outputs | Early LangChain import paths; needs working dir `5.2.4-RAG-Example/` or updated `docPath` |
| [`5.2.4-RAG-Example/doc/.env.example`](5.2.4-RAG-Example/doc/.env.example) | Key/value parser | 6 placeholder keys (`2024-02-01`, `gpt4-turbo`, `text-embedding-3-small`) | Must be copied to `.env` with real Azure OpenAI values |
| [`5.2.4-RAG-Example/doc/故宫简介.pdf`](5.2.4-RAG-Example/doc/%E6%95%85%E5%AE%AB%E7%AE%80%E4%BB%8B.pdf) | LFS pointer or `%PDF-` size check | 131-byte LFS pointer targeting `397,166` bytes (OID `sha256:07171936...`) | Requires `git lfs pull` before running cell 6 |
| [`5.3.2-Listing-Example/listing.ipynb`](5.3.2-Listing-Example/listing.ipynb) | `nbformat` 4, `ast.parse` on 16 cells, pure helper `load_file`, AST check on `data/*.txt` and missing `return` | 16/16 cells parse; 0 saved outputs | Missing `azure.env`, missing `data/` (6 files), missing `return` in 3 functions |
| [`requirements.txt`](requirements.txt) | Package list check | 5 unpinned packages: `datasets`, `langchain`, `openai`, `python-dotenv`, `ragas` | Omits 5 runtime packages used by `rag-langchain.ipynb`: `pypdf`, `unstructured`, `chromadb`, `fastembed`, `pandas` |

All 14 offline tests in [`tests/test_offline.py`](tests/test_offline.py) pass using only the Python standard library; see [`docs/TESTING.md`](docs/TESTING.md) for the full test breakdown.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests: the 14 `unittest` tests (step 1) | local machine, Python 3 standard library only; measured with Python 3.13.17 on Windows 11 | under 1 second: 200, 155 and 172 milliseconds in 3 runs on 8 December 2026, Python start-up included | no Azure charge |
| Install the notebook packages with `pip install -r requirements.txt` (step 2) | local machine | not recorded | no Azure charge |
| Run the section 5.2.4 RAG notebook: index `故宫简介.pdf`, answer 3 questions, compute 4 Ragas metrics (step 3, cells 1–10) | local machine + Azure OpenAI, with the chat and embedding deployments named in `.env.example` (`gpt4-turbo`, `text-embedding-3-small`); Azure region not recorded | not recorded | not priced: no run, token count or token price is recorded |
| Run the section 5.3.2 listing notebook: 6 prompt functions (step 4, cells 1–16) | local machine + the Azure OpenAI chat deployment set in `azure.env`; Azure region not recorded | not recorded | not priced: no run, token count or token price is recorded |

Where these come from: the offline-test times were measured on 8 December 2026 by running the step 1 command `python -m unittest discover -s tests -v` 3 times on the 14 tests of [`tests/test_offline.py`](tests/test_offline.py); `unittest` itself reported 21 to 49 milliseconds for the tests. The `git clone` and `git lfs pull` of step 1 were not timed. Steps 2 to 4 have no recorded time: [`rag-langchain.ipynb`](5.2.4-RAG-Example/doc/rag-langchain.ipynb) and [`listing.ipynb`](5.3.2-Listing-Example/listing.ipynb) keep no saved outputs and this folder holds no run log, so no duration, token count, Azure region or price is recorded. VM prices would come from the Azure Retail Prices API (Linux pay-as-you-go, read 8 December 2026), but no step runs on an Azure VM, so none is used. The table does not include storage, network traffic, package downloads, idle time, or the Azure OpenAI chat and embedding tokens of steps 3 and 4.

## Steps

These steps pull the chapter files, run the 14 offline tests, and prepare both notebooks to run against your Azure OpenAI deployments.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | local machine | clone this chapter, pull Git LFS PDF, run offline tests | `git clone`, `git lfs pull`, `python -m unittest discover -s tests -v` | seconds |
| 2 | local machine | install Python packages for the notebooks | `pip install -r requirements.txt` | not recorded |
| 3 | local machine + Azure OpenAI | create `.env` from `.env.example` and run [`rag-langchain.ipynb`](5.2.4-RAG-Example/doc/rag-langchain.ipynb) | copy `.env.example` to `.env`, run cells 1–10 in Jupyter | not recorded |
| 4 | local machine + Azure OpenAI | create `azure.env` and `data/*.txt`, then run [`listing.ipynb`](5.3.2-Listing-Example/listing.ipynb) | create `azure.env` and 6 `data/*.txt` files, run cells 1–16 in Jupyter | not recorded |

Prerequisites:

- **Python.** Offline tests require only Python 3 (standard library). Both notebooks record Python `3.11.8` / `3.11.9` in kernel metadata.
- **Git LFS.** Required to replace the 131-byte pointer at `5.2.4-RAG-Example/doc/故宫简介.pdf` with the `397,166`-byte PDF.
- **Azure OpenAI deployments (steps 3 and 4 only).** An Azure OpenAI resource with a chat completion deployment (example in `.env.example`: `gpt4-turbo`) and, for section 5.2.4 Ragas evaluation, an embedding deployment (`text-embedding-3-small`).
- **Additional Python libraries (step 3 only).** On top of the 5 packages in [`requirements.txt`](requirements.txt), `rag-langchain.ipynb` imports or invokes `pypdf`, `unstructured`, `chromadb`, `fastembed`, and `pandas`, and expects early LangChain import paths (or updated imports from `langchain_community` and `langchain_openai`).
- **Listing input files (step 4 only).** Six UTF-8 text files placed under `5.3.2-Listing-Example/data/`: `customer_feedback.txt`, `key_words.txt`, `search_words.txt`, `prohibited_words.txt`, `title.txt`, and `bullet_points.txt`.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book/Chapter5
git lfs pull --include "Code-of-Book/Chapter5/**"
cd Code-of-Book/Chapter5
python -m unittest discover -s tests -v
```

Expected output of the offline tests:

```text
Ran 14 tests in <n>s

OK
```

### 2. Install Python packages

```bash
pip install -r requirements.txt
```

Because `requirements.txt` contains only 5 unpinned names (`datasets`, `langchain`, `openai`, `python-dotenv`, `ragas`), install the additional libraries needed by `rag-langchain.ipynb` (`pypdf`, `unstructured`, `chromadb`, `fastembed`, `pandas`) in your notebook environment before executing step 3. On current LangChain versions, update the cell 1 imports from `langchain.*` to `langchain_community` and `langchain_openai`.

### 3. Configure and run the section 5.2.4 RAG notebook

In `5.2.4-RAG-Example/doc/`, copy [`.env.example`](5.2.4-RAG-Example/doc/.env.example) to `.env` and fill in your Azure OpenAI endpoint, key, API version, chat deployment, and embedding deployment. Launch Jupyter from `5.2.4-RAG-Example/` with `.env` reachable by `find_dotenv()` (or run from `5.2.4-RAG-Example/doc/` after changing cell 6 `docPath = './doc/故宫简介.pdf'` to `docPath = './故宫简介.pdf'`).

Expected prints from cells 6 and 9 once all dependencies and credentials are configured (exact values depend on the live run, as no saved outputs are stored):

```text
Number of chunks: <n>
result: {'question': [...], 'answer': [...], 'contexts': [...], 'ground_truths': [...]}
```

Cell 10 displays the 4-metric Ragas DataFrame (`context_precision`, `context_recall`, `faithfulness`, `answer_relevancy`) via `df.head()`.

### 4. Configure and run the section 5.3.2 listing notebook

In `5.3.2-Listing-Example/`, create `azure.env` with three settings:

```text
OPENAI_API_BASE=https://<your-resource>.openai.azure.com/
OPENAI_API_KEY=<your-api-key>
AZURE_OPENAI_DEPLOYMENT=<your-chat-deployment>
```

Create `5.3.2-Listing-Example/data/` with the 6 UTF-8 input files listed in Result 2. Before running cells 11 through 16, add `return` statements to `customer_feedback_keywords()`, `keywords_from_search()`, and `customer_feedback_summary()` (and assign `customer_feedback_summary = customer_feedback_summary()` in cell 14, or use distinct variable names so the functions are not overwritten) so downstream prompts receive generated text instead of `None` or a function object.

### If a step stops

| You see | Do |
|---|---|
| `Error readPDF(): ...` in cell 2, followed by `TypeError` in cell 6 | confirm `5.2.4-RAG-Example/doc/故宫简介.pdf` is `397,166` bytes (not the 131-byte LFS pointer), install `pypdf`, and run from `5.2.4-RAG-Example/` or set `docPath = './故宫简介.pdf'` |
| `Error readMSWord_old(): ...` in cell 3 | install `unstructured` and check the `.doc`/`.docx` file path passed to `getEmbeddingEntireDoc` |
| `Error getDocumentExtension(): ...` or `Error getEmbeddingEntireDoc(): ...` in cells 4–5 | pass a valid file path string ending in `.pdf`, `.doc`, or `.docx` |
| `ModuleNotFoundError` or `ImportError` on `langchain.chat_models`, `langchain.document_loaders`, `langchain.vectorstores`, or `langchain.embeddings` | update cell 1 imports to `langchain_community` and `langchain_openai`, or install the 2024 LangChain release family; also install `chromadb`, `fastembed`, and `pandas` |
| `故宫简介.pdf` is 131 bytes | run `git lfs pull --include "Code-of-Book/Chapter5/**"` to download the `397,166`-byte PDF |
| `FileNotFoundError` on `data/customer_feedback.txt` (or another `data/*.txt` file) in `listing.ipynb` | create `5.3.2-Listing-Example/data/` and supply the 6 text files (`customer_feedback.txt`, `key_words.txt`, `search_words.txt`, `prohibited_words.txt`, `title.txt`, `bullet_points.txt`) |
| `generate_title()` or `generate_bulletin_points()` sends `None` or `<function customer_feedback_summary at ...>` in the prompt | add `return` statements to cells 5, 9, and 13 and store the returned strings in distinct variables before running cells 11 and 15 |
| Azure OpenAI authentication or deployment error (`401` / `404`) | verify real values in `.env` (6 keys for section 5.2.4) or `azure.env` (3 keys for section 5.3.2) and check that the API version (`2024-02-01` or `2024-02-15-preview`) is supported by your deployment |
