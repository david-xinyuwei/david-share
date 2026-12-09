# Chapter 2: Preparing and Augmenting High-Quality Datasets for the Edge

[![Book](https://img.shields.io/badge/book-Chapter%202%20%C2%B7%20China%20Machine%20Press%202026-0078D4)](../README.md)
[![Models](https://img.shields.io/badge/models-Phi--3.5%20%C2%B7%20Qwen2.5--7B%20%C2%B7%20Qwen2.5--1.5B-0078D4)](#results)
[![Datasets](https://img.shields.io/badge/datasets-FinePersonas--v0.1%20%C2%B7%20ChatGPT%20Prompts-0078D4)](#results)
[![Committed](https://img.shields.io/badge/committed-2026--09--18-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-17%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Fine-tuning a small edge model fails early when training samples lack consistent role tags, end-of-sequence (EOS) boundaries, deduplication, or preference pairs. This folder holds the companion code, sample files, and project snapshots for Chapter 2 (*Preparing and Augmenting High-Quality Datasets for the Edge*) of [*Edge-Side AI: Training, Optimizing and Deploying Small Models*](../README.md) (《边缘侧AI小模型训练、优化与部署》, China Machine Press, 2026): 20 companion files (6 Python scripts and 14 files under `samples/`), [`requirements.txt`](requirements.txt), and 2 full project snapshots under `projects/`. The files and saved snapshot records answer four questions:

1. How are instruction, speech, chat-template, and EOS-delimited samples structured in Section 2.2?
2. How does the Section 2.3 four-stage vLLM pipeline turn `argilla/FinePersonas-v0.1` personas into a deduplicated train/test chat dataset?
3. In the Section 2.3 Azure OpenAI end-to-end snapshot, what dataset and hyperparameter changes stabilized GPT-3.5 fine-tuning loss?
4. How do Sections 2.4 and 2.5 generate paired candidate answers and preference records, and what win rates did the Section 2.5 `LLM-Judgment` snapshot record?

The verified answers are under [Results](#results), the section-to-file index and printed-book errata are under [Book Listings and Project Snapshots](#book-listings-and-project-snapshots), reproduction commands are under [Steps](#steps), and the offline test scope is in [`docs/TESTING.md`](docs/TESTING.md).

Four things to know before you start:

- **Snapshot date and versions (as of 18 September 2026).** This chapter folder was committed on 2026-09-18 (snapshot headers mark 2026-09); exact execution dates, Azure regions, and wall-clock durations of the book runs are not recorded. [`requirements.txt`](requirements.txt) lists 6 unpinned packages (`torch`, `transformers`, `datasets`, `vllm`, `tqdm`, `huggingface_hub`), and both `projects/` snapshots use legacy `openai` 0.x settings (`openai.ChatCompletion.create` and `api_version = "2024-02-15-preview"`).
- **Hardware and offline boundary.** The book experiments ran on Azure GPU VMs (NVIDIA A100 80 GB / H100). Running the 17 offline unit tests needs only Python 3 standard library with no GPU, network, Hugging Face, or Azure access.
- **In-memory state across Section 2.3 scripts.** [`2.3.1_persona_to_prompt.py`](2.3.1_persona_to_prompt.py) through [`2.3.4_export_dataset.py`](2.3.4_export_dataset.py) share in-memory variables (`questions`, `llm`, `question_prompts`, `generated_dataset`) from the book's sequential walkthrough, and `format_dataset(row)` in [`2.2.4_eos_token_setup.py`](2.2.4_eos_token_setup.py) expects `system_prompt` from the caller.
- **Scope limits and printed-book fix.** In Section 2.3.3, the printed text had `llm.chat(messages=prompt_messages` (missing comma and wrong variable name); [`2.3.3_generate_answers_vllm.py`](2.3.3_generate_answers_vllm.py) corrects it to `question_prompts`. This folder stores no raw vLLM generation log or post-deduplication row count for Section 2.3; measured loss charts and pairwise win rates come from the saved screenshots inside `projects/`.

## Results

Four results, in the order of the work:

1. [Section 2.2 formats and EOS setup](#result-1-section-22-formats-and-eos-setup): 7 files under `samples/` and 1 script ([`2.2.4_eos_token_setup.py`](2.2.4_eos_token_setup.py)) define 3 sample families and 2 EOS insertion methods for `microsoft/Phi-3.5-Mini-instruct`, with 1 valid ASR JSONL row and 1 valid 2-field prompt-completion JSON.
2. [Section 2.3 Persona synthetic QA pipeline](#result-2-section-23-persona-synthetic-qa-pipeline): 4 chained scripts filter 5,000 `"Education"` personas from `argilla/FinePersonas-v0.1`, run 5 vLLM passes on `Qwen/Qwen2.5-7B-Instruct` (`max_model_len=1500`, `temperature=0.7`, `top_p=0.95`, `max_tokens=1024`) for up to 25,000 question prompts, deduplicate on `question + answer`, and split `qa_dataset.json` at `test_size=0.05` (95% train / 5% test).
3. [Azure OpenAI fine-tuning stabilization across three rounds](#result-3-azure-openai-fine-tuning-stabilization-across-three-rounds): on 500 `"Programmer"` personas sampled from 21 million in `argilla/FinePersonas-v0.1` (up to 300 Q&A pairs via `gpt-4o-2`), raising GPT-3.5 training data from 100 to 500 rows, batch size from 1 to 12, and epochs from 1 and 3 to 5 reduced loss oscillation from about 0.3–0.85 over about 150 steps to a steady drop from about 0.64 to 0.25–0.35 over 96 steps.
4. [Paired answer generation and GPT-4 LLM-as-Judge win rates](#result-4-paired-answer-generation-and-gpt-4-llm-as-judge-win-rates): [`2.5.2_generate_paired_answers.py`](2.5.2_generate_paired_answers.py) pairs `top_p=0.8` vs `top_p=1.0` outputs from `Qwen/Qwen2.5-1.5B-Instruct` (`batch_size=8`, `max_length=1024`) on `train[:1]` of `fka/awesome-chatgpt-prompts`; in [`projects/LLM-Judgment/`](projects/LLM-Judgment/), Azure OpenAI GPT-4 made 169 valid judgments, giving `microsoft/Phi-3.5-mini-instruct` 143 wins (84.62%) vs 26 wins (15.38%) for `HuggingFaceTB/SmolLM-135M-Instruct`.

Where they come from: results 1, 2, and the Section 2.5 script behavior come from static inspection and isolated offline execution of the 6 Python scripts and 14 `samples/` files committed on 2026-09-18, checked by [`tests/test_offline.py`](tests/test_offline.py) and documented in [`docs/TESTING.md`](docs/TESTING.md); result 3 comes from the saved documentation and Azure OpenAI Studio screenshots in [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) (2026-09 snapshot); result 4's win rates come from the saved terminal output and chart screenshots in [`projects/LLM-Judgment/`](projects/LLM-Judgment/) (2026-09 snapshot).

### Result 1: Section 2.2 formats and EOS setup

Section 2.2 contrasts three training-data layouts (instruction triplets, audio ASR JSONL, and chat templates) and demonstrates two ways to add EOS tokens for `microsoft/Phi-3.5-Mini-instruct`.

| Format or mechanism | Files | Verified structure or parameters |
|---|---|---|
| Instruction triplet (§2.2.1) | [`samples/2.2.1_instruction_sample_format.txt`](samples/2.2.1_instruction_sample_format.txt) | 3 labeled fields (`指令：`, `输入：`, `回答：`) |
| Speech ASR JSONL (§2.2.2) | [`samples/2.2.2_audio_asr_sample.jsonl`](samples/2.2.2_audio_asr_sample.jsonl) | 1 valid JSONL row with keys `audio` (`.wav` path) and `text` containing `<asr_text>` |
| Prompt-completion & chat templates (§2.2.3) | [`samples/2.2.3_prompt_completion_sample.json`](samples/2.2.3_prompt_completion_sample.json), [`samples/2.2.3_llama3_chat_template_sample.txt`](samples/2.2.3_llama3_chat_template_sample.txt), [`samples/2.2.3_custom_multirole_template_sample.txt`](samples/2.2.3_custom_multirole_template_sample.txt) | 2-key JSON (`prompt`, `completion`); Llama 3 header/turn markers `<|start_header_id|>` and `<|eot_id|>`; custom `tech_support` role |
| EOS boundary setup (§2.2.4) | [`2.2.4_eos_token_setup.py`](2.2.4_eos_token_setup.py), [`samples/2.2.4_without_eos_sample.txt`](samples/2.2.4_without_eos_sample.txt), [`samples/2.2.4_with_eos_sample.txt`](samples/2.2.4_with_eos_sample.txt) | Method 1: `AutoTokenizer.from_pretrained("microsoft/Phi-3.5-Mini-instruct", trust_remote_code=True, add_eos_token=True, use_fast=True)`; Method 2: `format_dataset(row)` appends `tokenizer.eos_token` after `row['Answer']`; sample pair contrasts missing `<|eos|>` continuation against 2 explicit `<|eos|>` markers |

Verbatim record from [`samples/2.2.2_audio_asr_sample.jsonl`](samples/2.2.2_audio_asr_sample.jsonl):

```json
{"audio":"/path/to/audio.wav","text":"language Chinese<asr_text>这是训练文本。" }
```

Limits: [`2.2.4_eos_token_setup.py`](2.2.4_eos_token_setup.py) loads `microsoft/Phi-3.5-Mini-instruct` at module import time and leaves `system_prompt` to the caller; offline tests parse the AST and execute `format_dataset` with a stub tokenizer (`<|endoftext|>`).

### Result 2: Section 2.3 Persona synthetic QA pipeline

Sections 2.3.1 to 2.3.4 chain four scripts to synthesize and export an education-domain instruction dataset using `Qwen/Qwen2.5-7B-Instruct` on vLLM.

| Stage | Script | Key inputs and parameters | Output artifact or variable |
|---|---|---|---|
| 1. Filter personas (§2.3.1) | [`2.3.1_persona_to_prompt.py`](2.3.1_persona_to_prompt.py) | `argilla/FinePersonas-v0.1` (`split="train"`, `streaming=True`), filter `"Education" in example["labels"]`, `max_personas = 5000` | `questions` list matching [`samples/2.3.1_prompt_template.txt`](samples/2.3.1_prompt_template.txt) |
| 2. Generate questions (§2.3.2) | [`2.3.2_generate_questions_vllm.py`](2.3.2_generate_questions_vllm.py) | `vllm.LLM(model="Qwen/Qwen2.5-7B-Instruct", max_model_len=1500)`, `SamplingParams(temperature=0.7, top_p=0.95, max_tokens=1024)`, 5 passes (`range(5)`) | `question_prompts` (up to 25,000 items for 5,000 personas) |
| 3. Generate and deduplicate answers (§2.3.3) | [`2.3.3_generate_answers_vllm.py`](2.3.3_generate_answers_vllm.py) | Same `llm` and `SamplingParams`; deduplication key `example['question'] + example['answer']` | `generated_dataset` entries with `prompt`, `question`, `persona`, `answer`, and 2-turn `messages` |
| 4. Export and split (§2.3.4) | [`2.3.4_export_dataset.py`](2.3.4_export_dataset.py) | Writes `qa_dataset.json`, splits with `train_test_split(test_size=0.05)` (95% train / 5% test) | `DatasetDict({'train', 'test'})` pushed via `push_to_hub("my_repo", private=True)` |

Sample 2-turn `messages` output format from [`samples/2.3.3_messages_format_sample.json`](samples/2.3.3_messages_format_sample.json):

```json
[
  {
    "content": "为什么法国大革命对欧洲产生了深远的影响？",
    "role": "user"
  },
  {
    "content": "法国大革命传播了自由、平等等启蒙思想，导致了欧洲多国君主专制的衰落，启发了民主运动，并且刺激了民族国家意识的兴起，深刻影响了后续200年欧洲的政治格局。",
    "role": "assistant"
  }
]
```

Limits: this folder contains no execution log, GPU timing, or post-deduplication row count from the book's vLLM run. Offline tests verify the `"Education"` filter, prompt formatting, `question + answer` deduplication, and `qa_dataset.json` export with `test_size=0.05` using stub `datasets` and `vllm` modules inside a temporary directory.

### Result 3: Azure OpenAI fine-tuning stabilization across three rounds

The bundled snapshot [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) applies the same Persona workflow to `"Programmer"` personas from `argilla/FinePersonas-v0.1` (21 million descriptions, 500 sampled), synthesizes up to 300 Q&A pairs with Azure OpenAI `gpt-4o-2` (`temperature=0.7`, `top_p=0.95`, skipping `"Hello! How can I assist you today?"`), formats them into `aoai-final-sft.jsonl` (`system` / `user` / `assistant`), and runs three Azure OpenAI GPT-3.5 supervised fine-tuning rounds.

| Fine-tuning round | Training rows | Batch size | Epochs | Learning rate multiplier |
|---|---:|---:|---:|---:|
| First SFT | 100 | 1 | 1 | 1 |
| Second SFT | 100 | 1 | 3 | 1 |
| Third SFT | 500 | 12 | 5 | 1 |

<img src="projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/images/wx-b2ba783912ea.webp" width="900" alt="Azure OpenAI Studio loss chart before optimization: the pink training loss and blue validation loss curves oscillate roughly between 0.3 and 0.85 across about 150 steps.">

Before optimization (author screenshot in [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/)): with small batch size and 100 rows, training loss oscillates roughly between 0.3 and 0.85 across about 150 steps.

<img src="projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/images/wx-6926256a1b72.webp" width="900" alt="Azure OpenAI Studio loss chart after optimization: the pink training loss and blue validation loss curves decline from roughly 0.64 down to 0.25-0.35 across 96 steps.">

After optimization (author screenshot from the same snapshot): raising batch size to 12, dataset size to 500 rows, and epochs to 5 yields a steady decline from roughly 0.64 down to 0.25–0.35 over 96 steps.

Limits: loss values are read visually from the saved Azure OpenAI Studio screenshots because raw metrics CSVs are not stored in the snapshot; the snapshot's trailing `### Result analyze` heading has no body text; its code uses legacy `openai.ChatCompletion.create` (`api_version = "2024-02-15-preview"`).

### Result 4: Paired answer generation and GPT-4 LLM-as-Judge win rates

Section 2.4 defines the 3-key preference record (`input`, `preferred_output`, `non_preferred_output`, verified on [`samples/2.5.2_preference_record_sample.json`](samples/2.5.2_preference_record_sample.json)). Section 2.5.2's [`2.5.2_generate_paired_answers.py`](2.5.2_generate_paired_answers.py) loads `fka/awesome-chatgpt-prompts` (`split="train[:1]"`) and generates paired answers with `Qwen/Qwen2.5-1.5B-Instruct` (`padding_side='left'`, `torch.float16`, `batch_size=8`, `max_length=1024`) at `top_p=0.8` vs `top_p=1.0`, while `extract_generated_text(item)` normalizes `list`/`dict` pipeline outputs and raises `ValueError` on unexpected types.

The bundled snapshot [`projects/LLM-Judgment/`](projects/LLM-Judgment/) compares `HuggingFaceTB/SmolLM-135M-Instruct` (Model A) against `microsoft/Phi-3.5-mini-instruct` (Model B) on `fka/awesome-chatgpt-prompts` (`split="train"`, vLLM `gpu_memory_utilization=0.2`, `max_model_len=1024`, `temperature=0.0`, `top_p=0.95`, `max_tokens=500`) using Azure OpenAI GPT-4 (`temperature=0.0`, `max_tokens=1`, `timeout=30`) as judge.

| Evaluation metric (`projects/LLM-Judgment/`) | Model A: `HuggingFaceTB/SmolLM-135M-Instruct` | Model B: `microsoft/Phi-3.5-mini-instruct` |
|---|---:|---:|
| Prompts evaluated | not recorded | not recorded |
| Valid GPT-4 judgments | 169 | 169 |
| Wins | 26 | 143 |
| Win rate (%) | 15.38% | 84.62% |

<img src="projects/LLM-Judgment/images/wx-f383bce18bd4.webp" width="900" alt="Code from projects/LLM-Judgment: model_a is HuggingFaceTB/SmolLM-135M-Instruct, model_b is microsoft/Phi-3.5-mini-instruct, a comment names Azure OpenAI GPT-4 as the evaluation model, and load_dataset reads fka/awesome-chatgpt-prompts with split train; red boxes mark the two model names and the dataset name.">

Code screenshot from [`projects/LLM-Judgment/`](projects/LLM-Judgment/): the two models compared and the prompt dataset; it shows no evaluation results.

<img src="projects/LLM-Judgment/images/wx-9bf9dc20f12c.webp" width="900" alt="Console output Model A wins: 26, Model B wins: 143, Total valid evaluations: 169, Model A win rate: 15.38%, Model B win rate: 84.62%, above a bar chart titled Model Comparison: Win Rates with Model A in blue at about 15% and Model B in orange at about 85%.">

Console output and win-rate bar chart from the same snapshot: 26 vs 143 wins out of 169 valid evaluations (`15.38%` vs `84.62%`).

Limits: in [`projects/LLM-Judgment/`](projects/LLM-Judgment/), `desired_prompts = total_prompts * 2; prompts = prompts[:desired_prompts]` is a no-op slice in Python because slicing past the list length keeps the original list; the number of prompts the run loaded, the number of judgments that returned neither `"0"` nor `"1"` (or timed out as `"-1"`), the exact run date and the per-prompt raw responses are not stored in this folder.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| §2.3 synthetic QA data: 4 scripts, `Qwen/Qwen2.5-7B-Instruct` on vLLM, 5,000 personas × 5 passes | Azure GPU VM, NVIDIA A100 80 GB / H100 (this folder does not say which run used which) | not recorded | no price: the VM size is not recorded |
| §2.5.2 paired answers: `Qwen/Qwen2.5-1.5B-Instruct` on `train[:1]` | Azure GPU VM, NVIDIA A100 80 GB / H100 (this folder does not say which run used which) | not recorded | no price: the VM size is not recorded |
| Azure OpenAI snapshot, data synthesis: 500 personas, up to 300 Q&A pairs | Azure OpenAI, `gpt-4o-2` deployment | not recorded | not recorded: Azure OpenAI bills per token, and the snapshot records no token count or price |
| Azure OpenAI snapshot, three GPT-3.5 fine-tuning rounds (100, 100 and 500 rows) | Azure OpenAI fine-tuning | not recorded; the loss charts count steps, not time | not recorded |
| Azure OpenAI snapshot, GPT-4o fine-tuning: 229,000 tokens, batch size 12 | Azure OpenAI fine-tuning | 41 minutes | not recorded: the snapshot gives the token count but no price |
| `LLM-Judgment` snapshot: vLLM answers from both models, then GPT-4 judging | vLLM on a GPU the snapshot does not name (`gpu_memory_utilization=0.2`); judge: Azure OpenAI GPT-4 | not recorded | no price: the GPU host and the Azure OpenAI token use are not recorded |
| Offline tests (step 1) | local machine; measured on Windows with Python 3.13.17 | under 1 second: `Ran 17 tests in 0.035s`, 0.19 s wall clock | no Azure charge |

Where these come from: the 41 minutes, 229,000 tokens and batch size 12 of the GPT-4o fine-tuning job are written under the heading "Training time reference" in the snapshot page [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/readme.md`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/readme.md#training-time-reference); the other runs left no log, notebook output or stated duration in this folder, as the first of the four things to know under [Purpose](#purpose) says. The offline-test time was measured on 8 December 2026 by running the step 1 command. No row has a list price: this folder names the GPUs (A100 80 GB, H100) but not the Azure VM size, so the Azure Retail Prices API list prices (Linux pay-as-you-go, read 8 December 2026) cannot be applied, and it records no Azure OpenAI price. The table leaves out storage, network, idle VM time and Azure OpenAI token charges, which this folder does not record.

## Book Listings and Project Snapshots

All 20 companion code and sample files retain their printed-book filenames and paths:

| Section | File | Description |
|---|---|---|
| 2.2.1 | [`samples/2.2.1_instruction_sample_format.txt`](samples/2.2.1_instruction_sample_format.txt) | Instruction / Input / Answer three-part sample template |
| 2.2.2 | [`samples/2.2.2_audio_asr_sample.jsonl`](samples/2.2.2_audio_asr_sample.jsonl) | Speech recognition (ASR) JSONL sample record |
| 2.2.3 | [`samples/2.2.3_prompt_completion_sample.json`](samples/2.2.3_prompt_completion_sample.json) | Prompt-completion JSON sample |
| 2.2.3 | [`samples/2.2.3_llama3_chat_template_sample.txt`](samples/2.2.3_llama3_chat_template_sample.txt) | Llama 3 Instruct chat template sample |
| 2.2.3 | [`samples/2.2.3_custom_multirole_template_sample.txt`](samples/2.2.3_custom_multirole_template_sample.txt) | Custom multi-role conversation template sample (`tech_support`) |
| 2.2.4 | [`samples/2.2.4_without_eos_sample.txt`](samples/2.2.4_without_eos_sample.txt) | Uncontrolled continuation example without EOS token |
| 2.2.4 | [`samples/2.2.4_with_eos_sample.txt`](samples/2.2.4_with_eos_sample.txt) | Bounded output example with `<|eos|>` markers |
| 2.2.4 | [`2.2.4_eos_token_setup.py`](2.2.4_eos_token_setup.py) | Two methods to append EOS tokens for `microsoft/Phi-3.5-Mini-instruct` |
| 2.3.1 | [`2.3.1_persona_to_prompt.py`](2.3.1_persona_to_prompt.py) | Select 5,000 `"Education"` personas from `argilla/FinePersonas-v0.1` and build prompts |
| 2.3.1 | [`samples/2.3.1_prompt_template.txt`](samples/2.3.1_prompt_template.txt) | Persona-to-question prompt template |
| 2.3.2 | [`2.3.2_generate_questions_vllm.py`](2.3.2_generate_questions_vllm.py) | Generate 5 questions per persona with vLLM and `Qwen/Qwen2.5-7B-Instruct` |
| 2.3.3 | [`samples/2.3.3_answer_prompt_sample.txt`](samples/2.3.3_answer_prompt_sample.txt) | Answer-generation stage prompt sample |
| 2.3.3 | [`samples/2.3.3_messages_format_sample.json`](samples/2.3.3_messages_format_sample.json) | Two-turn `messages` field sample (`user` / `assistant`) |
| 2.3.3 | [`2.3.3_generate_answers_vllm.py`](2.3.3_generate_answers_vllm.py) | Batch answer generation, deduplication, and `messages` assembly |
| 2.3.4 | [`2.3.4_export_dataset.py`](2.3.4_export_dataset.py) | Save `qa_dataset.json`, split train/test (`test_size=0.05`), and push to Hugging Face Hub |
| 2.4 | [`samples/2.4_preference_dataset_schema.txt`](samples/2.4_preference_dataset_schema.txt) | Preference dataset schema (`preferred_output` / `non_preferred_output`) |
| 2.5.2 | [`2.5.2_generate_paired_answers.py`](2.5.2_generate_paired_answers.py) | Generate paired answers for one prompt using `top_p=0.8` vs `top_p=1.0` |
| 2.5.2 | [`samples/2.5.2_judge_prompt_sample_zh.txt`](samples/2.5.2_judge_prompt_sample_zh.txt) | Chinese pairwise A/B judge prompt sample |
| 2.5.2 | [`samples/2.5.2_preference_record_sample.json`](samples/2.5.2_preference_record_sample.json) | Final preference training record JSON sample |
| 2.5.2 | [`samples/2.5.2_judge_prompt_leaderboard_en.txt`](samples/2.5.2_judge_prompt_leaderboard_en.txt) | English leaderboard pairwise judge prompt template (`0` / `1`) |

Snapshots of the two full `david-share` projects cited in Chapter 2 (saved under `projects/` as of 2026-09):

| Snapshot folder | Section | Content | Original location |
|---|---|---|---|
| [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) | §2.3 | End-to-end Persona synthesis and 3-round Azure OpenAI GPT-3.5 SFT workflow | [`Deep-Learning/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice`](https://github.com/david-xinyuwei/david-share/tree/master/Deep-Learning/LLM-Fine-Tuning-and-Alignment/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice) |
| [`projects/LLM-Judgment/`](projects/LLM-Judgment/) | §2.5 | Pairwise LLM-as-Judge evaluation of `SmolLM-135M-Instruct` vs `Phi-3.5-mini-instruct` with GPT-4 | [`Agents/LLM-Judgment`](https://github.com/david-xinyuwei/david-share/tree/master/DL-Algorithm-Insights/Correctness-Training-And-Evaluation/LLM-Judgment) |

Difference from the printed text:

- §2.3.3 [`2.3.3_generate_answers_vllm.py`](2.3.3_generate_answers_vllm.py): the printed `llm.chat(messages=prompt_messages` missed a comma and referenced the wrong variable name; corrected to `question_prompts` from §2.3.2.

## Steps

These steps run the offline verification suite locally and outline how to execute the GPU scripts and optional Azure OpenAI snapshots.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | local machine | fetch this chapter and run the 17 offline unit tests | `git clone`, `python -m unittest discover -s tests -v` | seconds |
| 2 | NVIDIA GPU VM | install the 6 Python dependencies | `pip install -r requirements.txt` | not recorded |
| 3 | NVIDIA GPU VM | run §2.2.4 EOS setup, §2.3.1–§2.3.4 Persona pipeline, or §2.5.2 paired generation | `python 2.5.2_generate_paired_answers.py` (or run §2.3.1–§2.3.4 in one Python session) | not recorded |
| 4 | local machine + Azure OpenAI (optional) | reproduce either bundled snapshot under `projects/` | follow [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) or [`projects/LLM-Judgment/`](projects/LLM-Judgment/) | not recorded |

Prerequisites:

- **Offline checks (Step 1).** Python 3 with the standard library only; no GPU, network, Hugging Face token, or Azure subscription is required.
- **GPU scripts (Steps 2 and 3).** An NVIDIA GPU VM (the book ran on Azure A100 80 GB / H100), internet access to Hugging Face Hub for `microsoft/Phi-3.5-Mini-instruct`, `Qwen/Qwen2.5-7B-Instruct`, `Qwen/Qwen2.5-1.5B-Instruct`, `argilla/FinePersonas-v0.1`, and `fka/awesome-chatgpt-prompts`, plus a write token (`huggingface-cli login`) and your own repository name in [`2.3.4_export_dataset.py`](2.3.4_export_dataset.py) instead of `"my_repo"`.
- **Bundled snapshots (Step 4).** An Azure OpenAI resource with `gpt-4o-2`, `gpt-4`, or GPT-3.5 fine-tuning access, and either legacy `openai<1` or code updated to the `openai>=1` `AzureOpenAI` client.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book-Edge-AI/Chapter2-Dataset-Preparation
cd Code-of-Book-Edge-AI/Chapter2-Dataset-Preparation
python -m unittest discover -s tests -v
```

The test command needs no GPU or network access and ends with:

```text
Ran 17 tests in <n>s

OK
```

### 2. Install GPU dependencies and run the chapter scripts

```bash
pip install -r requirements.txt
python 2.3.1_persona_to_prompt.py
python 2.5.2_generate_paired_answers.py
```

Running [`2.3.1_persona_to_prompt.py`](2.3.1_persona_to_prompt.py) prints the persona prompt count (`5000`); running [`2.3.2_generate_questions_vllm.py`](2.3.2_generate_questions_vllm.py) in the same session prints `总计生成问题数量：25000`; running [`2.5.2_generate_paired_answers.py`](2.5.2_generate_paired_answers.py) on `train[:1]` begins with:

```text
Dataset length: 1

Prompt 1: <prompt text from fka/awesome-chatgpt-prompts>

Output A (top_p=0.8) 的生成结果:
...
Output B (top_p=1.0) 的生成结果:
...
```

To execute the full Section 2.3 pipeline (`2.3.1` → `2.3.2` → `2.3.3` → `2.3.4`), run them sequentially inside one notebook or Python session so `questions`, `llm`, `question_prompts`, and `generated_dataset` remain in memory, and replace `"my_repo"` in [`2.3.4_export_dataset.py`](2.3.4_export_dataset.py) with your Hugging Face dataset ID.

### 3. Run the bundled Azure OpenAI snapshots

Open [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) for the four-step Persona synthesis and GPT-3.5 SFT walkthrough, or [`projects/LLM-Judgment/`](projects/LLM-Judgment/) for the vLLM + GPT-4 pairwise evaluation script. Replace placeholder endpoints (`https://***.openai.azure.com/`) and API keys with your own Azure OpenAI credentials before running.

### If a step stops

| You see | Do |
|---|---|
| `NameError: name 'questions' is not defined` (or `llm`, `question_prompts`, `generated_dataset`) | run `2.3.1` through `2.3.4` inside one Python/notebook session, or save and reload intermediate JSON files between stages |
| `NameError: name 'system_prompt' is not defined` in [`2.2.4_eos_token_setup.py`](2.2.4_eos_token_setup.py) | define `system_prompt` in the calling scope before calling `format_dataset(row)` with `Question` and `Answer` keys |
| `ValueError: 未知的数据结构类型：...` in [`2.5.2_generate_paired_answers.py`](2.5.2_generate_paired_answers.py) | inspect the `transformers.pipeline` element returned for your installed `transformers` version; `extract_generated_text` accepts a `dict` or a single-element `list` of `dict` |
| `HfHubHTTPError` or `401 Unauthorized` in [`2.3.4_export_dataset.py`](2.3.4_export_dataset.py) | sign in with `huggingface-cli login` (or set `HF_TOKEN`) and replace `"my_repo"` with `<your-username>/<dataset-name>` |
| `APIRemovedInV1` or `AttributeError` when running [`projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/`](projects/4-Steps-of-AOAI-E2E-Fine-Tuning-best-practice/) | the snapshot uses `openai.ChatCompletion.create` (`openai<1` SDK, `api_version = "2024-02-15-preview"`); pin `openai<1` in a separate environment or migrate calls to `AzureOpenAI` |
| `文件 final-sft.jsonl 未找到` or `JSON 解码错误` in the Step 3 converter of the AOAI snapshot | confirm Step 2 wrote `final-sft.jsonl` in the working directory and that every line is valid JSON |
| `LLM-Judgment` records `"-1"` or fewer valid evaluations than total prompts (the snapshot's console output counts 169 valid evaluations) | check the Azure OpenAI endpoint, key, rate limit, and 30-second timeout; keep the `valid_judgments` filter before computing win rates |

