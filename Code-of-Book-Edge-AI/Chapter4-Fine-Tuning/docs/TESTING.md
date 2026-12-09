# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page states what each check in `Code-of-Book-Edge-AI/Chapter4-Fine-Tuning` proves, how the offline tests run, and what requires a GPU or external API key.

## Checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | all 7 `.py` listings parse with `ast.parse`; §4.1 `TrainingArguments` and `LoraConfig` parameters match the book values; isolated `format_dataset(row)` in `4.2.7_phi35_dataset_formatting.py` renders `<|system|>`, `<|user|>`, `<|assistant|>` and `eos_token`; `run_inference` in `4.3.3_florence2_lora_inference.py` guards missing image paths; `notes/` holds 3 formulas and `samples/` holds all 7 valid files (including 1 valid `<OD>` JSONL record and the 10-file adapter listing); `requirements.txt` lists 9 packages; both `projects/` snapshots keep their saved logs, notebooks and images; key numbers and test counts in `README.md` and `README-CN.md` match the files | that `torch`, `transformers`, `peft`, `roboflow` or `supervision` train or infer on a live GPU |
| Chapter GPU scripts | `pip install -r requirements.txt` and run §4.1 / §4.2.7 / §4.3.3 scripts | NVIDIA GPU host (book runs used Azure A100 80 GB / H100), Hugging Face access, a Roboflow API key for §4.3.3, and your own CSV/image paths | live dataset download, LoRA fine-tuning and `<OD>` bounding-box rendering run end to end | identical loss or mAP values on newer `transformers` or `supervision` releases |
| Bundled project snapshots | open [`../projects/Florence-2/`](../projects/Florence-2/) or [`../projects/Phi-Model-Family/`](../projects/Phi-Model-Family/) | NVIDIA A100 80 GB or H100 NVL GPU (the GPUs of the saved notebook runs), Hugging Face access, and Roboflow API key (for the LoRA notebook) | full LoRA and full-parameter fine-tuning notebooks and vLLM 4-bit inference execute in your environment | that deprecated notebook calls (`from_lmm`, `is_trainable`, missing `shutil`) succeed without patching |

## Offline tests

```bash
python -m unittest discover -s tests -v
```

Expected output:

```text
Ran 13 tests in <n>s

OK
```

All 13 tests use only the Python 3 standard library and make no network, GPU, Hugging Face or Roboflow calls.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestScriptSyntaxAndConfigs` | 4 | all 7 `.py` files exist and parse via `ast.parse`; `4.1.2_training_arguments_full_example.py` defines 18 `TrainingArguments` fields (`4 * 2 = 8` per-GPU batch size, `adamw_8bit`, `1e-4`, `3` epochs), `4.1_training_arguments_snippets.py` defines 5 blocks (`warmup_steps=500`, `save_total_limit=3`, `bf16=True`), and `4.1.10_lora_config.py` sets `r=16`, `lora_alpha=16` on 7 projection modules; `4.2.7_phi35_dataset_formatting.py` configures `microsoft/Phi-3.5-mini-instruct` with 4 special tokens and isolated `format_dataset` returns the formatted chat string ending with `tokenizer.eos_token`; `4.3.3_florence2_*` scripts pin `box-versus-wheel-auto-dataset` v5, `EPOCHS=30`, `LR=5e-6`, `microsoft/Florence-2-base-ft` (`refs/pr/6`), `vlm="florence_2"`, and isolated `run_inference` prints `Error: 图像路径不存在` on a nonexistent path |
| `TestNotesAndSamples` | 4 | `notes/4.1_training_time_and_batch_size_formulas.txt` holds 3 formula lines; `samples/` holds all 7 files; §4.2 samples contain the expected broken output, English CoT `HomeController`, random-swapping snippet and `<|endoftext|>` EOS fragment; `4.3.3_florence2_annotations_sample.jsonl` parses as 1 JSONL row with `<OD>`, 2 `wheel` boxes and 1 `box`; `4.3.3_florence2_adapter_files.txt` lists 10 files including `7747264`-byte `adapter_model.safetensors`; `4.3.3_florence2_inference_output.txt` records `<OD>` `bboxes` and `result.jpg` |
| `TestSnapshotsAndRequirements` | 3 | `requirements.txt` lists all 9 packages; `projects/Phi-Model-Family/` retains both Markdown files, both `.webp` images and the logged Phi-4 4-bit vLLM numbers (`8.5107 GB`, `4.4306` s, `1.58` req/s, `1152` tokens, `260.01` tokens/s); `projects/Florence-2/` retains all 7 documentation/notebook files, the Florence-2 architecture figure, and the saved notebook metrics (`1,929,928` / `272,733,896` / `0.7076%`, 30-epoch losses, `map50_95: 0.88`, `map50: 0.95`, `map75: 0.93`, DocumentVQA `0.8966` / `0.7106`, BlueJay `3.4285` to `2.1209`) |
| `TestEvidenceParity` | 2 | 33 key figures from scripts, samples and saved snapshot logs appear in both `README.md` and `README-CN.md`; the offline-test badges and expected `Ran 13 tests` lines in `README.md`, `README-CN.md`, `docs/TESTING.md` and `docs/TESTING_CN.md` match the discovered test count |

## What the offline tests do not cover

- **Live model loading and GPU training.** The tests inspect AST nodes and execute pure Python functions in isolation; they do not load `microsoft/Phi-3.5-mini-instruct`, `microsoft/Phi-3.5-MoE-instruct`, `microsoft/Phi-4` or `microsoft/Florence-2-base-ft`/`large-ft`.
- **Private and external datasets.** `/home/david/Phi3.5_20241031_1question.csv`, `/root/BlueJayAnnotation`, Roboflow `box-versus-wheel-auto-dataset` v5 and `HuggingFaceM4/DocumentVQA` are not downloaded or bundled in this folder.
- **Third-party API compatibility.** Running §4.1 `evaluation_strategy` on newer `transformers` or running legacy notebook cells (`sv.Detections.from_lmm`, `param.is_trainable = False`, missing `import shutil`) requires the adjustments noted in [`../README.md`](../README.md#if-a-step-stops).
