# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md) · [中文 README](../README-CN.md)

This page records what the offline tests in `Code-of-Book/Chapter4` check, how to run them, and what remains outside offline verification.

## Checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | `phi2rag.ipynb` is valid JSON with 38 cells and 25 code cells whose Python statements parse with `ast.parse`; every row of `training.jsonl` (65 rows) and `validation.jsonl` (15 rows) matches the Azure OpenAI chat fine-tuning JSONL schema and records exact 15/15 validation overlap; both PDF files or Git LFS pointers match their expected SHA-256 OIDs and byte sizes; `requirements.txt` lists all 7 packages; key numbers in `README.md` and `README-CN.md` match the source files | that Ollama, LlamaIndex, Chroma, or Azure OpenAI run in your environment |
| Local RAG notebook run | Run [`../phi2rag.ipynb`](../phi2rag.ipynb) after pulling LFS files and updating the folder path in cell 27 | Ollama server on port 11434, `phi:latest`, Python packages from `requirements.txt`, Hugging Face access for `BAAI/bge-small-en-v1.5` | that the local RAG stack indexes the tour document and answers queries on your machine | answer accuracy across arbitrary documents or newer library APIs |
| Azure OpenAI fine-tuning upload | Upload `training.jsonl` and a held-out validation split in Microsoft Foundry / Azure OpenAI | Azure subscription and fine-tuning quota | that the service accepts the dataset for a training job | downstream task quality (the repository holds no training job script or evaluation log) |

## Offline tests

```bash
python -m unittest discover -s tests -v
```

Expected output:

```text
Ran 14 tests in <n>s

OK
```

The 14 tests make no network, GPU, Ollama, or Azure calls.

| Test class | Tests | What it asserts |
|---|---|---|
| `NotebookStructureAndSyntax` | 4 | `phi2rag.ipynb` uses `nbformat` 4 and contains 38 cells (13 markdown, 25 code, 24 non-empty code, 24 executed); all 25 code cells parse with `ast.parse` once IPython `!`/`%` line magics and `var = !cmd` shell assignments are stripped; the notebook sets `OLLAMA_MODEL='phi:latest'`, `BAAI/bge-small-en-v1.5`, `/root/BeijingTravelGuidebook`, and `poc-llamaindex-ops-thaipm2`, and its saved outputs record 30 March 2024, `NVIDIA A100 80GB PCIe`, `Ubuntu 22.04.3 LTS x86_64`, Python 3.10.14, and Ollama 0.1.30; the saved outputs contain 2 cells with `/api/generate` HTTP 200, 1 cell with `/api/chat` HTTP 200, `Loaded 3 docs`, `CN¥2,600`, `Prayut Chan-o-cha` (`September 19, 2014`), and the cell 37 `NameError: name 'query_engine' is not defined` |
| `FineTuningJsonlData` | 4 | `training.jsonl` has 65 valid JSON rows and `validation.jsonl` has 15 valid JSON rows; every row has only the top-level key `messages` with 3 messages in `system`, `user`, `assistant` order and non-empty string `role`/`content` keys; all 80 rows share the system prompt `You are an AI assistant help user find answer`, with 65 unique training rows and 15 unique validation rows; all 15 validation rows duplicate rows 1 to 15 of `training.jsonl` |
| `CompanionAssetsAndRequirements` | 3 | `2401.08500.pdf` and `4 days Beijing City Highlights Tour.pdf` exist and are either valid 131-byte Git LFS pointers with their pinned SHA-256 OIDs and sizes (`475308` and `272989` bytes) or real `%PDF-` files of those exact byte sizes; `requirements.txt` lists the 7 expected package names; all 6 original companion files and both root README files exist |
| `EvidenceParity` | 3 | counts and byte sizes computed from `training.jsonl`, `validation.jsonl`, and the PDF records (`65`, `15`, `80`, `475,308`, `272,989`, `131`) appear in both `README.md` and `README-CN.md`; key versions and outputs read from `phi2rag.ipynb` (`0.1.30`, `3.10.14`, `11434`, `200`, `2,600`, `2014`, `2024`) appear in both README files; the offline test count on both README badges matches the 14 tests discovered in this module |

## What is not tested offline

- **Live Ollama and LlamaIndex execution.** The tests do not start `ollama serve`, download `phi:latest` or `BAAI/bge-small-en-v1.5`, or create a Chroma database.
- **PDF text extraction.** When the workspace holds 131-byte Git LFS pointers, the tests verify the LFS metadata rather than PDF page contents, so they do not verify whether `CN¥2,600` appears inside `4 days Beijing City Highlights Tour.pdf`.
- **Azure OpenAI fine-tuning execution.** No fine-tuning job is submitted or evaluated.
