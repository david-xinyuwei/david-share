# Sora on Azure: Generate and Remix Videos with Sora-2, and How Sora Works

[![Model](https://img.shields.io/badge/model-Sora--2%20%C2%B7%20Azure%20OpenAI-0078D4)](#purpose)
[![API](https://img.shields.io/badge/API-v1%20videos%20%2B%20remix-0078D4)](#result-1-create-poll-download-and-remix-videos-via-4-v1-endpoints)
[![First commit](https://img.shields.io/badge/first%20commit-2026--06--15-0078D4)](#results)
[![Offline tests](https://img.shields.io/badge/offline%20tests-19%20unittest-0078D4)](docs/TESTING.md)

Author: Xinyu Wei · [中文](README-CN.md)

## Purpose

Calling Azure OpenAI `sora-2` for video generation requires an asynchronous create, poll, download, and remix workflow, while evaluating Sora for video tasks requires knowing how its latent spacetime patches and Diffusion Transformer (DiT) work. This folder covers both across two chapter subfolders to answer two questions:

1. How do you create a video with `sora-2` on Azure OpenAI, poll its status, download the MP4, and remix it from Python?
2. How does Sora generate long, variable-resolution videos, and how does its Diffusion Transformer (DiT) differ from ViT?

The answers are under [Results](#results), backed by the two chapter guides in [azure-api/README.md](azure-api/README.md) and [theory/readme.md](theory/readme.md), plus the offline test reference in [docs/TESTING.md](docs/TESTING.md). To run the offline checks or call `sora-2` in your own Azure OpenAI resource, follow [Steps](#steps).

<img src="theory/images/2.png" width="900" alt="Figure in theory/images/2.png: the author's Chinese flowchart of Sora training (raw video, frame sequence, spacetime latent features, spacetime patches and trainable transformer tokens; a GPT-4V description of the video turned into text description vectors; both feeding Diffusion Transformers Training), next to the Language understanding passage of OpenAI's Sora technical report and the DiT block diagram from Scalable Diffusion Models with Transformers.">

What the figure shows: how Sora is trained, as the author lays it out in `theory/images/2.png`. In the flowchart on the left, raw video is split into a frame sequence, turned into spacetime latent features, then into spacetime patches and trainable transformer tokens; GPT-4V writes a standardized description of the video from the frames, and the description becomes text description vectors; both streams feed Diffusion Transformer training. The right side holds two excerpts: the "Language understanding" passage of OpenAI's technical report [Video generation models as world simulators](https://openai.com/index/video-generation-models-as-world-simulators/), which describes re-captioning the training videos, and the DiT block diagram from the paper [Scalable Diffusion Models with Transformers](https://arxiv.org/abs/2212.09748), with the author's note below it that Sora is Stable Diffusion with the U-Net replaced by DiT. The flowchart is the author's; the two excerpts belong to those sources.

Three things to know before you start: both chapters were first committed on 2026-06-15 with no live run date, Azure region, or generation latency recorded in the repository, and the four sample video links in [azure-api/README.md](azure-api/README.md) are `<resource-id>` placeholders; the Python client targets the Azure OpenAI `/openai/v1` video API for `sora-2` using `requests>=2.31.0` (see the official [Azure OpenAI video generation](https://learn.microsoft.com/azure/ai-foundry/openai/concepts/video-generation) and [OpenAI video generation](https://platform.openai.com/docs/guides/video-generation) guides for current availability); and [theory/readme.md](theory/readme.md) is written in Chinese, while the 19 tests in [tests/test_offline.py](tests/test_offline.py) run offline without Azure credentials.

## Results

Two results, in the order of the chapters:

1. [Create, poll, download, and remix videos via 4 v1 endpoints](#result-1-create-poll-download-and-remix-videos-via-4-v1-endpoints): `SoraVideoClient` in [azure-api/sora_client.py](azure-api/sora_client.py) calls `sora-2` at `720x1280` or `1280x720` for 4, 8, or 12 seconds, polls every 20 seconds, streams downloads in 8192 bytes per chunk, and documents limits of 2 concurrent tasks and 24 hours of download retention.
2. [Spacetime patches in latent space and DiT denoising](#result-2-spacetime-patches-in-latent-space-and-dit-denoising): [theory/readme.md](theory/readme.md) contrasts 1 to 4 second short-clip models against Sora's Video-VAE latent compression, 3D spacetime patches (for example `8x8` or `16x16` spatial blocks across 2 to 4 frames), 20 to 30 denoising steps, and native multi-resolution outputs (`1920×1080`, `1080×1920`, `2048×858`; 1080p clips of 15 s).

Where they come from: the two chapters first committed on 2026-06-15 (no live execution date or Azure region is recorded). Result 1 comes from [azure-api/sora_client.py](azure-api/sora_client.py), [azure-api/demo.py](azure-api/demo.py), [azure-api/requirements.txt](azure-api/requirements.txt), and [azure-api/README.md](azure-api/README.md), with client contracts checked offline by [tests/test_offline.py](tests/test_offline.py) ([docs/TESTING.md](docs/TESTING.md)). Result 2 comes from the Chinese architecture chapter [theory/readme.md](theory/readme.md) and its three figures ([theory/images/1.png](theory/images/1.png), [theory/images/2.png](theory/images/2.png), [theory/images/3.png](theory/images/3.png)).

### Result 1: Create, poll, download, and remix videos via 4 v1 endpoints

`SoraVideoClient` authenticates with the `api-key` header against `https://<your-resource>.openai.azure.com/openai/v1` and wraps all four v1 video operations plus a polling helper:

| Method in `SoraVideoClient` | HTTP route | Request parameters and defaults | Return value or side effect | Source |
|---|---|---|---|---|
| `create_video` | `POST /videos` | `model="sora-2"`, `prompt`, `size="720x1280"` (`"720x1280"` or `"1280x720"`), `seconds="4"` (`"4"`, `"8"`, or `"12"`) | returns JSON with `"id"`; prints HTTP status and body before re-raising `HTTPError` | [azure-api/sora_client.py](azure-api/sora_client.py) |
| `get_status` | `GET /videos/{video_id}` | `video_id` in path | returns JSON with `"status"` and `"progress"` | [azure-api/sora_client.py](azure-api/sora_client.py) |
| `wait_until_complete` | polls `GET /videos/{video_id}` | `check_interval=20` seconds | returns the response dict on `completed`; returns `None` on `failed` or `cancelled` | [azure-api/sora_client.py](azure-api/sora_client.py) |
| `download_video` | `GET /videos/{video_id}/content` | `stream=True`, `chunk_size=8192` bytes | writes binary MP4 chunks to `filename` and returns `True` | [azure-api/sora_client.py](azure-api/sora_client.py) |
| `remix_video` | `POST /videos/{video_id}/remix` | `{"prompt": prompt}`; inherits size and duration from the source video | returns JSON with new `"id"` and `"remixed_from_video_id"` | [azure-api/sora_client.py](azure-api/sora_client.py) |

The interactive script [azure-api/demo.py](azure-api/demo.py) prompts for credentials, a video prompt, and a duration choice (`1` -> 4 s, `2` -> 8 s, `3` -> 12 s, default 4 s), calls `create_video` with `size="720x1280"`, saves `original_video.mp4`, and then optionally remixes the completed video into `remixed_video.mp4`. When both steps complete, `demo.py` prints:

```text
Generated Files:
  1. original_video.mp4 - Original video
  2. remixed_video.mp4 - Remixed video
```

Documented service states and limits from [azure-api/README.md](azure-api/README.md): five job states (`queued`, `in_progress`, `completed`, `failed`, `cancelled`), at most 2 concurrent generation tasks, 24 hours of download availability after generation, and `completed` status required before calling remix. Limits of this evidence: no live API run log or generation duration is stored in the folder, and the four sample video links in [azure-api/README.md](azure-api/README.md) are `<resource-id>` placeholders.

### Result 2: Spacetime patches in latent space and DiT denoising

[theory/readme.md](theory/readme.md) compares three video-generation approaches: frame-by-frame extension (such as AnimateDiff, which drifts over longer sequences because each frame conditions on the previous frame), short-clip generation (such as Runway and Pika, trained on 1 to 4 second clips that require stitching for longer videos), and Sora's joint latent-space denoising with a Diffusion Transformer (DiT).

<img src="theory/images/1.png" width="900" alt="Figure from OpenAI's Sora technical report, captured in theory/images/1.png: a stack of 7 video frames passes through a visual encoder into a 3D block of spacetime patches, which is flattened into a 1D sequence; below it is the report's sentence on compressing videos into a lower-dimensional latent space and then decomposing that representation into spacetime patches.">

<img src="theory/images/3.png" width="900" alt="Author flowchart in Chinese from theory/images/3.png with 6 stages of Sora inference: input text, AI expands it into a standard description, Sora generates initial spacetime image units from noise, predicts the next unit from the existing ones, restores the frame sequence, and outputs the video; beside it are sample patches and frames of a video of a wave crashing inside an ornate hall.">

Key architectural points documented in [theory/readme.md](theory/readme.md):

- **Latent spacetime patches**: a Video-VAE compresses video before splitting the latent tensor into 3D patches (illustrated as `8x8` or `16x16` spatial blocks spanning 2 to 4 frames) with `(x, y, t)` positional encoding and diffusion timestep embedding.
- **Hidden denoising and native aspect ratios**: unlike Progressive GAN or StyleGAN upsampling visible pixels from `8×8`, Sora runs roughly 20 to 30 denoising steps inside latent space and decodes to RGB pixels once at the end, supporting native aspect ratios (`1920×1080`, `1080×1920`, `2048×858`) and decoding targets (`720p`, `1080p`, `4K`) for 1080p, 15 s shots.
- **ViT vs DiT**:

| Architecture dimension | ViT (Vision Transformer, 2020) | DiT in Sora (Diffusion Transformer) |
|---|---|---|
| Primary task | discriminative understanding (classification, detection, segmentation) | generative denoising from random noise to video |
| Input tokens | static raw pixel patches (typically `16×16`) | noisy compressed latent / 3D spacetime patches |
| Positional and step encoding | 2D spatial positional embedding | 3D spacetime positional embedding plus diffusion timestep embedding |
| Output head and loss | CLS token + MLP class prediction; Cross-Entropy loss | noise residual or latent update; MSE loss |

Limits of this evidence: [theory/readme.md](theory/readme.md) is a conceptual architecture walkthrough with no local training or inference benchmark; its reference to >20,000 H100 GPUs cites a Wall Street Journal report without a primary URL.

### Time and cost

| Stage | Where it ran | Time measured | Cost at list price |
|---|---|---|---|
| Offline tests (step 1) | your machine; needs only the Python standard library; measured on Windows with Python 3.13.17 | under 1 second: 19 tests in 0.027 to 0.030 s per run, 6 runs on 9 December 2026 | no Azure charge |
| Install `requests` (step 2) | your machine | not recorded | no Azure charge |
| Create a video, poll its status and download the MP4 with `demo.py` (result 1, step 3) | your machine, calling an Azure OpenAI `sora-2` deployment; resource and region not recorded | not recorded: no API run log or generation time is stored in this folder | not recorded: this folder records no `sora-2` price |
| Remix the finished video with `demo.py` (result 1, step 3) | the same machine and `sora-2` deployment | not recorded | not recorded |
| Call `SoraVideoClient` from your own script (step 4) | your machine, calling an Azure OpenAI `sora-2` deployment | not recorded | not recorded |

Where these come from: the offline-test time was measured for this section on 9 December 2026: 6 runs of `python -m unittest discover -s tests` ([tests/test_offline.py](tests/test_offline.py)), reported by unittest as 0.027 to 0.030 s each and 0.41 to 0.49 s with interpreter start-up. The video stages have no time: [azure-api/sora_client.py](azure-api/sora_client.py) and [azure-api/demo.py](azure-api/demo.py) print progress but save no log, and the four sample video links in [azure-api/README.md](azure-api/README.md) are `<resource-id>` placeholders. No step runs on an Azure VM, so the VM list prices from the Azure Retail Prices API (Linux, pay-as-you-go, read 8 December 2026) do not apply, and this folder records no Azure OpenAI resource, region or `sora-2` price. Result 2 ([theory/readme.md](theory/readme.md)) is a conceptual chapter with no run, so it has no row. Not included: the Azure OpenAI charges for created and remixed videos, storage of the downloaded MP4 files, and network; this folder records none of them.

## Steps

Run the offline checks locally, then install `requests` and run the demo against your own Azure OpenAI `sora-2` deployment.

| Order | Where | What | Command | Takes about |
|---|---|---|---|---|
| 1 | your machine | get the folder and run the offline tests | `git clone`, `python -m unittest discover -s tests -v` | under 1 second (offline) |
| 2 | your machine | install the HTTP client dependency | `cd azure-api && pip install -r requirements.txt` | not recorded |
| 3 | your machine | run the interactive generate-and-remix demo | `python demo.py` | not recorded |
| 4 | your machine | call `SoraVideoClient` from your own Python script | `python -c "from sora_client import SoraVideoClient"` | not recorded |

Prerequisites:

- **Azure resource.** An Azure OpenAI resource with a `sora-2` deployment, its API key, and its v1 base URL `https://<your-resource>.openai.azure.com/openai/v1` (region and cost are not recorded in this folder).
- **Python and packages.** Python 3 (offline tests verified on Python 3.13; no packages required for step 1). Steps 2 to 4 install `requests>=2.31.0` from [azure-api/requirements.txt](azure-api/requirements.txt).
- **Service limits.** Keep at most 2 concurrent generation jobs, download outputs within 24 hours, and wait for `completed` status before remixing.

### 1. Get the code and run the offline tests

```bash
git clone --filter=blob:none --sparse https://github.com/david-xinyuwei/david-share.git
cd david-share
git sparse-checkout set Multimodal-Models/Sora
cd Multimodal-Models/Sora

python -m unittest discover -s tests -v
```

The test command uses only the Python standard library and ends with:

```text
Ran 19 tests in <n>s

OK
```

### 2. Install the dependency and run the interactive demo

```bash
cd azure-api
pip install -r requirements.txt
python demo.py
```

Enter your API key, v1 base URL, original video prompt, duration choice (`1` for 4 s, `2` for 8 s, `3` for 12 s), and optional remix prompt. On completion, the script saves `original_video.mp4` and `remixed_video.mp4` in `azure-api/` and prints:

```text
Generated Files:
  1. original_video.mp4 - Original video
  2. remixed_video.mp4 - Remixed video
```

### 3. Call `SoraVideoClient` programmatically

The minimal workflow from [azure-api/README.md](azure-api/README.md) (see [azure-api/sora_client.py](azure-api/sora_client.py) for `example_create_video`, `example_remix_video`, and `example_complete_workflow`):

```python
from sora_client import SoraVideoClient

client = SoraVideoClient(
    api_key="YOUR_API_KEY",
    base_url="https://<your-resource>.openai.azure.com/openai/v1",
)

original = client.create_video(
    prompt="A robot walking in a futuristic city at night",
    size="1280x720",
    seconds="8",
)
client.wait_until_complete(original["id"])
client.download_video(original["id"], "robot_night.mp4")

remixed = client.remix_video(
    video_id=original["id"],
    prompt="Change to bright daytime with blue sky and sunshine",
)
client.wait_until_complete(remixed["id"])
client.download_video(remixed["id"], "robot_day.mp4")
```

### If a step stops

Error messages and documented failure modes from [azure-api/sora_client.py](azure-api/sora_client.py), [azure-api/demo.py](azure-api/demo.py), and [azure-api/README.md](azure-api/README.md):

| You see | Do |
|---|---|
| `ModuleNotFoundError: No module named 'requests'` | run `pip install -r azure-api/requirements.txt` (`requests>=2.31.0`) |
| `API Error Details:` with `Status Code:` and `Response:` (`HTTPError`) | verify your API key, that `base_url` ends with `/openai/v1`, that `sora-2` is deployed, and that `size` is `720x1280` or `1280x720` and `seconds` is `"4"`, `"8"`, or `"12"` |
| `生成失败: failed` or `生成失败: cancelled`, followed by `Failed to create video. Exiting.` | check whether the prompt triggered content filtering or a transient service error, adjust the prompt, and retry |
| `No remix prompt provided. Skipping remix.` | enter a non-empty remix instruction at the prompt if you want a remixed video |
| Request rejected when running parallel jobs | keep at most 2 concurrent video generation tasks and wait for active jobs to finish |
| Download fails for an older video ID | download videos within 24 hours of generation; expired videos must be regenerated |
| Remix request fails on a newly created video ID | call `wait_until_complete(video_id)` first; remix requires the original video to be in `completed` status |
