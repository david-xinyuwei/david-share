# BERT Sentiment Analysis on SST-2 with NVIDIA NeMo and ONNX Runtime (Book Chapter 3)

[![Model](https://img.shields.io/badge/model-bert--base--uncased%20%C2%B7%20NVIDIA%20NeMo-0078D4)](#results)
[![Dataset](https://img.shields.io/badge/dataset-SST--2%20(GLUE)-0078D4)](#result-2-sst-2-download-and-nemo-tsv-preprocessing)
[![Book](https://img.shields.io/badge/book-China%20Machine%20Press%202024%20%C2%B7%20Ch.%203-0078D4)](../README.md)
[![Offline tests](https://img.shields.io/badge/offline%20tests-18%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

This folder holds the companion notebook for Chapter 3, *GPU pooling: building the compute foundation for large language models* (GPU池化——构建大语言模型算力基础), of [*The Principles, Training and Applications of Large Language Models — Based on GPT*](../README.md) (China Machine Press, September 2024, 272 pages; [Douban listing](https://book.douban.com/subject/37196036/)). It provides an NVIDIA NeMo GPU training and inference workload — fine-tuning `bert-base-uncased` on the [Stanford Sentiment Treebank (SST-2)](https://nlp.stanford.edu/sentiment/index.html) dataset and running inference through both NeMo and ONNX Runtime — so readers can inspect and execute every step of the pipeline. The files in this folder answer 4 questions:

1. What is inside the companion notebook, what packages does it require, and what execution outputs are saved in it?
2. How does the notebook fetch SST-2 and convert it into the TSV format required by NeMo `TextClassificationModel`?
3. Which pretrained model, training parameters, checkpoint paths and evaluation settings are configured for fine-tuning and native NeMo inference?
4. How is the trained model exported and executed with ONNX Runtime?

The answers are under [Results](#results). Verification scope and offline checks are documented in [`docs/TESTING.md`](docs/TESTING.md) and implemented in [`tests/test_offline.py`](tests/test_offline.py). To verify the files locally or run the notebook on a GPU machine, follow [Steps](#steps).

Four things to know before you start:

- **No saved execution outputs.** [`Text_Classification_Sentiment_Analysis.ipynb`](Text_Classification_Sentiment_Analysis.ipynb) sets `colab.private_outputs: true` and stores 0 cells with saved outputs. No training loss, validation accuracy, predicted labels or run duration are recorded in this folder.
- **Book era and upstream drift (as of September 2024).** The notebook metadata records Python `3.8.12`, cell 0 installs `NVIDIA/NeMo` from `BRANCH = 'main'`, and cell 44's commented source-build snippet references ONNX Runtime `v1.8.0`. Because NeMo's `main` branch has evolved since the book's publication in [September 2024](../README.md), pin `BRANCH` to a NeMo release that still exposes `nemo.collections.nlp.models.text_classification` and `examples/nlp/text_classification/conf/text_classification_config.yaml`. The notebook was first committed on 1 September 2024 ([`4a0fffcd`](https://github.com/david-xinyuwei/david-share/commit/4a0fffcd81b366b9e97b1a11a75b848d2bcc513a), in the earlier history kept by the tag [`audio-assets-v1`](https://github.com/david-xinyuwei/david-share/tree/audio-assets-v1)).
- **Environment assumptions.** Cells 7, 10 and 11 call Unix shell commands (`wget`, `unzip`, `sed`, `ls`, `head`), targeting Linux, WSL or Google Colab with an NVIDIA GPU and CUDA; cell 33's `%tensorboard` extension runs only in Google Colab.
- **Unmodified quirks in the original notebook.** Kept unchanged to preserve the book's companion file: cell 15 stores `print(OmegaConf.to_yaml(config))` as a Markdown cell instead of a code cell; cell 16 prose writes `0-positive and 1-negative` while cell 5's SST-2 examples and cell 48's code map `{"0": "negative", "1": "positive"}`; cell 18 prose names `classes_num` / `file_name` while cells 17 and 19 set `num_classes` / `file_path`; cell 38 prose says `model.infer()` while cell 41 calls `infer_model.classifytext(...)`; cell 42 contains filename typos (`text_classifciation_with_bert.py`, `text_classifciation_config.py`, `--config-name==`).

## Results

4 results, in the order of the notebook pipeline:

1. [Notebook structure, dependencies and saved outputs](#result-1-notebook-structure-dependencies-and-saved-outputs): 49 cells (23 code, 26 markdown, nbformat 4.4, recorded Python 3.8.12), 6 non-NeMo packages in [`requirements.txt`](requirements.txt) plus NeMo from `BRANCH = 'main'`, and 0 cells with saved outputs.
2. [SST-2 download and NeMo TSV preprocessing](#result-2-sst-2-download-and-nemo-tsv-preprocessing): unpacks 3 files (`train.tsv`, `dev.tsv`, `test.tsv`) from `SST-2.zip`, strips headers on 2 labelled splits with `sed 1d`, and previews 5 lines with `head -n 5`.
3. [BERT fine-tuning, evaluation and native NeMo inference settings](#result-3-bert-fine-tuning-evaluation-and-native-nemo-inference-settings): fine-tunes `bert-base-uncased` with `num_classes = 2`, `devices = 1`, `max_epochs = 1` (cell 42 CLI example: `max_epochs = 50`, `devices = 2`), evaluates `dev_nemo_format.tsv` at `batch_size = 64` (`num_samples = -1`), and runs `classifytext` on 3 sample queries (`max_seq_length = 512`).
4. [ONNX export and ONNX Runtime inference pipeline](#result-4-onnx-export-and-onnx-runtime-inference-pipeline): exports `trained-model.onnx` and executes `onnxruntime.InferenceSession` on `CPUExecutionProvider` for 4 sample queries (`max_seq_length = 512`, `num_workers = 2`) across 3 input tensors, mapping `argmax` with `{"0": "negative", "1": "positive"}`.

Where they come from: all 4 results are extracted directly from [`Text_Classification_Sentiment_Analysis.ipynb`](Text_Classification_Sentiment_Analysis.ipynb) (first committed on 1 September 2024, [`4a0fffcd`](https://github.com/david-xinyuwei/david-share/commit/4a0fffcd81b366b9e97b1a11a75b848d2bcc513a)) and [`requirements.txt`](requirements.txt) (updated 7 December 2026), and verified offline by the 18 unit tests in [`tests/test_offline.py`](tests/test_offline.py) (details in [`docs/TESTING.md`](docs/TESTING.md)). Because the notebook keeps 0 saved outputs, no empirical accuracy, loss or latency is claimed.

### Result 1: notebook structure, dependencies and saved outputs

[`Text_Classification_Sentiment_Analysis.ipynb`](Text_Classification_Sentiment_Analysis.ipynb) is an unexecuted NVIDIA NeMo tutorial copy paired with [`requirements.txt`](requirements.txt). All 23 code cells parse cleanly as Python once `%` and `!` notebook magics are replaced (`tests/test_offline.py`).

| Notebook inspection item | Value in this folder |
|---|---|
| File format and cell count | nbformat 4.4; 49 cells total (23 code cells, 26 markdown cells) |
| Saved outputs and execution counts | 0 cells with saved outputs (`colab.private_outputs: true`); all 23 code cells have `execution_count: null` |
| Recorded metadata | `accelerator: "GPU"`, kernel `Python 3 (ipykernel)`, `language_info.version: "3.8.12"` |
| Non-NeMo packages in `requirements.txt` | 6 packages: `numpy`, `omegaconf`, `onnxruntime`, `pytorch_lightning`, `torch`, `wget` |
| NeMo install source (cell 0) | `BRANCH = 'main'`, installed via `pip install git+https://github.com/NVIDIA/NeMo.git@$BRANCH#egg=nemo_toolkit[nlp]` |

Limit: static inspection verifies notebook JSON integrity, Python syntax and dependency coverage, not live package resolution on current NeMo `main`.

### Result 2: SST-2 download and NeMo TSV preprocessing

Cells 4 to 11 fetch [SST-2](https://nlp.stanford.edu/sentiment/index.html) from the [GLUE Benchmark](https://gluebenchmark.com/tasks) archive and reformat it for NeMo's [TextClassificationModel](https://github.com/NVIDIA/NeMo/blob/stable/nemo/collections/nlp/models/text_classification/text_classification_model.py), which expects headerless `[sentence][TAB][label]` rows.

```text
Cell 7:  wget https://dl.fbaipublicfiles.com/glue/data/SST-2.zip
         unzip -o SST-2.zip -d DATA_DIR
         -> 3 extracted files: train.tsv, dev.tsv, test.tsv

Cell 10: sed 1d DATA_DIR/SST-2/train.tsv > DATA_DIR/SST-2/train_nemo_format.tsv
         sed 1d DATA_DIR/SST-2/dev.tsv   > DATA_DIR/SST-2/dev_nemo_format.tsv
         ls -l DATA_DIR/SST-2

Cell 11: head -n 5 DATA_DIR/SST-2/train_nemo_format.tsv
         head -n 5 DATA_DIR/SST-2/test.tsv
```

Cell 9 notes that `train.tsv` and `dev.tsv` carry a single header line removed by `sed 1d`, while `test.tsv` uses a different layout without ground-truth labels. Dataset row counts and download times are not recorded in the notebook.

### Result 3: BERT fine-tuning, evaluation and native NeMo inference settings

Cells 14 to 42 configure a pretrained [BERT](https://arxiv.org/pdf/1810.04805.pdf) encoder plus `[CLS]` classification head using `text_classification_config.yaml` loaded via `OmegaConf`, train with PyTorch Lightning (`pl.Trainer`) and NeMo `exp_manager`, evaluate the best checkpoint, and run native `classifytext` inference.

| Pipeline stage | Parameter | Value in notebook |
|---|---|---|
| Config download (cell 14) | `MODEL_CONFIG` / `CONFIG_DIR` | `text_classification_config.yaml` under `WORK_DIR/configs/` |
| Dataset and artifacts (cells 17, 19) | `num_classes` / `save_to` / `export_to` | `2` / `trained-model.nemo` / `trained-model.onnx` |
| Pretrained backbone (cell 29) | `pretrained_model_name` | `bert-base-uncased` |
| Trainer (cells 23, 26) | `accelerator` / `devices` / `strategy` / `max_epochs` | `'gpu'` if CUDA else `'cpu'` / `1` / `'auto'` / `1` (logs default to `./nemo_experiments`) |
| Checkpoint evaluation (cell 37) | `file_path` / `batch_size` / `shuffle` / `num_samples` | `dev_nemo_format.tsv` / `64` / `False` / `-1` (single-device `strategy = 'auto'`) |
| Native NeMo inference (cell 41) | `queries` / `batch_size` / `max_seq_length` | 3 sample queries / `3` / `512` via `infer_model.classifytext(...)` |
| CLI script example (cell 42) | `num_classes` / `max_epochs` / `devices` / `accelerator` | `2` / `50` / `2` / `'gpu'` |

Limit: `trainer.fit(model)`, `eval_trainer.test(...)` and `classifytext(...)` have no saved outputs in the notebook; training duration, validation loss and accuracy are not recorded.

### Result 4: ONNX export and ONNX Runtime inference pipeline

Cells 44 to 48 install `onnxruntime`, export `trained-model.onnx` via `model.export(config.export_to)` (cell 46), and execute CPU inference in cell 48 with three helper functions (`to_numpy`, `postprocessing`, `create_infer_dataloader`).

```text
Cell 46: model.export(config.export_to)  # config.export_to = 'trained-model.onnx'

Cell 48: queries = 4 sample movie-review strings
         TextClassificationDataset(..., max_seq_length=512)
         DataLoader(..., batch_size=len(queries), shuffle=False, num_workers=2, pin_memory=True, drop_last=False)
         onnxruntime.InferenceSession('trained-model.onnx', providers=['CPUExecutionProvider'])
         ort_inputs = {input_0: input_ids, input_1: input_mask, input_2: input_type_ids}  # 3 tensors
         preds = tensor2list(torch.argmax(logits, dim=-1))
         postprocessing(preds, {"0": "negative", "1": "positive"})
```

The offline test suite extracts `postprocessing` from cell 48's AST and verifies label mapping on `[0, 1, 0, 1]` -> `["negative", "positive", "negative", "positive"]`. Live ONNX export and ONNX Runtime inference outputs are not recorded in the notebook.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests: the 18 `unittest` tests (step 1) | your machine, Python 3 standard library only; measured with Python 3.13.17 on Windows | under 1 second: 235, 327 and 420 milliseconds in 3 runs on 8 December 2026, Python start-up included | no Azure charge |
| Package installation and Jupyter (step 2) | an NVIDIA GPU with CUDA on Linux or WSL, or Google Colab with the GPU runtime; GPU model not recorded | not recorded | no price: GPU model and VM size not recorded |
| NeMo installation, SST-2 download and TSV preprocessing (step 3, cells 0 to 11) | same as step 2 | not recorded | no price: GPU model and VM size not recorded |
| Fine-tuning `bert-base-uncased` for 1 epoch, evaluation and native NeMo inference (step 4, cells 14 to 41) | same as step 2, on 1 device (`devices = 1`) | not recorded | no price: GPU model and VM size not recorded |
| ONNX export and ONNX Runtime inference on 4 sample queries (step 5, cells 44 to 48) | same as step 2; ONNX Runtime runs on the CPU (`CPUExecutionProvider`) | not recorded | no price: GPU model and VM size not recorded |

Where these come from: the offline-test times were measured on 8 December 2026 by running the step 1 command `python -m unittest discover -s tests -v` 3 times on the 18 tests of [`tests/test_offline.py`](tests/test_offline.py); `unittest` itself reported 25 to 41 milliseconds for the tests. The other rows come from [`Text_Classification_Sentiment_Analysis.ipynb`](Text_Classification_Sentiment_Analysis.ipynb): it keeps 0 saved outputs and no execution counts, so no run time is recorded, and its metadata names the hardware only as `accelerator: "GPU"`. Prices would come from the Azure Retail Prices API (Linux pay-as-you-go, read 8 December 2026), but this folder records no Azure VM size or region, so no row is priced. The table does not include storage, network traffic or idle time.

## Steps

These steps verify the chapter files offline first and then run the notebook on a GPU environment.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | sparse-clone this folder and run the 18 offline tests | `git clone`, `python -m unittest discover -s tests -v` | under 1 second for tests ([docs/TESTING.md](docs/TESTING.md)) |
| 2 | GPU Linux, WSL or Google Colab | install the 6 non-NeMo packages and open Jupyter | `pip install -r requirements.txt` | not recorded |
| 3 | inside the notebook (cells 0 to 11) | install NeMo from `BRANCH`, download `SST-2.zip` and strip TSV headers | run cells 0 to 11 in order | not recorded |
| 4 | inside the notebook (cells 14 to 41) | download config, fine-tune `bert-base-uncased` for 1 epoch, evaluate and run native inference | run cells 14 to 41 in order | not recorded |
| 5 | inside the notebook (cells 44 to 48) | export `trained-model.onnx` and run ONNX Runtime inference on 4 sample queries | run cells 44 to 48 in order | not recorded |

Prerequisites:

- **Offline tests (step 1).** Python 3 standard library only; no GPU, CUDA or network access required. Verified with Python 3.13 ([docs/TESTING.md](docs/TESTING.md)).
- **Notebook execution (steps 2 to 5).** An NVIDIA GPU with CUDA (or Google Colab with GPU runtime enabled), Linux/WSL shell utilities (`wget`, `unzip`, `sed`, `ls`, `head`), internet access to GitHub (`NVIDIA/NeMo`), `dl.fbaipublicfiles.com` (SST-2) and Hugging Face (`bert-base-uncased`), plus the packages in [`requirements.txt`](requirements.txt) and `nemo_toolkit[nlp]`.
- **NeMo branch compatibility.** Cell 0 sets `BRANCH = 'main'`. Because the notebook was written for the [September 2024 book](../README.md) (metadata Python `3.8.12`), adjust `BRANCH` to a NeMo tag that retains `nemo.collections.nlp.models.text_classification` if current `main` has removed or renamed it.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Code-of-Book/Chapter3
cd Code-of-Book/Chapter3
python -m unittest discover -s tests -v
```

Expected tail of the offline test output:

```text
Ran 18 tests in <n>s

OK
```

### 2. Install packages and open the notebook

On a Linux/WSL GPU host (or skip directly to Google Colab and upload `Text_Classification_Sentiment_Analysis.ipynb`):

```bash
pip install -r requirements.txt
jupyter notebook Text_Classification_Sentiment_Analysis.ipynb
```

If running locally outside Colab and Jupyter reports missing `IProgress`, run cell 1 (`pip install ipywidgets` and `jupyter nbextension enable --py widgetsnbextension`) and restart the kernel.

### 3. Run SST-2 preprocessing, training, evaluation and ONNX export

Execute the code cells in [`Text_Classification_Sentiment_Analysis.ipynb`](Text_Classification_Sentiment_Analysis.ipynb) from cell 0 through cell 48 in order. Key expected milestones defined by the notebook code:

```text
Cell 10: DATA_DIR/SST-2/train_nemo_format.tsv and DATA_DIR/SST-2/dev_nemo_format.tsv created
Cell 11: Contents (first 5 lines) of train.tsv:
         Contents (first 5 lines) of test.tsv:
Cell 14: Config file downloaded!
         WORK_DIR/configs/text_classification_config.yaml
Cell 35: trained-model.nemo saved in the working directory
Cell 41: The prediction results of some sample queries with the trained model:
         (3 Query / Predicted label pairs)
Cell 46: trained-model.onnx exported in the working directory
Cell 48: The prediction results of some sample queries with the trained model:
         (4 Query / Predicted label pairs mapped to negative or positive)
```

Exact loss, accuracy and runtime values are not recorded in this repository because the companion notebook contains 0 saved outputs.

### If a step stops

| You see | Do |
|---|---|
| `ImportError: IProgress not found. Please update jupyter and ipywidgets.` (cell 1 comment) | run cell 1 (`pip install ipywidgets` and `jupyter nbextension enable --py widgetsnbextension`), then restart the Jupyter kernel |
| `To use tensorboard, please use this notebook in a Google Colab environment.` (cell 33) | normal outside Google Colab; launch `tensorboard --logdir ./nemo_experiments` from a separate terminal if you want TensorBoard locally |
| `wget`, `unzip`, `sed`, `ls` or `head` command not found (cells 7, 10, 11) | run the notebook in Linux, WSL or Google Colab rather than native Windows `cmd`/PowerShell |
| NeMo import error or 404 when fetching `text_classification_config.yaml` (cells 0, 2, 14) | replace `BRANCH = 'main'` in cell 0 with a NeMo release tag that includes `nemo.collections.nlp.models.text_classification` and `examples/nlp/text_classification/conf/text_classification_config.yaml`, then reinstall and restart the kernel |
| Cell 15 renders as text instead of printing `config` | cell 15 is stored as a Markdown cell in the original notebook; change its cell type to Code if you want to print `OmegaConf.to_yaml(config)` |
| `exp_manager` error when re-running cell 26, or multi-GPU failure in cell 37 | keep `trainer = pl.Trainer(**config.trainer)` inside cell 26 (the experiment manager cannot be attached twice to one trainer) and keep single-device `strategy = 'auto'` in cell 37 |
| Confusion between cell 16 (`0-positive and 1-negative`) and cell 48 (`{"0": "negative", "1": "positive"}`) | follow SST-2 standard labels and cell 48's code (`0 = negative`, `1 = positive`), which also match the SST-2 examples in cell 5 |
| Cell 42 CLI example fails with missing file or bad flag (`text_classifciation_with_bert.py`, `--config-name==`) | fix the typos from cell 42 to `text_classification_with_bert.py` and single `=` in `--config-name=PATH_TO_CONFIG_FILE` |

