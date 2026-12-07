# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what the offline checks in this folder verify, how to run them, what each test class asserts, and what is not tested offline.

## What is checked

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | all 10 chapter folders and bilingual READMEs exist; hub READMEs and `docs/` pages link cleanly; all 9 chapter `.py` scripts parse with `ast` and define documented modules/functions; the 4 EXAONE training JSONL files each hold 80 valid ShareGPT rows and `corpus.jsonl` holds 800 valid text rows; `rag_compare_report.csv` is a valid Git LFS pointer or CSV; every headline number in the hub README Results list appears verbatim in `docs/EXPLANATION.md` or the chapter READMEs | that GPU fine-tuning, vLLM serving, FAISS indexing, `llama.cpp` inference, or Azure OpenAI jobs succeed at runtime |
| EXAONE Multi-LoRA serving & benchmark (manual) | `bash scripts/train_all.sh` then `python scripts/test_multi_lora.py` and `python scripts/benchmark_multi_lora.py` (inside `EXAONE-Multi-LoRA-on-Azure`) | Azure GPU VM (`NC40ads_H100_v5`), `vllm==0.15.1`, `peft`, `transformers` (5.1.0 train / 4.57.6 serve + patches), downloaded `EXAONE-3.5-2.4B-Instruct` | trains 4 domain LoRAs and validates sequential and concurrent Multi-LoRA throughput and responses | commercial license eligibility (EXAONE 3.5 is NC) |
| Sentence-embedding RAG evaluation (manual) | `python 1_train_embedding.py --base_model sentence-transformers/all-distilroberta-v1 --epochs 5 --bsz 8`, `python 0_build_corpus.py --size 800`, `python 2_eval_retrieval.py`, `python 3-rag_batch_eval.py` (inside `Fine-Tuning-Sentence-Embeddings`) | Python + `requirements.txt` (`torch`, `sentence-transformers`, `datasets`, `faiss-gpu`) and Hugging Face access | trains the bi-encoder and reproduces retrieval Hit@K and MRR@10 metrics | downstream LLM answer quality unless `WRITE_LLM=True` with Azure OpenAI credentials |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 19 tests use only the Python standard library and make no GPU, Azure, or network calls.

| Test class | Tests | What it asserts |
|---|---|---|
| `HubAndChapterStructureTests` | 4 | all 10 chapter folders exist with exact-case EN and CN README filenames and non-empty bodies; `README.md`, `README-CN.md`, `docs/EXPLANATION.md`, `docs/EXPLANATION_CN.md`, `docs/TESTING.md`, and `docs/TESTING_CN.md` exist; both hub READMEs link every chapter folder and docs page; all 4 docs pages link back to the hub READMEs |
| `ChapterScriptsSyntaxTests` | 3 | all 9 chapter `.py` files (5 under `EXAONE-Multi-LoRA-on-Azure/scripts/` and 4 under `Fine-Tuning-Sentence-Embeddings/`) parse cleanly with `ast.parse`; `train_lora_sft.py` defines the 4 attention + 3 FFN EXAONE modules and core functions, and `train_all.sh` covers all 4 domains; `0_build_corpus.py` checks negative-pool size with `ValueError`, and both retrieval evaluators define `evaluate()` |
| `ChapterDataFilesTests` | 3 | all 4 `EXAONE-Multi-LoRA-on-Azure/data/*.jsonl` files contain 80 valid JSONL rows each with `human`/`gpt` ShareGPT turns; `Fine-Tuning-Sentence-Embeddings/corpus.jsonl` contains 800 valid JSONL rows with non-empty `text`; `rag_compare_report.csv` is either a valid Git LFS pointer (`size 70328`) or a readable CSV with `Hit@1` and `MRR@10` |
| `HeadlineEvidenceParityTests` | 9 | dynamically extracts every multi-digit/decimal number from all 8 numbered items in `README.md` `## Results` and asserts every number appears in `docs/EXPLANATION.md` or the 10 chapter READMEs; 8 per-result tests check exact parity across `README.md`, `README-CN.md`, and the corresponding source files |

## What is not tested offline

- GPU SFT, QLoRA, GaLore, DPO, DeepSpeed ZeRO-3, and Accelerate FSDP runs documented in [docs/EXPLANATION.md](EXPLANATION.md).
- Live Azure OpenAI fine-tuning jobs (`4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice`) and live GPU training/inference runs in `DenseMixer-Better-MoE-Fine-Tuning`, `Fine-Tuning-Tools-Axolotl-LLaMA-Factory`, `GGUF-LoRA`, `Knowledge-Distillation`, `Multi-LoRA-adapter`, `SmolLM-Full-Fine-Tuning`, and `Unsloth-Full-SFT`.
- Runtime execution of `EXAONE-Multi-LoRA-on-Azure/scripts/*` and `Fine-Tuning-Sentence-Embeddings/*.py` against downloaded weights or remote endpoints.
