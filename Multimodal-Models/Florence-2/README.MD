# Florence-2 Zero-Shot Vision Tasks, Full Fine-Tuning on DocVQA, and LoRA Object Detection

[![Model](https://img.shields.io/badge/model-Florence--2--base--ft%20(0.23B)%20%C2%B7%20large--ft%20(0.77B)-0078D4)](#purpose)
[![Hardware](https://img.shields.io/badge/hardware-H100%20NVL%2094%20GB%20%C2%B7%20A100%2080%20GB-0078D4)](#results)
[![Measured](https://img.shields.io/badge/measured-2024--07--06%20%C2%B7%202024--07--17%20%C2%B7%202025--03--11%20%C2%B7%202025--03--17-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-15%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Computer vision teams often maintain separate models for image captioning, object detection, phrase grounding, and OCR, then rebuild training pipelines when they need domain-specific document VQA or custom object classes. This companion folder for *Edge-Side AI: Training, Optimizing and Deploying Small Models* (China Machine Press, 2026), [Chapter 4 (§4.3 and §4.3.3)](../../Code-of-Book-Edge-AI/Chapter4-Fine-Tuning/README.md#book-listings-and-project-snapshots), evaluates Microsoft **Florence-2** (`Florence-2-base-ft` at 0.23B parameters and `Florence-2-large-ft` at 0.77B parameters) across zero-shot inference, full fine-tuning, LoRA fine-tuning, and custom task-prompt training to answer 4 questions:

1. Which zero-shot vision tasks does `microsoft/Florence-2-large-ft` handle through prompt tokens alone, and how much GPU memory does it take?
2. What loss, training time, and GPU memory result from 1 epoch of full fine-tuning on `HuggingFaceM4/DocumentVQA`?
3. How accurate is LoRA fine-tuning (`r=8`) of `microsoft/Florence-2-base-ft` on a custom 2-class object detection dataset (`box` and `wheel`), and does it retain zero-shot detection?
4. Can full fine-tuning teach `microsoft/Florence-2-large` a brand-new task prompt (`<BIRD_OD>`) on a small local CSV dataset?

The answers are under [Results](#results), and a side-by-side summary of the two main training paths is under [Full Fine-Tuning vs LoRA Fine-Tuning](#full-fine-tuning-vs-lora-fine-tuning). The original step-by-step guide with all 16 screenshots is preserved in [`docs/EXPLANATION.md`](docs/EXPLANATION.md), the Florence-2 paper architecture and FLD-5B reading notes live in [`intro.md`](intro.md), the custom `<BIRD_OD>` script and log live in [`train-task.md`](train-task.md), and offline verification details live in [`docs/TESTING.md`](docs/TESTING.md). To reproduce the notebooks or run the offline suite, follow [Steps](#steps).

<img src="images/wx-3114cde0f93a.png" width="900" alt="Microsoft Florence-2 paper Figure 2 showing the unified sequence-to-sequence architecture: an input image passes through the Image Encoder to produce visual embeddings, five multi-task prompts become text + location embeddings, both feed Transformer Encoders and Transformer Decoders, and the output is text + location tokens: a detailed caption, boxes such as person (0.41, 0.15, 0.63, 0.73) and car (0.58, 0.26, 0.89, 0.61), a grounded phrase, a region description, and a polygon (0.48, 0.19, 0.48, 0.18, 0.49, 0.17, ...).">

What the figure shows: Florence-2 routes every vision task through one image encoder and one Transformer encoder-decoder. A task prompt selects the output format: plain text for a caption or a region description, or location tokens for boxes and polygons, which the figure prints as coordinates such as `person (0.41, 0.15, 0.63, 0.73)`. This is Figure 2 from the official Microsoft Florence-2 paper ([arXiv:2311.06242](https://arxiv.org/abs/2311.06242)), also discussed in [`intro.md`](intro.md); the paper text there, not the figure, says that the image encoder is DaViT, that all tasks share one set of weights, that coordinates are quantized into 1000 bins (`<loc_0>` to `<loc_999>`), and that OCR uses quad boxes.

4 things to know before you start:

- **Dates of the measured runs**: the zero-shot CV tests ran on H100 NVL and were finished by 6 July 2024 (`images/gpu.jpg`), and the A100 80 GB DocVQA run is dated 17 July 2024 (`images/gpu2.jpg`, taken during training); [`Florence_2_Full_Fine_tunning.ipynb`](Florence_2_Full_Fine_tunning.ipynb) ran on 11 March 2025 on H100 NVL; [`Florence2_LoRA_ObjectDetection.ipynb`](Florence2_LoRA_ObjectDetection.ipynb) ran on 17 March 2025 on A100 80 GB; the run date and GPU for [`train-task.md`](train-task.md) were not recorded.
- **Dependency compatibility (as of March 2025)**: both notebooks ran with `trust_remote_code=True` on `transformers<4.50` and logged a `FutureWarning` that `Florence2LanguageForConditionalGeneration` does not inherit from `GenerationMixin`, which breaks `.generate()` from `transformers` v4.50 onward; `transformers.AdamW` and `supervision` `Detections.from_lmm` (removed in `supervision-0.31.0`) also emit deprecation warnings.
- **Unmodified book-cited files**: every filename cited in the book (`Florence_2_Full_Fine_tunning.ipynb`, `Florence2_LoRA_ObjectDetection.ipynb`, `intro.md`, `train-task.md`, `requirements.txt`, `README.MD`) is kept as printed, including known quirks documented under [If a step stops](#if-a-step-stops) (`param.is_trainable = False` instead of `requires_grad`, a missing `import shutil` after checkpoint save, and the `YOUR_ROBOFLOW_API_KEY` placeholder).
- **What the numbers cover**: offline tests verify notebook JSON, AST syntax, pure helper logic, and saved-output parity without a GPU; DocVQA ANLS benchmark accuracy, per-image zero-shot latency, and peak VRAM for the H100 full fine-tuning and A100 LoRA runs were not recorded.

## Results

4 results, in the order of the work:

1. [Zero-shot CV tasks run within 11,217 MiB on H100 NVL](#result-1-zero-shot-cv-tasks-run-within-11217-mib-on-h100-nvl): `microsoft/Florence-2-large-ft` (0.77B) executed 9 prompt tokens across 5 CV task families; loading it was estimated at 3.46 GB in float32, and 11,217 MiB were in use after all zero-shot tests.
2. [Full fine-tuning on DocumentVQA lowers loss on H100 NVL and A100 80 GB](#result-2-full-fine-tuning-on-documentvqa-lowers-loss-on-h100-nvl-and-a100-80-gb): 1 epoch on `HuggingFaceM4/DocumentVQA` finished in 2:42:15 (3,947 batches, average training loss 0.8966, validation loss 0.7106 across 535 batches) on H100 NVL, and in 2:49:29 (1,974 batches, average training loss 1.8126, validation loss 0.7708 across 268 batches, 75,763 MiB VRAM) on A100 80 GB.
3. [LoRA object detection reaches 0.95 mAP@50 with 0.7076% trainable parameters](#result-3-lora-object-detection-reaches-095-map50-with-07076-trainable-parameters): tuning 1,929,928 of 272,733,896 parameters (0.7076%) on `microsoft/Florence-2-base-ft` for 30 epochs reduced training loss from 6.3805 to 1.4797 and achieved 0.88 mAP@50:95, 0.95 mAP@50, and 0.93 mAP@75 with a 7,747,264-byte adapter file.
4. [Custom task-prompt fine-tuning learns BIRD_OD in 7 epochs](#result-4-custom-task-prompt-fine-tuning-learns-bird_od-in-7-epochs): training `microsoft/Florence-2-large` with frozen `vision_tower` on 144 training batches and 35 validation batches lowered training loss from 3.4285 to 2.1209 and validation loss from 2.6094 to 2.3098.

Where they come from: Result 1 and the A100 80 GB portion of Result 2 come from the July 2024 runs recorded in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) and the `nvidia-smi` screenshots under `images/` (dated 6, 17 and 18 July 2024). The H100 NVL portion of Result 2 comes from the saved cell outputs of [`Florence_2_Full_Fine_tunning.ipynb`](Florence_2_Full_Fine_tunning.ipynb) (11 March 2025). Result 3 comes from the saved cell outputs of [`Florence2_LoRA_ObjectDetection.ipynb`](Florence2_LoRA_ObjectDetection.ipynb) (17 March 2025). Result 4 comes from the training and inference logs in [`train-task.md`](train-task.md). Paper architecture background is in [`intro.md`](intro.md), and every quoted metric is cross-checked offline in [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: Zero-shot CV tasks run within 11,217 MiB on H100 NVL

In tests finished by 6 July 2024 on 1 × `NVIDIA H100 NVL` (Driver 535.183.01, CUDA 12.2; the Python version is not recorded), `microsoft/Florence-2-large-ft` (0.77B) was evaluated with `max_new_tokens=1024`, `do_sample=False`, and `num_beams=3` across 9 prompt tokens spanning 5 task families. Loading the model was estimated at 3.46 GB in float32 (`images/2.png` is an estimate table, not an `nvidia-smi` reading; it also lists 13.83 GB for training with Adam); after finishing all zero-shot tests, VRAM usage stood at 11,217 MiB of 95,830 MiB (`11,052 MiB` Python process, `images/gpu.jpg`).

| Task family | Prompt tokens tested | Sample output from the tests finished by 6 July 2024 | Full examples |
|---|---|---|---|
| Image captioning | `<CAPTION>`, `<DETAILED_CAPTION>`, `<MORE_DETAILED_CAPTION>` | `'A bee is sitting on a pink flower.'` (`bee.jpg`); `'A man in a tuxedo sitting at a piano.'` (`zhou.jpeg`) | [`docs/EXPLANATION.md`](docs/EXPLANATION.md#genarate-caption-from-the-images) |
| Dense region captioning and proposals | `<DENSE_REGION_CAPTION>`, `<REGION_PROPOSAL>` | Region bounding boxes and descriptions on `bee.jpg` and `zhou.jpeg` | [`docs/EXPLANATION.md`](docs/EXPLANATION.md#dense-region-caption-and-region_proposa) |
| Phrase grounding | `<CAPTION_TO_PHRASE_GROUNDING>` | Grounded `"A green car parked in front of a yellow building."` on `car.jpg` (snippet uses `microsoft/Florence-2-large`) | [`docs/EXPLANATION.md`](docs/EXPLANATION.md#caption-to-phrase-grounding) |
| Object detection | `<OD>` | 4 boxes on `zhou.jpeg`: `human face`, `person`, `suit`, `tie`; multi-person boxes on `city.jpg` | [`docs/EXPLANATION.md`](docs/EXPLANATION.md#bounding-boxes) |
| OCR and region OCR | `<OCR>`, `<OCR_WITH_REGION>` | Transcribed and boxed lines of handwritten letter `letter.jpg` (`26th May, 2010Dear Evie...`) | [`docs/EXPLANATION.md`](docs/EXPLANATION.md#ocr-test) |

Recorded `<OD>` output on `zhou.jpeg`:

```text
{'<OD>': {'bboxes': [[220.4290008544922, 84.06000518798828, 312.9389953613281, 197.82000732421875], [69.86100006103516, 24.660001754760742, 363.34100341796875, 359.46002197265625], [71.13700103759766, 162.1800079345703, 358.875, 359.46002197265625], [222.34300231933594, 207.54000854492188, 279.76300048828125, 239.94000244140625]], 'labels': ['human face', 'person', 'suit', 'tie']}}
```

<img src="images/zhou1.jpeg" width="900" alt="Zero-shot Florence-2-large-ft object detection output on zhou.jpeg showing 4 red bounding boxes labeled person, human face, suit, and tie.">

<img src="images/letter1.jpg" width="900" alt="Zero-shot Florence-2-large-ft OCR with region output on letter.jpg showing colored polygon boxes and recognized text lines over a handwritten English letter dated 26th May 2010.">

Limits: per-image inference latency was not logged; `<OCR>` made minor spelling slips on cursive handwriting (for example `Louure` instead of `Louvre`), and `Microsoft AI Day` appeared as `Microsoft Al Day` in `<CAPTION>`.

### Result 2: Full fine-tuning on DocumentVQA lowers loss on H100 NVL and A100 80 GB

Two 1-epoch full fine-tuning runs on `HuggingFaceM4/DocumentVQA` (`AdamW`, `lr=1e-6`, linear LR decay, no warmup) are recorded in this project: the primary notebook run on 11 March 2025 ([`Florence_2_Full_Fine_tunning.ipynb`](Florence_2_Full_Fine_tunning.ipynb)) and an earlier run on 17 July 2024 ([`docs/EXPLANATION.md`](docs/EXPLANATION.md#fine-tuning-florence2)).

| Run metric | 11 March 2025 (`Florence_2_Full_Fine_tunning.ipynb`) | 17 July 2024 (`docs/EXPLANATION.md`) |
|---|---|---|
| GPU and CUDA | 1 × `NVIDIA H100 NVL` (95,830 MiB), Driver 560.35.05, CUDA 12.6 | 1 × `NVIDIA A100 80GB PCIe` (81,920 MiB), Driver 555.42.06, CUDA 12.5 (`images/gpu2.jpg`) |
| Model checkpoint in code | `microsoft/Florence-2-large-ft` (model and processor) | `microsoft/Florence-2-base-ft` model + `Florence-2-large-ft` processor (`revision='refs/pr/6'`) |
| Batch size and epochs | `batch_size=10`, 1 epoch | `batch_size=20`, 1 epoch |
| Training batches and duration | 3,947 batches in 2:42:15 (2.47 s/it) | 1,974 batches in 2:49:29 (5.15 s/it) |
| Average training loss | 0.8966 (`0.8966494457891071`) | 1.8126 (`1.8126093233277853`) |
| Validation batches and duration | 535 batches in 11:39 (1.31 s/it) | 268 batches in 12:55 (2.89 s/it) |
| Average validation loss | 0.7106 (`0.7105821662417082`) | 0.7708 (`0.7707678641178715`) |
| Training / inference VRAM | Not recorded | 75,763 MiB at 100% GPU util (`images/gpu2.jpg`) / 1,993 MiB (`images/infergpu.jpg`) |
| Local inference check | `<DocVQA>The component on the far right in the picture.` -> `LLM` | `<DocVQA>What is the stage betweenHidden states and LLM?` -> `64 tokens/image` (`images/arch.jpg`) |

Saved output from [`Florence_2_Full_Fine_tunning.ipynb`](Florence_2_Full_Fine_tunning.ipynb) cell 6 (11 March 2025):

```text
Training Epoch 1/1: 100%|██████████| 3947/3947 [2:42:15<00:00,  2.47s/it]
Average Training Loss: 0.8966494457891071
Validation Epoch 1/1: 100%|██████████| 535/535 [11:39<00:00,  1.31s/it]
0.7105821662417082
Checkpoint saved at /root/models/florence2/checkpoint-epoch-1
Model saved at /root/models/florence2
NameError: name 'shutil' is not defined
```

<img src="images/gpu2.jpg" width="900" alt="nvidia-smi screenshot from 17 July 2024 during DocumentVQA full fine-tuning on NVIDIA A100 80GB PCIe showing 75763 MiB of 81920 MiB memory used, 100% GPU utilization, 299 W power draw, and 51 C temperature.">

<img src="images/arch.jpg" width="900" alt="Fine-tuned Florence-2 DocVQA inference screenshot showing a multimodal architecture diagram (an image of up to 980x980 to Vision encoder to Hidden states to Modality projection + Pooling to 64 tokens / image to LLM) with output Question DocVQA What is the stage betweenHidden states and LLM and Answer 64 tokens/image.">

Limits: both runs set `param.is_trainable = False` instead of PyTorch's `param.requires_grad = False`, so `vision_tower` parameters remained trainable; reloading the local `/root/models/florence2` checkpoint requires setting `config.vision_config.model_type = 'davit'`; neither run computed DocVQA ANLS accuracy.

### Result 3: LoRA object detection reaches 0.95 mAP@50 with 0.7076% trainable parameters

On 17 March 2025 on 1 × `NVIDIA A100 80GB PCIe` (81,920 MiB, Driver 560.35.05, CUDA 12.6), [`Florence2_LoRA_ObjectDetection.ipynb`](Florence2_LoRA_ObjectDetection.ipynb) fine-tuned `microsoft/Florence-2-base-ft` (`revision='refs/pr/6'`) with PEFT LoRA (`r=8`, `lora_alpha=8`, `lora_dropout=0.05`, `use_rslora=True`, `init_lora_weights="gaussian"`, 8 `target_modules`: `q_proj`, `o_proj`, `k_proj`, `v_proj`, `linear`, `Conv2d`, `lm_head`, `fc2`) on Roboflow `marcelo-rovai-riila/box-versus-wheel-auto-dataset` version 5 (`florence2-od` format, 2 classes: `box` and `wheel`).

| LoRA run metric (17 March 2025, `Florence2_LoRA_ObjectDetection.ipynb`) | Recorded value |
|---|---|
| Trainable / total parameters | 1,929,928 / 272,733,896 (`0.7076%`; earlier README summary approximated `~0.5%`) |
| Training setup | `batch_size=2` (68 train batches, 6 validation batches / 12 validation images, the version 5 valid split on [Roboflow Universe](https://universe.roboflow.com/marcelo-rovai-riila/box-versus-wheel-auto-dataset/dataset/5)), 30 epochs, `lr=5e-6`, `AdamW` |
| Duration | ~18 s per training epoch (~9 min loop); 32 min notebook wall time (14:09:44 to 14:41:25 UTC) |
| Training loss (Epoch 1 -> Epoch 30) | 6.3805 -> 1.4797 (minimum 1.4554 at Epoch 25) |
| Validation loss (Epoch 1 -> min -> Epoch 30) | 4.9283 -> 1.8690 (minimum at Epoch 16) -> 1.8783 |
| Validation detection accuracy (`supervision`) | mAP@50:95 = 0.88 (`map50_95`), mAP@50 = 0.95 (`map50`), mAP@75 = 0.93 (`map75`) |
| Saved adapter size (`/content/florence2-lora/`) | `adapter_model.safetensors`: 7,747,264 bytes (7.4 MiB); full folder with tokenizer: 12,848 KiB |
| Post-training generalization and reload | Still detects classes outside the 2 trained ones on `dog.jpeg`: the cell 32 image labels `dog`, `person`, `backpack`, and `traffic light` (the base model before training listed `backpack`, `dog`, `hat`, `person` in cell 13); reloaded `PeftModel` outputs 8 boxes on `/var/3.png` (5 `box`, 2 `wheel`, 1 `dog`) |

Saved outputs from [`Florence2_LoRA_ObjectDetection.ipynb`](Florence2_LoRA_ObjectDetection.ipynb) cells 27, 30, and 35:

```text
trainable params: 1,929,928 || all params: 272,733,896 || trainable%: 0.7076
Training Epoch 1/30: 100%|██████████| 68/68 [00:18<00:00,  3.61it/s]
Average Training Loss: 6.3805049237082985
Average Validation Loss: 4.9282846848169966
...
Training Epoch 30/30: 100%|██████████| 68/68 [00:18<00:00,  3.74it/s]
Average Training Loss: 1.4797345303437288
Average Validation Loss: 1.8783089121182759
map50_95: 0.88
map50: 0.95
map75: 0.93
```

Limits: mAP was measured on the 12 validation images of version 5 ([Roboflow Universe](https://universe.roboflow.com/marcelo-rovai-riila/box-versus-wheel-auto-dataset/dataset/5)) from 2 classes (`box` and `wheel`) with `confidence=1.0` assigned uniformly to predicted boxes; peak GPU VRAM during LoRA training was not recorded.

### Result 4: Custom task-prompt fine-tuning learns BIRD_OD in 7 epochs

[`train-task.md`](train-task.md) records a standalone full fine-tuning script on `microsoft/Florence-2-large` that correctly freezes the vision encoder (`param.requires_grad = False`) and trains a custom prompt token `<BIRD_OD>` on a local CSV dataset (`/root/BlueJayAnnotation`, `batch_size=1`, 144 training batches and 35 validation batches per epoch, `lr=1e-6`, 7 epochs). Each epoch took 39 to 40 seconds for training and 6 to 7 seconds for validation (~5.5 minutes total).

```text
Training Epoch 1/7: 100%|██████████| 144/144 [00:40<00:00,  3.54it/s]
[Epoch 1] Train Loss: 3.4285
[Epoch 1] Val Loss: 2.6094
...
Training Epoch 7/7: 100%|██████████| 144/144 [00:40<00:00,  3.60it/s]
[Epoch 7] Train Loss: 2.1209
[Epoch 7] Val Loss: 2.3098
=== Running inference on: /root/BlueJayAnnotation/valid/BlueJay_1e8b8b6047d34edf.jpeg ===
===== Generated Output =====
</s><s><s><s>Blue Jay <loc 753 557 1237 875></s>
```

Reloading `./model_checkpoints/epoch_7` via `load_model_and_processor()` (which auto-patches `config.json` to set `vision_config.model_type = "davit"`) with `temperature=0.1` produced `</s><s><s><s>Blue Jay <loc 0 547 746 1079></s>`.

Limits: the run date, GPU model, GPU VRAM, and quantitative detection mAP were not recorded in [`train-task.md`](train-task.md), and the local `/root/BlueJayAnnotation` dataset is not bundled in this repository.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests (step 1) | your machine, CPU only | under 1 second: 15 tests in 0.272 s on 8 December 2026 | no Azure charge |
| Zero-shot CV inference, 9 prompt tokens (step 2), finished by 6 July 2024 | 1 × `NVIDIA H100 NVL` (95,830 MiB), host `h100vm` in `images/gpu.jpg` | not recorded | VM size not recorded, so no list price |
| DocumentVQA full fine-tuning, 1 epoch, 11 March 2025 (step 3) | 1 × `NVIDIA H100 NVL` (95,830 MiB) | 2:53:54: training 2:42:15 (3,947 batches) and validation 11:39 (535 batches); the dataset download and the cell 7 inference check were not timed | VM size not recorded, so no list price |
| DocumentVQA full fine-tuning, 1 epoch, 17 July 2024 | 1 × `NVIDIA A100 80GB PCIe` (81,920 MiB), host `xinyu2a100vm` in `images/gpu2.jpg` | 3:02:24: training 2:49:29 (1,974 batches) and validation 12:55 (268 batches) | VM size not recorded, so no list price |
| Inference check of the 17 July 2024 checkpoint | the same A100 80GB PCIe host (`images/infergpu.jpg`, 18 July 2024) | 3.3 s for the notebook cell that loads the checkpoint, answers one question and plots the image (`images/arch.jpg`) | VM size not recorded, so no list price |
| LoRA object detection fine-tuning, 30 epochs, mAP evaluation and adapter save, 17 March 2025 (step 4) | 1 × `NVIDIA A100 80GB PCIe` (81,920 MiB) | 17 to 18 s per training epoch, 530 s for the 30 training progress bars (about 9 minutes); 31:41 from the first cell (14:09:44) to the `date` cell (14:41:25 UTC), about 32 minutes | VM size not recorded, so no list price |
| Custom `<BIRD_OD>` fine-tuning, 7 epochs (step 5) | GPU not recorded | 39 to 40 s training and 6 to 7 s validation per epoch; about 5.5 minutes for 7 epochs | GPU and VM size not recorded, so no list price |

Where these come from: the 2024 times are the progress bars of the training log in [`docs/EXPLANATION.md`](docs/EXPLANATION.md#fine-tuning-florence2) and the cell time printed in [`images/arch.jpg`](images/arch.jpg); the 2024 hosts and GPUs are the `nvidia-smi` screenshots [`images/gpu.jpg`](images/gpu.jpg), [`images/gpu2.jpg`](images/gpu2.jpg), and [`images/infergpu.jpg`](images/infergpu.jpg). The 2025 times are the saved outputs of [`Florence_2_Full_Fine_tunning.ipynb`](Florence_2_Full_Fine_tunning.ipynb) (cell 6) and [`Florence2_LoRA_ObjectDetection.ipynb`](Florence2_LoRA_ObjectDetection.ipynb) (cells 2, 30, and 39), and the `<BIRD_OD>` times are the log in [`train-task.md`](train-task.md). No row has a list price: the project records GPU models and host names but no Azure VM size or region, so no rate from the Azure Retail Prices API (Linux pay-as-you-go, read 8 December 2026) can be applied. The times do not include dataset and model downloads, checkpoint saves, idle VM time, storage, or network.

## Full Fine-Tuning vs LoRA Fine-Tuning

The table below preserves the comparison from [`docs/EXPLANATION.md`](docs/EXPLANATION.md#comparison-of-two-fine-tuning-methods) and updates the trainable parameter figure to the measured PEFT printout (`0.7076%`).

| Comparison dimension | Full fine-tuning (`Florence_2_Full_Fine_tunning.ipynb`) | LoRA fine-tuning (`Florence2_LoRA_ObjectDetection.ipynb`) |
|---|---|---|
| Notebook | [`Florence_2_Full_Fine_tunning.ipynb`](Florence_2_Full_Fine_tunning.ipynb) | [`Florence2_LoRA_ObjectDetection.ipynb`](Florence2_LoRA_ObjectDetection.ipynb) |
| Task | Document VQA (`<DocVQA>`) | Object detection (`<OD>`) |
| Dataset | `HuggingFaceM4/DocumentVQA` (3,947 train / 535 val batches at `batch_size=10`) | Roboflow `box-versus-wheel-auto-dataset` v5 (68 train / 6 val batches at `batch_size=2`) |
| Base model | `microsoft/Florence-2-large-ft` (0.77B; 17 July 2024 snippet used `base-ft` model) | `microsoft/Florence-2-base-ft` (0.23B, `revision='refs/pr/6'`) |
| Trainable parameters | All parameters (`vision_tower` not frozen due to `is_trainable` typo) | 1,929,928 / 272,733,896 (`0.7076%`; old table estimated `~0.5%`) |
| GPU memory and artifact | 75,763 MiB measured on A100 80 GB (full checkpoint saved) | Peak VRAM not recorded; `adapter_model.safetensors` is 7,747,264 bytes (7.4 MiB) |
| Training time | 2:42:15 (1 epoch on H100 NVL) / 2:49:29 (1 epoch on A100 80 GB) | ~9 min loop (30 epochs on A100 80 GB; ~32 min end-to-end with rendering) |

## Steps

Follow these steps to verify the repository offline and reproduce the zero-shot inference or fine-tuning runs.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the code and run the offline tests | `git clone` (sparse), `python -m unittest discover -s tests` | 1 minute |
| 2 | GPU VM or local CUDA host | install dependencies and run zero-shot CV snippets from [`docs/EXPLANATION.md`](docs/EXPLANATION.md) | `pip install -r requirements.txt` and `pip install timm einops flash_attn` | not recorded |
| 3 | GPU VM (H100 NVL or A100 80 GB) | run DocumentVQA full fine-tuning | `jupyter notebook Florence_2_Full_Fine_tunning.ipynb` | ~3 hours (2:54 on H100 NVL; 3:02 on A100 80 GB) |
| 4 | GPU VM or Colab (A100 80 GB tested) | run LoRA object detection fine-tuning and mAP evaluation | `jupyter notebook Florence2_LoRA_ObjectDetection.ipynb` | ~32 minutes (17 March 2025 run) |
| 5 | GPU VM (optional) | run custom `<BIRD_OD>` fine-tuning script from [`train-task.md`](train-task.md) | save Train Code from `train-task.md` as `train_bird_od.py` and run `python train_bird_od.py` | ~5.5 minutes (7 epochs) |

The offline tests of step 1 took under 1 second on 8 December 2026, and the times of steps 3 to 5 come from the saved runs (see [Time and cost](#time-and-cost)); the 1 minute given for step 1 includes the clone and is an estimate, not a measurement.

Prerequisites:

- **Hardware**: step 1 needs CPU only. Steps 2 to 5 require an NVIDIA CUDA GPU; the recorded runs used `NVIDIA H100 NVL` (94 GB; CUDA 12.2 in July 2024, CUDA 12.6 in March 2025) and `NVIDIA A100 80GB PCIe` (80 GB; CUDA 12.5 in July 2024, CUDA 12.6 in March 2025).
- **Python and packages**: tested with Python 3.10 (17 July 2024) and Python 3.12 (11 March 2025). Core packages are listed in [`requirements.txt`](requirements.txt) (`IPython`, `Pillow`, `datasets`, `matplotlib`, `numpy`, `peft`, `roboflow`, `supervision`, `torch`, `tqdm`, `transformers`); Florence-2 remote code and LoRA cell 7 also require `timm`, `einops`, and `flash_attn`. Pin `transformers<4.50` because Florence-2 remote code does not inherit from `GenerationMixin`.
- **Accounts and API keys**: step 3 downloads `HuggingFaceM4/DocumentVQA` from Hugging Face; step 4 requires a [Hugging Face Token](https://huggingface.co/settings/tokens) (`HF_TOKEN`) and a [Roboflow API Key](https://app.roboflow.com/settings/api) (`ROBOFLOW_API_KEY`) to download `box-versus-wheel-auto-dataset` v5.
- **Local image and dataset paths**: adjust hardcoded paths before running (`/root/zhou.jpeg`, `/root/4.jpg`, `/root/letter.jpg`, `/home/david/1.png`, `/home/david/2.jpg`, `/var/3.png`, `/root/BlueJayAnnotation`).

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/Florence-2
cd Multimodal-Models/Florence-2

python -m unittest discover -s tests -v
```

The last command needs no GPU, network, or third-party packages and ends with:

```text
Ran 15 tests in <n>s

OK
```

### 2. Run zero-shot CV inference

Install the Python dependencies and run the model-loading and task-prompt snippets in [`docs/EXPLANATION.md`](docs/EXPLANATION.md#load-model):

```bash
pip install -r requirements.txt
pip install "transformers<4.50" timm einops flash_attn
```

Loading `microsoft/Florence-2-large-ft` and running `run_example("<CAPTION>", image1)` on `images/bee.jpg` prints:

```text
{'<CAPTION>': 'A bee is sitting on a pink flower.'}
```

### 3. Run DocumentVQA full fine-tuning

Open [`Florence_2_Full_Fine_tunning.ipynb`](Florence_2_Full_Fine_tunning.ipynb) in Jupyter:

```bash
jupyter notebook Florence_2_Full_Fine_tunning.ipynb
```

Before running cell 6, either add `import shutil` and create the `dependencies` folder or comment out the final `shutil.copytree(...)` line; if you intend to freeze the vision encoder, replace `param.is_trainable = False` in cell 3 with `param.requires_grad = False`. In cell 7, replace `/home/david/1.png` with a local document or diagram path. On 11 March 2025 on H100 NVL, cell 6 printed:

```text
Average Training Loss: 0.8966494457891071
0.7105821662417082
Checkpoint saved at /root/models/florence2/checkpoint-epoch-1
Model saved at /root/models/florence2
```

### 4. Run LoRA object detection fine-tuning

Open [`Florence2_LoRA_ObjectDetection.ipynb`](Florence2_LoRA_ObjectDetection.ipynb) in Jupyter or Google Colab:

```bash
jupyter notebook Florence2_LoRA_ObjectDetection.ipynb
```

Replace `YOUR_ROBOFLOW_API_KEY` in cell 20 with your Roboflow API key (and set `HF_TOKEN` if required), update `IMAGE_PATH = "/var/3.png"` in cell 40 to a test image on disk, then run all cells. On 17 March 2025 on A100 80 GB, cells 27 and 35 printed:

```text
trainable params: 1,929,928 || all params: 272,733,896 || trainable%: 0.7076
map50_95: 0.88
map50: 0.95
map75: 0.93
```

### 5. Run custom task-prompt fine-tuning

Prepare a local dataset matching `/root/BlueJayAnnotation/{train,valid}/metadata.csv` (2 columns: image filename and Python dict string with `bboxes` in `[x1, y1, w, h]` plus `labels`), then run the Train Code and Inference code from [`train-task.md`](train-task.md). Expected progression across 7 epochs on 144 training and 35 validation samples:

```text
[Epoch 1] Train Loss: 3.4285
[Epoch 1] Val Loss: 2.6094
[Epoch 7] Train Loss: 2.1209
[Epoch 7] Val Loss: 2.3098
```

### If a step stops

| You see | Do |
|---|---|
| `Florence2LanguageForConditionalGeneration ... doesn't directly inherit from GenerationMixin` or `AttributeError: ... has no attribute 'generate'` on `transformers>=4.50` | install a `transformers<4.50` release (for example `pip install "transformers<4.50"`) when running the March 2025 remote code |
| `NameError: name 'shutil' is not defined` at the end of `Florence_2_Full_Fine_tunning.ipynb` cell 6 | checkpoints were already saved to `/root/models/florence2`; add `import shutil` only if you have a local `dependencies/` directory to copy |
| Local checkpoint reload fails on vision config type | set `config.vision_config.model_type = 'davit'` before `AutoModelForCausalLM.from_pretrained(...)` (shown in full fine-tuning cell 7 and `load_model_and_processor` in [`train-task.md`](train-task.md)) |
| Roboflow authentication or download error in LoRA cell 20 | replace `ROBOFLOW_API_KEY = "YOUR_ROBOFLOW_API_KEY"` with your real key from [Roboflow Settings](https://app.roboflow.com/settings/api) |
| `Detections.from_lmm` deprecated or removed in `supervision>=0.31.0` | replace `sv.Detections.from_lmm(sv.LMM.FLORENCE_2, ...)` with `sv.Detections.from_vlm(vlm="florence_2", ...)` as used in LoRA cells 27 and 40 |
| `ImportError: cannot import name 'AdamW' from 'transformers'` or `AdamW` `FutureWarning` | import `AdamW` from `torch.optim` (`from torch.optim import AdamW`) |
| `FileNotFoundError: Image file ... not found.` or `Error: 图像路径不存在 -> /var/3.png` | point `IMAGE_PATH` or `local_image_path` to an existing image on your machine (for example `images/3.png` or `images/zhou.jpeg`) |
| `ValueError: CSV 文件 ... 格式不正确` or `FileNotFoundError: 配置文件 ... 不存在` (`train-task.md`) | verify `metadata.csv` has at least 2 columns (`file_name`, annotation dict) and `MODEL_PATH` contains `config.json` |
| `Failed to render model response:` in LoRA cell 27 or `TOKENIZERS_PARALLELISM` fork warning | pass `color_lookup=sv.ColorLookup.INDEX` to `BoxAnnotator`/`LabelAnnotator` (as in cell 27) and set `os.environ["TOKENIZERS_PARALLELISM"] = "false"` |

