# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md) · [中文 README](../README-CN.md)

This page records what the offline tests in `Code-of-Book/Chapter5` check, how to run them, and what remains outside offline verification.

## Checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | both notebooks (`rag-langchain.ipynb` with 10 code cells and `listing.ipynb` with 16 code cells) are valid `nbformat` 4 JSON and every code cell parses with `ast.parse`; pure helpers `getDocumentExtension` and `load_file` work on sample inputs; `.env.example` holds all 6 expected keys; `故宫简介.pdf` matches its 131-byte Git LFS pointer (`397,166` bytes, pinned SHA-256 OID) or the full PDF; `requirements.txt` lists all 5 packages and the 5 omitted runtime libraries are flagged; key numbers in `README.md` and `README-CN.md` match the source files | that Azure OpenAI, LangChain, Chroma, FastEmbed, or Ragas run in your environment |
| Section 5.2.4 RAG notebook run | Run [`../5.2.4-RAG-Example/doc/rag-langchain.ipynb`](../5.2.4-RAG-Example/doc/rag-langchain.ipynb) after `git lfs pull` and `.env` setup | Azure OpenAI chat and embedding deployments, `requirements.txt` plus `pypdf`, `unstructured`, `chromadb`, `fastembed`, `pandas`, and compatible LangChain imports | that the RAG chain indexes `故宫简介.pdf`, answers the 3 questions, and returns a 4-metric Ragas table | accuracy on arbitrary documents or current LangChain APIs without import updates |
| Section 5.3.2 listing notebook run | Run [`../5.3.2-Listing-Example/listing.ipynb`](../5.3.2-Listing-Example/listing.ipynb) after creating `azure.env`, 6 `data/*.txt` files, and adding missing `return` statements | Azure OpenAI chat deployment (`2024-02-15-preview`), `openai`, `python-dotenv`, local `data/` inputs | that Azure OpenAI chat completions generate titles and bullet points under the notebook prompts | listing conversion quality or Amazon policy compliance |

## Offline tests

```bash
python -m unittest discover -s tests -v
```

Expected output:

```text
Ran 14 tests in <n>s

OK
```

The 14 tests make no network, Azure OpenAI, LangChain, or third-party library calls.

| Test class | Tests | What it asserts |
|---|---|---|
| `RagNotebookAndConfig` | 4 | `5.2.4-RAG-Example/doc/rag-langchain.ipynb` uses `nbformat` 4, holds 10 code cells with 0 saved outputs and Python `3.11.9` metadata, and all 10 cells pass `ast.parse`; the code defines `one_page_size = 300`, `docPath = './doc/故宫简介.pdf'`, `chunk_size=500`, `chunk_overlap=50`, `FastEmbedEmbeddings()`, `k=3`, `score_threshold=0.5`, 3 Palace Museum questions, and 4 Ragas metrics (`context_precision`, `context_recall`, `faithfulness`, `answer_relevancy`); AST-extracted `getDocumentExtension` returns expected extensions and logs an error / returns `None` on invalid input; `.env.example` contains the exact 6 expected keys and placeholder values |
| `ListingNotebookStructure` | 4 | `5.3.2-Listing-Example/listing.ipynb` uses `nbformat` 4, holds 16 code cells with 0 saved outputs and Python `3.11.8` metadata, and all 16 cells pass `ast.parse`; the code loads `azure.env` (`OPENAI_API_BASE`, `OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT`), pins `api_version="2024-02-15-preview"`, sets `temperature=0.7`, `max_tokens=2048`, `top_p=0.95`, `frequency_penalty=0`, `presence_penalty=0`, and specifies `200`, `80`–`120`, and `600`–`700` character rules; AST inspection confirms all 8 functions and the 6 `data/*.txt` file paths while confirming `data/` is absent; AST inspection confirms `customer_feedback_keywords`, `keywords_from_search`, and `customer_feedback_summary` lack `return` statements, and AST-extracted `load_file` reads a UTF-8 temporary file |
| `CompanionAssetsAndRequirements` | 3 | `5.2.4-RAG-Example/doc/故宫简介.pdf` exists and is either a valid 131-byte Git LFS pointer with OID `sha256:07171936a236d394f1b42bbdd02a65d84926f9233b2a836cf77c88806ee44fa5` and size `397,166` bytes or a `%PDF-` file of `397,166` bytes; `requirements.txt` lists the 5 expected packages (`datasets`, `langchain`, `openai`, `python-dotenv`, `ragas`) and omits the 5 runtime packages (`pypdf`, `unstructured`, `chromadb`, `fastembed`, `pandas`); all 5 original companion files and both root README files exist |
| `EvidenceParity` | 3 | RAG counts, settings, and PDF size read from source files (`10`, `500`, `50`, `300`, `0.5`, `6`, `2024-02-01`, `131`, `397,166`, `3.11.9`) appear in both `README.md` and `README-CN.md`; listing counts and parameters (`16`, `26`, `2024-02-15-preview`, `0.7`, `2048`, `0.95`, `200`, `80`, `120`, `600`, `700`, `20`, `3.11.8`) appear in both README files; the offline test count on both README badges and expected output blocks matches the 14 tests discovered in this module |

## What is not tested offline

- **Live Azure OpenAI calls and Ragas scoring.** No API requests are sent to Azure OpenAI, and no Ragas scores are computed.
- **PDF text extraction and vector indexing.** When the worktree holds the 131-byte Git LFS pointer for `故宫简介.pdf`, the tests check LFS metadata rather than PDF page contents, and Chroma / FastEmbed are not imported.
- **End-to-end listing rewriting.** Because `5.3.2-Listing-Example/data/` and `azure.env` are not in the repository, the 6 listing prompt functions are checked structurally rather than executed against a model.
