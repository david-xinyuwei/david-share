# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page says what each check in this folder proves, how to run it, what each offline test class asserts, and what is not tested here.

## The two checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | the five chunking implementations in `examples/chunking_strategies.py` reproduce the worked examples of `5-ways-chunking/`, reject invalid parameters, and match the numbers reported in `README.md`, `README-CN.md`, and `docs/EXPLANATION.md` | that Azure AI Search `2025-11-01-preview` accepts live REST calls or that pre-trained embeddings produce the illustrative semantic scores |
| Offline chunking walkthrough | `python examples/chunking_strategies.py` (or `--json`) | Python 3 standard library only | deterministic chunk boundaries, chunk counts, and mid-word split counts across Levels 1 to 5 on your machine | live Azure OpenAI LLM proposition grouping or Azure AI Search indexing behavior |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 20 tests make no network, Azure, or LLM calls. They execute `examples/chunking_strategies.py` directly and compare the documentation files on disk.

| Test class | Tests | What it asserts |
|---|---|---|
| `FixedSizeChunkingTests` | 4 | Level 1 slices the 79-character paragraph into 4 chunks with 2 mid-word splits, slices the 137-character two-paragraph sample into 7 chunks with 3 mid-word splits, handles overlap and empty input, and raises `ValueError` for non-positive `chunk_size` or invalid `overlap` |
| `RecursiveChunkingTests` | 3 | Level 2 splits the 137-character sample at `max_chars=30` into the exact 5 word-aligned chunks with 0 mid-word splits, falls back to fixed-size slicing on a single unbroken token, and raises `ValueError` for invalid `max_chars` or empty separators |
| `DocumentBasedChunkingTests` | 2 | Level 3 splits the 2-chapter sample on `# ` into 2 chapter chunks and raises `ValueError` on an empty heading prefix |
| `SemanticChunkingTests` | 4 | `cosine_similarity` satisfies unit, orthogonal, and zero-vector identities; Level 4 computes `[0.9875, 0.3324]` on the illustrative 4-axis concept vectors and splits the 3-sentence sample into 2 chunks; the bag-of-words fallback groups similar sentences without external vectors; invalid thresholds or mismatched vector lengths raise `ValueError` |
| `AgenticChunkingTests` | 3 | Level 5 merges the 5 article propositions into 2 topic chunks (`dates_and_times` with 2 propositions, `performance_and_returns` with 3) when `group_by_topic=True`, reproduces the original snippet's 5 per-proposition chunks when `group_by_topic=False`, and exits 0 in CLI text and `--json` modes |
| `EvidenceParityTests` | 4 | the `2025-11-01-preview` activity numbers (`1455`, `102`, `2341`, `741`, `2985`, `82`, `2796`), `3072`-dim vector note, `512-1024` token range, `2025-12-09` date appear in `docs/EXPLANATION.md`, and all 6 Knowledge Source `kind` values appear in both `docs/EXPLANATION.md` and `README.md`; the worked-example strings in `examples/chunking_strategies.py` match `5-ways-chunking/readme.md`; the chunking counts and cosines reported in `README.md` and `README-CN.md` equal `run_all_examples()`; all required bilingual README and `docs/` files exist |

## What is not tested offline

- **Live Foundry IQ REST API (`2025-11-01-preview`).** Creating Azure AI Search Knowledge Sources, Knowledge Bases, and calling `/retrieve` require an active Azure AI Search Standard (or higher) service and Azure OpenAI deployments (`text-embedding-3-large` and `gpt-4o`). The results in [EXPLANATION.md](EXPLANATION.md) were verified on 2025-12-09 in East US; no live Azure calls are run by `tests/test_offline.py`.
- **Pre-trained embeddings and live LLM stewardship.** Level 4 uses explicit 4-axis illustrative vectors (`ILLUSTRATIVE_SEMANTIC_VECTORS`) to demonstrate cosine-threshold splitting offline, and Level 5 uses a deterministic keyword classifier (`default_topic_classifier`) instead of calling Azure OpenAI.
- **External demo web app.** Cloning and running `farzad528/azure-ai-search-knowledge-retrieval-demo` with Node.js is not covered by the offline Python test suite.
