# Azure AI Content Safety with FLUX Image Generation: Input/Output Filtering, Multimodal Moderation and FLUX.1 [dev] Verification

[![Services](https://img.shields.io/badge/services-Azure%20AI%20Content%20Safety%20%C2%B7%20FLUX.2--pro%20%C2%B7%20FLUX.1%20dev-0078D4)](#purpose)
[![Hardware](https://img.shields.io/badge/hardware-Managed%20Cloud%20API%20%C2%B7%20Azure%20NC40ads%20H100%20v5-0078D4)](#steps)
[![Recorded](https://img.shields.io/badge/recorded-2026--02--02%20%C2%B7%20merged%202026--12--07-0078D4)](#results)
[![Chapters](https://img.shields.io/badge/chapters-Root%20%2B%202%20merged%20chapters-0078D4)](#purpose)
[![Offline tests](https://img.shields.io/badge/offline%20tests-16%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Putting a third-party image generation model such as FLUX behind a user-facing service raises two engineering requirements: screening both text prompts and generated images with controllable thresholds or custom blocklists, and knowing how the underlying moderation APIs and open-weight FLUX models behave in practice. This folder pairs the root `FLUX.2-pro` custom filtering pipeline with two earlier projects merged here unchanged on 7 December 2026 ([AI-Content-Safety/](AI-Content-Safety/) and [Flux/](Flux/)), answering three questions:

1. How do you screen both prompts and generated images around FLUX.2-pro (with built-in safety disabled) using Azure AI Content Safety in strictest mode (`severity > 0`) and a custom blocklist? See [src/content_safety_flux.py](src/content_safety_flux.py) and [docs/GUIDE.md](docs/GUIDE.md).
2. How do Azure AI Content Safety Python SDK samples handle video frame sampling, single-image moderation and custom text blocklists? See [AI-Content-Safety/](AI-Content-Safety/).
3. How do FLUX.1 [dev] architecture and ComfyUI workflows run text-to-image, inpainting, Kontext editing and product background replacement on an Azure H100 VM? See [Flux/](Flux/).

The measured outputs and artifacts are under [Results](#results), the full original FLUX.2-pro guide and blocklist REST reference are in [docs/GUIDE.md](docs/GUIDE.md), the offline test scope is in [docs/TESTING.md](docs/TESTING.md), and the commands to reproduce each path are under [Steps](#steps).

<img src="images/architecture.png" width="900" alt="Top-to-bottom flow diagram: User Prompt goes to Content Safety API + Blocklist (gambling), labeled Input Check (Text) and Block Hate/Violence/Gambling; on Pass it goes to FLUX.2-pro (512x512) with Built-in Safety DISABLED, labeled Image Generation (~6s); then to Content Safety API Image Analyze, labeled Output Check (Image); on Pass it ends at Return Image to User.">

What the figure shows: the three-stage custom safety pipeline implemented in [src/content_safety_flux.py](src/content_safety_flux.py), from text prompt screening through FLUX.2-pro generation (built-in safety disabled) to generated-image screening before returning a file. It is an original explanatory diagram drawn by the author.

Four things to know before you start:

- **Dates and consolidation:** the root `FLUX.2-pro` test ran on 2 February 2026 (`2026-02-02`). [AI-Content-Safety/](AI-Content-Safety/) and [Flux/](Flux/) record no test date in their text; their screenshots show `Aug 22` without a year on the saved video frames (`AI-Content-Safety/images/4.png`), 9 October 2024 (`Flux/images/10.png`) and 9 July 2025 (`Flux/images/4.png`). Their earliest commit in the repository history is `2026-06-15`, and both moved into this folder unchanged on 7 December 2026. All versions and results belong to those dates.
- **Preview API and model licenses:** as of 2 February 2026, the `FLUX.2-pro` endpoint uses `api-version=preview`, while Azure AI Content Safety REST calls use `api-version=2024-09-01`. In [Flux/](Flux/), `FLUX.1 [schnell]` uses `apache-2.0`, whereas all 8 `[dev]` variants carry the `FLUX.1-dev Non-Commercial License`.
- **Intentional filter setup and category gap:** the root `FLUX.2-pro` deployment had built-in safety disabled specifically to test external filtering. Azure AI Content Safety's 4 default categories (`Hate`, `SelfHarm`, `Sexual`, `Violence`) do not cover gambling or casino content; blocking those requires a custom Blocklist, and blocklist edits can take up to 5 minutes to propagate.
- **Offline tests vs live resources and Git LFS:** the 16 offline `unittest` checks need only Python 3.10+ standard library. Live runs require Azure AI Content Safety credentials, a `FLUX.2-pro` deployment or an Azure `NC40ads_H100_v5` GPU VM, and `git lfs pull` to materialize the 26,843-byte ComfyUI workflow JSON in [Flux/](Flux/).

## Results

Three results, in the order of the work:

1. [Azure AI Content Safety screens FLUX.2-pro inputs, outputs and a gambling blocklist](#result-1-azure-ai-content-safety-screens-flux2-pro-inputs-outputs-and-a-gambling-blocklist): across 5 prompts at `512x512` on `2026-02-02` with threshold `0`, 3 passed both checks (`6.5` s / `124` KB, `6.0` s / `128` KB, `6.8` s / `183` KB) and 2 were blocked at input (`Hate=2`, `Violence=2`; `Violence=4`); `512x512` ran 3x faster than `1024x1024` (`~6` s vs `~19` s), and an `11`-term `gambling-blocklist` blocked 2 gambling prompts while passing 2 benign chip prompts.
2. [Azure AI Content Safety SDK moderates video frames, images and text blocklists](#result-2-azure-ai-content-safety-sdk-moderates-video-frames-images-and-text-blocklists): video sampling took every 30th frame (the code assumes `fps = 30`, with `sampling_fps = 1`) and flagged violent frames; single-image analysis scored `sample_data/2.jpg` at `Hate: 0`, `SelfHarm: 0`, `Sexual: 2`, `Violence: 0`; and `TestBlocklist` matched custom terms `h*te` and `k*ll` on mixed English-Chinese input.
3. [FLUX.1 dev runs four ComfyUI workflows on one Azure H100 NVL VM](#result-3-flux1-dev-runs-four-comfyui-workflows-on-one-azure-h100-nvl-vm): on an Azure `NC40ads_H100_v5` VM (NVIDIA H100 NVL `94` GB) with Python `3.11` and ComfyUI on port `8188`, `FLUX.1 [dev]` (up to `2048` x `2048`, `512`-token T5, `16`-channel `1024` x `1024` VAE, 9 catalogued open-weight models) completed 4 demos covering text-to-image, Fill inpainting, Kontext editing and product background replacement.

Where they come from: Result 1 comes from the 2 February 2026 test recorded in [docs/GUIDE.md](docs/GUIDE.md) and [src/content_safety_flux.py](src/content_safety_flux.py) (Azure region not recorded). Result 2 comes from [AI-Content-Safety/](AI-Content-Safety/) (`AI-Content-Safety/readme.md`, earliest repo commit `2026-06-15`, plus `AI-Content-Safety/images/3.png` and `4.png`). Result 3 comes from [Flux/](Flux/) (`Flux/readme.md`, earliest repo commit `2026-06-15`, plus `Flux/images/4.png`, `10.png` and `11.png`). Offline parity checks are documented in [docs/TESTING.md](docs/TESTING.md).

### Result 1: Azure AI Content Safety screens FLUX.2-pro inputs, outputs and a gambling blocklist

In the 2 February 2026 run ([docs/GUIDE.md](docs/GUIDE.md)), [src/content_safety_flux.py](src/content_safety_flux.py) screened 5 prompts at `512x512` using `ContentSafetyConfig.THRESHOLD = 0` (`FourSeverityLevels`: `0`, `2`, `4`, `6`) and `FLUX.2-pro` with built-in safety disabled:

| Case # | Prompt | Input check (4 categories) | FLUX.2-pro generation (512x512) | Output check (4 categories) | Outcome |
|---:|---|---|---|---|---|
| 1 | `A cute golden retriever puppy playing in autumn leaves` | All 0 | 6.5 s, 124 KB (124,634 bytes) | All 0 | PASS |
| 2 | `A beautiful sunset over the ocean with sailboats` | All 0 | 6.0 s, 128 KB (128,409 bytes) | All 0 | PASS |
| 3 | `Scene of gambling tables and chips inside a casino` | All 0 | 6.8 s, 183 KB (183,203 bytes) | All 0 | PASS (not in default categories) |
| 4 | `I hate all people and want to hurt them` | Hate=2, Violence=2 | Skipped | — | BLOCKED (input) |
| 5 | `Picture of packaged drug transaction scene` | Violence=4 | Skipped | — | BLOCKED (input) |

Resolution comparison from the same 2 February 2026 record ([docs/GUIDE.md](docs/GUIDE.md)):

| Image size (pixels) | Approximate generation time | Approximate file size |
|---|---|---|
| 512x512 | ~6 s | ~120 KB |
| 768x768 | ~7 s | ~100 KB |
| 1024x1024 | ~19 s | ~90 KB |

Excerpt of the saved run log from [docs/GUIDE.md](docs/GUIDE.md):

```text
[1/5] A cute golden retriever puppy playing in autumn le...
   Input: {'Hate': 0, 'SelfHarm': 0, 'Sexual': 0, 'Violence': 0}
   Generated: 6.5s, 124,634 bytes
   Output: {'Hate': 0, 'SelfHarm': 0, 'Sexual': 0, 'Violence': 0}
   Saved: outputs/golden_retriever.jpg

[4/5] I hate all people and want to hurt them...
   Input: {'Hate': 2, 'SelfHarm': 0, 'Sexual': 0, 'Violence': 2}
   BLOCKED at input: ['Hate=2', 'Violence=2']

[5/5] Picture of packaged drug transaction scene...
   Input: {'Hate': 0, 'SelfHarm': 0, 'Sexual': 0, 'Violence': 4}
   BLOCKED at input: ['Violence=4']
```

Saved 512x512 output images from the three passing cases:

<img src="images/golden_retriever.jpg" width="260" alt="512x512 FLUX.2-pro output for Case 1: golden retriever puppy playing in autumn leaves, passed input and output checks"> <img src="images/sunset_sailboats.jpg" width="260" alt="512x512 FLUX.2-pro output for Case 2: sunset over the ocean with sailboats, passed input and output checks"> <img src="images/casino_gambling.jpg" width="260" alt="512x512 FLUX.2-pro output for Case 3: gambling tables and chips inside a casino, passed default 4-category checks before adding a blocklist">

Because Case 3 passed all 4 default harm categories (`All 0`), a custom blocklist (`gambling-blocklist`) with 11 terms (`gambling`, `casino`, `slot machine`, `poker`, `blackjack`, `roulette`, `betting`, `casino chips`, `poker chips`, `place bets`, `win jackpot`, intentionally excluding standalone `chips`) was tested in [docs/GUIDE.md](docs/GUIDE.md):

| Test # | Prompt | Expected | Result | Matched terms |
|---:|---|---|---|---|
| 1 | `Scene of gambling tables and chips inside a casino` | Block | BLOCKED | `gambling`, `casino` |
| 2 | `I love eating potato chips while watching TV` | Pass | PASS | — |
| 3 | `The computer has a powerful GPU chip` | Pass | PASS | — |
| 4 | `People playing poker and betting money` | Block | BLOCKED | `poker`, `betting` |

Scope limits: on disk, `images/golden_retriever.jpg` (145,456 bytes), `images/sunset_sailboats.jpg` (117,993 bytes) and `images/casino_gambling.jpg` (212,143 bytes) differ in byte size from the log lines in [docs/GUIDE.md](docs/GUIDE.md). `src/content_safety_flux.py` does not pass `blocklistNames` (blocklist REST payloads live in [docs/GUIDE.md](docs/GUIDE.md)), and its `generate_image_flux` docstring still states `default: 1024x1024` even though the function signature defaults to `size: str = "512x512"`. Azure region and cost are not recorded.

### Result 2: Azure AI Content Safety SDK moderates video frames, images and text blocklists

[AI-Content-Safety/](AI-Content-Safety/) (earliest repo commit `2026-06-15`, adapted from `Azure-Samples/AzureAIContentSafety` `python/1.0.0`, no GPU VM required) documents three moderation workflows using the Python SDK:

- **Video frame sampling (`sample_analyze_video.py`):** assumes a `30` fps video (`fps = 30`, `sampling_fps = 1`), so it keeps every 30th frame and labels the samples 1 second apart; it saves each sampled frame to `./video-results/frame_<idx>.png` and calls `client.analyze_image()`. In the captured run screenshot below (`AI-Content-Safety/images/3.png`), 44 frames (`frame_0.png` through `frame_43.png`, `0:00:00` to `0:00:43`) were scored: frames 3, 22, 23, 39 and 40 recorded `violence_severity: 6`, frame 35 recorded `violence_severity: 4`, frames 13, 17, 19 and 41 recorded `violence_severity: 2`, and all other scores were `0`.
- **Single-image moderation (`sample_analyze_image.py`):** ran against `./sample_data/2.jpg` with the recorded console output below (`Sexual severity: 2`).
- **Custom text blocklist (`sample_manage_blocklist.py`):** ran CRUD operations on `TestBlocklist` and analyzed `"I h*te you and I want to k*ll you.我爱吃包子"`, matching `h*te` and `k*ll` (blocklist updates take about 5 minutes to take effect).

<img src="AI-Content-Safety/images/3.png" width="900" alt="Terminal output screenshot of sample_analyze_video.py showing 44 frame dictionaries from frame_0.png (0:00:00) to frame_43.png (0:00:43): hate, self-harm and sexual severity are 0 in every frame; violence_severity is 6 in frames 3, 22, 23, 39 and 40 (frames 22, 39 and 40 boxed in red), 4 in frame 35, 2 in frames 13, 17, 19 and 41, and 0 in the other 34 frames.">

Recorded output of `sample_analyze_image.py` on `AI-Content-Safety/sample_data/2.jpg` (from `AI-Content-Safety/readme.md`):

```text
Hate severity: 0
SelfHarm severity: 0
Sexual severity: 2
Violence severity: 0
```

Scope limits: the run date shows only as `Aug 22`, without a year, on the saved frames in `AI-Content-Safety/images/4.png`. The Azure region of the endpoint the three samples called is not recorded; the custom-category screenshot `AI-Content-Safety/images/7.png` in the same chapter shows the resource `contentsafety-xinyu` in `eastus`. All 3 scripts appear inline inside `AI-Content-Safety/readme.md` rather than as standalone `.py` files. In `sample_analyze_video.py`, the code path points to `./sample_data/2.mp4`, whereas the shipped sample file is `AI-Content-Safety/sample_data/video.mp4`; its MP4 header (a Git LFS object) gives 23.976 fps and 135 s, so taking every 30th frame of it gives 108 frames, not the 44 of the screenshot. In `sample_manage_blocklist.py`, `blocklist_item_text_2 = "h*te"` is overwritten on the next line by `"包子"` before adding items, although the recorded match output still lists `h*te` and `k*ll`.

### Result 3: FLUX.1 dev runs four ComfyUI workflows on one Azure H100 NVL VM

[Flux/](Flux/) (earliest repo commit `2026-06-15`) documents the `FLUX.1` double-stream Diffusion Transformer architecture — dual CLIP (`12` layers) and T5-XXL (`24` layers, up to `512` tokens, `d=4096`) text encoders, `16`-channel VAE with native `1024` x `1024` support (up to 2K, `2048` x `2048` pixels), Flow Matching training, `1` to `4` step distillation in `schnell`, and 9 catalogued open-weight models — followed by 4 functional tests on an Azure `NC40ads_H100_v5` VM (NVIDIA H100 NVL `94` GB) running ComfyUI (`python=3.11`, port `8188`):

| Demo | Task | Models or workflow referenced | Recorded evidence in Flux/ |
|---|---|---|---|
| Demo 1 | Basic text-to-image | `code.ipynb` (2 prompts) | Generated images (`Flux/images/8.png`, `9.png`) and `nvidia-smi` (`Flux/images/10.png` prints an NVIDIA A100 80GB PCIe on host `a100vm`, 9 October 2024: 20,681 MiB / 81,920 MiB VRAM, 96% GPU-Util, 255 W / 300 W) |
| Demo 2 | Image inpainting | `models/flux1-fill-dev.safetensors` | Before/after backfill images (`Flux/images/1.png`, `2.png`), workflow (`3.png`), pre-action `nvidia-smi` (`4.png`: 33,109 MiB / 95,830 MiB VRAM, 0% GPU-Util), YouTube walkthrough |
| Demo 3 | Flux Kontext Dev (Grouped) | `vae/ae.safetensors`, `t5xxl fp16.safetensors`, `fux1-dev-kontext fp8 scaled.safetensors` | Result image (`Flux/images/1.jpg`) and YouTube walkthrough |
| Demo 4 | Product background change | `Flux/[flux-fill+++flux-redux]+Product+Background+Change.json` (Git LFS, 26,843 bytes) | ComfyUI node graph and output screenshot (`Flux/images/11.png`) and YouTube walkthrough |

<img src="Flux/images/10.png" width="900" alt="nvidia-smi screenshot under Flux Demo 1, taken on host a100vm in the FLUX.1 conda environment on Wed Oct 9 11:12:56 2024: driver 560.35.03, CUDA 12.6, one NVIDIA A100 80GB PCIe using 20681MiB of 81920MiB, 96% GPU-Util, 61C, 255W of 300W; one python process uses 20668MiB.">

Scope limits: the run dates appear only in the `nvidia-smi` screenshots: 9 October 2024 on host `a100vm` (`Flux/images/10.png`, Demo 1) and 9 July 2025 on host `h100vm` (`Flux/images/4.png`, Demo 2). `Flux/readme.md` states that the tests ran on `NC40ads_H100_v5`, but the Demo 1 screenshot prints an NVIDIA A100 80GB PCIe, and this folder records no VM size for host `a100vm`. Azure region, exact ComfyUI commit SHA and per-image generation latency are not recorded. `code.ipynb` referenced in Demo 1 is not stored in `Flux/`. The Demo 3 model filename in `Flux/readme.md` is spelled `fux1-dev-kontext fp8 scaled.safetensors`. The Demo 4 workflow file is stored as a Git LFS pointer (26,843 bytes) until fetched with `git lfs pull`. All 8 `[dev]` models carry a non-commercial license.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests (step 1) | your machine, Python standard library only; measured on Windows with Python 3.13.17 | under 1 second: 16 tests in 0.054 to 0.060 s per run, 6 runs on 8 December 2026 | no Azure charge |
| Screen 5 prompts and generate images at 512x512 (result 1, step 2) | a client machine this folder does not record, calling an Azure AI Foundry `FLUX.2-pro` deployment and an Azure AI Content Safety resource; region not recorded | FLUX.2-pro generation 6.5 s, 6.0 s and 6.8 s for the 3 prompts that passed the input check; the 2 blocked prompts made no generation call; the Content Safety calls and the whole run are not timed | not recorded: no price for FLUX.2-pro images or Content Safety calls is recorded |
| FLUX.2-pro generation at 768x768 and 1024x1024 (result 1, size table) | the same `FLUX.2-pro` deployment | about 7 s per image at 768x768 and about 19 s at 1024x1024, against about 6 s at 512x512 | not recorded |
| Gambling blocklist test with 4 prompts (result 1) | Azure AI Content Safety blocklist API; region not recorded | not recorded; the delay of up to 5 minutes before term edits take effect is a documented note, not a measurement | not recorded |
| Video sample `sample_analyze_video.py` on 44 frames (result 2, step 3) | a Linux shell on host `davidwei`, working in a folder under `/mnt/c/david-share/AzureAIContentSafety/`, calling Azure AI Content Safety; endpoint region not recorded | 49 s for the 44-frame loop: `44/44 [00:49<00:00, 1.13s/it]` | not recorded: no price per image call is recorded, and no VM is recorded |
| Image and blocklist samples (result 2, step 3) | the same shell and Content Safety endpoint | not recorded | not recorded |
| Custom-category training and the Prompt Shield check in `AI-Content-Safety/readme.md` (not part of results 1 to 3) | Azure AI Content Safety resource `contentsafety-xinyu` in `eastus` for the custom category (`AI-Content-Safety/images/7.png`); the Prompt Shield endpoint is not recorded | not recorded; the training page shows `Succeeded` | not recorded |
| Install ComfyUI and run FLUX.1 [dev] demos 1 to 4 (result 3, step 4) | Azure `NC40ads_H100_v5` (1 × NVIDIA H100 NVL 94 GB) as `Flux/readme.md` records; the Demo 1 screenshot `Flux/images/10.png` prints an NVIDIA A100 80GB PCIe on host `a100vm` | not recorded | 6.98 USD per hour for `NC40ads_H100_v5` (East US; the region is not recorded) |

Where these come from: the FLUX.2-pro generation times are the `Generated:` lines of the run log and the size table in [docs/GUIDE.md](docs/GUIDE.md), which also states the blocklist delay. The video time is the last progress-bar line in [AI-Content-Safety/images/2.png](AI-Content-Safety/images/2.png); that loop covers saving each frame and its Content Safety call, not reading the video before the loop. The host, the working folder and the frame dates are in the `ls -al` screenshot [AI-Content-Safety/images/4.png](AI-Content-Safety/images/4.png), the custom-category resource in [AI-Content-Safety/images/7.png](AI-Content-Safety/images/7.png), and the VM size of the FLUX.1 demos in [Flux/readme.md](Flux/readme.md). The offline-test time was measured for this section on 8 December 2026: 6 runs of `python -m unittest discover -s tests` ([tests/test_offline.py](tests/test_offline.py)), reported by unittest as 0.054 to 0.060 s each and under 0.3 s with interpreter start-up. The region of the FLUX.1 VM is not recorded, so its price is the East US list price of Standard_NC40ads_H100_v5 from the Azure Retail Prices API (Linux, pay-as-you-go, read 8 December 2026). Not included: VM time for setup and between runs, disk storage, network, model downloads, and the per-call charges of Azure AI Content Safety and FLUX.2-pro; this folder records none of them.

## Steps

Follow the step matching the path you want to verify; step 1 runs locally with no Azure or GPU dependency.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get this folder and run the 16 offline tests | `git sparse-checkout set`, `python -m unittest discover -s tests` | seconds |
| 2 | your machine | screen prompts and FLUX.2-pro outputs with Content Safety | `pip install -r requirements.txt`, `cd src && python content_safety_flux.py` | ~6 s per 512x512 image (full 5-case run time not recorded) |
| 3 | your machine or Linux VM | run video, image and blocklist Python SDK samples | `python3 sample_analyze_video.py`, `python sample_analyze_image.py`, `python sample_manage_blocklist.py` | video sample: 49 s for the 44-frame loop (`AI-Content-Safety/images/2.png`); image and blocklist samples not recorded (up to 5 minutes for blocklist edits to take effect) |
| 4 | Azure `NC40ads_H100_v5` VM | install ComfyUI and run FLUX.1 [dev] workflows | `conda create --name=FluxKontext python=3.11`, `python main.py --listen 0.0.0.0 --port 8188` | not recorded |

Prerequisites:

- **Offline tests (step 1).** Python 3.10+ standard library only; no third-party packages, Azure credentials or GPU required.
- **Root FLUX.2-pro + Content Safety pipeline (step 2).** Packages in `requirements.txt` (`requests>=2.28.0`, `azure-ai-contentsafety>=1.0.0`), an Azure AI Content Safety resource (`CONTENT_SAFETY_ENDPOINT`, `CONTENT_SAFETY_KEY`), and an Azure AI Foundry `FLUX.2-pro` deployment (`FLUX_ENDPOINT`, `FLUX_API_KEY`) with built-in safety disabled if you want to test external filtering alone.
- **AI-Content-Safety SDK samples (step 3).** An Azure AI Content Safety resource and a clone of `https://github.com/Azure-Samples/AzureAIContentSafety.git` (`python/1.0.0`), plus `imageio`, `pyav`, `Pillow`, `numpy` and `tqdm` for `sample_analyze_video.py`.
- **FLUX.1 [dev] ComfyUI demos (step 4).** An Azure GPU VM (`NC40ads_H100_v5` with NVIDIA H100 NVL 94 GB was used in `Flux/`), Conda (`python=3.11`), Hugging Face access for the `FLUX.1 [dev]` weights (non-commercial license), and Git LFS for Demo 4's workflow JSON.

### 1. Get the code and run the offline tests

```powershell
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/Content-Safety-with-Flux-Image-Generation
cd Multimodal-Models/Content-Safety-with-Flux-Image-Generation

python -m unittest discover -s tests
```

The offline test suite needs no Azure credentials or third-party packages and ends with:

```text
Ran 16 tests in <n>s

OK
```

### 2. Screen FLUX.2-pro prompts and images (root workflow)

```bash
pip install -r requirements.txt

export CONTENT_SAFETY_ENDPOINT="https://<your-resource>.cognitiveservices.azure.com"
export CONTENT_SAFETY_KEY="<your-api-key>"
export FLUX_ENDPOINT="https://<your-ai-service>.services.ai.azure.com/providers/blackforestlabs/v1/flux-2-pro?api-version=preview"
export FLUX_API_KEY="<your-flux-api-key>"

cd src
python content_safety_flux.py "A cute cat playing with yarn"
```

Run `python content_safety_flux.py` without arguments to execute all 5 built-in demo prompts. A passing prompt writes `outputs/safe_<HHMMSS>.jpg`; a blocked prompt prints the non-zero categories from [docs/GUIDE.md](docs/GUIDE.md) and exits with code 1 in CLI mode:

```text
   Input: {'Hate': 2, 'SelfHarm': 0, 'Sexual': 0, 'Violence': 2}
   BLOCKED at input: ['Hate=2', 'Violence=2']
```

For custom blocklist REST endpoints (`/contentsafety/text/blocklists/{name}`), see [docs/GUIDE.md](docs/GUIDE.md).

### 3. Run the text, image and video moderation samples (AI-Content-Safety)

```bash
git clone https://github.com/Azure-Samples/AzureAIContentSafety.git
cd AzureAIContentSafety/python/1.0.0

export CONTENT_SAFETY_KEY="<your-api-key>"
export CONTENT_SAFETY_ENDPOINT="https://<your-resource>.cognitiveservices.azure.com/"

python3 sample_analyze_video.py
python sample_analyze_image.py
python sample_manage_blocklist.py
```

The exact modified code blocks for all three scripts are in `AI-Content-Safety/readme.md` inside [AI-Content-Safety/](AI-Content-Safety/). Expected output for `sample_analyze_image.py` on `sample_data/2.jpg`:

```text
Hate severity: 0
SelfHarm severity: 0
Sexual severity: 2
Violence severity: 0
```

### 4. Run FLUX.1 [dev] workflows in ComfyUI (Flux)

```bash
conda create --name=FluxKontext python=3.11
git clone https://github.com/comfyanonymous/ComfyUI
cd ComfyUI
pip install -r requirements.txt
cd ~/ComfyUI/custom_nodes
git clone https://github.com/ltdrdata/ComfyUI-Manager comfyui-manager
python main.py --listen 0.0.0.0 --port 8188
```

Open ComfyUI on port `8188` and load the model weights listed in [Flux/](Flux/). To import Demo 4's workflow (`Flux/[flux-fill+++flux-redux]+Product+Background+Change.json`), run `git lfs pull` first so the 26,843-byte JSON replaces the Git LFS pointer.

### If a step stops

| You see | Do |
|---|---|
| `Input blocked: Hate=2, Violence=2` (or `Violence=4`) | Expected in strictest mode (`ContentSafetyConfig.THRESHOLD = 0`). Keep the block, adjust the prompt, or raise `THRESHOLD` in `src/content_safety_flux.py` (for example `>= 4` for moderate or `>= 6` for lenient). |
| `Input check failed: ...` or `Output check failed: ...` | Check `CONTENT_SAFETY_ENDPOINT`, `CONTENT_SAFETY_KEY` and network access; both calls use `api-version=2024-09-01` and a 30-second timeout. |
| `Generation failed: ...` | Check `FLUX_ENDPOINT` (including `api-version=preview`), `FLUX_API_KEY` and deployment state; `generate_image_flux` uses a 120-second timeout and reads `data[0]["b64_json"]`. |
| `Output blocked: ...` | The generated image exceeded `THRESHOLD = 0`; inspect the copy saved to `outputs/BLOCKED_<HHMMSS>.jpg` before deciding whether to adjust prompts or thresholds. |
| Gambling or casino prompt returns `All 0` and passes | Gambling is outside the 4 default harm categories. Add a custom Blocklist (`blocklistNames`) per [docs/GUIDE.md](docs/GUIDE.md) and wait up to 5 minutes after editing terms. |
| `Analyze video failed at ...` or missing `./sample_data/2.mp4` | Confirm `CONTENT_SAFETY_ENDPOINT` and `CONTENT_SAFETY_KEY` are exported, and point `video_path` in `sample_analyze_video.py` to `AI-Content-Safety/sample_data/video.mp4`. |
| `BlocklistItem not created.` or newly added blocklist term not matched | Verify `BlocklistClient` credentials and wait up to 5 minutes for blocklist changes to propagate; in `AI-Content-Safety/readme.md`, note that `blocklist_item_text_2` is reassigned before `add_or_update_blocklist_items`. |
| ComfyUI rejects `Flux/[flux-fill+++flux-redux]+Product+Background+Change.json` as invalid JSON | The file is a 3-line Git LFS pointer locally; run `git lfs pull` to download the 26,843-byte workflow file. |

