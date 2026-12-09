# Chapter 4: Local RAG with Ollama, LlamaIndex and Chroma, and Chat Fine-Tuning Data

[![Book](https://img.shields.io/badge/book-Chapter%204%20%C2%B7%20China%20Machine%20Press%202024-0078D4)](../README.md)
[![RAG stack](https://img.shields.io/badge/RAG-Ollama%20%C2%B7%20LlamaIndex%20%C2%B7%20Chroma-0078D4)](#results)
[![Recorded](https://img.shields.io/badge/recorded-2024--03--30-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-14%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

A small language model running on one machine carries only the facts frozen in its weights, while supervised fine-tuning needs chat datasets formatted to the serving platform's schema. This folder holds the companion files for Chapter 4 (*Optimizing and orchestrating GPT*) of [*The Principles, Training and Applications of Large Language Models — Based on GPT*](../README.md) (China Machine Press, September 2024, 272 pages): the local retrieval-augmented generation (RAG) notebook [`phi2rag.ipynb`](phi2rag.ipynb), Python dependencies [`requirements.txt`](requirements.txt), chat fine-tuning files [`training.jsonl`](training.jsonl) and [`validation.jsonl`](validation.jsonl), and two source PDFs ([`2401.08500.pdf`](2401.08500.pdf) and [`4 days Beijing City Highlights Tour.pdf`](4%20days%20Beijing%20City%20Highlights%20Tour.pdf)). The saved notebook outputs and data files answer four questions:

1. Does a small model served locally by Ollama answer LlamaIndex requests on one machine?
2. What does `phi:latest` answer without an external knowledge base?
3. Does RAG with `BAAI/bge-small-en-v1.5` and Chroma answer from the Beijing tour document, and where does the saved notebook stop?
4. Do `training.jsonl` and `validation.jsonl` match the Azure OpenAI chat fine-tuning format, and are the validation rows held out from training?

The verified answers are under [Results](#results), reproduction instructions are under [Steps](#steps), and the offline verification scope is documented in [`docs/TESTING.md`](docs/TESTING.md).

Four things to know before you start:

- **Versions as of 30 March 2024.** The saved outputs in [`phi2rag.ipynb`](phi2rag.ipynb) were recorded on 30 March 2024 with Python 3.10.14, Ollama 0.1.30, `llama-index` 0.10.25 and `chromadb` 0.4.24. [`requirements.txt`](requirements.txt) lists 7 packages without version pins, and LlamaIndex and Chroma APIs have changed since March 2024.
- **Notebook attribution and metadata.** [`phi2rag.ipynb`](phi2rag.ipynb) is adapted from a Kaggle notebook by [Korkrid Kyle Akepanidtaworn](https://github.com/korkridake), credited in cell 1. The notebook metadata still retains a 7 March 2024 Kaggle Tesla T4 papermill record (265 seconds), whereas the saved cell outputs come from the 30 March 2024 Azure NVIDIA A100 80GB PCIe run.
- **Git LFS pointers for PDFs.** Both [`2401.08500.pdf`](2401.08500.pdf) (arXiv [2401.08500](https://arxiv.org/abs/2401.08500), 475,308 bytes) and [`4 days Beijing City Highlights Tour.pdf`](4%20days%20Beijing%20City%20Highlights%20Tour.pdf) (272,989 bytes) are stored in Git LFS. Without `git lfs pull`, each local file is a 131-byte pointer.
- **Scope limits.** Cell 27 hardcodes `/root/BeijingTravelGuidebook` from the 2024 virtual machine rather than this folder, and this folder contains no Azure OpenAI fine-tuning script, job log or evaluation output.

## Results

Four results, in the order of the work:

1. [Local Ollama serves phi:latest through LlamaIndex over HTTP 200](#result-1-local-ollama-serves-philatest-through-llamaindex-over-http-200): Ollama 0.1.30 on port 11434 answered two LlamaIndex `/api/generate` calls with HTTP 200.
2. [Without a knowledge base, phi:latest returns an outdated 2014 fact](#result-2-without-a-knowledge-base-philatest-returns-an-outdated-2014-fact): asking for the current Prime Minister of Thailand returned Prayut Chan-o-cha (office since 2014), and the Perelman prompt drifted into an unrequested 18.75% probability problem.
3. [Chroma RAG retrieves CN¥2,600 per person, while the second RAG query hits NameError](#result-3-chroma-rag-retrieves-cn2600-per-person-while-the-second-rag-query-hits-nameerror): indexing 3 docs with `BAAI/bge-small-en-v1.5` and Chroma returned CN¥2,600 per person over `/api/chat` HTTP 200, then the follow-up query raised `NameError`.
4. [All 80 chat JSONL rows parse cleanly, but all 15 validation rows duplicate training rows](#result-4-all-80-chat-jsonl-rows-parse-cleanly-but-all-15-validation-rows-duplicate-training-rows): `training.jsonl` holds 65 unique rows and `validation.jsonl` holds 15 rows identical to rows 1 to 15 of `training.jsonl`.

Where they come from: results 1 to 3 come from the saved outputs of [`phi2rag.ipynb`](phi2rag.ipynb) (38 cells: 13 markdown and 25 code, 24 executed), recorded on 30 March 2024 on an Azure Ubuntu 22.04.3 LTS virtual machine with an NVIDIA A100 80GB PCIe GPU; result 4 comes from direct offline inspection of [`training.jsonl`](training.jsonl), [`validation.jsonl`](validation.jsonl) and the two Git LFS PDF records, checked by [`tests/test_offline.py`](tests/test_offline.py) and documented in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: Local Ollama serves phi:latest through LlamaIndex over HTTP 200

On 30 March 2024, `phi2rag.ipynb` started `ollama serve` in the background, checked the CLI with `ollama run phi:latest` on two prompts (cells 13 and 15), and then called the same local model (`phi:latest`, listed on the [Ollama `phi` library page](https://ollama.com/library/phi) as Microsoft Research's 2.7B Phi-2 model, 1.6 GB) through LlamaIndex's `Ollama(model=OLLAMA_MODEL)` client.

| Environment item | Recorded value on 30 March 2024 (`phi2rag.ipynb`) |
|---|---|
| Operating system and kernel | Ubuntu 22.04.3 LTS x86_64, kernel `6.2.0-1011-azure` |
| CPU and memory | AMD EPYC 7V13 (24 cores, 2.910 GHz), 221,439 MiB RAM |
| GPU, driver and CUDA | NVIDIA A100 80GB PCIe, driver 535.54.03, CUDA 12.2 |
| Python and Ollama | Python 3.10.14 (`/opt/miniconda/envs/rag`), Ollama 0.1.30 |
| LlamaIndex packages | `llama-index` 0.10.25, `llama-index-core` 0.10.25.post3, `llama-index-llms-ollama` 0.1.2 |
| Embedding and vector packages | `llama-index-embeddings-huggingface` 0.2.0, `llama-index-vector-stores-chroma` 0.1.6, `chromadb` 0.4.24 |
| ML and utility packages | `sentence-transformers` 2.6.1, `transformers` 4.39.2, `torch` 2.2.2, `pandas` 2.2.1 |
| Target model and endpoint | `OLLAMA_MODEL='phi:latest'`, `http://localhost:11434` |

Saved CLI version check (cell 11) and LlamaIndex HTTP response log (cells 23 and 24):

```text
ollama version is 0.1.30
INFO:httpx:HTTP Request: POST http://localhost:11434/api/generate "HTTP/1.1 200 OK"
```

In cells 23, 24 and 36, each `httpx` log line appears 7 times (1 `INFO:httpx:...` line and 6 plain lines) because cell 21 calls `logging.getLogger().addHandler(...)` repeatedly without clearing earlier handlers; each cell sent one HTTP request, not seven. The Azure region, VM SKU name and wall-clock run duration were not recorded.

### Result 2: Without a knowledge base, phi:latest returns an outdated 2014 fact

Cells 23 and 24 query `Ollama(model=OLLAMA_MODEL)` directly with `llm.complete(...)` before any document index is attached. On cell 24 (`Who is the current Prime Minister of Thailand?`), the saved output is:

```text
INFO:httpx:HTTP Request: POST http://localhost:11434/api/generate "HTTP/1.1 200 OK"
 The current Prime Minister of Thailand is Prayut Chan-o-cha. He took office on September 19, 2014, following the resignation of Yingluck Shinawatra. Prayut is a member of the Palang Pracharath Party and has been involved in Thai politics since 2011.
```

On cell 23 (`Who is Grigori Perelman and why is he so important in mathematics?`), `phi:latest` summarized the Poincaré conjecture and then appended an unrequested four-dimensional manifold probability question ending with `6/32 = 0.1875 or 18.75%`. The notebook includes no automated fact check on either answer.

### Result 3: Chroma RAG retrieves CN¥2,600 per person, while the second RAG query hits NameError

Cells 27 to 35 load documents from `/root/BeijingTravelGuidebook`, embed them with `BAAI/bge-small-en-v1.5`, persist vectors in `./chroma_db` under collection `poc-llamaindex-ops-thaipm2`, and build `query_engine = index.as_query_engine()`. Cell 36 (`execution_count=75`) queries `"How much money will it take of 4 days Beijing City Highlights Tour"`, and cell 37 (`execution_count=1`) queries `"Tell me about MuTianyu and how long it will take from beijing to MuTianyu"`:

```text
Loaded 3 docs
INFO:httpx:HTTP Request: POST http://localhost:11434/api/chat "HTTP/1.1 200 OK"
From the provided context, there is no direct mention of the total cost for a 4-day tour in Beijing. However, you mentioned that the price per person is CN¥2,600. To calculate the total cost for a group of people, you need to know how many people are going on the tour.
NameError: name 'query_engine' is not defined
```

Limits of the saved RAG run:

- Cell 27 reads `/root/BeijingTravelGuidebook` and reports `Loaded 3 docs`, without recording which filenames were inside that directory.
- Whether `CN¥2,600` matches the text inside [`4 days Beijing City Highlights Tour.pdf`](4%20days%20Beijing%20City%20Highlights%20Tour.pdf) (272,989 bytes in Git LFS) was not checked offline because the worktree holds the 131-byte LFS pointer.
- Cell 37 ran after a kernel restart (`execution_count=1`) before recreating `query_engine`, so the MuTianyu question has no saved answer.
- [`2401.08500.pdf`](2401.08500.pdf) (arXiv [2401.08500](https://arxiv.org/abs/2401.08500), 475,308 bytes in Git LFS) is not loaded by `phi2rag.ipynb`, and which chapter section uses it is not recorded in this folder.

### Result 4: All 80 chat JSONL rows parse cleanly, but all 15 validation rows duplicate training rows

Every row in [`training.jsonl`](training.jsonl) and [`validation.jsonl`](validation.jsonl) is valid JSON with the single top-level key `messages`, three entries in exact `system`, `user`, `assistant` order, and the shared system prompt `You are an AI assistant help user find answer`.

| File | Rows | Unique rows | Overlap with `training.jsonl` | File size (bytes) |
|---|---|---|---|---|
| [`training.jsonl`](training.jsonl) | 65 | 65 | 65 | 15,177 |
| [`validation.jsonl`](validation.jsonl) | 15 | 15 | 15 (rows 1 to 15) | 3,369 |

Row 1 of both files verbatim:

```json
{"messages": [{"role": "system", "content": "You are an AI assistant help user find answer"}, {"role": "user", "content": "Whenever I start my computer,"}, {"role": "assistant", "content": "it takes a long time to boot up."}]}
```

All 15 rows in `validation.jsonl` are exact copies of rows 1 to 15 of `training.jsonl` (0 held-out rows), contrary to the [Microsoft Foundry supervised fine-tuning guide](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/fine-tuning) recommendation to keep validation examples out of the training set. This folder stores the files unchanged for book fidelity and contains no fine-tuning job script or training metrics.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests: the 14 `unittest` tests (step 1) | your machine, Python 3 standard library only; measured with Python 3.13.17 on Windows 11 | under 1 second: 202, 222 and 204 milliseconds in 3 runs on 8 December 2026, Python start-up included | no Azure charge |
| Install Ollama, start the server on port 11434 and pull `phi:latest` (step 2, cells 5 to 15), saved run of 30 March 2024 | Azure VM with 1 × NVIDIA A100 80GB PCIe, Ubuntu 22.04.3 LTS; VM size and region not recorded | not recorded | no price: VM size not recorded |
| Install the Python packages and run the RAG notebook (step 3, cells 17 to 37), saved run of 30 March 2024 | same VM as step 2 | not recorded | no price: VM size not recorded |
| Steps 2 and 3 in one notebook run on Kaggle on 7 March 2024 (papermill record) | Kaggle notebook with an NVIDIA Tesla T4 (`accelerator: nvidiaTeslaT4`) | 265 seconds (4 minutes 25 seconds) | no Azure charge (ran on Kaggle) |
| Split out held-out validation rows and upload the JSONL files for Azure OpenAI fine-tuning (step 4) | Azure OpenAI / Microsoft Foundry; this folder records no fine-tuning job | not recorded | not priced: no fine-tuning job, token count or price is recorded |

Where these come from: the offline-test times were measured on 8 December 2026 by running the step 1 command `python -m unittest discover -s tests -v` 3 times on the 14 tests of [`tests/test_offline.py`](tests/test_offline.py); `unittest` itself reported 19 to 31 milliseconds for the tests. The rows of steps 2 and 3 come from the saved outputs of [`phi2rag.ipynb`](phi2rag.ipynb): cells 3 and 6 record the GPU, CPU and operating system of the Azure VM, but no cell records how long step 2 or step 3 took, the VM size or the region. The 265 seconds are the `duration` field of the `papermill` block in the metadata of the same notebook, written by the Kaggle run on 7 March 2024; cells 19, 20 and 37 have no papermill record. Prices would come from the Azure Retail Prices API (Linux pay-as-you-go, read 8 December 2026), but this folder records no Azure VM size, so no row is priced. The table does not include storage, network traffic or idle time, nor the Azure OpenAI training tokens and hosting of step 4, which this folder does not record.

## Steps

These steps run the offline tests, reproduce the local RAG notebook, and prepare the fine-tuning dataset for Azure OpenAI.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | local machine | clone this chapter, pull Git LFS PDFs, run offline tests | `git clone`, `git lfs pull`, `python -m unittest discover -s tests -v` | seconds |
| 2 | local machine | install Ollama, start the server on port 11434, pull `phi:latest` | `ollama serve`, `ollama run phi:latest "..."` | not recorded |
| 3 | local machine | install Python dependencies and run [`phi2rag.ipynb`](phi2rag.ipynb) | `pip install -r requirements.txt` | not recorded |
| 4 | Azure OpenAI / Foundry | split held-out validation rows and upload JSONL files | portal or SDK fine-tuning upload | not recorded |

Prerequisites:

- **Hardware.** Ollama supports CPU or GPU execution (cell 1); the 30 March 2024 saved run used an Azure Ubuntu 22.04.3 LTS VM with an NVIDIA A100 80GB PCIe GPU.
- **Git LFS.** Required to replace the 131-byte pointers with the full PDFs (`475,308` bytes and `272,989` bytes).
- **Ollama.** Install from [ollama.com](https://ollama.com) and run the server on `http://localhost:11434`. The saved notebook ran Ollama 0.1.30.
- **Python and packages.** Offline tests need only Python 3. Running [`phi2rag.ipynb`](phi2rag.ipynb) needs the 7 packages in [`requirements.txt`](requirements.txt) plus `ipywidgets` for Jupyter progress bars; the 30 March 2024 run used Python 3.10.14 with `llama-index` 0.10.25 and `chromadb` 0.4.24.
- **Azure OpenAI (step 4 only).** An Azure subscription with fine-tuning access if you upload the JSONL files.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book/Chapter4
git lfs pull --include "Code-of-Book/Chapter4/**"
cd Code-of-Book/Chapter4
python -m unittest discover -s tests -v
```

Expected output of the offline test suite:

```text
Ran 14 tests in <n>s

OK
```

### 2. Start Ollama and pull `phi:latest`

```bash
ollama -v
ollama serve
ollama run phi:latest "Translate the following emoji sentence to a meaningful text : 💙🤓💻📱🔧🌀💡"
```

Expected version line from cell 11 (your installed version may be newer):

```text
ollama version is 0.1.30
```

### 3. Install packages and run the RAG notebook

```bash
pip install -r requirements.txt
```

Before running cell 27 in [`phi2rag.ipynb`](phi2rag.ipynb), change `SimpleDirectoryReader("/root/BeijingTravelGuidebook")` to a local folder containing the pulled `4 days Beijing City Highlights Tour.pdf`, then run cells 21 through 37 in order. Expected log lines from cells 27 and 36:

```text
Loaded 3 docs
INFO:httpx:HTTP Request: POST http://localhost:11434/api/chat "HTTP/1.1 200 OK"
```

### 4. Split a held-out validation set before Azure OpenAI fine-tuning

Before uploading [`training.jsonl`](training.jsonl) and [`validation.jsonl`](validation.jsonl) to a Microsoft Foundry / Azure OpenAI fine-tuning job, remove the 15 duplicated validation rows from the training set (or build a new held-out validation split) so validation loss measures unseen examples.

### If a step stops

| You see | Do |
|---|---|
| `NameError: name 'query_engine' is not defined` (cell 37) | run cells 21 through 35 in order after a kernel restart before executing cell 36 or cell 37 |
| Directory `/root/BeijingTravelGuidebook` does not exist (cell 27) | create a local folder containing the pulled `4 days Beijing City Highlights Tour.pdf` and point `SimpleDirectoryReader(...)` to it |
| `404 Not Found` on `libde265-0` while installing `neofetch` (cell 5) | run `sudo apt-get update` first, or skip cell 5 and cell 6 (`neofetch` only prints system info) |
| `2401.08500.pdf` or `4 days Beijing City Highlights Tour.pdf` is 131 bytes | run `git lfs pull --include "Code-of-Book/Chapter4/**"` to fetch the real PDFs (475,308 and 272,989 bytes) |
| Chroma error that collection `poc-llamaindex-ops-thaipm2` already exists (cell 31) | delete `./chroma_db` or change `create_collection` to `get_or_create_collection` |
| Connection refused on `http://localhost:11434` | start `ollama serve` in a separate terminal and verify `ollama -v` before running cell 23 |
| Validation loss tracks training loss identically in Azure OpenAI fine-tuning | split out a held-out validation set; all 15 rows of `validation.jsonl` duplicate rows 1 to 15 of `training.jsonl` |
