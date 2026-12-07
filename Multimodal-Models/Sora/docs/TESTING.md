# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page records what the offline tests in `Multimodal-Models/Sora` verify, how to run them, and what remains untested without a live Azure OpenAI `sora-2` deployment.

## The two checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python standard library only (no network, no Azure account) | chapter files and images exist; `azure-api/sora_client.py` and `azure-api/demo.py` parse cleanly; `SoraVideoClient` builds the expected v1 URLs, headers, payloads, polling intervals, error re-raises, and 8192-byte streaming writes; `demo.py` duration mapping and skip/download branches work; every number in the root README Results lists appears verbatim in `azure-api/` or `theory/` | that a live Azure OpenAI `sora-2` endpoint accepts the requests or generates valid MP4 video |
| Live interactive demo | `cd azure-api && pip install -r requirements.txt && python demo.py` | Azure OpenAI resource with a `sora-2` deployment, API key, v1 base URL, and `requests>=2.31.0` | end-to-end video creation, status polling, MP4 download (`original_video.mp4`), and remix (`remixed_video.mp4`) against your subscription | video visual quality or latency outside your own subscription and region |

## Offline tests

Run from the `Multimodal-Models/Sora` folder:

```bash
python -m unittest discover -s tests -v
```

The 19 tests make no network calls. When `requests` is absent from the Python environment, the test suite registers a minimal standard-library stub for `requests.exceptions.HTTPError` and mocks `requests.post` and `requests.get` directly on the loaded `sora_client` module.

| Test class | Tests | What it asserts |
|---|---|---|
| `ChapterStructureAndSyntax` | 4 | all expected files under `azure-api/` and `theory/` exist and are non-empty; the three diagram files under `theory/images/` have valid PNG or JPEG headers; `azure-api/requirements.txt` pins `requests>=2.31.0`; `sora_client.py` and `demo.py` parse via `ast` and define the documented class methods and functions; `docs/TESTING.md` and `docs/TESTING_CN.md` exist and link back to the root READMEs |
| `SoraVideoClientBehavior` | 8 | `__init__` strips trailing slashes from `base_url` and sets `Content-Type` and `api-key` headers; `create_video` posts to `/videos` with default `model="sora-2"`, `size="720x1280"`, `seconds="4"` and passes custom values through; `create_video` prints status/body details and re-raises `HTTPError` for both JSON and plain-text error responses; `remix_video` posts `{"prompt": ...}` to `/videos/{id}/remix`; `get_status` calls `GET /videos/{id}`; `wait_until_complete` polls `queued` -> `in_progress` -> `completed` using the default 20-second `check_interval`; `wait_until_complete` returns `None` immediately on `failed` or `cancelled`; `download_video` streams `GET /videos/{id}/content` with `stream=True` and `chunk_size=8192` |
| `InteractiveDemoLogic` | 4 | `get_user_input` maps `"1"`, `"2"`, `"3"`, empty input, and unknown input to `"4"`, `"8"`, `"12"`, `"4"`, `"4"`; `demo.create_video` uses `size="720x1280"` and saves `original_video.mp4`; `demo.create_video` returns `(None, None)` without downloading when polling fails; `demo.remix_video` skips remixing on an empty prompt and saves `remixed_video.mp4` when a prompt is entered |
| `EvidenceNumberParity` | 3 | `azure-api/README.md` and `azure-api/sora_client.py` contain the documented resolutions, durations, 5 status values, polling interval (`20`), chunk size (`8192`), concurrency limit (`2`), and retention window (`24`); `theory/readme.md` contains the cited architecture figures (`1080p`, `15 s`, `1到4秒`, `20～30`, `8x8`, `16x16`, `2到4帧`, `1920×1080`, `1080×1920`, `2048×858`, `2020`, `Video-VAE`, `DiT`, `ViT`); every number in the numbered Results lists of `README.md` and `README-CN.md` appears verbatim in `azure-api/` or `theory/` |

## What is not tested

- No live Azure OpenAI `sora-2` API calls were run by this test suite; server-side schema changes, quota enforcement, content filtering, and generation latency are only verified when you run `azure-api/demo.py` against your own deployment.
- The four video links in [`azure-api/README.md`](../azure-api/README.md) are placeholders (`<resource-id>`) and are not downloadable assets.
- [`theory/readme.md`](../theory/readme.md) is a conceptual architecture article in Chinese with no runnable training or inference code.
