# Blueprint Region Detector: Cross-Style Floor Plan Detection with SAM 2.1 and Auto-Tuned Connected Components

[![Model](https://img.shields.io/badge/model-SAM%202.1%20hiera__large%20%2B%20OpenCV%20CC-0078D4)](#purpose)
[![Hardware](https://img.shields.io/badge/hardware-Azure%20Standard__NV36adms__A10__v5%20%C2%B7%2024%20GB-0078D4)](#result-3-v11-to-v13-speedup-and-resource-footprint-on-one-azure-a10-vm)
[![First commit](https://img.shields.io/badge/first%20commit-2026--06--15-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-16%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md) · [MIT License](LICENSE)

## Purpose

Engineering floor plans vary widely across projects: gray-fill structural drawings, black-and-white line-enclosed plans, and colored architectural blueprints. Extracting bounding boxes and center points for every room or structural element into BIM, CAD, or spatial databases takes hours by hand, yet single-method detectors break across styles—SAM 1 works only on gray-fill drawings, pure OpenCV templates do not generalize, and SAM 2.1 alone misses featureless white enclosed rooms. This repository implements a hybrid CLI detector in [`detect_v13.py`](detect_v13.py) (SAM 2.1 `hiera_large` plus an auto-tuned OpenCV connected-components white-space branch) alongside the earlier SAM 1 detector in [`detect_v11.py`](detect_v11.py) to answer four questions:

1. Can one fixed SAM 2.1 + auto-tuned connected-components white-space pipeline (`detect_v13.py`) detect rooms and structural entities across gray-fill, line-enclosed, and colored blueprints without manual per-image tuning?
2. What precision, recall, and overall score does `detect_v13.py` achieve on three public CubiCasa5K floor plans, and where does it miss or over-detect?
3. How do processing time, GPU memory, and style coverage change from `detect_v11.py` (SAM 1) to `detect_v13.py` (SAM 2.1) on one Azure A10 GPU VM?
4. Why use a SAM 2.1 + connected-components hybrid instead of zero-shot foundation models or pure OpenCV?

The answers are under [Results](#results). To run the offline tests or reproduce inference on your own blueprints, follow [Steps](#steps). The original full walkthrough—including the Mermaid pipeline diagram, business scenario, industry applications, and roadmap—is preserved in [`docs/EXPLANATION.md`](docs/EXPLANATION.md); what the offline suite checks and does not check is in [`docs/TESTING.md`](docs/TESTING.md).

<img src="images/v13_4in1_comparison.png" width="900" alt="Three side-by-side panels titled Blueprint Entity Detector v13 — 3 Styles, Zero Config, with green bounding boxes and red center dots: HQA 1579 (Architectural) 31 entities in 16 s, HQA 3883 (Two-Story) 22 entities in 14 s, and HQ 8507 (High Quality) 12 entities in 20 s.">

What the figure shows: outputs from [`detect_v13.py`](detect_v13.py) on three CubiCasa5K floor plans, assembled by the author under the title "Blueprint Entity Detector v13 — 3 Styles, Zero Config"—HQA 1579 (Architectural, 31 entities, 16 s), HQA 3883 (Two-Story, 22 entities, 14 s), and HQ 8507 (High Quality, 12 entities, 20 s). Green rectangles mark detected regions and red dots mark center coordinates. Despite `4in1` in its file name, the image has three panels.

Four things to know before you start:

- **Date and environment.** The exact execution date was not recorded in the original notes; this folder was first committed on 2026-06-15 (and updated on 2026-11-14). Runs took place on one Azure [Standard_NV36adms_A10_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nva10v5-series) VM (NVIDIA A10 24 GB GDDR6, 36 vCPUs, 440 GB RAM, Ubuntu 22.04 LTS); the Azure region was not recorded.
- **Scope of committed evidence.** This folder stores [`detect_v13.py`](detect_v13.py), [`detect_v11.py`](detect_v11.py), seven annotated/comparison PNGs under `images/`, and the recorded metrics in [`docs/EXPLANATION.md`](docs/EXPLANATION.md). Original [CubiCasa5K](https://zenodo.org/record/2613548) inputs, ground-truth polygons, `*_v13.json` output files, and the GPT-4o evaluation script are not committed here.
- **Dependency split between v13 and v11.** [`requirements.txt`](requirements.txt) targets legacy [`detect_v11.py`](detect_v11.py) (`torch>=2.0.0`, `torchvision>=0.15.0`, `opencv-python>=4.8.0`, `numpy>=1.24.0`, `segment-anything`, `pdf2image>=1.16.0`). Running [`detect_v13.py`](detect_v13.py) requires Python 3.10+, PyTorch 2.5.1+, OpenCV, NumPy, and [SAM 2.1](https://github.com/facebookresearch/sam2) installed from source.
- **CUDA autocast in `detect_v13.py`.** Although [`docs/EXPLANATION.md`](docs/EXPLANATION.md) states that SAM 2.1 runs on CPU without modification, `sam_detect` in [`detect_v13.py`](detect_v13.py) wraps inference in `torch.autocast("cuda", dtype=torch.bfloat16)`; a CUDA GPU (16 GB+ VRAM recommended) is required unless that context manager is changed for CPU.

## Results

Four results, in the order of the work:

1. [Cross-style detection across three blueprints with one pipeline](#result-1-cross-style-detection-across-three-blueprints-with-one-pipeline): using one fixed CLI pipeline and 36 morphology combos per image, `detect_v13.py` detected 31 entities on HQA 1579 in 16 s, 22 on HQA 3883 in 14 s, and 12 on HQ 8507 in 20 s.
2. [CubiCasa5K evaluation quality and error boundaries](#result-2-cubicasa5k-evaluation-quality-and-error-boundaries): across the three CubiCasa5K blueprints, the recorded eagle-eye GPT-4o evaluation averages ~83% precision, ~91% recall, and 8.5/10 overall (HQA 1579: ~73% / ~94% / 8.5/10; HQA 3883: ~85% / ~90% / 9/10; HQ 8507: ~90% / ~90% / 8/10).
3. [v11 to v13 speedup and resource footprint on one Azure A10 VM](#result-3-v11-to-v13-speedup-and-resource-footprint-on-one-azure-a10-vm): `detect_v13.py` (SAM 2.1 `hiera_large`, 224M parameters) finishes in 12–20 s per blueprint at 2000 px using ~12 GB of a 24 GB A10 GPU, down from 70 s per image in `detect_v11.py` (SAM 1 ViT-H, 636M parameters), while extending coverage beyond gray-fill drawings.
4. [Comparison of eight evaluated detection approaches](#result-4-comparison-of-eight-evaluated-detection-approaches): 2 of 8 evaluated methods produced usable blueprint detections (`detect_v11.py` for gray-fill only, `detect_v13.py` across styles); 6 failed or were blocked, including SAM 3 (gated access rejected on Hugging Face), Grounded-SAM2 (4 image-spanning boxes), and Florence-2 (1000-bin quantization too coarse).

Where they come from: results 1 to 4 come from the Azure `Standard_NV36adms_A10_v5` test runs documented in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) (first committed 2026-06-15, Azure region not recorded) using public floor plans from [CubiCasa5K](https://zenodo.org/record/2613548), the pipeline implementations in [`detect_v13.py`](detect_v13.py) and [`detect_v11.py`](detect_v11.py), and the seven stored PNG images verified by [`docs/TESTING.md`](docs/TESTING.md).

### Result 1: Cross-style detection across three blueprints with one pipeline

[`detect_v13.py`](detect_v13.py) runs a five-stage pipeline without per-image manual parameter tuning: Stage 0 (`detect_style`) computes mid-gray (`80–185`) pixel share to choose `gray_fill` (`mid_gray > 0.05`) or `line_enclosed`; Stage 1 (`get_params`) loads a 9-parameter preset; Stage 2 (`find_building_outline`) thresholds at 200 and keeps the largest closed contour as the building mask; Stage 3a (`sam_detect`) runs SAM 2.1 (`points_per_side=64`, `points_per_batch=32`, `pred_iou_thresh=0.70`, `stability_score_thresh=0.85`); Stage 3b (`cc_whitespace_detect`) searches 36 morphology combos (`dk` in `[3, 5, 7]` × `di` in `[1, 2, 3]` × `ci` in `[2, 3, 4, 5]`) with 4-connected `cv2.connectedComponentsWithStats` (not `cv2.floodFill`); Stage 4 (`merge_and_nms`) merges candidates by descending area with IoU (`0.30` / `0.25`) and containment (`0.55` / `0.50`) NMS and drops centers outside a 20 px building-box margin.

| CubiCasa5K blueprint | Floor plan style | Original resolution (px) | Entities detected | Processing time (s) |
|---|---|---:|---:|---:|
| HQA 1579 | Architectural, single-floor | 4344×3266 | 31 | 16 |
| HQA 3883 | Architectural, two-story | 1592×1316 | 22 | 14 |
| HQ 8507 | High-quality black-and-white | 4000×3000 | 12 | 20 |

`images/v13_4in1_comparison.png`, the figure under [Purpose](#purpose), shows these three plans side by side with the same counts and times; no image or log of a fourth blueprint is stored in this folder. Full-resolution annotated PNG headers stored in `images/` match the table resolutions verbatim: [`images/HQA1579_v13.png`](images/HQA1579_v13.png) (`4344×3266`), [`images/HQA3883_v13.png`](images/HQA3883_v13.png) (`1592×1316`), and [`images/HQ8507_v13.png`](images/HQ8507_v13.png) (`4000×3000`).

<img src="images/HQA_1579_comparison.png" width="900" alt="Side-by-side comparison for CubiCasa5K HQA 1579: original single-floor architectural blueprint on the left, detect_v13.py output on the right with 31 detected entities marked in green boxes and red center dots in 16 seconds.">

HQA 1579 (`4344×3266`, single-floor): 31 entities in 16 s across rooms, corridors, bathroom fixtures, and kitchen elements.

<img src="images/HQA_3883_comparison.png" width="900" alt="Side-by-side comparison for CubiCasa5K HQA 3883: original two-story architectural blueprint on the left, detect_v13.py output on the right with 22 detected entities marked in green boxes and red center dots in 14 seconds.">

HQA 3883 (`1592×1316`, two-story): 22 entities in 14 s across both floors.

<img src="images/HQ_8507_comparison.png" width="900" alt="Side-by-side comparison for CubiCasa5K HQ 8507: original high-quality black-and-white floor plan on the left, detect_v13.py output on the right with 12 detected entities marked in green boxes and red center dots in 20 seconds.">

HQ 8507 (`4000×3000`, high-quality black-and-white with thick wall lines): 12 entities in 20 s, where the connected-components white-space branch captures wall-enclosed rooms.

Recorded console log from [`docs/EXPLANATION.md`](docs/EXPLANATION.md) showing the `4344×3266` resize (`scale=0.46`), raw SAM 2.1 and CC candidate counts before NMS, and saved outputs:

```text
🚀 Blueprint Region Detector v13
   Device: cuda (NVIDIA A10-24Q)
   Input: floor_plan.png
   Size: 4344x3266 -> 2000x1503 (scale=0.46)
   [SAM 2.1] Segmenting...
   [SAM 2.1] 282 masks -> 100 entities
    [CC White-Space] Auto-tuning...
    [CC White-Space] 16 entities

📊 Total: 31 entities (SAM:100 + CC:16) in 16.1s
   ✅ Saved: output/floor_plan_v13.png
   ✅ Saved: output/floor_plan_v13.json
```

Limits: the per-blueprint `*_v13.json` output files and separate SAM/CC breakdown for HQA 3883 and HQ 8507 were not committed; only the PNGs and the single console snippet above remain in the repository.

### Result 2: CubiCasa5K evaluation quality and error boundaries

[`docs/EXPLANATION.md`](docs/EXPLANATION.md) records the author's eagle-eye GPT-4o visual assessment on the three CubiCasa5K blueprints:

| CubiCasa5K blueprint | Precision (GPT-4o eval) | Recall (GPT-4o eval) | Overall score (out of 10) |
|---|---:|---:|---:|
| HQA 1579 | ~73% | ~94% | 8.5/10 |
| HQA 3883 | ~85% | ~90% | 9/10 |
| HQ 8507 | ~90% | ~90% | 8/10 |
| **Average (3 blueprints)** | **~83%** | **~91%** | **8.5/10** |

The reported averages match the rounded arithmetic means of the three rows: `(73 + 85 + 90) / 3 = 82.67` (~83%), `(94 + 90 + 90) / 3 = 91.33` (~91%), and `(8.5 + 9 + 8) / 3 = 8.5`.

Observed error boundaries and limits:

- **Score source.** Precision, recall, and 10-point scores (8–9/10 on the three blueprints; the "7-9/10 range across styles" in [`docs/EXPLANATION.md`](docs/EXPLANATION.md) has no 7/10 result behind it) come from the documented GPT-4o visual assessment, not from an automated IoU match against CubiCasa5K ground-truth polygons; neither ground-truth files nor the evaluation script are in this repository.
- **Missed rooms and threshold note.** Large featureless white rooms rely on continuous walls in the CC branch, and small utility rooms can be missed. [`docs/EXPLANATION.md`](docs/EXPLANATION.md) notes `<3%` of image area as a practical limitation, whereas [`detect_v13.py`](detect_v13.py) sets `flood_min_ratio` to `0.003` (0.3%) for `gray_fill` and `0.005` (0.5%) for `line_enclosed` (`sam_min_ratio` is `0.0005` / `0.001`).
- **False positives and overlaps.** Text annotations are occasionally boxed as entities, and SAM 2.1 and CC detections can still produce overlapping boxes when neither IoU nor containment exceeds the NMS threshold.

### Result 3: v11 to v13 speedup and resource footprint on one Azure A10 VM

Comparing legacy [`detect_v11.py`](detect_v11.py) (two-stage SAM 1 + gray-fill CC) with [`detect_v13.py`](detect_v13.py) (SAM 2.1 + auto-tuned CC white-space branch) as recorded in [`docs/EXPLANATION.md`](docs/EXPLANATION.md):

| Dimension | `detect_v11.py` (v11) | `detect_v13.py` (v13) |
|---|---|---|
| Segmentation backbone | SAM 1 ViT-H (636M parameters) | SAM 2.1 `hiera_large` (224M parameters) |
| End-to-end processing time | 70 s/image | 12–20 s/image (at `--max-size 2000`) |
| Gray-fill blueprints | Supported | Supported |
| Line-enclosed floor plans | Not supported (0 entities) | Supported |
| Colored blueprints | Not supported | Supported |
| Auto parameter tuning | Not supported | Supported (36 morphology combos) |

On Azure [Standard_NV36adms_A10_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nva10v5-series) (36 vCPUs, 440 GB RAM, one NVIDIA A10 24 GB GDDR6, Ubuntu 22.04 LTS), `detect_v13.py` uses ~12 GB GPU memory, leaving headroom on a single 24 GB A10 without multi-GPU distribution.

Limits and code discrepancies left unchanged: [`detect_v11.py`](detect_v11.py) defaults to `--model sam_vit_b.pth --model-type vit_b` (`--max-size 4000`, `--sam-points 48`), so matching the ViT-H row above requires passing `--model-type vit_h` explicitly. [`docs/EXPLANATION.md`](docs/EXPLANATION.md) also mentions "15x faster than SAM 1" in its approach table without specifying the denominator; Meta's [SAM 2 paper](https://arxiv.org/abs/2408.00714) states "6x faster than the Segment Anything Model (SAM)" for image segmentation, and the end-to-end table figures above (70 s vs 12–20 s) represent the recorded full-pipeline comparison.

### Result 4: Comparison of eight evaluated detection approaches

[`docs/EXPLANATION.md`](docs/EXPLANATION.md) documents eight approaches tested before settling on v13:

| Evaluated approach | Outcome | Recorded reason |
|---|---|---|
| SAM 1 ViT-H (`detect_v11.py`) | Usable (gray-fill only) | Works on gray-fill structural drawings; 0 entities on line-enclosed floor plans |
| SAM 2.1 + CC white-space (`detect_v13.py`) | Usable (current baseline) | Combines SAM 2.1 texture masks with auto-tuned CC room detection across styles |
| SAM 3 text-prompt (Meta, Nov 2025) | Blocked | Hugging Face gated model; access request rejected by Meta |
| Grounded-SAM2 (Grounding DINO + SAM 2.1) | Failed | Grounding DINO could not interpret architectural drawings; returned only 4 boxes covering the entire image |
| Florence-2 | Not suitable | 1000-bin coordinate quantization too coarse for center-point localization |
| OpenCV template matching | Failed | Parameters tuned for one blueprint failed to generalize to others |
| GPT-4o Vision | Failed | Vision-language model trained on natural images could not interpret engineering drawings |
| Pre-trained YOLO | Failed | Not trained on architectural blueprint entities |

SAM 2.1 handles textured elements (furniture, fixtures, small structures) while the OpenCV connected-components branch detects wall-enclosed featureless white spaces. Future phases noted in [`docs/EXPLANATION.md`](docs/EXPLANATION.md)—SAM 3 text prompts, fine-tuning SAM 2.1 on 5000 labeled CubiCasa5K images, and VLM-guided pre-analysis—were not implemented or tested here.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests (step 1) | your machine, Python standard library only; measured on Windows with Python 3.13.17 | under 1 second: 16 tests in 0.061 to 0.064 s per run, 6 runs on 8 December 2026 | no Azure charge |
| Install SAM 2.1 and the Python dependencies, download the checkpoint (steps 2 and 3) | Azure Standard_NV36adms_A10_v5 (1 × NVIDIA A10 24 GB) | not recorded | 4.52 USD per hour (East US; the region is not recorded) |
| Detection with `detect_v13.py` on the three CubiCasa5K plans (result 1) | Azure Standard_NV36adms_A10_v5 (1 × NVIDIA A10 24 GB) | HQA 1579 16 s (16.1 s in the console log), HQA 3883 14 s, HQ 8507 20 s: 50 s in total | 0.06 USD for the 50 s (East US) |
| Detection with legacy `detect_v11.py`, SAM 1 ViT-H (result 3) | Azure Standard_NV36adms_A10_v5 (1 × NVIDIA A10 24 GB) | 70 s per image; the number of images is not recorded | 0.09 USD per image (East US) |
| GPT-4o evaluation of the three outputs (result 2) | GPT-4o; the endpoint is not recorded | not recorded | not recorded: no token counts or prices are recorded |
| Trials of the approaches that failed or were blocked (result 4) | not recorded | not recorded | not recorded |

Where these come from: the three detection times are in the detection results and their summary table in [`docs/EXPLANATION.md`](docs/EXPLANATION.md#detection-results), and the comparison images [`images/HQA_1579_comparison.png`](images/HQA_1579_comparison.png), [`images/HQA_3883_comparison.png`](images/HQA_3883_comparison.png) and [`images/HQ_8507_comparison.png`](images/HQ_8507_comparison.png) print the same values; the console log on the same page prints 16.1 s for the 4344×3266 input. `detect_v13.py` starts that clock after reading the image and stops it before writing the PNG and JSON, so the time includes loading the SAM 2.1 checkpoint but not starting Python. The 70 s of `detect_v11.py` is in the v11 → v13 table of the same page. The offline-test time was measured for this section on 8 December 2026: 6 runs of `python -m unittest discover -s tests` ([`tests/test_offline.py`](tests/test_offline.py)), reported by unittest as 0.061 to 0.064 s each and under 0.2 s with interpreter start-up. This folder records no Azure region, so the prices are the East US list prices of Standard_NV36adms_A10_v5 from the Azure Retail Prices API (Linux, pay-as-you-go, read 8 December 2026). Not included: VM time for setup and between runs, disk storage, network, downloading CubiCasa5K, and GPT-4o tokens; this folder records none of them.

## Steps

Follow these steps to verify the repository offline first, then run [`detect_v13.py`](detect_v13.py) on your own floor plan image.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the code and run the 16 offline unit tests | `git clone`, `python -m unittest discover -s tests` | under 1 second for tests |
| 2 | GPU machine | install SAM 2.1 from source and Python dependencies | `git clone https://github.com/facebookresearch/sam2.git && cd sam2 && pip install -e .`, `pip install opencv-python numpy torch torchvision` | not recorded |
| 3 | GPU machine | download the SAM 2.1 `hiera_large` checkpoint | `wget https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_large.pt -O checkpoints/sam2.1_hiera_large.pt` | not recorded |
| 4 | GPU machine | run cross-style detection (`detect_v13.py`) | `python detect_v13.py input.png -o output/ -m checkpoints/sam2.1_hiera_large.pt` | 12–20 seconds per blueprint (A10 24 GB, 2000 px) |
| Optional | GPU machine | run legacy gray-fill detector (`detect_v11.py`) | `python detect_v11.py input.png -o output/ -m sam_vit_h_4b8939.pth --model-type vit_h` | about 70 seconds per blueprint (ViT-H) |

Prerequisites:

- **Hardware.** Step 1 runs on any machine with Python 3.10+. Steps 2–4 require a CUDA-enabled GPU (16 GB+ VRAM recommended; tested on Azure [Standard_NV36adms_A10_v5](https://learn.microsoft.com/en-us/azure/virtual-machines/nva10v5-series) with one NVIDIA A10 24 GB GPU and Ubuntu 22.04 LTS).
- **Software for `detect_v13.py`.** Python 3.10+, PyTorch 2.5.1+, `torchvision`, `opencv-python`, `numpy`, and [SAM 2.1](https://github.com/facebookresearch/sam2) installed from source.
- **Software for legacy `detect_v11.py`.** Install [`requirements.txt`](requirements.txt) (`torch>=2.0.0`, `torchvision>=0.15.0`, `opencv-python>=4.8.0`, `numpy>=1.24.0`, `segment-anything`, `pdf2image>=1.16.0`) and download a SAM 1 checkpoint (`sam_vit_b.pth` or `sam_vit_h_4b8939.pth`).
- **Input blueprints.** Supply PNG or JPG floor plan images (for example from [CubiCasa5K](https://zenodo.org/record/2613548)); no raw input drawings are bundled in this folder.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/Blueprint-Region-Detector
cd Multimodal-Models/Blueprint-Region-Detector

python -m unittest discover -s tests
```

The offline test suite uses only the Python standard library and ends with:

```text
Ran 16 tests in <n>s

OK
```

### 2. Install SAM 2.1 and Python dependencies

```bash
git clone https://github.com/facebookresearch/sam2.git && cd sam2
pip install -e .
pip install opencv-python numpy torch torchvision
```

Expected result: `pip install` completes without dependency errors, and `python -c "import sam2, cv2, torch"` exits with code 0.

### 3. Download the SAM 2.1 checkpoint

From `Multimodal-Models/Blueprint-Region-Detector`, create `checkpoints/` if needed and download the `sam2.1_hiera_large.pt` weights:

```bash
mkdir -p checkpoints
wget https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_large.pt -O checkpoints/sam2.1_hiera_large.pt
```

Expected result: `checkpoints/sam2.1_hiera_large.pt` exists on disk (ignored by `.gitignore`).

### 4. Run detection with `detect_v13.py`

```bash
python detect_v13.py input.png -o output/ -m checkpoints/sam2.1_hiera_large.pt
```

CLI parameters defined in [`detect_v13.py`](detect_v13.py):

| CLI flag | Default value | Purpose |
|---|---|---|
| `-m, --model` | `checkpoints/sam2.1_hiera_large.pt` | SAM 2.1 checkpoint path |
| `--config` | `configs/sam2.1/sam2.1_hiera_l.yaml` | SAM 2.1 Hydra config path |
| `-o, --output` | `.` | Output directory for annotated PNG and JSON |
| `--max-size` | `2000` | Maximum image dimension (px) during inference |
| `--sam-points` | `64` | SAM 2.1 `points_per_side` grid density |
| `--show-style` | `False` (`store_true`) | Print JSON style analysis dictionary (`style`, `wall_thickness`, pixel ratios) |

Expected output: console lines matching the example under [Result 1](#result-1-cross-style-detection-across-three-blueprints-with-one-pipeline), plus two files in `output/`: `<input>_v13.png` (green bounding boxes, red center points) and `<input>_v13.json` (`style`, `entities` with `x/y/w/h/cx/cy/area`, and `stats` with `total/sam/cc/time_sec`).

To run the legacy gray-fill detector [`detect_v11.py`](detect_v11.py) instead (default `--nms-thresh 0.3`, `--max-size 4000`, `--sam-points 48`):

```bash
python detect_v11.py input.png -o output/ -m sam_vit_h_4b8939.pth --model-type vit_h
```

### If a step stops

| You see | Do |
|---|---|
| `FileNotFoundError: Cannot read: <input>` | Check the input path and format. Both scripts read images via `cv2.imread`; convert PDF blueprints to PNG or JPG first. |
| `ModuleNotFoundError: No module named 'sam2'` | Install SAM 2.1 from source using Step 2; `requirements.txt` installs SAM 1 (`segment-anything`) for `detect_v11.py`, not `sam2`. |
| Missing checkpoint or Hydra config error inside `build_sam2` | Confirm `checkpoints/sam2.1_hiera_large.pt` exists from Step 3 and pass matching `-m` and `--config` paths. |
| Error or warning from `torch.autocast("cuda", dtype=torch.bfloat16)` on a CPU-only machine | Run on a CUDA GPU with bfloat16 support (such as NVIDIA A10), or edit line 135 of `detect_v13.py` before attempting CPU inference. |
| `ValueError: max() iterable argument is empty` inside `find_building_outline` | Verify the image is not blank white; `find_building_outline` requires dark structural lines below grayscale intensity 200 to form a contour. |
| `ModuleNotFoundError: No module named 'segment_anything'` when running `detect_v11.py` | Install legacy dependencies with `pip install -r requirements.txt`. |
| Missed small rooms, text boxed as entities, or overlapping SAM/CC boxes | Inspect `<input>_v13.png` and `<input>_v13.json`; try `--show-style` to verify the selected preset (`gray_fill` vs `line_enclosed`), or adjust `--max-size` / `--sam-points` (documented v13 limitations). |
