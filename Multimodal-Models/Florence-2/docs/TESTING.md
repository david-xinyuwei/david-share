# Testing

[中文](TESTING_CN.md) · back to the [README](../README.MD)

This page says what the offline checks of this project prove, how to run them, what each test class asserts, and what they do not test.

## The checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | both `.ipynb` notebooks parse as valid JSON; every code cell (after stripping `!`/`%` Jupyter magics) and both Python blocks in `train-task.md` parse with `ast.parse`; every loss, step count, trainable-parameter count, mAP score, adapter size, and inference output quoted in the README matches the saved notebook outputs, `train-task.md`, and `docs/EXPLANATION.md`; `annotation_to_od_style` converts `[x1, y1, w, h]` boxes into `<loc ...>` strings; all book-cited filenames and local images exist | that Hugging Face or Roboflow downloads succeed, that GPU training converges under current package versions, or that model checkpoints load under `transformers>=4.50` |
| Full fine-tuning notebook | Run `Florence_2_Full_Fine_tunning.ipynb` in Jupyter | 1 × CUDA GPU (tested on H100 NVL 94 GB and A100 80 GB), Hugging Face access, `transformers<4.50` | `microsoft/Florence-2-large-ft` trains for 1 epoch on `HuggingFaceM4/DocumentVQA` and answers DocVQA prompts after reloading `/root/models/florence2` with `vision_config.model_type = 'davit'` | DocVQA ANLS benchmark accuracy (not computed in the notebook) |
| LoRA object detection notebook | Run `Florence2_LoRA_ObjectDetection.ipynb` in Jupyter or Colab | 1 × CUDA GPU (tested on A100 80 GB), Hugging Face token, Roboflow API key, `transformers<4.50` | `microsoft/Florence-2-base-ft` with LoRA (`r=8`, `0.7076%` trainable parameters) trains for 30 epochs on `box-versus-wheel-auto-dataset` v5, computes validation mAP via `supervision`, and reloads via `PeftModel` | generalization beyond the 12-image validation split of version 5 ([Roboflow Universe](https://universe.roboflow.com/marcelo-rovai-riila/box-versus-wheel-auto-dataset/dataset/5)) or other custom object classes |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 15 tests make no network call, load no weights, and need no GPU or third-party package.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestNotebookStructureAndSyntax` | 4 | `Florence_2_Full_Fine_tunning.ipynb` has 8 cells (7 code) and `Florence2_LoRA_ObjectDetection.ipynb` has 41 cells (27 code) with required symbols; every code cell across both notebooks parses with `ast.parse` after commenting out `!`/`%` magics; both Python script blocks in `train-task.md` parse with `ast.parse` |
| `TestSavedOutputsAndEvidenceParity` | 5 | `Florence_2_Full_Fine_tunning.ipynb` saved outputs contain the 11 March 2025 H100 NVL `nvidia-smi` log, 3,947 training batches (`2:42:15`, loss `0.8966`), 535 validation batches (`11:39`, loss `0.7106`), the post-save `shutil` `NameError`, and `Answer: LLM`; `Florence2_LoRA_ObjectDetection.ipynb` saved outputs contain the 17 March 2025 A100 80 GB log, `1,929,928 / 272,733,896 = 0.7076%` trainable parameters (recomputed), all 30 epochs of training and validation losses (`68/68` and `6/6` batches), `map50_95: 0.88` / `map50: 0.95` / `map75: 0.93`, `adapter_model.safetensors` (`7,747,264` bytes), and 8 reloaded detections (`5` `box`, `2` `wheel`, `1` `dog`); `train-task.md` contains all 7 `<BIRD_OD>` epochs (`144/144` train, `35/35` val, train loss `3.4285` to `2.1209`, val loss `2.6094` to `2.3098`); `docs/EXPLANATION.md` and `docs/EXPLANATION_CN.md` retain the 17 July 2024 A100 80 GB run metrics (`1974/1974`, `1.8126`, `0.7708`) and zero-shot outputs |
| `TestPureLogicHelpers` | 3 | `annotation_to_od_style` extracted via `ast` from `train-task.md` converts `[x1, y1, w, h]` into `<loc x1 y1 x2 y2>`, falls back to `"object"` when labels are short, and returns `"no_bbox"` on empty or invalid input; all 5 saved `annotations.jsonl` rows in LoRA cell 23 parse as valid JSON with `prefix == "<OD>"` and 1000-bin coordinates in `[0, 999]` (`x1 < x2`, `y1 < y2`); both full fine-tuning reload paths check and patch `vision_config.model_type = 'davit'` |
| `TestBookReferencedFilesAndAssets` | 3 | exact book-cited filenames (`README.MD` uppercase, `README-CN.md`, both `.ipynb` files, `intro.md`, `train-task.md`, `requirements.txt`) and `docs/` pages exist and are non-empty; `intro.md` includes paper figures (`images/wx-*.png`) and key terms (`232`, `771`, `FLD-5B`, `DaViT`) and `requirements.txt` lists core packages; every local image referenced in `README.MD` and `README-CN.md` exists and is non-empty |

## What is not tested

- **Live model execution and downloads**: neither notebook is executed during offline testing, so Hugging Face Hub availability, Roboflow API authentication, CUDA kernel compilation (`flash_attn`), and runtime GPU memory are not verified here.
- **Newer dependency versions**: both notebooks ran on `transformers<4.50` and emitted a warning that `Florence2LanguageForConditionalGeneration` does not inherit from `GenerationMixin` (breaking `.generate()` from `transformers` v4.50 onward). Compatibility with `transformers>=4.50` or `supervision>=0.31.0` (which removes `Detections.from_lmm`) is not tested.
- **Unrecorded metrics**: zero-shot per-image latency, DocVQA ANLS accuracy, peak VRAM during the H100 full fine-tuning and A100 LoRA runs, and GPU hardware/mAP for `train-task.md` were not logged in the original runs and cannot be verified offline.
