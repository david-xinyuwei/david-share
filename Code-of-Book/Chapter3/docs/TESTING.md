# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page says what each check in `Code-of-Book/Chapter3` proves, how to run the offline test suite, what each test class asserts, and what is not tested offline.

## The two checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3 standard library only | `Text_Classification_Sentiment_Analysis.ipynb` is valid nbformat 4.4 JSON with 49 cells (23 code, 26 markdown) and 0 saved outputs; all 23 code cells parse as Python once `%`/`!` magics are replaced; the extracted `postprocessing` helper maps label IDs `0`/`1` to `negative`/`positive`; `requirements.txt` lists the 6 non-NeMo packages imported by the notebook; all configuration numbers reported in `README.md` and `README-CN.md` match the notebook and `requirements.txt` | that NeMo installs cleanly on `BRANCH = 'main'`, that SST-2 downloads, or that GPU training and ONNX export converge |
| Live notebook execution | Run `Text_Classification_Sentiment_Analysis.ipynb` top to bottom | NVIDIA GPU with CUDA (or Google Colab), Linux/WSL shell tools (`wget`, `unzip`, `sed`, `head`), internet access, NeMo + `requirements.txt` | end-to-end SST-2 preprocessing, `bert-base-uncased` fine-tuning, checkpoint evaluation, NeMo `classifytext` inference, and `trained-model.onnx` inference with ONNX Runtime | not executed by the offline suite and not saved in the repository notebook |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

The 18 tests run with no GPU, no internet access, and no third-party packages installed. Measured on 2026-12-09 on a Windows 11 VM with Python 3.13.17: 3 runs of `python -m unittest discover -s tests -v` took 0.22 s to 0.24 s, Python start-up included.

| Test class | Tests | What it asserts |
|---|---|---|
| `TestNotebookStructure` | 4 | `Text_Classification_Sentiment_Analysis.ipynb` is valid nbformat 4.4 JSON with 49 cells (23 code, 26 markdown); metadata records `accelerator = "GPU"`, Python `3.8.12`, and `colab.private_outputs = true`; all 23 code cells have empty `outputs` and `execution_count = None`; cell 15 stays stored as a Markdown cell in the untouched original |
| `TestCodeCellsSyntaxAndPureLogic` | 3 | all 23 code cells pass `ast.parse` after replacing `%`/`!` magic lines with indented `pass`; cell 48 defines `to_numpy`, `postprocessing`, and `create_infer_dataloader`; the extracted `postprocessing` function maps `[0, 1, 0, 1]` with `{"0": "negative", "1": "positive"}` to `["negative", "positive", "negative", "positive"]` |
| `TestNotebookConfigurationAndPipeline` | 6 | cell 0 pins `BRANCH = 'main'` and cell 14 fetches `text_classification_config.yaml`; cells 7, 10 and 11 download `SST-2.zip`, strip headers with `sed 1d` and preview 5 lines; training uses `num_classes = 2`, `bert-base-uncased`, `devices = 1`, `max_epochs = 1`, `strategy = 'auto'`, `trained-model.nemo` and `trained-model.onnx`; evaluation uses `batch_size = 64`, `num_samples = -1` and native inference runs 3 queries (`max_seq_length = 512`); cell 42 CLI example uses `max_epochs = 50` and `devices = 2`; cells 46 and 48 export ONNX and run `CPUExecutionProvider` on 4 queries with 3 input tensors and `num_workers = 2` |
| `TestRequirementsFile` | 2 | `requirements.txt` lists exactly 6 unique non-NeMo packages (`numpy`, `omegaconf`, `onnxruntime`, `pytorch_lightning`, `torch`, `wget`); every listed package is imported directly by a notebook code cell |
| `TestEvidenceNumberParity` | 3 | every count and configuration number extracted from the notebook and `requirements.txt` (`49`, `23`, `26`, `0`, `6`, `4.4`, `3.8.12`, `3`, `2`, `5`, `64`, `50`, `512`, `4`) appears in `README.md` (`## Results`) and `README-CN.md` (`## 实现效果`); both README pages name the book and Chapter 3 and state that 0 cells hold saved outputs |

## What is not tested offline

- **NeMo installation and API compatibility.** Cell 0 installs `NVIDIA/NeMo` from `BRANCH = 'main'`, which changes upstream over time. The offline suite does not install NeMo or verify that current `main` still exposes `nemo.collections.nlp.models.text_classification`.
- **Dataset download and Unix shell magics.** Cells 7, 10 and 11 invoke `wget`, `unzip`, `sed` and `head` against `https://dl.fbaipublicfiles.com/glue/data/SST-2.zip`. The offline suite performs no network calls and executes no shell commands.
- **Model training, accuracy and ONNX export.** No GPU training, validation scoring, checkpoint loading, or ONNX Runtime session execution runs offline; the repository notebook itself stores 0 execution outputs.
