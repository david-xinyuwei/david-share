# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in `Code-of-Book-Edge-AI/Chapter3-Training-and-Deployment` proves, how the offline tests run, and what requires a GPU VM or cloud API.

## Checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | all 12 `.py` scripts parse with `ast.parse`; `3.4.2_vllm_serve_multi_lora.sh` carries the expected vLLM multi-LoRA flags; isolated pure functions (`process`, three Phi-4 GRPO reward functions, AI PC `reward_function`, and `has_valid_python` AST routing) behave as coded; all 6 `samples/` files and `requirements.txt` (10 packages) are valid; all 4 `projects/` snapshots hold their READMEs, scripts, and exact JSONL row counts (`850` SFT train, `50` val, `100` DPO pairs); key numbers and test counts in `README.md` and `README-CN.md` match the files | that `torch`, `vllm`, `unsloth`, `bitsandbytes`, `trl`, Hugging Face Hub, or Azure OpenAI run live on your machine |
| Chapter GPU scripts | `pip install -r requirements.txt` and run §3.1.2–§3.6.3 listings | NVIDIA GPU VM (book runs used Azure A100 80 GB / H100), Hugging Face access, and local model/adapter paths substituted for placeholders | models load, train, merge, or serve adapters live on your GPU | downstream benchmark accuracy beyond the saved book examples |
| Bundled project snapshots | follow the four folders under [`../projects/`](../projects/AIPC-Agent-Training/) | NVIDIA GPU VM (Azure `Standard_NC24ads_A100_v4` for `AIPC-Agent-Training`, H100 for Phi-4 SFT/GRPO); Azure OpenAI API key for GPT-5.2 judge in `AIPC-Agent-Training` | end-to-end training and evaluation pipelines execute in your environment | identical loss values or GPT-5.2 judge scores on newer model snapshots |

## Offline tests

```bash
python -m unittest discover -s tests -v
```

Expected output:

```text
Ran 19 tests in <n>s

OK
```

All 19 tests use only the Python 3 standard library and make no network, GPU, Hugging Face, or Azure calls.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestScriptSyntaxAndConfiguration` | 7 | all 12 `.py` scripts exist and parse via `ast.parse`; `3.1.2_pretraining_vs_finetuning.py` contrasts random `GPT2Config()` init on `wikitext-2-raw-v1` with `flash_attention_2` and `gradient_checkpointing_enable`; `3.2.2_sft_phi4_reasoning.py`'s `process(row)` wraps `reasoning` in `<think>...</think>` and configures `microsoft/phi-4` on `train[:30000]` with LoRA `r=16`; `3.2.2_grpo_phi4_reasoning.py`'s three reward functions score a compliant `<reasoning>/<answer>/<aha>` completion at `[0.5, 0.5, 0.5]`, `samples/3.2.2_grpo_expected_output.txt` at `[0.5, 0.5, 0.0]` (two `aha` matches in tags), and plain text at `[0.0, 0.0, 0.0]`; `3.3.3_lora_config.py`, `3.3.3_qlora_config.py`, and `3.3.4_merge_lora_adapter.py` share 7 target modules (`r=128`, `lora_alpha=32`), 4-bit `nf4` double quantization, `merge_and_unload()`, and corrected `device_map`/`torch.bfloat16`; `3.4.2_vllm_serve_multi_lora.sh`, `3.4.2_multi_lora_vllm_offline.py`, and `3.4.2_multi_lora_openai_client.py` wire `oasst` and `xlam` on `meta-llama/Meta-Llama-3-8B` and `http://localhost:8000/v1`; `3.6.3_flywheel_sft_train.py` and `3.6.3_flywheel_dpo_train.py` retain their SFT/DPO hyperparameters |
| `TestFlywheelPureFunctions` | 3 | direct import of `3.6.3_flywheel_grpo_reward_function.py` verifies `reward_function` returns `1.0` for a structured 100–500-char AI PC answer with 6+ keywords and no hallucinations, `0.0` for a short hallucinated server response, `0.5` for a 55-char case-insensitive match, `0.55` for an over-800-char structured answer, and caps keyword reward at `0.3` across all 9 keywords; `3.6.3_flywheel_ast_code_validator.py`'s `has_valid_python` handles missing blocks, valid blocks, syntax errors, and mixed blocks; executing the script's top-level routing places valid Python into `chosen_responses` and invalid Python into `rejected_responses` |
| `TestSamplesAndRequirements` | 5 | `samples/` contains all 6 files; `3.2.2_grpo_target_format.txt`, `3.2.2_grpo_test_prompt.txt`, and `3.2.2_grpo_expected_output.txt` carry all three tag pairs and 10 numbered panda equations; `3.6.3_sft_data_sample.jsonl` holds 2 valid `prompt`/`completion` rows and `3.6.3_sft_training_log.txt` records Epochs 1–3 (`1.234` → `0.654` train loss, `1.156` → `0.612` eval loss); `3.6.3_dpo_data_sample.json` holds 2-turn `chosen`/`rejected` lists; `requirements.txt` lists all 10 expected packages |
| `TestProjectSnapshots` | 2 | all 4 snapshot folders (`SmolLM-Full-Fine-Tuning`, `LLM-RL-Training-and-Reasoning`, `Multi-LoRA-adapter`, `AIPC-Agent-Training`) contain non-empty EN/CN READMEs, local `wx-f028292c052b.webp`, and parseable `LLM-RL-Training-and-Reasoning/scripts/*.py`; `projects/AIPC-Agent-Training/data/` JSONL files parse line by line with exact row counts (`850` train, `50` val, `33` style DPO, `33` feedback DPO, `34` code DPO = `100` DPO pairs), and `EXPERIMENT-REPORT.md` contains the recorded `2026-03-13` A100 results |
| `TestEvidenceParity` | 2 | key inventory counts, hyperparameters, and recorded metrics (`19`, `12`, `10`, `6`, `4`, `49,152`, `2048`, `252`, `4000`, `30,000`, `10,000`, `72149`, `250`, `128`, `32`, `16`, `500`, `850`, `50`, `33`, `34`, `100`, `1.234`, `0.654`, `2.8`, `4.0`, `5.0`, `25%`, `80`) appear in both `README.md` and `README-CN.md`; expected `Ran 19 tests` lines across both READMEs and both `docs/TESTING*.md` pages match the discovered test count |

## What the offline tests do not cover

- **Live GPU training, quantization, and merging.** The tests do not execute `transformers`, `peft`, `bitsandbytes`, `trl`, or `unsloth` on a GPU; they do not download `gpt2`, `microsoft/phi-4`, `meta-llama/Meta-Llama-3-8B`, `microsoft/Phi-3-mini-4k-instruct`, or `meta-llama/Llama-3.2-3B-Instruct`.
- **vLLM multi-LoRA serving and OpenAI HTTP calls.** `3.4.2_vllm_serve_multi_lora.sh` and `3.4.2_multi_lora_openai_client.py` are verified statically; no vLLM server is started on `localhost:8000`.
- **Training metrics and judge scores.** The Phi-4 SFT memory/time numbers (`72149 MiB`, `4 hours` on H100), the §3.6.3 SFT log (`1.234` → `0.654`), and the `2026-03-13` `AIPC-Agent-Training` 3-round scores (`2.8/10` pure GPT-5.2 vs `5.0/10` hybrid, `~80 min` on `Standard_NC24ads_A100_v4`) come from the saved logs and reports in `samples/` and `projects/`, not from a rerun during unit testing.
