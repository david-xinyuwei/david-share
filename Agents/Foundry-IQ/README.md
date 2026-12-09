# Foundry IQ on Azure AI Search: Agentic Knowledge Retrieval and Five-Level Document Chunking

[![Service](https://img.shields.io/badge/service-Azure%20AI%20Search%20%C2%B7%20Foundry%20IQ%20(2025--11--01--preview)-0078D4)](#purpose)
[![Verified](https://img.shields.io/badge/verified-2025--12--09%20%C2%B7%20East%20US-0078D4)](#results)
[![Chunking](https://img.shields.io/badge/chunking-5%20levels%20%C2%B7%20offline%20example-0078D4)](#result-4-five-chunking-levels-produce-distinct-boundaries-on-the-same-worked-examples)
[![Offline tests](https://img.shields.io/badge/offline%20tests-20%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Every RAG application usually rebuilds its own data connectors, document chunking, embeddings, routing, and citation synthesis. This folder checks two connected parts of that stack on [Azure AI Search](https://learn.microsoft.com/en-us/azure/search/): the **Foundry IQ** Knowledge Store REST layer (`2025-11-01-preview`, announced in the [Foundry IQ blog](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/foundry-iq-unlocking-ubiquitous-knowledge-for-agents/4470812)) and the five document-chunking strategies preserved in the merged chapter [`5-ways-chunking/`](5-ways-chunking/) (first committed on 2024-09-02 and merged into this folder on 2026-12-07 with its original pages and files kept unchanged). Together they answer 4 questions:

1. How does Foundry IQ agentic retrieval plan, decompose, and answer a single query?
2. Which knowledge sources does Foundry IQ support, and which ones keep data inside Azure's compliance boundary?
3. Do separate Knowledge Bases isolate Blob document sets and return grounded vector answers?
4. How do the 5 chunking levels in `5-ways-chunking/` split the same worked examples, and what boundaries does each level produce?

The answers are under [Results](#results). The full Foundry IQ concept guide, ASCII architecture diagram, REST API payloads, and troubleshooting notes live in [`docs/EXPLANATION.md`](docs/EXPLANATION.md); the original 5-level chunking walkthrough lives in [`5-ways-chunking/`](5-ways-chunking/); and what the offline test suite verifies is in [`docs/TESTING.md`](docs/TESTING.md). To run the offline chunking example, the 20 unit tests, or the Azure AI Search setup, follow the [Steps](#steps).

<img src="5-ways-chunking/images/wx-01b1fb2065e0.webp" width="900" alt="Comparison table in Chinese of five chunking methods (fixed-size, recursive, document-based, semantic and agentic chunking), with the advantages, disadvantages and suitable scenarios of each.">

What the figure shows: the comparison table of the five chunking methods in the 2024-09-02 chapter [`5-ways-chunking/`](5-ways-chunking/), in Chinese: fixed-size, recursive, document-based, semantic and agentic chunking, each with its advantages, disadvantages and suitable scenarios. Fixed-size chunking, for example, is simple to implement but can break the meaning and structure of the text; agentic chunking lets an LLM adjust the chunking strategy, at a higher compute cost and with a more complex implementation. The table follows Level 5 in that chapter, which names no other source for it.

4 things to know before you start: as of 2025-12-09, Foundry IQ is a set of REST APIs inside Azure AI Search (`2025-11-01-preview`, Public Preview, no SLA, not recommended for production, no dedicated SDK) and requires the **Standard** SKU or higher; `web` Knowledge Sources call Grounding with Bing Search or Bing Custom Search, so query data leaves the Azure compliance boundary and is not covered by the Microsoft Data Protection Addendum (DPA); `5-ways-chunking/` is preserved from 2024-09-02 (its embedded `AgenticChunker` snippet targets `2024-02-15-preview` and creates 1 chunk per proposition rather than merging topics); and the offline script [`examples/chunking_strategies.py`](examples/chunking_strategies.py) plus [`tests/test_offline.py`](tests/test_offline.py) run locally with the Python 3 standard library only, whereas reproducing the live Foundry IQ calls requires your own Azure AI Search and Azure OpenAI resources.

## Results

4 results, in the order of the work:

1. [Agentic retrieval decomposes 1 query into 3 sub-queries across 6 activity steps](#result-1-agentic-retrieval-decomposes-1-query-into-3-sub-queries-across-6-activity-steps): `modelQueryPlanning` took 2,341 ms (1,455 input / 102 output tokens), `agenticReasoning` used 741 reasoning tokens at `low` effort, and `modelAnswerSynthesis` took 2,796 ms (2,985 input / 82 output tokens).
2. [6 knowledge source types split between Azure boundary and Bing grounding](#result-2-6-knowledge-source-types-split-between-azure-boundary-and-bing-grounding): 4 pre-indexed types (`azureBlob`, `searchIndex`, `indexedOneLake`, `indexedSharePoint`) and 2 real-time types (`remoteSharePoint`, `web`), with `web` routed through Grounding with Bing Search outside the Azure DPA boundary.
3. [Separate Knowledge Bases pass 3 of 3 retrieval and isolation checks](#result-3-separate-knowledge-bases-pass-3-of-3-retrieval-and-isolation-checks): 3 Knowledge Sources (3,072-dim `text-embedding-3-large` vectors for Blob) and 3 Knowledge Bases on `aisearch-foundry-iq` returned `512-1024` tokens for RAG chunking, matched K8s deployment strategies on `kb-tech-docs`, and returned `"Could not find"` on `kb-blob-only`.
4. [Five chunking levels produce distinct boundaries on the same worked examples](#result-4-five-chunking-levels-produce-distinct-boundaries-on-the-same-worked-examples): on the 137-character two-paragraph sample, Level 1 (20 chars) emits 7 chunks with 3 mid-word splits while Level 2 (`max_chars=30`) emits 5 chunks with 0 mid-word splits; Level 3 emits 2 chapter chunks; Level 4 emits 2 chunks at illustrative adjacent cosines `0.9875` and `0.3324`; Level 5 groups 5 propositions into 2 topic chunks (vs 5 per-proposition chunks in the 2024-09-02 snippet).

Where they come from: results 1 to 3 come from the 2025-12-09 verification in East US on Azure AI Search `aisearch-foundry-iq` (Standard SKU), Azure OpenAI `aoai-davidai-di` (`text-embedding-3-large` and `gpt-4o`), and Storage Account `safoundryiqdemo` using Managed Identity, documented in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (first committed 2025-12-11); raw full HTTP JSON captures and per-step durations were not saved to disk. Result 4 comes from the 2024-09-02 chapter [`5-ways-chunking/`](5-ways-chunking/), reproduced offline by [`examples/chunking_strategies.py`](examples/chunking_strategies.py) and checked by the 20 unit tests in [`tests/test_offline.py`](tests/test_offline.py) ([`docs/TESTING.md`](docs/TESTING.md)).

### Result 1: agentic retrieval decomposes 1 query into 3 sub-queries across 6 activity steps

Calling `POST /knowledgebases('<name>')/retrieve?api-version=2025-11-01-preview` on `"What is the optimal chunk size for RAG?"` returned an `activity` trace showing query planning, 3 decomposed `azureBlob` searches against `blob-demo-vector`, reasoning evaluation (`retrievalReasoningEffort.kind = "low"`), and final answer synthesis:

| Activity step | Type | Input / output or reasoning tokens | Latency (ms) |
|---|---|---|---|
| 1 | `modelQueryPlanning` | 1,455 input / 102 output | 2,341 |
| 2 to 4 | 3 × `azureBlob` sub-queries | not returned per sub-query | not recorded |
| 5 | `agenticReasoning` (`low`) | 741 reasoning tokens | not recorded |
| 6 | `modelAnswerSynthesis` | 2,985 input / 82 output | 2,796 |

Excerpt from the 2025-12-09 `/retrieve` response recorded in [`docs/EXPLANATION.md`](docs/EXPLANATION.md):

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

Limits: query planning as of 2025-12-09 supported `gpt-4o`, `gpt-4.1`, and `gpt-5 series`, and did not support `gpt-4-turbo` or `gpt-35-turbo`. Only `low` effort was captured in the `activity` trace; `medium` and `high` latency/token measurements were not recorded.

### Result 2: 6 knowledge source types split between Azure boundary and Bing grounding

Foundry IQ defines 6 Knowledge Source `kind` values. Indexed sources auto-create 4 Azure AI Search objects (`{source}-datasource`, `{source}-indexer`, `{source}-skillset`, `{source}-index`).

| Knowledge source kind | Underlying data store | Indexing mode | Azure compliance boundary |
|---|---|---|---|
| `azureBlob` | Azure Blob Storage containers | Pre-indexed (embedding configurable) | Inside Azure boundary |
| `searchIndex` | Existing Azure AI Search index | Pre-indexed (depends on index) | Inside Azure boundary |
| `indexedOneLake` | Microsoft Fabric Lakehouse | Pre-indexed (embedding configurable) | Not specified in 2025-12-09 note |
| `indexedSharePoint` | SharePoint indexed into AI Search | Pre-indexed (embedding configurable) | Inside Azure boundary |
| `remoteSharePoint` | SharePoint direct query | Real-time (no indexing) | Not specified in 2025-12-09 note |
| `web` | Grounding with Bing Search / Bing Custom Search | Real-time (no indexing) | Leaves Azure boundary (no Microsoft DPA) |

Limits: `web` queries are billed separately under [Grounding with Bing Search pricing](https://azure.microsoft.com/pricing/details/ai-services/). Specifying a `domains` array restricts results via Bing Custom Search but still routes queries through Bing infrastructure.

### Result 3: separate Knowledge Bases pass 3 of 3 retrieval and isolation checks

On 2025-12-09 in East US (`aisearch-foundry-iq`, Standard SKU; `aoai-davidai-di` with `text-embedding-3-large` 3,072-dim vectors and `gpt-4o`; `safoundryiqdemo` with Managed Identity), 3 Knowledge Sources (`web-azure-docs`, `blob-demo-vector` over `demo-docs`, `blob-tech-docs` over `tech-docs`) were attached to 3 Knowledge Bases (`kb-azure-docs`, `kb-blob-only`, `kb-tech-docs`).

| Verification check | Query and target Knowledge Base | Expected content | Observed result | Status |
|---|---|---|---|---|
| Vector retrieval | `"RAG chunk size"` → `kb-blob-only` | `512-1024` tokens | Matched | Pass |
| Data isolation (in-scope) | `"K8s deployment"` → `kb-tech-docs` | Rolling / Blue-Green / Canary | Matched | Pass |
| Data isolation (out-of-scope) | `"K8s deployment"` → `kb-blob-only` | No result | `"Could not find"` | Pass |

Limits: only 3 manual queries were recorded in [`docs/EXPLANATION.md`](docs/EXPLANATION.md); recall/precision benchmarks and full raw response payloads were not saved.

### Result 4: five chunking levels produce distinct boundaries on the same worked examples

Running [`examples/chunking_strategies.py`](examples/chunking_strategies.py) reproduces all 5 chunking levels from [`5-ways-chunking/`](5-ways-chunking/) offline on the article's exact inputs:

| Chunking level | Worked example input | Rule or threshold | Output chunks | Mid-word splits / note |
|---|---|---|---|---|
| Level 1: Fixed size | Paragraph 1 (79 chars) / 2 paragraphs (137 chars) | 20 chars per slice | 4 / 7 | 2 / 3 mid-word splits (`pa\|ragraph`, `senten\|ce`) |
| Level 2: Recursive | 2 paragraphs (137 chars) | Separators `["\n\n", ".", " "]`, `max_chars=30` | 5 | 0 mid-word splits; matches article word groups |
| Level 3: Document based | 2-chapter Markdown | Split on `# ` heading marker | 2 | Natural chapter boundaries |
| Level 4: Semantic | 3-sentence ML/DL passage | Cosine threshold `0.5` on 4-axis illustrative vectors | 2 | Adjacent cosines `0.9875` and `0.3324` |
| Level 5: Agentic | 5 propositions (dates + returns) | Offline deterministic topic steward | 2 grouped (5 ungrouped) | 2 date props + 3 return props; 2024-09-02 snippet emits 5 |

Output of `python examples/chunking_strategies.py`:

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

Limits: Level 4 uses explicit illustrative vectors (`ILLUSTRATIVE_SEMANTIC_VECTORS`) to demonstrate the cosine-threshold split offline rather than calling a pre-trained embedding model, and Level 5 uses a deterministic rule classifier rather than calling Azure OpenAI. In [`5-ways-chunking/`](5-ways-chunking/), the 2024-09-02 `AgenticChunker` snippet allocates a new 5-character UUID per proposition without merging matching topics, producing 5 separate chunks for 5 propositions.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Azure AI Search service and the demo web app (step 3) | Azure AI Search `aisearch-foundry-iq`, Standard SKU, East US, used in the 2025-12-09 verification; the demo web app runs on your machine (`npm run dev`, `http://localhost:3000`), Node.js version not recorded | not recorded | not computed: no VM; Azure AI Search is billed as AI Search usage, and this folder records no price |
| Knowledge Sources and Knowledge Bases (step 4) | `aisearch-foundry-iq` (East US) with Azure OpenAI `aoai-davidai-di` (`text-embedding-3-large`, 3,072-dim vectors) and Storage Account `safoundryiqdemo` (Managed Identity) | not recorded | not computed: no VM; the embedding calls and Azure AI Search usage are billed, no price recorded |
| `/retrieve` call of result 1, 2025-12-09 | Knowledge Source `blob-demo-vector` on `aisearch-foundry-iq` (East US), Knowledge Base name not recorded; `gpt-4o` on `aoai-davidai-di`; reasoning effort `low` | `modelQueryPlanning` 2,341 ms and `modelAnswerSynthesis` 2,796 ms (`elapsedMs` in the response); the 3 `azureBlob` sub-queries and `agenticReasoning` returned no time; total request time not recorded | not computed: no VM; the response lists the tokens of each model step (result 1), and this folder records no token price |
| 3 retrieval and isolation queries of result 3, 2025-12-09 | `kb-blob-only` and `kb-tech-docs` on `aisearch-foundry-iq` (East US) | not recorded | not computed: no VM; no price recorded |
| Offline five-level chunking example (step 2, result 4) | your machine, Python 3 standard library only; measured on Windows 11 with Python 3.13.17 | under 1 second: 0.101 to 0.108 s per run in 3 runs on 2026-12-08, Python start-up included | no Azure charge |
| The 20 offline tests of step 1, without the clone | your machine, Python 3 standard library only; measured on Windows 11 with Python 3.13.17 | under 1 second: 0.138 to 0.235 s per run in 3 runs on 2026-12-08, Python start-up included; unittest reported 0.005 to 0.006 s | no Azure charge |

Where these come from: the two `elapsedMs` values, the service names, the SKU, the East US region of `aisearch-foundry-iq` and the 3 queries of result 3 are in the 2025-12-09 record [`docs/EXPLANATION.md`](docs/EXPLANATION.md); no file in this folder records how long creating the service, the Knowledge Sources and the Knowledge Bases, or running the 3 queries took. The offline times come from 3 runs each of `python -m unittest discover -s tests` and `python examples/chunking_strategies.py` on 2026-12-08, timed with PowerShell `Measure-Command`. No stage uses an Azure VM, so no list price from the Azure Retail Prices API (Linux pay-as-you-go, read on 2026-12-08) applies. Azure AI Search Standard, the Azure OpenAI calls (`text-embedding-3-large` and `gpt-4o`), the Storage Account and queries to the `web-azure-docs` Knowledge Source through Grounding with Bing Search (billed separately, see result 2) are billed, and this folder records none of their prices. No row includes storage, network, the idle time of the search service or Azure OpenAI tokens.

## Steps

Follow steps 1 and 2 to verify the chunking examples offline, then steps 3 and 4 if you want to reproduce the Foundry IQ REST demo in your own Azure subscription.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the folder and run the 20 offline tests | `git sparse-checkout set Agents/Foundry-IQ`, `python -m unittest discover -s tests` | under 1 second for tests |
| 2 | your machine | run the 5-level chunking walkthrough offline | `python examples/chunking_strategies.py` | under 1 second |
| 3 | your machine + Azure | create Azure AI Search (Standard) and start the external demo web app | `az search service create`, `git clone`, `npm install`, `npm run dev` | not recorded |
| 4 | your machine + Azure | create Knowledge Sources, a Knowledge Base, and call `/retrieve` | `curl -X PUT/POST` payloads in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) | not recorded |

Prerequisites:

- **Offline steps (steps 1 and 2).** Python 3 only (standard library; no packages, Azure subscription, or network calls). Tested with Python 3.13 on Windows.
- **Azure AI Search (steps 3 and 4).** **Standard** SKU or higher (Basic does not support Knowledge Store), API version `2025-11-01-preview`, with System-Assigned Managed Identity enabled and `Storage Blob Data Reader` assigned on the Storage Account when using Blob sources.
- **Azure OpenAI (steps 3 and 4).** Deployments for `text-embedding-3-large` (3,072-dim vectors) and `gpt-4o` (or `gpt-4.1` / `gpt-5 series` for query planning).
- **Demo web app (step 3).** Node.js and the external repository [farzad528/azure-ai-search-knowledge-retrieval-demo](https://github.com/farzad528/azure-ai-search-knowledge-retrieval-demo). Exact Node.js version from 2025-12-09 was not recorded.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Agents/Foundry-IQ
cd Agents/Foundry-IQ

python -m unittest discover -s tests
```

The last command runs [`tests/test_offline.py`](tests/test_offline.py) with no Azure access and ends with:

```text
Ran 20 tests in <n>s

OK
```

### 2. Run the offline five-level chunking example

```powershell
python examples/chunking_strategies.py
```

Add `--json` to print structured JSON instead of the text summary. The expected text output matches the `text` block under [Result 4](#result-4-five-chunking-levels-produce-distinct-boundaries-on-the-same-worked-examples).

### 3. Provision Azure AI Search and start the demo app

These commands come directly from [`docs/EXPLANATION.md`](docs/EXPLANATION.md). Replace `<your-search-name>`, `<your-rg>`, and the keys in `.env.local` with your own values:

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

Set `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_API_KEY`, `AZURE_SEARCH_API_VERSION=2025-11-01-preview`, `NEXT_PUBLIC_AZURE_OPENAI_ENDPOINT`, and `AZURE_OPENAI_API_KEY` in `.env.local`, then open `http://localhost:3000`. Exact console output from `npm run dev` was not recorded in the 2025-12-09 note.

### 4. Create Knowledge Sources, Knowledge Bases, and call /retrieve

Use the full `curl` payloads in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (`PUT /knowledgesources/<name>`, `PUT /knowledgebases/<name>`, and `POST /knowledgebases('<name>')/retrieve`, all with `api-version=2025-11-01-preview`). A successful `/retrieve` call returns JSON containing `response`, `activity` (including `modelQueryPlanning`, source calls, `agenticReasoning`, and `modelAnswerSynthesis`), and `references`.

### If a step stops

| You see | Do |
|---|---|
| `ValueError: chunk_size must be a positive integer` or `max_chars must be a positive integer` | pass a positive integer to `fixed_size_chunk` or `recursive_chunk`, and keep `0 <= overlap < chunk_size` |
| `ValueError: separators must contain at least one non-empty delimiter` | supply at least one non-empty delimiter such as `("\n\n", ".", " ")` to `recursive_chunk` |
| Knowledge Store API rejected on Azure AI Search | verify the service uses `--sku standard` or higher; Basic does not support Knowledge Store |
| Schema validation error on `PUT /knowledgesources` | use `"kind": "azureBlob"` (not `"type"`) and `"containerName"` (not `"container"`) |
| Auto-created search index has no vector fields | add a complete `embeddingModel` block inside `azureBlobParameters.ingestionParameters` |
| Storage connection fails when key access is disabled | use `ResourceId=/subscriptions/{sub}/resourceGroups/{rg}/providers/Microsoft.Storage/storageAccounts/{account}` and grant the AI Search Managed Identity `Storage Blob Data Reader` |
| Schema validation error on `PUT /knowledgebases` | pass `"knowledgeSources": [{"name": "my-source"}]` (array of objects), not a string array `["my-source"]` |
| `.next` directory lock errors when running the Node.js demo on a WSL mounted drive | copy the project into the WSL filesystem with `rsync -av --exclude='.next' --exclude='node_modules' ./ ~/project/` |
