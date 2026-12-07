# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in `Code-of-Book-Edge-AI/Chapter2-Dataset-Preparation` proves, how the offline tests run, and what requires a GPU or cloud service.

## Checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | all 6 `.py` scripts parse with `ast.parse`; isolated `format_dataset`, Persona `"Education"` filtering, vLLM prompt/dedup logic, `qa_dataset.json` export with `test_size=0.05` in a temporary directory, and `extract_generated_text` error handling behave as coded; all 14 `samples/` files (JSON, JSONL and text templates) are valid; `requirements.txt` lists 6 packages; both `projects/` snapshots keep all referenced images and valid embedded JSONL; key numbers and test counts in `README.md` and `README-CN.md` match the files | that `vllm`, `transformers`, Hugging Face Hub or Azure OpenAI run live on your machine |
| Chapter GPU scripts | `pip install -r requirements.txt` and run `2.2.4` through `2.5.2` | Linux/Windows host with an NVIDIA GPU (book runs used Azure A100 80GB / H100), Hugging Face access and token for `push_to_hub` | models download and generate real synthetic questions, answers and paired candidates | downstream fine-tuned model accuracy |
| Bundled Azure OpenAI snapshots | follow [`../projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](../projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) or [`../projects/LLM-Judgment/`](../projects/LLM-Judgment/) | Azure OpenAI deployment (`gpt-4o-2` / `gpt-4` / GPT-3.5 SFT) and legacy `openai<1` SDK or v1 migration | live API fine-tuning and pairwise judging work on your subscription | identical win rates or loss values on newer model snapshots |

## Offline tests

```bash
python -m unittest discover -s tests -v
```

Expected output:

```text
Ran 17 tests in <n>s

OK
```

All 17 tests use only the Python 3 standard library and make no network, GPU, Hugging Face or Azure calls.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestScriptSyntaxAndPureLogic` | 6 | all 6 `.py` listings exist and parse via `ast.parse`; `2.2.4_eos_token_setup.py` configures `microsoft/Phi-3.5-Mini-instruct` with `add_eos_token=True` and `format_dataset` appends `tokenizer.eos_token`; `2.3.1_persona_to_prompt.py` filters `argilla/FinePersonas-v0.1` by `"Education"` up to `max_personas = 5000` and matches `samples/2.3.1_prompt_template.txt`; `2.3.2_generate_questions_vllm.py` and `2.3.3_generate_answers_vllm.py` (with the fixed `question_prompts` variable) extract `persona`, `question`, `answer`, deduplicate on `question + answer`, and emit 2-turn `user`/`assistant` messages; `2.3.4_export_dataset.py` writes `qa_dataset.json`, splits with `test_size=0.05` and calls `push_to_hub("my_repo", private=True)` inside a temporary directory with stub `datasets`; `2.5.2_generate_paired_answers.py` configures `top_p=0.8` vs `top_p=1.0` on `Qwen/Qwen2.5-1.5B-Instruct` and `extract_generated_text` handles `list`/`dict` and raises `ValueError` on invalid input |
| `TestSampleFilesAndSchemas` | 6 | `samples/` holds all 14 files; `2.2.2_audio_asr_sample.jsonl` has 1 valid JSONL row with `<asr_text>`; `2.2.3_prompt_completion_sample.json` parses with `prompt` and `completion`; `2.3.3_messages_format_sample.json` has 2 messages (`user`, `assistant`); `2.5.2_preference_record_sample.json` matches the 3-key preference schema (`input`, `preferred_output`, `non_preferred_output`); all 10 `.txt` templates contain their expected tags and format placeholders |
| `TestSnapshotsAndRequirements` | 3 | `requirements.txt` lists the 6 expected packages; `projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/` contains both Markdown files, all 8 `.webp` images and a valid embedded 3-message JSONL training sample; `projects/LLM-Judgment/` contains both Markdown files, both `.webp` images and the expected model and dataset identifiers |
| `TestEvidenceParity` | 2 | key file counts, script parameters and snapshot numbers (`20`, `14`, `6`, `5,000`, `25,000`, `1500`, `0.7`, `0.95`, `1024`, `0.05`, `0.8`, `1.0`, `500`, `300`, `100`, `12`, `153`, `151`, `13`, `138`, `8.61`, `91.39`) appear in both `README.md` and `README-CN.md`; the offline-test badges and expected `Ran 17 tests` lines in both READMEs match the discovered test count |

## What the offline tests do not cover

- **Live model inference and dataset downloads.** The tests stub `datasets`, `tqdm` and `vllm` in memory; they do not load `microsoft/Phi-3.5-Mini-instruct`, `Qwen/Qwen2.5-7B-Instruct` or `Qwen/Qwen2.5-1.5B-Instruct`, and do not stream `argilla/FinePersonas-v0.1` or `fka/awesome-chatgpt-prompts`.
- **Hugging Face Hub upload.** `2.3.4_export_dataset.py` is checked against a stub `DatasetDict.push_to_hub` in a temporary directory; no remote repository is created or modified.
- **Azure OpenAI fine-tuning and GPT-4 judging.** No API calls are sent to Azure OpenAI; the loss curves (`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/images/`) and win rates (`153` prompts, `151` valid, `13` vs `138`, `8.61%` vs `91.39%` in `projects/LLM-Judgment/images/wx-f383bce18bd4.webp`) come from the saved snapshot screenshots.
