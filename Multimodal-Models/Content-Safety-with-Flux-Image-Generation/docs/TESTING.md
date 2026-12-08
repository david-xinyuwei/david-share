# Testing

[中文](TESTING_CN.md) · back to the [README](../README.md)

This page documents what the offline test suite verifies, how to run it, what each test class asserts, and what requires live Azure or GPU environments.

## The checks

| Check | Command | Needs | Proves | Does not prove |
|---|---|---|---|---|
| Offline tests | `python -m unittest discover -s tests -v` | Python 3.10+ standard library only | Python syntax (`ast.parse`) across `src/content_safety_flux.py` and embedded samples, default config values, strictest-mode filtering and early input-block decisions with stubbed HTTP responses, chapter and asset presence, and number parity between the README pair and source files | that live Azure AI Content Safety or FLUX.2-pro endpoints accept requests, or that ComfyUI generates images on a GPU VM |
| Live FLUX.2-pro + Content Safety run | `cd src && python content_safety_flux.py` | Azure AI Content Safety resource, Azure AI Foundry FLUX.2-pro deployment (built-in safety disabled), `pip install -r requirements.txt` | end-to-end input check, image generation and output check against live endpoints | custom blocklist matching (not wired into `src/content_safety_flux.py`; see [docs/GUIDE.md](GUIDE.md)) |
| Live text/image/video moderation samples | `python3 sample_analyze_video.py`, `python sample_analyze_image.py`, `python sample_manage_blocklist.py` | Azure AI Content Safety resource and `Azure-Samples/AzureAIContentSafety` (`python/1.0.0`) | live video frame sampling, single-image moderation and blocklist CRUD via the Python SDK | exact frame scores on videos other than `AI-Content-Safety/sample_data/video.mp4` |
| Live FLUX.1 [dev] ComfyUI demos | `python main.py --listen 0.0.0.0 --port 8188` | Azure `NC40ads_H100_v5` (NVIDIA H100 NVL 94 GB) or comparable GPU VM, ComfyUI, downloaded FLUX.1 weights, `git lfs pull` for Demo 4 workflow | interactive generation, inpainting, Kontext editing and product background replacement | reproduction of `code.ipynb` (not included in `Flux/`) |

## Offline tests

```powershell
python -m unittest discover -s tests -v
```

All 16 tests run offline without installing `requests` or `azure-ai-contentsafety`. `WorkflowLogicWithMockedRequests` injects a lightweight stub `requests` module into `sys.modules` while importing `src/content_safety_flux.py`, feeds real Azure Content Safety and FLUX response shapes, and writes temporary test files only inside `tempfile.TemporaryDirectory()`.

| Test class | Tests | What it asserts |
|---|---|---|
| `CodeStructureAndSyntax` | 3 | Every `.py` file under the project parses with `ast.parse` and `src/content_safety_flux.py` defines the expected classes and functions; all 3 embedded Python scripts in `AI-Content-Safety/readme.md` parse with `ast.parse`; `requirements.txt` pins `requests>=2.28.0` and `azure-ai-contentsafety>=1.0.0`, and `ContentSafetyConfig.API_VERSION` (`2024-09-01`), `THRESHOLD` (`0`) and `generate_image_flux` default `size` (`512x512`) match the documented values |
| `WorkflowLogicWithMockedRequests` | 5 | `check_text_safety` passes all-zero scores and sends `outputType="FourSeverityLevels"` with `timeout=30`; non-zero severities (`Hate=2`, `Violence=2`, `Violence=4`) are blocked; `check_image_safety` base64-encodes image bytes and flags `Sexual=2`; `safe_generate_image` stops at input when unsafe without calling FLUX or writing files; `safe_generate_image` saves `safe_*.jpg` on full pass and `BLOCKED_*.jpg` when blocked at output |
| `ChaptersAndAssets` | 4 | Root docs, `src/content_safety_flux.py`, `AI-Content-Safety/` (including its 4 sample files) and `Flux/` files exist; the ComfyUI workflow file is either valid JSON or a valid Git LFS pointer (`size 26843`); root PNG and JPEG images carry valid file headers; all `docs/*.md` pages link back to the root README |
| `EvidenceParity` | 4 | Result 1 numbers (`2026-02-02`, `512x512`, `1024x1024`, generation times and sizes, `Hate=2`/`Violence=2`/`Violence=4`, 11 `gambling-blocklist` terms) match `docs/GUIDE.md`; Result 2 numbers (`fps = 30`, `sampling_fps = 1`, `Sexual severity: 2`, `TestBlocklist`) match `AI-Content-Safety/readme.md`; Result 3 numbers (`NC40ads_H100_v5`, `94GB`, `2048`, `512`, `16`, `1024`, `3.11`, `8188`, 9 open-weight models) match `Flux/readme.md`; both `README.md` and `README-CN.md` have 3 numbered questions matching 3 numbered results |

## What is not tested offline

- Live HTTP calls to Azure AI Content Safety (`/contentsafety/text:analyze`, `/contentsafety/image:analyze`, `/contentsafety/text/blocklists/*`) and Azure AI Foundry `FLUX.2-pro` (`api-version=preview`).
- Image generation latency (`~6 s` at `512x512`, `~7 s` at `768x768`, `~19 s` at `1024x1024`) and the 5-minute blocklist propagation window.
- Video decoding via `imageio.v3` / `pyav` on `AI-Content-Safety/sample_data/video.mp4` and GPU VRAM consumption (`nvidia-smi` screenshots: `20681 MiB` of `81920 MiB` on an NVIDIA A100 80GB PCIe, host `a100vm`, in `Flux/images/10.png`; `33109 MiB` of `95830 MiB` in `Flux/images/4.png`; `Flux/readme.md` names Azure `NC40ads_H100_v5`).
- Downloading the 26,843-byte Git LFS payload for `Flux/[flux-fill+++flux-redux]+Product+Background+Change.json` and executing it inside ComfyUI.
